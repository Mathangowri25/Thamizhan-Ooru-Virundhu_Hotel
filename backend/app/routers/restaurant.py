from datetime import date
import json
from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Customer, MenuItem, Reservation, RestaurantInfo, RestaurantTable
from app.schemas import OrderItemInput
from app.services.kitchen_service import (
    compute_loyalty_offer,
    estimate_order_prep_minutes,
    get_kitchen_load_info,
    serialize_menu_item,
)

router = APIRouter(prefix="/api/restaurant", tags=["Restaurant & Floor Plan"])


def _build_time_slots() -> list[dict]:
    slots = []
    for h in range(settings.OPERATING_START_HOUR, settings.OPERATING_END_HOUR):
        suffix = "AM" if h < 12 else "PM"
        h12 = h if 1 <= h <= 12 else (h - 12 if h > 12 else 12)
        slots.append({"value": f"{h:02d}:00", "label": f"{h12}:00 {suffix}"})
    return slots


@router.get("/info")
def get_restaurant_info(db: Session = Depends(get_db)):
    info = db.query(RestaurantInfo).first()
    if not info:
        return {}
    return {
        "name": info.name,
        "tagline": info.tagline,
        "description": info.description,
        "address": info.address,
        "location": info.location,
        "phone": info.phone,
        "email": info.email,
        "rating": info.rating,
        "rating_count": info.rating_count,
        "tamil_quote": info.tamil_quote,
        "hotel_specialties": json.loads(info.hotel_specialties),
        "operating_start": info.operating_start,
        "operating_end": info.operating_end,
        "slot_duration_minutes": info.slot_duration_minutes,
        "time_slots": _build_time_slots(),
    }


@router.get("/menu")
def get_menu(db: Session = Depends(get_db)):
    load_info = get_kitchen_load_info(db)
    items = db.query(MenuItem).order_by(MenuItem.id).all()
    categories = []
    seen_cats = set()
    for it in items:
        if it.category not in seen_cats:
            seen_cats.add(it.category)
            categories.append(it.category)
    return {
        "kitchen_load": load_info,
        "categories": categories,
        "items": [
            serialize_menu_item(item, load_info["workload_extra_minutes"])
            for item in items
        ],
    }


@router.get("/tables")
def get_tables_availability(
    booking_date: str = Query(default_factory=lambda: date.today().isoformat()),
    time_slot: str = Query(default="19:00"),
    db: Session = Depends(get_db),
):
    tables = db.query(RestaurantTable).order_by(RestaurantTable.id).all()
    active_reservations = (
        db.query(Reservation)
        .filter(
            Reservation.booking_date == booking_date,
            Reservation.time_slot == time_slot,
            Reservation.status.in_(["CONFIRMED", "SEATED"]),
        )
        .all()
    )
    res_by_table = {r.table_id: r for r in active_reservations}

    result = []
    for tbl in tables:
        res = res_by_table.get(tbl.id)
        is_booked = res is not None
        result.append(
            {
                "id": tbl.id,
                "table_code": tbl.table_code,
                "label": tbl.label,
                "shape": tbl.shape,
                "capacity": tbl.capacity,
                "zone": tbl.zone,
                "qr_token": tbl.qr_token,
                "status": "BOOKED" if is_booked else "AVAILABLE",
                "status_label": "Already Booked" if is_booked else "Available",
                "booked_by": res.customer.full_name if (res and res.customer) else None,
                "booking_type": res.booking_type if res else None,
            }
        )
    return {
        "booking_date": booking_date,
        "time_slot": time_slot,
        "tables": result,
    }


@router.post("/estimate-order")
def estimate_order_preview(
    items: List[OrderItemInput],
    customer_phone: str = "",
    db: Session = Depends(get_db),
):
    resolved = []
    subtotal = 0.0
    for entry in items:
        mi = db.query(MenuItem).filter(MenuItem.id == entry.menu_item_id).first()
        if mi:
            resolved.append((mi, entry.quantity))
            subtotal += mi.price * entry.quantity
    est_minutes, breakdown = estimate_order_prep_minutes(db, resolved)
    customer = (
        db.query(Customer).filter(Customer.phone == customer_phone.strip()).first()
        if customer_phone.strip()
        else None
    )
    loyalty = compute_loyalty_offer(customer, subtotal)
    return {
        "estimated_prep_minutes": est_minutes,
        "prep_breakdown": breakdown,
        "subtotal_amount": round(subtotal, 2),
        "loyalty": loyalty,
        "total_amount": max(0.0, round(subtotal - loyalty["discount_amount"], 2)),
    }
