from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# 1. Separate Role-Specific User Tables (Waiter, Chef, Customer, Admin)
# ---------------------------------------------------------------------------

class Waiter(Base):
    __tablename__ = "waiters"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=False, index=True)
    phone = Column(String(30), nullable=False)
    password_hash = Column(String(255), nullable=False)
    orders_booked_count = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    orders = relationship("Order", back_populates="waiter")


class Chef(Base):
    __tablename__ = "chefs"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=False, index=True)
    specialty = Column(String(120), default="Multi-Cuisine", nullable=False)
    password_hash = Column(String(255), nullable=False)
    dishes_accepted_count = Column(Integer, default=0, nullable=False)
    dishes_completed_count = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    accepted_orders = relationship(
        "Order", foreign_keys="Order.chef_id", back_populates="accepted_chef"
    )
    completed_orders = relationship(
        "Order", foreign_keys="Order.completed_by_chef_id", back_populates="completed_chef"
    )


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    phone = Column(String(30), unique=True, nullable=False, index=True)
    email = Column(String(160), unique=True, nullable=True, index=True)
    password_hash = Column(String(255), nullable=True)  # Nullable for walk-in capture
    visit_count = Column(Integer, default=0, nullable=False)
    loyalty_points = Column(Integer, default=0, nullable=False)
    is_registered = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_visit_at = Column(DateTime(timezone=True), nullable=True)

    reservations = relationship("Reservation", back_populates="customer")
    orders = relationship("Order", back_populates="customer")


class Admin(Base):
    __tablename__ = "admins"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


# ---------------------------------------------------------------------------
# 2. Restaurant Metadata, Floor Plan Tables, Ingredients & Menu
# ---------------------------------------------------------------------------

class RestaurantInfo(Base):
    __tablename__ = "restaurant_info"

    id = Column(Integer, primary_key=True)
    name = Column(String(160), nullable=False)
    tagline = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    address = Column(String(255), nullable=False)
    location = Column(String(120), default="Gobichettipalayam", nullable=False)
    phone = Column(String(40), nullable=False)
    email = Column(String(160), default="virundhu@thamizhanooru.in", nullable=False)
    rating = Column(Float, default=4.8, nullable=False)
    rating_count = Column(Integer, default=2480, nullable=False)
    tamil_quote = Column(Text, default="", nullable=False)
    hotel_specialties = Column(Text, nullable=False)  # JSON string list
    operating_start = Column(String(10), default="06:30", nullable=False)
    operating_end = Column(String(10), default="22:30", nullable=False)
    slot_duration_minutes = Column(Integer, default=60, nullable=False)


class RestaurantTable(Base):
    __tablename__ = "restaurant_tables"

    id = Column(Integer, primary_key=True, index=True)
    table_code = Column(String(20), unique=True, nullable=False)  # T1..T7
    label = Column(String(80), nullable=False)
    shape = Column(String(20), nullable=False)  # 'round' or 'large'
    capacity = Column(Integer, nullable=False)  # 5 or 10
    qr_token = Column(String(64), unique=True, nullable=False, index=True)
    zone = Column(String(60), default="Main Dining Hall", nullable=False)

    reservations = relationship("Reservation", back_populates="table")
    orders = relationship("Order", back_populates="table")


class Ingredient(Base):
    __tablename__ = "ingredients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    unit = Column(String(30), default="portions", nullable=False)
    stock_quantity = Column(Float, default=25.0, nullable=False)
    low_stock_threshold = Column(Float, default=5.0, nullable=False)
    is_in_stock = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    menu_links = relationship("MenuItemIngredient", back_populates="ingredient")


class MenuItem(Base):
    __tablename__ = "menu_items"
    __table_args__ = (UniqueConstraint("category", "name", name="uq_menu_category_name"),)

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(140), nullable=False, index=True)
    category = Column(String(60), nullable=False, index=True)
    description = Column(Text, nullable=False)
    price = Column(Float, nullable=False)
    base_prep_minutes = Column(Integer, nullable=False)
    health_benefits = Column(Text, nullable=False)
    calories = Column(Integer, default=350, nullable=False)
    dietary_tags = Column(String(120), default="", nullable=False)
    is_specialty = Column(Boolean, default=False, nullable=False)
    is_available_manual = Column(Boolean, default=True, nullable=False)
    emoji = Column(String(16), default="🍽️", nullable=False)
    image_url = Column(String(255), default="/images/dishes/meals.png", nullable=False)

    ingredient_links = relationship(
        "MenuItemIngredient", back_populates="menu_item", cascade="all, delete-orphan"
    )
    order_items = relationship("OrderItem", back_populates="menu_item")


