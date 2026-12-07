from collections import Counter
from datetime import datetime, timezone
import math
from typing import Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models import (
    Chef,
    Customer,
    Ingredient,
    MenuItem,
    Order,
    OrderItem,
    Reservation,
    RestaurantTable,
)


def compute_menu_item_availability(item: MenuItem) -> Tuple[bool, Optional[str]]:
    """Automated Inventory & Menu Sync: dish is available only if manually enabled and all ingredients are in stock."""
    if not item.is_available_manual:
        return False, "Paused by kitchen"
    missing = []
    for link in item.ingredient_links:
        ing = link.ingredient
        if not ing.is_in_stock or ing.stock_quantity < link.quantity_required:
            missing.append(ing.name)
    if missing:
        return False, f"Out of stock: {', '.join(missing)}"
    return True, None


def get_kitchen_load_info(db: Session) -> dict:
    """Dynamic Kitchen Prep-Time Estimation based on active kitchen workload."""
    active_orders = (
        db.query(Order)
        .filter(Order.status.in_(["PENDING", "ACCEPTED", "PREPARING"]))
        .all()
    )
    active_count = len(active_orders)
    active_dish_count = sum(sum(oi.quantity for oi in o.items) for o in active_orders)
    active_chefs = max(1, db.query(Chef).filter(Chef.is_active == True).count())

    # Dynamic delay scales with active dishes per chef
    workload_extra = int(math.floor((active_dish_count / active_chefs) * 1.8))
    workload_extra = min(25, max(0, workload_extra))

    if active_count <= 2:
        load_level = "LOW"
    elif active_count <= 5:
        load_level = "MODERATE"
    else:
        load_level = "HIGH"

    return {
        "active_orders_count": active_count,
        "active_dishes_count": active_dish_count,
        "active_chefs_count": active_chefs,
        "workload_extra_minutes": workload_extra,
        "load_level": load_level,
    }


def estimate_order_prep_minutes(
    db: Session, items_with_qty: list[tuple[MenuItem, int]]
) -> tuple[int, dict]:
    load_info = get_kitchen_load_info(db)
    if not items_with_qty:
        return 15 + load_info["workload_extra_minutes"], load_info

    max_base = max(item.base_prep_minutes for item, _ in items_with_qty)
    total_qty = sum(qty for _, qty in items_with_qty)
    multi_dish_buffer = min(10, max(0, total_qty - 1) * 2)
    estimated = max_base + multi_dish_buffer + load_info["workload_extra_minutes"]
    return estimated, {
        **load_info,
        "base_max_minutes": max_base,
        "multi_dish_buffer": multi_dish_buffer,
        "estimated_total_minutes": estimated,
    }


def serialize_menu_item(item: MenuItem, workload_extra_minutes: int = 0) -> dict:
    is_available, reason = compute_menu_item_availability(item)
    return {
        "id": item.id,
        "name": item.name,
        "category": item.category,
        "description": item.description,
        "price": round(item.price, 2),
        "base_prep_minutes": item.base_prep_minutes,
        "dynamic_prep_minutes": item.base_prep_minutes + workload_extra_minutes,
        "health_benefits": item.health_benefits,
        "calories": item.calories,
        "dietary_tags": item.dietary_tags,
        "is_specialty": item.is_specialty,
        "is_available": is_available,
        "unavailable_reason": reason,
        "emoji": item.emoji,
        "image_url": item.image_url,
        "ingredients": [
            {
                "id": link.ingredient.id,
                "name": link.ingredient.name,
                "quantity_required": link.quantity_required,
                "stock_quantity": round(link.ingredient.stock_quantity, 2),
                "is_in_stock": link.ingredient.is_in_stock,
            }
            for link in item.ingredient_links
        ],
    }


