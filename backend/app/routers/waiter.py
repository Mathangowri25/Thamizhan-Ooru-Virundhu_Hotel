from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Customer, Order, OrderItem, RestaurantTable
from app.schemas import WaiterOrderCreateRequest
from app.security import require_role
from app.services.kitchen_service import (
    compute_loyalty_offer,
    estimate_order_prep_minutes,
    generate_order_code,
    serialize_order,
    upsert_customer_by_phone,
    validate_and_deduct_inventory,
)
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/waiter", tags=["Waiter Portal"])


@router.get("/customer-lookup")
def lookup_customer_by_phone(
    phone: str = Query(..., min_length=4),
    actor: dict = Depends(require_role("waiter", "admin")),
    db: Session = Depends(get_db),
):
    cust = db.query(Customer).filter(Customer.phone == phone.strip()).first()
    if not cust:
        return {"found": False, "customer": None}
    loyalty = compute_loyalty_offer(cust, 100.0)
    return {
        "found": True,
        "customer": {
            "id": cust.id,
            "full_name": cust.full_name,
            "phone": cust.phone,
            "visit_count": cust.visit_count,
            "loyalty_tier": loyalty["tier"],
            "discount_percent": loyalty["discount_percent"],
            "offer_label": loyalty["offer_label"],
        },
    }


@router.get("/orders")
def get_waiter_orders(
    actor: dict = Depends(require_role("waiter")),
    db: Session = Depends(get_db),
):
    waiter = actor["user"]
    my_orders = (
        db.query(Order)
        .filter(Order.waiter_id == waiter.id)
        .order_by(Order.created_at.desc())
        .all()
    )
    all_dine_in = (
        db.query(Order)
        .filter(Order.order_type.in_(["WAITER_DINE_IN", "QR_ADDON"]))
        .order_by(Order.created_at.desc())
        .limit(40)
        .all()
    )
    return {
        "waiter": {
            "id": waiter.id,
            "full_name": waiter.full_name,
            "orders_booked_count": waiter.orders_booked_count,
        },
        "my_orders": [serialize_order(o) for o in my_orders],
        "floor_orders": [serialize_order(o) for o in all_dine_in],
    }


@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def create_waiter_order(
    payload: WaiterOrderCreateRequest,
    actor: dict = Depends(require_role("waiter")),
    db: Session = Depends(get_db),
):
    waiter = actor["user"]
    table = db.query(RestaurantTable).filter(RestaurantTable.id == payload.table_id).first()
    if not table:
        raise HTTPException(status_code=404, detail="Selected table does not exist.")

    resolved_items, depleted_ids = validate_and_deduct_inventory(db, payload.items)
    customer = upsert_customer_by_phone(
        db, full_name=payload.customer_name, phone=payload.customer_phone, increment_visit=False
    )
    prior_visits = customer.visit_count
    customer.visit_count += 1
    customer.loyalty_points += 10

    est_prep, _ = estimate_order_prep_minutes(db, resolved_items)
    subtotal = sum(item.price * qty for item, qty in resolved_items)
    curr_visits = customer.visit_count
    customer.visit_count = prior_visits
    loyalty = compute_loyalty_offer(customer, subtotal)
    customer.visit_count = curr_visits
    total = max(0.0, round(subtotal - loyalty["discount_amount"], 2))

    order = Order(
        order_code="TEMP",
        order_type="WAITER_DINE_IN",
        table_id=table.id,
        customer_id=customer.id,
        waiter_id=waiter.id,
        customer_name_snapshot=customer.full_name,
        customer_phone_snapshot=customer.phone,
        estimated_prep_minutes=est_prep,
        subtotal_amount=subtotal,
        discount_amount=loyalty["discount_amount"],
        total_amount=total,
        loyalty_offer_applied=loyalty["offer_label"],
        status="PENDING",
        notes=payload.notes,
    )
    db.add(order)
    db.flush()
    order.order_code = generate_order_code("WAITER_DINE_IN", order.id)

    for item, qty in resolved_items:
        db.add(
            OrderItem(
                order_id=order.id,
                menu_item_id=item.id,
                quantity=qty,
                unit_price=item.price,
            )
        )

    # Increment Waiter performance counter
    waiter.orders_booked_count += 1
    db.commit()
    db.refresh(order)

    serialized = serialize_order(order)
    # Simultaneous dispatch to Chef Portal and Admin Dashboard + Waiter sync
    await ws_manager.broadcast(
        "order_created",
        {"order": serialized, "source": "waiter"},
        channels=["chef", "admin", "waiter"],
    )
    if depleted_ids:
        await ws_manager.broadcast(
            "menu_updated",
            {"reason": "inventory_depleted", "depleted_ingredient_ids": depleted_ids},
        )

    return {
        "order": serialized,
        "waiter_orders_booked_count": waiter.orders_booked_count,
    }