class MenuItemIngredient(Base):
    __tablename__ = "menu_item_ingredients"

    id = Column(Integer, primary_key=True)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False)
    quantity_required = Column(Float, default=1.0, nullable=False)

    menu_item = relationship("MenuItem", back_populates="ingredient_links")
    ingredient = relationship("Ingredient", back_populates="menu_links")


# ---------------------------------------------------------------------------
# 3. Reservations, Orders & Chatbot Sessions
# ---------------------------------------------------------------------------

class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        UniqueConstraint("table_id", "booking_date", "time_slot", "active_slot_key", name="uq_table_date_slot"),
    )

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False, index=True)
    table_id = Column(Integer, ForeignKey("restaurant_tables.id"), nullable=False, index=True)
    booking_date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD
    time_slot = Column(String(10), nullable=False, index=True)     # HH:MM (24h, e.g. "18:00")
    party_size = Column(Integer, nullable=False)
    booking_type = Column(String(30), nullable=False)  # TABLE_ONLY | TABLE_PLUS_PREORDER
    status = Column(String(20), default="CONFIRMED", nullable=False)  # CONFIRMED | SEATED | COMPLETED | CANCELLED
    booked_via = Column(String(20), default="PORTAL", nullable=False)  # PORTAL | CHATBOT
    active_slot_key = Column(String(40), nullable=True)  # Set when active, NULL if cancelled so slot frees up
    notes = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="reservations")
    table = relationship("RestaurantTable", back_populates="reservations")
    orders = relationship("Order", back_populates="reservation")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_code = Column(String(24), unique=True, nullable=False, index=True)
    order_type = Column(String(30), nullable=False, index=True)  # WAITER_DINE_IN | SCHEDULED_PREORDER | QR_ADDON
    reservation_id = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    table_id = Column(Integer, ForeignKey("restaurant_tables.id"), nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    waiter_id = Column(Integer, ForeignKey("waiters.id"), nullable=True)
    chef_id = Column(Integer, ForeignKey("chefs.id"), nullable=True)
    completed_by_chef_id = Column(Integer, ForeignKey("chefs.id"), nullable=True)

    customer_name_snapshot = Column(String(120), nullable=False)
    customer_phone_snapshot = Column(String(30), nullable=False)
    scheduled_date = Column(String(10), nullable=True)
    scheduled_time_slot = Column(String(10), nullable=True)

    estimated_prep_minutes = Column(Integer, nullable=False)
    accepted_prep_minutes = Column(Integer, nullable=True)
    subtotal_amount = Column(Float, nullable=False)
    discount_amount = Column(Float, default=0.0, nullable=False)
    total_amount = Column(Float, nullable=False)
    loyalty_offer_applied = Column(String(160), default="", nullable=False)

    status = Column(String(24), default="PENDING", nullable=False, index=True)
    # PENDING -> ACCEPTED -> PREPARING -> READY -> SERVED / COMPLETED
    pre_order_verified = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, default="", nullable=False)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    reservation = relationship("Reservation", back_populates="orders")
    table = relationship("RestaurantTable", back_populates="orders")
    customer = relationship("Customer", back_populates="orders")
    waiter = relationship("Waiter", back_populates="orders")
    accepted_chef = relationship("Chef", foreign_keys=[chef_id], back_populates="accepted_orders")
    completed_chef = relationship("Chef", foreign_keys=[completed_by_chef_id], back_populates="completed_orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"), nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    unit_price = Column(Float, nullable=False)
    item_status = Column(String(20), default="PENDING", nullable=False)
    accepted_by_chef_id = Column(Integer, ForeignKey("chefs.id"), nullable=True)
    completed_by_chef_id = Column(Integer, ForeignKey("chefs.id"), nullable=True)

    order = relationship("Order", back_populates="items")
    menu_item = relationship("MenuItem", back_populates="order_items")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), unique=True, nullable=False, index=True)
    state_json = Column(Text, default="{}", nullable=False)
    history_json = Column(Text, default="[]", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
