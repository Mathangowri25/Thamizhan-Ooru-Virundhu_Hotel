from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Order
from app.schemas import ChefAcceptDurationRequest, ChefStatusUpdateRequest
from app.security import require_role
from app.services.kitchen_service import get_kitchen_load_info, serialize_order
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/chef", tags=["Chef Kitchen Portal"])


@router.get("/queues")
def get_chef_queues(
    actor: dict = Depends(require_role("chef")),
    db: Session = Depends(get_db),
):
    chef = actor["user"]
    dine_in_orders = (
        db.query(Order)
        .filter(Order.order_type.in_(["WAITER_DINE_IN", "QR_ADDON"]))
        .order_by(Order.created_at.desc())
        .all()
    )
    preorder_orders = (
        db.query(Order)
        .filter(Order.order_type == "SCHEDULED_PREORDER")
        .order_by(Order.scheduled_date.asc(), Order.scheduled_time_slot.asc(), Order.created_at.desc())
        .all()
    )
    return {
        "chef": {
            "id": chef.id,
            "full_name": chef.full_name,
            "specialty": chef.specialty,
            "dishes_accepted_count": chef.dishes_accepted_count,
            "dishes_completed_count": chef.dishes_completed_count,
        },
        "kitchen_load": get_kitchen_load_info(db),
        "waiter_dine_in_queue": [serialize_order(o) for o in dine_in_orders],
        "scheduled_preorders_queue": [serialize_order(o) for o in preorder_orders],
    }


@router.post("/orders/{order_id}/accept")
async def accept_order_duration(
    order_id: int,
    payload: ChefAcceptDurationRequest,
    actor: dict = Depends(require_role("chef")),
    db: Session = Depends(get_db),
):
    chef = actor["user"]
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")
    if order.status not in ("PENDING", "ACCEPTED"):
        raise HTTPException(status_code=400, detail=f"Order is already in status '{order.status}'.")

    was_pending = order.status == "PENDING"
    order.chef_id = chef.id
    order.accepted_prep_minutes = payload.accepted_prep_minutes or order.estimated_prep_minutes
    order.accepted_at = order.accepted_at or datetime.now(timezone.utc)
    order.status = "ACCEPTED"

    total_dishes = 0
    for oi in order.items:
        oi.accepted_by_chef_id = chef.id
        if oi.item_status == "PENDING":
            oi.item_status = "ACCEPTED"
        total_dishes += oi.quantity

    if was_pending:
        chef.dishes_accepted_count += total_dishes

    db.commit()
    db.refresh(order)

    serialized = serialize_order(order)
    await ws_manager.broadcast(
        "order_updated",
        {"order": serialized, "action": "duration_accepted"},
        channels=["chef", "waiter", "admin", "customer"],
    )
    return {"order": serialized, "chef_dishes_accepted_count": chef.dishes_accepted_count}


@router.post("/orders/{order_id}/verify-preorder")
async def verify_preorder(
    order_id: int,
    actor: dict = Depends(require_role("chef")),
    db: Session = Depends(get_db),
):
    chef = actor["user"]
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")
    if order.order_type != "SCHEDULED_PREORDER":
        raise HTTPException(status_code=400, detail="Only scheduled pre-orders require pre-order verification.")

    order.pre_order_verified = True
    if not order.chef_id:
        order.chef_id = chef.id
        order.accepted_at = datetime.now(timezone.utc)
        order.accepted_prep_minutes = order.estimated_prep_minutes
        if order.status == "PENDING":
            order.status = "ACCEPTED"
            chef.dishes_accepted_count += sum(oi.quantity for oi in order.items)
            for oi in order.items:
                oi.accepted_by_chef_id = chef.id
                oi.item_status = "ACCEPTED"

    db.commit()
    db.refresh(order)

    serialized = serialize_order(order)
    await ws_manager.broadcast(
        "order_updated",
        {"order": serialized, "action": "preorder_verified"},
        channels=["chef", "admin", "customer"],
    )
    return {"order": serialized}


@router.patch("/orders/{order_id}/status")
async def update_order_status(
    order_id: int,
    payload: ChefStatusUpdateRequest,
    actor: dict = Depends(require_role("chef")),
    db: Session = Depends(get_db),
):
    chef = actor["user"]
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")

    if not order.chef_id:
        order.chef_id = chef.id
        order.accepted_at = datetime.now(timezone.utc)
        order.accepted_prep_minutes = order.estimated_prep_minutes
        chef.dishes_accepted_count += sum(oi.quantity for oi in order.items)

    prev_completed = order.completed_by_chef_id is not None
    order.status = payload.status

    if payload.status == "PREPARING":
        for oi in order.items:
            oi.item_status = "PREPARING"
    elif payload.status in ("READY", "COMPLETED"):
        order.completed_by_chef_id = chef.id
        order.completed_at = order.completed_at or datetime.now(timezone.utc)
        for oi in order.items:
            oi.item_status = "DONE"
            oi.completed_by_chef_id = chef.id
        if not prev_completed:
            chef.dishes_completed_count += sum(oi.quantity for oi in order.items)
        if order.reservation and payload.status == "COMPLETED":
            order.reservation.status = "COMPLETED"
            order.reservation.active_slot_key = None

    db.commit()
    db.refresh(order)

    serialized = serialize_order(order)
    await ws_manager.broadcast(
        "order_updated",
        {"order": serialized, "action": f"status_{payload.status.lower()}"},
        channels=["chef", "waiter", "admin", "customer"],
    )
    return {
        "order": serialized,
        "chef_dishes_accepted_count": chef.dishes_accepted_count,
        "chef_dishes_completed_count": chef.dishes_completed_count,
    }
