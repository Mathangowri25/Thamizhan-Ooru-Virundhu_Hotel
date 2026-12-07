from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Auth Schemas
# ---------------------------------------------------------------------------

class WaiterSignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)
    phone: str = Field(..., min_length=6, max_length=30)
    password: str = Field(..., min_length=4, max_length=100)


class ChefSignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)
    specialty: str = Field(default="Multi-Cuisine", max_length=120)
    password: str = Field(..., min_length=4, max_length=100)


class CustomerSignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=6, max_length=30)
    email: Optional[str] = Field(default=None, max_length=160)
    password: str = Field(..., min_length=4, max_length=100)


class AdminSignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=4, max_length=100)


class LoginRequest(BaseModel):
    identifier: str = Field(..., description="Email (for staff/admin) or Phone/Email (for customer)")
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user: dict


# ---------------------------------------------------------------------------
# Menu, Inventory & Floor Plan Schemas
# ---------------------------------------------------------------------------

class MenuItemOut(BaseModel):
    id: int
    name: str
    category: str
    description: str
    price: float
    base_prep_minutes: int
    dynamic_prep_minutes: int
    health_benefits: str
    calories: int
    dietary_tags: str
    is_specialty: bool
    is_available: bool
    unavailable_reason: Optional[str] = None
    emoji: str
    ingredients: List[dict] = []


class TableStatusOut(BaseModel):
    id: int
    table_code: str
    label: str
    shape: str
    capacity: int
    zone: str
    qr_token: str
    status: str  # "AVAILABLE" (Green) | "BOOKED" (Red)
    status_label: str  # "Available" | "Already Booked"
    booked_by: Optional[str] = None
    booking_type: Optional[str] = None


class IngredientUpdateRequest(BaseModel):
    stock_quantity: Optional[float] = Field(default=None, ge=0)
    is_in_stock: Optional[bool] = None


# ---------------------------------------------------------------------------
# Orders & Reservations
# ---------------------------------------------------------------------------

class OrderItemInput(BaseModel):
    menu_item_id: int
    quantity: int = Field(default=1, ge=1, le=30)


class WaiterOrderCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=120)
    customer_phone: str = Field(..., min_length=6, max_length=30)
    table_id: int
    items: List[OrderItemInput] = Field(..., min_length=1)
    notes: str = ""


class QROrderCreateRequest(BaseModel):
    customer_name: str = Field(default="Table Guest", min_length=1, max_length=120)
    customer_phone: str = Field(default="", max_length=30)
    items: List[OrderItemInput] = Field(..., min_length=1)
    notes: str = ""


class ReservationCreateRequest(BaseModel):
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    table_id: int
    booking_date: str  # YYYY-MM-DD
    time_slot: str     # HH:MM
    party_size: int = Field(..., ge=1, le=10)
    booking_type: str = Field(..., pattern="^(TABLE_ONLY|TABLE_PLUS_PREORDER)$")
    items: List[OrderItemInput] = []
    notes: str = ""


class ChefAcceptDurationRequest(BaseModel):
    accepted_prep_minutes: Optional[int] = Field(default=None, ge=1, le=180)


class ChefStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(PREPARING|READY|COMPLETED)$")


# ---------------------------------------------------------------------------
# Chatbot
# ---------------------------------------------------------------------------

class ChatbotMessageRequest(BaseModel):
    session_id: str = Field(..., min_length=4, max_length=64)
    message: str = Field(..., min_length=1, max_length=1000)


class ChatbotResetRequest(BaseModel):
    session_id: str = Field(..., min_length=4, max_length=64)
