from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Admin, Chef, Customer, Waiter
from app.schemas import (
    AdminSignupRequest,
    AuthResponse,
    ChefSignupRequest,
    CustomerSignupRequest,
    LoginRequest,
    WaiterSignupRequest,
)
from app.security import (
    create_access_token,
    get_current_actor,
    hash_password,
    verify_password,
)
from app.services.kitchen_service import compute_loyalty_offer

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_actor(role: str, user) -> dict:
    if role == "waiter":
        return {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "orders_booked_count": user.orders_booked_count,
        }
    if role == "chef":
        return {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "specialty": user.specialty,
            "dishes_accepted_count": user.dishes_accepted_count,
            "dishes_completed_count": user.dishes_completed_count,
        }
    if role == "customer":
        loyalty = compute_loyalty_offer(user, 100.0)
        return {
            "id": user.id,
            "full_name": user.full_name,
            "phone": user.phone,
            "email": user.email,
            "visit_count": user.visit_count,
            "loyalty_points": user.loyalty_points,
            "loyalty_tier": loyalty["tier"],
            "discount_percent": loyalty["discount_percent"],
        }
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
    }


@router.get("/admin/slots")
def get_admin_slots(db: Session = Depends(get_db)):
    count = db.query(Admin).count()
    return {
        "current_admins": count,
        "max_admins": settings.MAX_ADMINS,
        "slots_remaining": max(0, settings.MAX_ADMINS - count),
        "signup_allowed": count < settings.MAX_ADMINS,
    }


@router.get("/me")
def get_me(actor: dict = Depends(get_current_actor)):
    return {
        "role": actor["role"],
        "user": _serialize_actor(actor["role"], actor["user"]),
    }


# ---------------------------------------------------------------------------
# Waiter Sign-Up & Login
# ---------------------------------------------------------------------------

@router.post("/waiter/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def waiter_signup(payload: WaiterSignupRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(Waiter).filter(Waiter.email == email).first():
        raise HTTPException(status_code=409, detail="A waiter account with this email already exists.")
    waiter = Waiter(
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(waiter)
    db.commit()
    db.refresh(waiter)
    token = create_access_token(waiter.id, "waiter", waiter.email, waiter.full_name)
    return {"access_token": token, "role": "waiter", "user": _serialize_actor("waiter", waiter)}


@router.post("/waiter/login", response_model=AuthResponse)
def waiter_login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.identifier.strip().lower()
    waiter = db.query(Waiter).filter(Waiter.email == email).first()
    if not waiter or not verify_password(payload.password, waiter.password_hash):
        raise HTTPException(status_code=401, detail="Invalid waiter email or password.")
    token = create_access_token(waiter.id, "waiter", waiter.email, waiter.full_name)
    return {"access_token": token, "role": "waiter", "user": _serialize_actor("waiter", waiter)}


# ---------------------------------------------------------------------------
# Chef Sign-Up & Login
# ---------------------------------------------------------------------------

@router.post("/chef/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def chef_signup(payload: ChefSignupRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(Chef).filter(Chef.email == email).first():
        raise HTTPException(status_code=409, detail="A chef account with this email already exists.")
    chef = Chef(
        full_name=payload.full_name.strip(),
        email=email,
        specialty=payload.specialty.strip() or "Multi-Cuisine",
        password_hash=hash_password(payload.password),
    )
    db.add(chef)
    db.commit()
    db.refresh(chef)
    token = create_access_token(chef.id, "chef", chef.email, chef.full_name)
    return {"access_token": token, "role": "chef", "user": _serialize_actor("chef", chef)}


@router.post("/chef/login", response_model=AuthResponse)
def chef_login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.identifier.strip().lower()
    chef = db.query(Chef).filter(Chef.email == email).first()
    if not chef or not verify_password(payload.password, chef.password_hash):
        raise HTTPException(status_code=401, detail="Invalid chef email or password.")
    token = create_access_token(chef.id, "chef", chef.email, chef.full_name)
    return {"access_token": token, "role": "chef", "user": _serialize_actor("chef", chef)}


# ---------------------------------------------------------------------------
# Customer One-Time Sign-Up & Returning Login
# ---------------------------------------------------------------------------

@router.post("/customer/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def customer_signup(payload: CustomerSignupRequest, db: Session = Depends(get_db)):
    phone = payload.phone.strip()
    email = payload.email.strip().lower() if payload.email else None

    existing = db.query(Customer).filter(Customer.phone == phone).first()
    if existing and existing.is_registered:
        raise HTTPException(
            status_code=409,
            detail="This phone number is already registered. Please log in directly without re-registering.",
        )
    if email and db.query(Customer).filter(Customer.email == email).first():
        raise HTTPException(status_code=409, detail="This email is already registered.")

    if existing and not existing.is_registered:
        # Upgrade walk-in customer record while preserving past visit counts & orders!
        existing.full_name = payload.full_name.strip()
        existing.email = email
        existing.password_hash = hash_password(payload.password)
        existing.is_registered = True
        customer = existing
    else:
        customer = Customer(
            full_name=payload.full_name.strip(),
            phone=phone,
            email=email,
            password_hash=hash_password(payload.password),
            is_registered=True,
        )
        db.add(customer)

    db.commit()
    db.refresh(customer)
    token = create_access_token(customer.id, "customer", customer.phone, customer.full_name)
    return {"access_token": token, "role": "customer", "user": _serialize_actor("customer", customer)}


@router.post("/customer/login", response_model=AuthResponse)
def customer_login(payload: LoginRequest, db: Session = Depends(get_db)):
    ident = payload.identifier.strip()
    customer = (
        db.query(Customer)
        .filter((Customer.phone == ident) | (Customer.email == ident.lower()))
        .first()
    )
    if not customer or not customer.is_registered or not verify_password(payload.password, customer.password_hash):
        raise HTTPException(status_code=401, detail="Invalid customer phone/email or password.")
    token = create_access_token(customer.id, "customer", customer.phone, customer.full_name)
    return {"access_token": token, "role": "customer", "user": _serialize_actor("customer", customer)}


# ---------------------------------------------------------------------------
# Admin Restricted Sign-Up (Max 2 Admins) & Login
# ---------------------------------------------------------------------------

@router.post("/admin/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def admin_signup(payload: AdminSignupRequest, db: Session = Depends(get_db)):
    current_count = db.query(Admin).count()
    if current_count >= settings.MAX_ADMINS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Restricted Access: Maximum of {settings.MAX_ADMINS} Admin accounts already registered.",
        )
    email = payload.email.strip().lower()
    if db.query(Admin).filter(Admin.email == email).first():
        raise HTTPException(status_code=409, detail="An admin account with this email already exists.")
    admin = Admin(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    token = create_access_token(admin.id, "admin", admin.email, admin.full_name)
    return {"access_token": token, "role": "admin", "user": _serialize_actor("admin", admin)}


@router.post("/admin/login", response_model=AuthResponse)
def admin_login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.identifier.strip().lower()
    admin = db.query(Admin).filter(Admin.email == email).first()
    if not admin or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status_code=401, detail="Invalid admin email or password.")
    token = create_access_token(admin.id, "admin", admin.email, admin.full_name)
    return {"access_token": token, "role": "admin", "user": _serialize_actor("admin", admin)}
