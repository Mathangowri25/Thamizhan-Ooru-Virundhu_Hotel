from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ChatSession, Customer
from app.schemas import ChatbotMessageRequest, ChatbotResetRequest
from app.security import get_optional_customer
from app.services.chatbot_service import process_chat_message
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/chatbot", tags=["AI Booking Chatbot"])


@router.post("/message")
async def chat_message(
    payload: ChatbotMessageRequest,
    customer: Optional[Customer] = Depends(get_optional_customer),
    db: Session = Depends(get_db),
):
    result = process_chat_message(
        db=db,
        session_id=payload.session_id,
        message=payload.message,
        logged_in_customer=customer,
    )

    booking = result.get("booking_created")
    if booking:
        res = booking["reservation"]
        await ws_manager.broadcast(
            "table_updated",
            {
                "booking_date": res["booking_date"],
                "time_slot": res["time_slot"],
                "table_id": res["table_id"],
                "table_code": res["table_code"],
                "status": "BOOKED",
            },
        )
        if booking.get("order"):
            await ws_manager.broadcast(
                "order_created",
                {"order": booking["order"], "source": "chatbot_preorder"},
                channels=["chef", "admin", "customer"],
            )
        if booking.get("depleted_ingredient_ids"):
            await ws_manager.broadcast(
                "menu_updated",
                {"reason": "inventory_depleted", "depleted_ingredient_ids": booking["depleted_ingredient_ids"]},
            )

    return result


@router.post("/reset")
def reset_chat_session(
    payload: ChatbotResetRequest,
    customer: Optional[Customer] = Depends(get_optional_customer),
    db: Session = Depends(get_db),
):
    existing = db.query(ChatSession).filter(ChatSession.session_id == payload.session_id).first()
    if existing:
        db.delete(existing)
        db.commit()
    return process_chat_message(
        db=db,
        session_id=payload.session_id,
        message="hi",
        logged_in_customer=customer,
    )