def compute_loyalty_offer(customer: Optional[Customer], subtotal: float) -> dict:
    """History-Driven Loyalty Offers based on customer visit counts."""
    if not customer:
        return {
            "tier": "Guest",
            "discount_percent": 0,
            "discount_amount": 0.0,
            "offer_label": "",
            "next_milestone": "Sign up & complete 1 visit to start earning loyalty rewards.",
        }

    visits = customer.visit_count or 0
    if visits >= 5:
        pct = 15
        tier = "Platinum Patron (5+ Visits)"
        label = "VIP Loyalty Reward: 15% Off"
        next_msg = "Maximum VIP tier unlocked!"
    elif visits >= 3:
        pct = 10
        tier = "Gold Regular (3+ Visits)"
        label = "Returning Guest Reward: 10% Off"
        next_msg = f"{5 - visits} more visit(s) to unlock 15% Platinum tier."
    elif visits >= 1:
        pct = 5
        tier = "Welcome Back Member"
        label = "Repeat Visit Perk: 5% Off"
        next_msg = f"{3 - visits} more visit(s) to unlock 10% Gold tier."
    else:
        pct = 0
        tier = "New Member"
        label = ""
        next_msg = "Complete your first visit to unlock 5% off on your next booking!"

    discount_amount = round(subtotal * (pct / 100.0), 2)
    return {
        "tier": tier,
        "visit_count": visits,
        "loyalty_points": customer.loyalty_points,
        "discount_percent": pct,
        "discount_amount": discount_amount,
        "offer_label": label,
        "next_milestone": next_msg,
    }


def get_customer_recommendations(db: Session, customer: Optional[Customer], limit: int = 3) -> list[dict]:
    """Recommend dishes using past order history + available hotel specialties."""
    load_info = get_kitchen_load_info(db)
    all_items = db.query(MenuItem).all()
    available_items = [
        item for item in all_items if compute_menu_item_availability(item)[0]
    ]

    if not customer:
        specialties = [i for i in available_items if i.is_specialty] or available_items
        return [
            {
                **serialize_menu_item(i, load_info["workload_extra_minutes"]),
                "recommendation_reason": "Chef's Signature Specialty",
            }
            for i in specialties[:limit]
        ]

    past_orders = db.query(Order).filter(Order.customer_id == customer.id).all()
    item_counts: Counter[int] = Counter()
    category_counts: Counter[str] = Counter()
    for order in past_orders:
        for oi in order.items:
            item_counts[oi.menu_item_id] += oi.quantity
            if oi.menu_item:
                category_counts[oi.menu_item.category] += oi.quantity

    scored: list[tuple[int, MenuItem, str]] = []
    for item in available_items:
        score = 0
        reason = "Chef's Recommended Dish"
        if item.id in item_counts:
            score += 10 + item_counts[item.id] * 2
            reason = f"Your Past Favorite (ordered {item_counts[item.id]}x)"
        elif item.category in category_counts:
            score += 5 + category_counts[item.category]
            reason = f"Matches your taste for {item.category}"
        elif item.is_specialty:
            score += 3
            reason = "Chef's Health-Forward Specialty"
        scored.append((score, item, reason))

    scored.sort(key=lambda x: (-x[0], x[1].id))
    return [
        {
            **serialize_menu_item(item, load_info["workload_extra_minutes"]),
            "recommendation_reason": reason,
        }
        for _, item, reason in scored[:limit]
    ]


def validate_and_deduct_inventory(
    db: Session, items_input: list
) -> tuple[list[tuple[MenuItem, int]], list[int]]:
    """Checks live ingredient stock for requested items and deducts inventory."""
    resolved: list[tuple[MenuItem, int]] = []
    required_by_ing: dict[int, float] = {}
    ing_objects: dict[int, Ingredient] = {}

    for entry in items_input:
        menu_item_id = entry.menu_item_id if hasattr(entry, "menu_item_id") else entry["menu_item_id"]
        quantity = entry.quantity if hasattr(entry, "quantity") else entry["quantity"]
        item = db.query(MenuItem).filter(MenuItem.id == menu_item_id).first()
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Menu item ID {menu_item_id} not found.",
            )
        avail, reason = compute_menu_item_availability(item)
        if not avail:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"'{item.name}' is currently unavailable ({reason}).",
            )
        for link in item.ingredient_links:
            ing = link.ingredient
            ing_objects[ing.id] = ing
            required_by_ing[ing.id] = required_by_ing.get(ing.id, 0.0) + (
                link.quantity_required * quantity
            )
        resolved.append((item, quantity))

    # Verify cumulative ingredient sufficiency across the whole order
    for ing_id, needed in required_by_ing.items():
        ing = ing_objects[ing_id]
        if not ing.is_in_stock or ing.stock_quantity < needed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Insufficient kitchen stock for ingredient '{ing.name}' (available: {ing.stock_quantity}, needed: {needed}).",
            )

    depleted_ingredient_ids: list[int] = []
    for ing_id, needed in required_by_ing.items():
        ing = ing_objects[ing_id]
        ing.stock_quantity = max(0.0, round(ing.stock_quantity - needed, 2))
        if ing.stock_quantity <= 0:
            ing.is_in_stock = False
            depleted_ingredient_ids.append(ing.id)

    return resolved, depleted_ingredient_ids


