from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Chef,
    Customer,
    Ingredient,
    MenuItem,
    Order,
    Reservation,
    RestaurantTable,
    Waiter,
)
from app.schemas import IngredientUpdateRequest
from app.security import require_role
from app.services.kitchen_service import (
    compute_menu_item_availability,
    get_kitchen_load_info,
    serialize_order,
    serialize_reservation,
)
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/admin", tags=["Admin Manager Dashboard"])


@router.get("/dashboard")
def get_admin_dashboard(
    actor: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    orders = db.query(Order).order_by(Order.created_at.desc()).all()
    reservations = db.query(Reservation).order_by(Reservation.booking_date.desc(), Reservation.time_slot.desc()).all()
    waiters = db.query(Waiter).order_by(Waiter.orders_booked_count.desc()).all()
    chefs = db.query(Chef).order_by(Chef.dishes_completed_count.desc()).all()
    customers = db.query(Customer).order_by(Customer.visit_count.desc()).all()
    tables = db.query(RestaurantTable).order_by(RestaurantTable.id).all()

    total_revenue = sum(o.total_amount for o in orders if o.status != "CANCELLED")
    waiter_orders_count = sum(1 for o in orders if o.order_type == "WAITER_DINE_IN")
    preorder_count = sum(1 for o in orders if o.order_type == "SCHEDULED_PREORDER")
    qr_orders_count = sum(1 for o in orders if o.order_type == "QR_ADDON")

    return {
        "admin": {
            "id": actor["user"].id,
            "full_name": actor["user"].full_name,
            "email": actor["user"].email,
        },
        "summary": {
            "total_orders": len(orders),
            "waiter_dine_in_orders": waiter_orders_count,
            "scheduled_preorders": preorder_count,
            "qr_self_orders": qr_orders_count,
            "total_reservations": len(reservations),
            "total_revenue": round(total_revenue, 2),
            "registered_customers": len(customers),
            "kitchen_load": get_kitchen_load_info(db),
        },
        "orders": [serialize_order(o) for o in orders],
        "reservations": [serialize_reservation(r) for r in reservations],
        "waiters": [
            {
                "id": w.id,
                "full_name": w.full_name,
                "email": w.email,
                "phone": w.phone,
                "orders_booked_count": w.orders_booked_count,
            }
            for w in waiters
        ],
        "chefs": [
            {
                "id": c.id,
                "full_name": c.full_name,
                "email": c.email,
                "specialty": c.specialty,
                "dishes_accepted_count": c.dishes_accepted_count,
                "dishes_completed_count": c.dishes_completed_count,
            }
            for c in chefs
        ],
        "customers": [
            {
                "id": cu.id,
                "full_name": cu.full_name,
                "phone": cu.phone,
                "email": cu.email,
                "visit_count": cu.visit_count,
                "loyalty_points": cu.loyalty_points,
                "is_registered": cu.is_registered,
                "total_spent": round(
                    sum(o.total_amount for o in cu.orders if o.status != "CANCELLED"), 2
                ),
            }
            for cu in customers
        ],
        "tables": [
            {
                "id": t.id,
                "table_code": t.table_code,
                "label": t.label,
                "shape": t.shape,
                "capacity": t.capacity,
                "zone": t.zone,
                "qr_token": t.qr_token,
            }
            for t in tables
        ],
    }


@router.get("/inventory")
def get_inventory(
    actor: dict = Depends(require_role("admin", "chef")),
    db: Session = Depends(get_db),
):
    ingredients = db.query(Ingredient).order_by(Ingredient.id).all()
    menu_items = db.query(MenuItem).order_by(MenuItem.id).all()

    return {
        "ingredients": [
            {
                "id": ing.id,
                "name": ing.name,
                "unit": ing.unit,
                "stock_quantity": round(ing.stock_quantity, 2),
                "low_stock_threshold": ing.low_stock_threshold,
                "is_in_stock": ing.is_in_stock,
                "affected_dishes": [link.menu_item.name for link in ing.menu_links],
            }
            for ing in ingredients
        ],
        "menu_availability": [
            {
                "id": mi.id,
                "name": mi.name,
                "is_available_manual": mi.is_available_manual,
                "effective_available": compute_menu_item_availability(mi)[0],
                "reason": compute_menu_item_availability(mi)[1],
            }
            for mi in menu_items
        ],
    }


@router.patch("/inventory/{ingredient_id}")
async def update_ingredient_stock(
    ingredient_id: int,
    payload: IngredientUpdateRequest,
    actor: dict = Depends(require_role("admin", "chef")),
    db: Session = Depends(get_db),
):
    ing = db.query(Ingredient).filter(Ingredient.id == ingredient_id).first()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingredient not found.")

    if payload.stock_quantity is not None:
        ing.stock_quantity = round(payload.stock_quantity, 2)
        if payload.is_in_stock is None:
            ing.is_in_stock = ing.stock_quantity > 0

    if payload.is_in_stock is not None:
        ing.is_in_stock = payload.is_in_stock
        if payload.is_in_stock and ing.stock_quantity <= 0:
            ing.stock_quantity = 15.0

    db.commit()
    db.refresh(ing)

    affected = [
        {
            "id": link.menu_item.id,
            "name": link.menu_item.name,
            "effective_available": compute_menu_item_availability(link.menu_item)[0],
            "reason": compute_menu_item_availability(link.menu_item)[1],
        }
        for link in ing.menu_links
    ]

    await ws_manager.broadcast(
        "menu_updated",
        {
            "reason": "inventory_synced",
            "ingredient": ing.name,
            "is_in_stock": ing.is_in_stock,
            "affected_dishes": affected,
        },
    )
    return {
        "ingredient": {
            "id": ing.id,
            "name": ing.name,
            "stock_quantity": ing.stock_quantity,
            "is_in_stock": ing.is_in_stock,
        },
        "affected_dishes": affected,
    }


@router.patch("/menu/{menu_item_id}/toggle")
async def toggle_menu_item_manual(
    menu_item_id: int,
    actor: dict = Depends(require_role("admin", "chef")),
    db: Session = Depends(get_db),
):
    mi = db.query(MenuItem).filter(MenuItem.id == menu_item_id).first()
    if not mi:
        raise HTTPException(status_code=404, detail="Menu item not found.")
    mi.is_available_manual = not mi.is_available_manual
    db.commit()
    db.refresh(mi)

    avail, reason = compute_menu_item_availability(mi)
    await ws_manager.broadcast(
        "menu_updated",
        {"reason": "manual_toggle", "menu_item_id": mi.id, "is_available": avail},
    )
    return {"id": mi.id, "name": mi.name, "is_available": avail, "reason": reason}


@router.get("/qr-codes")
def get_all_table_qr_codes(db: Session = Depends(get_db)):
    tables = db.query(RestaurantTable).order_by(RestaurantTable.id).all()
    return {
        "tables": [
            {
                "id": t.id,
                "table_code": t.table_code,
                "label": t.label,
                "shape": t.shape,
                "capacity": t.capacity,
                "zone": t.zone,
                "qr_token": t.qr_token,
                "qr_path": f"/table/{t.qr_token}",
            }
            for t in tables
        ]
    }
