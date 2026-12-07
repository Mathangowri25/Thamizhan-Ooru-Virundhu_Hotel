from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Customer, MenuItem, Order, OrderItem, Reservation, RestaurantTable
from app.schemas import QROrderCreateRequest, ReservationCreateRequest
from app.security import get_optional_customer, require_role
from app.services.kitchen_service import (
    compute_loyalty_offer,
    estimate_order_prep_minutes,
    generate_order_code,
    get_customer_recommendations,
    get_kitchen_load_info,
    serialize_menu_item,
    serialize_order,
    serialize_reservation,
    upsert_customer_by_phone,
    validate_and_deduct_inventory,
)
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api", tags=["Customer Pre-Order & Table QR"])


@router.get("/customer/history")
def get_customer_visit_history(
    actor: dict = Depends(require_role("customer")),
    db: Session = Depends(get_db),
):
    customer: Customer = actor["user"]
    reservations = (
        db.query(Reservation)
        .filter(Reservation.customer_id == customer.id)
        .order_by(Reservation.booking_date.desc(), Reservation.time_slot.desc())
        .all()
    )
    orders = (
        db.query(Order)
        .filter(Order.customer_id == customer.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    loyalty = compute_loyalty_offer(customer, 100.0)
    recommendations = get_customer_recommendations(db, customer, limit=4)

    return {
        "customer": {
            "id": customer.id,
            "full_name": customer.full_name,
            "phone": customer.phone,
            "email": customer.email,
            "visit_count": customer.visit_count,
            "loyalty_points": customer.loyalty_points,
            "last_visit_at": customer.last_visit_at.isoformat() if customer.last_visit_at else None,
        },
        "loyalty": loyalty,
        "recommendations": recommendations,
        "reservations": [serialize_reservation(r) for r in reservations],
        "orders": [serialize_order(o) for o in orders],
    }


@router.get("/customer/recommendations")
def get_public_or_customer_recommendations(
    customer: Optional[Customer] = Depends(get_optional_customer),
    db: Session = Depends(get_db),
):
    loyalty = compute_loyalty_offer(customer, 100.0)
    recs = get_customer_recommendations(db, customer, limit=4)
    return {"loyalty": loyalty, "recommendations": recs}


@router.post("/customer/reservations", status_code=status.HTTP_201_CREATED)
async def create_reservation(
    payload: ReservationCreateRequest,
    logged_in_customer: Optional[Customer] = Depends(get_optional_customer),
    db: Session = Depends(get_db),
):
    table = db.query(RestaurantTable).filter(RestaurantTable.id == payload.table_id).first()
    if not table:
        raise HTTPException(status_code=404, detail="Selected table not found.")
    if payload.party_size > table.capacity:
        raise HTTPException(
            status_code=400,
            detail=f"{table.table_code} seats up to {table.capacity} guests. Please select a larger table.",
        )

    # Check Red/Green slot availability
    existing_slot = (
        db.query(Reservation)
        .filter(
            Reservation.table_id == table.id,
            Reservation.booking_date == payload.booking_date,
            Reservation.time_slot == payload.time_slot,
            Reservation.status.in_(["CONFIRMED", "SEATED"]),
        )
        .first()
    )
    if existing_slot:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{table.table_code} is already booked (Red) for {payload.booking_date} at {payload.time_slot}.",
        )

    if logged_in_customer:
        customer = logged_in_customer
        prior_visits = customer.visit_count
        customer.visit_count += 1
        customer.loyalty_points += 15
    else:
        if not payload.customer_name or not payload.customer_phone:
            raise HTTPException(
                status_code=400,
                detail="Please provide customer name and phone number, or log in.",
            )
        customer = upsert_customer_by_phone(
            db, full_name=payload.customer_name, phone=payload.customer_phone, increment_visit=False
        )
        prior_visits = customer.visit_count
        customer.visit_count += 1
        customer.loyalty_points += 15

    if payload.booking_type == "TABLE_PLUS_PREORDER" and not payload.items:
        raise HTTPException(
            status_code=400,
            detail="Please select at least one dish for Table + Pre-Order Food booking.",
        )

    reservation = Reservation(
        customer_id=customer.id,
        table_id=table.id,
        booking_date=payload.booking_date,
        time_slot=payload.time_slot,
        party_size=payload.party_size,
        booking_type=payload.booking_type,
        status="CONFIRMED",
        booked_via="PORTAL",
        active_slot_key=f"{table.id}:{payload.booking_date}:{payload.time_slot}",
        notes=payload.notes,
    )
    db.add(reservation)
    db.flush()

    created_order = None
    depleted_ids = []
    if payload.booking_type == "TABLE_PLUS_PREORDER":
        resolved_items, depleted_ids = validate_and_deduct_inventory(db, payload.items)
        est_prep, _ = estimate_order_prep_minutes(db, resolved_items)
        subtotal = sum(item.price * qty for item, qty in resolved_items)
        curr_visits = customer.visit_count
        customer.visit_count = prior_visits
        loyalty = compute_loyalty_offer(customer, subtotal)
        customer.visit_count = curr_visits
        total = max(0.0, round(subtotal - loyalty["discount_amount"], 2))

        order = Order(
            order_code="TEMP",
            order_type="SCHEDULED_PREORDER",
            reservation_id=reservation.id,
            table_id=table.id,
            customer_id=customer.id,
            customer_name_snapshot=customer.full_name,
            customer_phone_snapshot=customer.phone,
            scheduled_date=payload.booking_date,
            scheduled_time_slot=payload.time_slot,
            estimated_prep_minutes=est_prep,
            subtotal_amount=subtotal,
            discount_amount=loyalty["discount_amount"],
            total_amount=total,
            loyalty_offer_applied=loyalty["offer_label"],
            status="PENDING",
            pre_order_verified=False,
            notes=payload.notes or "Scheduled Pre-Order via Customer Portal",
        )
        db.add(order)
        db.flush()
        order.order_code = generate_order_code("SCHEDULED_PREORDER", order.id)
        for item, qty in resolved_items:
            db.add(
                OrderItem(
                    order_id=order.id,
                    menu_item_id=item.id,
                    quantity=qty,
                    unit_price=item.price,
                )
            )
        db.flush()
        created_order = order

    db.commit()
    db.refresh(reservation)
    if created_order:
        db.refresh(created_order)

    res_data = serialize_reservation(reservation)
    order_data = serialize_order(created_order) if created_order else None

    await ws_manager.broadcast(
        "table_updated",
        {
            "booking_date": payload.booking_date,
            "time_slot": payload.time_slot,
            "table_id": table.id,
            "table_code": table.table_code,
            "status": "BOOKED",
        },
    )
    if order_data:
        await ws_manager.broadcast(
            "order_created",
            {"order": order_data, "source": "preorder"},
            channels=["chef", "admin", "customer"],
        )
    if depleted_ids:
        await ws_manager.broadcast(
            "menu_updated",
            {"reason": "inventory_depleted", "depleted_ingredient_ids": depleted_ids},
        )

    return {
        "reservation": res_data,
        "order": order_data,
        "customer_visit_count": customer.visit_count,
    }


# ---------------------------------------------------------------------------
# Smart Enhancement 1: Table-Side QR Code Self-Ordering
# ---------------------------------------------------------------------------

@router.get("/qr/{qr_token}")
def get_qr_table_session(qr_token: str, db: Session = Depends(get_db)):
    table = db.query(RestaurantTable).filter(RestaurantTable.qr_token == qr_token).first()
    if not table:
        raise HTTPException(status_code=404, detail="Invalid Table QR Code.")
    load_info = get_kitchen_load_info(db)
    items = db.query(MenuItem).order_by(MenuItem.id).all()
    active_orders = (
        db.query(Order)
        .filter(Order.table_id == table.id, Order.status != "CANCELLED")
        .order_by(Order.created_at.desc())
        .limit(10)
        .all()
    )
    return {
        "table": {
            "id": table.id,
            "table_code": table.table_code,
            "label": table.label,
            "shape": table.shape,
            "capacity": table.capacity,
            "zone": table.zone,
            "qr_token": table.qr_token,
        },
        "kitchen_load": load_info,
        "menu": [serialize_menu_item(i, load_info["workload_extra_minutes"]) for i in items],
        "table_orders": [serialize_order(o) for o in active_orders],
    }


@router.post("/qr/{qr_token}/order", status_code=status.HTTP_201_CREATED)
async def place_qr_addon_order(
    qr_token: str,
    payload: QROrderCreateRequest,
    db: Session = Depends(get_db),
):
    table = db.query(RestaurantTable).filter(RestaurantTable.qr_token == qr_token).first()
    if not table:
        raise HTTPException(status_code=404, detail="Invalid Table QR Code.")

    resolved_items, depleted_ids = validate_and_deduct_inventory(db, payload.items)
    customer = None
    if payload.customer_phone.strip():
        customer = upsert_customer_by_phone(
            db, full_name=payload.customer_name, phone=payload.customer_phone, increment_visit=False
        )

    est_prep, _ = estimate_order_prep_minutes(db, resolved_items)
    subtotal = sum(item.price * qty for item, qty in resolved_items)
    loyalty = compute_loyalty_offer(customer, subtotal)
    total = max(0.0, round(subtotal - loyalty["discount_amount"], 2))

    order = Order(
        order_code="TEMP",
        order_type="QR_ADDON",
        table_id=table.id,
        customer_id=customer.id if customer else None,
        customer_name_snapshot=payload.customer_name.strip() or f"{table.table_code} Guest",
        customer_phone_snapshot=payload.customer_phone.strip() or "Walk-in QR",
        estimated_prep_minutes=est_prep,
        subtotal_amount=subtotal,
        discount_amount=loyalty["discount_amount"],
        total_amount=total,
        loyalty_offer_applied=loyalty["offer_label"],
        status="PENDING",
        notes=payload.notes or f"Table-Side QR Self-Order ({table.table_code})",
    )
    db.add(order)
    db.flush()
    order.order_code = generate_order_code("QR_ADDON", order.id)
    for item, qty in resolved_items:
        db.add(
            OrderItem(
                order_id=order.id,
                menu_item_id=item.id,
                quantity=qty,
                unit_price=item.price,
            )
        )
    db.commit()
    db.refresh(order)

    serialized = serialize_order(order)
    await ws_manager.broadcast(
        "order_created",
        {"order": serialized, "source": "qr_addon"},
        channels=["chef", "admin", "waiter", "public"],
    )
    if depleted_ids:
        await ws_manager.broadcast(
            "menu_updated",
            {"reason": "inventory_depleted", "depleted_ingredient_ids": depleted_ids},
        )
    return {"order": serialized}