def upsert_customer_by_phone(
    db: Session, full_name: str, phone: str, increment_visit: bool = True
) -> Customer:
    clean_phone = phone.strip()
    customer = db.query(Customer).filter(Customer.phone == clean_phone).first()
    now = datetime.now(timezone.utc)
    if not customer:
        customer = Customer(
            full_name=full_name.strip(),
            phone=clean_phone,
            visit_count=1 if increment_visit else 0,
            loyalty_points=10 if increment_visit else 0,
            is_registered=False,
            last_visit_at=now if increment_visit else None,
        )
        db.add(customer)
        db.flush()
    else:
        if full_name.strip() and customer.full_name != full_name.strip() and not customer.is_registered:
            customer.full_name = full_name.strip()
        if increment_visit:
            customer.visit_count += 1
            customer.loyalty_points += 10
            customer.last_visit_at = now
    return customer


def generate_order_code(order_type: str, order_id: int) -> str:
    prefix = {
        "WAITER_DINE_IN": "WDN",
        "SCHEDULED_PREORDER": "PRE",
        "QR_ADDON": "QRO",
    }.get(order_type, "ORD")
    return f"{prefix}-{1000 + order_id}"


def serialize_order(order: Order) -> dict:
    return {
        "id": order.id,
        "order_code": order.order_code,
        "order_type": order.order_type,
        "reservation_id": order.reservation_id,
        "table_id": order.table_id,
        "table_code": order.table.table_code if order.table else None,
        "table_label": order.table.label if order.table else None,
        "customer_id": order.customer_id,
        "customer_name": order.customer_name_snapshot,
        "customer_phone": order.customer_phone_snapshot,
        "waiter_id": order.waiter_id,
        "waiter_name": order.waiter.full_name if order.waiter else None,
        "chef_id": order.chef_id,
        "accepted_chef_name": order.accepted_chef.full_name if order.accepted_chef else None,
        "completed_by_chef_id": order.completed_by_chef_id,
        "completed_chef_name": order.completed_chef.full_name if order.completed_chef else None,
        "scheduled_date": order.scheduled_date,
        "scheduled_time_slot": order.scheduled_time_slot,
        "estimated_prep_minutes": order.estimated_prep_minutes,
        "accepted_prep_minutes": order.accepted_prep_minutes,
        "subtotal_amount": round(order.subtotal_amount, 2),
        "discount_amount": round(order.discount_amount, 2),
        "total_amount": round(order.total_amount, 2),
        "loyalty_offer_applied": order.loyalty_offer_applied,
        "status": order.status,
        "pre_order_verified": order.pre_order_verified,
        "notes": order.notes,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "accepted_at": order.accepted_at.isoformat() if order.accepted_at else None,
        "completed_at": order.completed_at.isoformat() if order.completed_at else None,
        "items": [
            {
                "id": oi.id,
                "menu_item_id": oi.menu_item_id,
                "name": oi.menu_item.name if oi.menu_item else "Unknown Dish",
                "emoji": oi.menu_item.emoji if oi.menu_item else "🍽️",
                "image_url": oi.menu_item.image_url if oi.menu_item else "/images/dishes/hero_virundhu.png",
                "quantity": oi.quantity,
                "unit_price": round(oi.unit_price, 2),
                "line_total": round(oi.unit_price * oi.quantity, 2),
                "item_status": oi.item_status,
            }
            for oi in order.items
        ],
    }


def serialize_reservation(res: Reservation) -> dict:
    return {
        "id": res.id,
        "customer_id": res.customer_id,
        "customer_name": res.customer.full_name if res.customer else "",
        "customer_phone": res.customer.phone if res.customer else "",
        "customer_visit_count": res.customer.visit_count if res.customer else 0,
        "table_id": res.table_id,
        "table_code": res.table.table_code if res.table else "",
        "table_label": res.table.label if res.table else "",
        "table_capacity": res.table.capacity if res.table else 0,
        "booking_date": res.booking_date,
        "time_slot": res.time_slot,
        "party_size": res.party_size,
        "booking_type": res.booking_type,
        "status": res.status,
        "booked_via": res.booked_via,
        "notes": res.notes,
        "created_at": res.created_at.isoformat() if res.created_at else None,
        "orders": [serialize_order(o) for o in res.orders],
    }
