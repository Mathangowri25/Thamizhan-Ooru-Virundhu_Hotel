from datetime import date, datetime, timezone
import json
import re
from typing import Optional
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    ChatSession,
    Customer,
    MenuItem,
    Order,
    OrderItem,
    Reservation,
    RestaurantTable,
)
from app.services.kitchen_service import (
    compute_loyalty_offer,
    compute_menu_item_availability,
    estimate_order_prep_minutes,
    generate_order_code,
    get_customer_recommendations,
    get_kitchen_load_info,
    serialize_order,
    serialize_reservation,
    upsert_customer_by_phone,
    validate_and_deduct_inventory,
)


VALID_SLOTS = [f"{h:02d}:00" for h in range(settings.OPERATING_START_HOUR, settings.OPERATING_END_HOUR)]


def normalize_time_slot(text: str) -> Optional[str]:
    t = text.lower().strip()
    # Match "7 pm", "7:00 pm", "19:00", "6pm"
    m12 = re.search(r"\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*(am|pm)\b", t)
    if m12:
        hour = int(m12.group(1))
        ampm = m12.group(3)
        if ampm == "pm" and hour != 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
        slot = f"{hour:02d}:00"
        if slot in VALID_SLOTS:
            return slot

    m24 = re.search(r"\b([01]?\d|2[0-3]):00\b", t)
    if m24:
        hour = int(m24.group(1))
        slot = f"{hour:02d}:00"
        if slot in VALID_SLOTS:
            return slot
    return None


def format_slot_label(slot: str) -> str:
    hour = int(slot.split(":")[0])
    suffix = "AM" if hour < 12 else "PM"
    h12 = hour if 1 <= hour <= 12 else (hour - 12 if hour > 12 else 12)
    return f"{h12}:00 {suffix}"


def extract_phone(text: str) -> Optional[str]:
    m = re.search(r"\b\d{7,15}\b", text.replace("-", ""))
    if m:
        return m.group(0)
    digits = re.sub(r"[^\d]", "", text)
    if 7 <= len(digits) <= 15:
        return digits
    return None


def extract_table_code(text: str) -> Optional[str]:
    m = re.search(r"\b(?:table\s*)?(t[1-7])\b", text.lower())
    if m:
        return m.group(1).upper()
    m_num = re.search(r"\btable\s*([1-7])\b", text.lower())
    if m_num:
        return f"T{m_num.group(1)}"
    if "large" in text.lower() or "10" in text:
        return "T7"
    return None


def extract_party_size(text: str) -> Optional[int]:
    m = re.search(r"\b(\d{1,2})\s*(?:people|guests|persons|members|seats|of us)?\b", text.lower())
    if m:
        val = int(m.group(1))
        if 1 <= val <= 10:
            return val
    return None


def get_available_tables_for_slot(db: Session, booking_date: str, time_slot: str) -> list[dict]:
    tables = db.query(RestaurantTable).order_by(RestaurantTable.id).all()
    booked_ids = {
        r.table_id
        for r in db.query(Reservation)
        .filter(
            Reservation.booking_date == booking_date,
            Reservation.time_slot == time_slot,
            Reservation.status.in_(["CONFIRMED", "SEATED"]),
        )
        .all()
    }
    result = []
    for tbl in tables:
        result.append(
            {
                "id": tbl.id,
                "table_code": tbl.table_code,
                "label": tbl.label,
                "shape": tbl.shape,
                "capacity": tbl.capacity,
                "is_available": tbl.id not in booked_ids,
            }
        )
    return result


def match_menu_items_from_text(db: Session, text: str) -> list[tuple[MenuItem, int]]:
    lower = text.lower()
    items = db.query(MenuItem).all()
    matched: list[tuple[MenuItem, int]] = []
    for item in items:
        item_words = [w for w in re.split(r"\W+", item.name.lower()) if len(w) > 3]
        if item.name.lower() in lower or (
            len(item_words) >= 2 and sum(1 for w in item_words if w in lower) >= 2
        ) or (len(item_words) == 1 and item_words[0] in lower):
            qty_match = re.search(rf"(\d+)\s*(?:x\s*)?{re.escape(item_words[0])}", lower) if item_words else None
            qty = int(qty_match.group(1)) if qty_match else 1
            matched.append((item, min(10, max(1, qty))))
    return matched


def get_or_create_session(db: Session, session_id: str, logged_in_customer: Optional[Customer]) -> tuple[ChatSession, dict]:
    row = db.query(ChatSession).filter(ChatSession.session_id == session_id).first()
    today_str = date.today().isoformat()
    if not row:
        default_state = {
            "step": "GREETING",
            "customer_name": logged_in_customer.full_name if logged_in_customer else None,
            "customer_phone": logged_in_customer.phone if logged_in_customer else None,
            "booking_date": today_str,
            "time_slot": None,
            "table_code": None,
            "party_size": None,
            "want_preorder": None,
            "selected_items": [],  # list of {"menu_item_id": int, "name": str, "quantity": int, "price": float}
            "completed_reservation_id": None,
        }
        row = ChatSession(
            session_id=session_id,
            state_json=json.dumps(default_state),
            history_json="[]",
        )
        db.add(row)
        db.flush()
    state = json.loads(row.state_json)
    if logged_in_customer and not state.get("customer_phone"):
        state["customer_name"] = logged_in_customer.full_name
        state["customer_phone"] = logged_in_customer.phone
    return row, state


def save_session(row: ChatSession, state: dict, user_msg: str, bot_reply: str) -> None:
    history = json.loads(row.history_json or "[]")
    history.append({"role": "user", "text": user_msg})
    history.append({"role": "bot", "text": bot_reply})
    row.state_json = json.dumps(state)
    row.history_json = json.dumps(history[-30:])


def _optional_llm_polish(user_message: str, system_facts: str) -> Optional[str]:
    """Optional LLM polish when OPENAI_API_KEY is configured; returns None if unavailable."""
    if not settings.OPENAI_API_KEY:
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are the friendly Saffron & Sage restaurant booking assistant. "
                        "Rewrite the system response warmly and concisely in 2-4 sentences while preserving ALL exact facts, numbers, prices, and table codes:\n"
                        f"{system_facts}"
                    ),
                },
                {"role": "user", "content": user_message},
            ],
            temperature=0.4,
            max_tokens=200,
        )
        return resp.choices[0].message.content
    except Exception:
        return None


def process_chat_message(
    db: Session,
    session_id: str,
    message: str,
    logged_in_customer: Optional[Customer] = None,
) -> dict:
    row, state = get_or_create_session(db, session_id, logged_in_customer)
    text = message.strip()
    lower = text.lower()
    today_str = date.today().isoformat()
    state["booking_date"] = state.get("booking_date") or today_str

    # Handle explicit restart
    if lower in {"restart", "reset", "start over", "new booking", "clear"}:
        state = {
            "step": "GREETING",
            "customer_name": logged_in_customer.full_name if logged_in_customer else None,
            "customer_phone": logged_in_customer.phone if logged_in_customer else None,
            "booking_date": today_str,
            "time_slot": None,
            "table_code": None,
            "party_size": None,
            "want_preorder": None,
            "selected_items": [],
            "completed_reservation_id": None,
        }

    # Global helper intents: Menu / Health Benefits inquiry
    if any(k in lower for k in ["health", "benefit", "menu", "dishes", "specialt", "recommend", "available food"]):
        load_info = get_kitchen_load_info(db)
        all_items = db.query(MenuItem).all()
        avail_items = [i for i in all_items if compute_menu_item_availability(i)[0]]
        unavail_items = [i for i in all_items if not compute_menu_item_availability(i)[0]]
        customer = None
        if state.get("customer_phone"):
            customer = db.query(Customer).filter(Customer.phone == state["customer_phone"]).first()
        recs = get_customer_recommendations(db, customer, limit=3)
        rec_lines = "\n".join(
            f"• {r['emoji']} **{r['name']}** (₹{r['price']:.0f}, ~{r['dynamic_prep_minutes']}m) — {r['health_benefits']}"
            for r in recs
        )
        unavail_note = ""
        if unavail_items:
            unavail_note = "\n\nCurrently out of stock: " + ", ".join(i.name for i in unavail_items) + "."
        reply = (
            f"Here are our top live-available dishes (Kitchen load: {load_info['load_level']}):\n"
            f"{rec_lines}{unavail_note}\n\n"
            "You can name any dishes to add to your pre-order, or tell me your preferred time slot & table!"
        )
        quick_replies = [r["name"] for r in recs] + ["Table-Only Booking", "6:00 PM", "7:00 PM"]
        save_session(row, state, text, reply)
        db.commit()
        return {"reply": reply, "state": state, "quick_replies": quick_replies, "booking_created": None}

    # Opportunistic entity extraction from free-text input
    if not state.get("time_slot"):
        slot = normalize_time_slot(text)
        if slot:
            state["time_slot"] = slot
    if not state.get("table_code"):
        tbl = extract_table_code(text)
        if tbl:
            state["table_code"] = tbl
    if not state.get("customer_phone"):
        ph = extract_phone(text)
        if ph:
            state["customer_phone"] = ph

    # Try extracting name if explicitly stated like "I am John" or "name is Sarah" or when asked
    if not state.get("customer_name"):
        m_name = re.search(r"(?:my name is|i am|i'm|this is|name:)\s+([a-zA-Z][a-zA-Z\s]{1,40})", text, re.I)
        if m_name:
            candidate = m_name.group(1).strip()
            candidate = re.split(r"\b(?:and|phone|number|at|for|table)\b", candidate, flags=re.I)[0].strip()
            if len(candidate) >= 2:
                state["customer_name"] = candidate.title()
        elif state.get("step") == "COLLECT_NAME" and not normalize_time_slot(text) and not extract_phone(text):
            cleaned = re.sub(r"[^a-zA-Z\s]", "", text).strip()
            if 2 <= len(cleaned) <= 50 and cleaned.lower() not in {"hi", "hello", "hey", "book", "book table"}:
                state["customer_name"] = cleaned.title()

    # If greeting / start
    if state.get("step") == "GREETING" and not state.get("customer_name"):
        state["step"] = "COLLECT_NAME"
        reply = (
            "Vanakkam! Welcome to **Thamizhan Ooru Virundhu (தமிழன் ஊரு விருந்து)**, Gobichettipalayam! "
            "I'm your AI Dining Concierge. I can book your table and schedule a fresh pre-order for your arrival.\n\n"
            "May I start with your **full name**?"
        )
        save_session(row, state, text, reply)
        db.commit()
        return {
            "reply": reply,
            "state": state,
            "quick_replies": ["Book a table for 7:00 PM", "Show healthy menu"],
            "booking_created": None,
        }

    # Step progression
    if not state.get("customer_name"):
        state["step"] = "COLLECT_NAME"
        reply = "Could you please share your **full name** for the reservation?"
        save_session(row, state, text, reply)
        db.commit()
        return {"reply": reply, "state": state, "quick_replies": [], "booking_created": None}

    if not state.get("customer_phone"):
        state["step"] = "COLLECT_PHONE"
        reply = (
            f"Nice to meet you, **{state['customer_name']}**! "
            "What **phone number** should we attach to your reservation (and loyalty visit history)?"
        )
        save_session(row, state, text, reply)
        db.commit()
        return {"reply": reply, "state": state, "quick_replies": [], "booking_created": None}

    # Lookup returning customer for loyalty greeting
    existing_customer = db.query(Customer).filter(Customer.phone == state["customer_phone"]).first()
    loyalty_banner = ""
    if existing_customer and existing_customer.visit_count > 0:
        loyalty = compute_loyalty_offer(existing_customer, 100.0)
        if loyalty["offer_label"]:
            loyalty_banner = f" (Loyalty Perk Active: **{loyalty['offer_label']}** across {existing_customer.visit_count} visits!)"

    if not state.get("time_slot"):
        state["step"] = "COLLECT_SLOT"
        reply = (
            f"Got it, **{state['customer_name']}** ({state['customer_phone']}){loyalty_banner}.\n"
            f"We're open **6:30 AM – 10:30 PM** today ({state['booking_date']}). "
            "Which **time slot** would you like to book?"
        )
        save_session(row, state, text, reply)
        db.commit()
        return {
            "reply": reply,
            "state": state,
            "quick_replies": ["6:00 PM", "7:00 PM", "8:00 PM", "9:00 PM"],
            "booking_created": None,
        }

    # Check table selection & Red/Green availability
    tables_status = get_available_tables_for_slot(db, state["booking_date"], state["time_slot"])
    green_tables = [t for t in tables_status if t["is_available"]]

    # Re-check if user changed or specified a table in this message
    explicit_tbl = extract_table_code(text)
    if explicit_tbl:
        state["table_code"] = explicit_tbl

    if state.get("table_code"):
        chosen = next((t for t in tables_status if t["table_code"] == state["table_code"]), None)
        if not chosen or not chosen["is_available"]:
            green_list = ", ".join(f"{t['table_code']} ({t['capacity']} seats)" for t in green_tables) or "None"
            state["table_code"] = None
            state["step"] = "COLLECT_TABLE"
            reply = (
                f"Table **{chosen['table_code'] if chosen else 'requested'}** is **Red (Already Booked)** at {format_slot_label(state['time_slot'])}.\n"
                f"Available **Green** tables for this slot: {green_list}. Please pick one!"
            )
            save_session(row, state, text, reply)
            db.commit()
            return {
                "reply": reply,
                "state": state,
                "quick_replies": [f"Table {t['table_code']}" for t in green_tables[:4]],
                "booking_created": None,
            }
        else:
            if not state.get("party_size"):
                p = extract_party_size(text)
                state["party_size"] = min(chosen["capacity"], p) if p else min(chosen["capacity"], 2)

    if not state.get("table_code"):
        state["step"] = "COLLECT_TABLE"
        if not green_tables:
            state["time_slot"] = None
            reply = "All 7 tables are booked for that time slot! Please choose another time slot (e.g., 6:00 PM, 8:00 PM, 9:00 PM)."
            save_session(row, state, text, reply)
            db.commit()
            return {
                "reply": reply,
                "state": state,
                "quick_replies": ["6:00 PM", "8:00 PM", "9:00 PM"],
                "booking_created": None,
            }
        summary_lines = []
        for t in tables_status:
            badge = "🟢 Green (Available)" if t["is_available"] else "🔴 Red (Booked)"
            summary_lines.append(f"• **{t['table_code']}** — {t['label']} (up to {t['capacity']}): {badge}")
        reply = (
            f"Live availability for **{format_slot_label(state['time_slot'])}** on {state['booking_date']}:\n"
            + "\n".join(summary_lines)
            + "\n\nWhich **Green** table would you like?"
        )
        save_session(row, state, text, reply)
        db.commit()
        return {
            "reply": reply,
            "state": state,
            "quick_replies": [f"Table {t['table_code']}" for t in green_tables[:5]],
            "booking_created": None,
        }

    # Ask whether they want Table-Only or Table + Pre-Order Food
    if state.get("want_preorder") is None:
        if any(k in lower for k in ["table only", "table-only", "no food", "just table", "no pre-order", "no preorder", "no thanks", "skip"]):
            state["want_preorder"] = False
        elif any(k in lower for k in ["pre-order", "preorder", "yes", "food", "order", "add dish"]):
            state["want_preorder"] = True
        else:
            # Check if they already named a dish
            matched = match_menu_items_from_text(db, text)
            if matched:
                state["want_preorder"] = True
            else:
                state["step"] = "ASK_PREORDER"
                recs = get_customer_recommendations(db, existing_customer, limit=3)
                rec_text = ", ".join(f"{r['emoji']} {r['name']} (₹{r['price']:.0f})" for r in recs)
                reply = (
                    f"Great! **{state['table_code']}** is available at **{format_slot_label(state['time_slot'])}**.\n"
                    "Would you like a **Table-Only Booking**, or would you like to **Pre-Order Food** so it's freshly prepared for your arrival?\n"
                    f"Top suggestions for you: {rec_text}"
                )
                save_session(row, state, text, reply)
                db.commit()
                return {
                    "reply": reply,
                    "state": state,
                    "quick_replies": ["Pre-Order Food", "Table-Only Booking"],
                    "booking_created": None,
                }

    # If they want pre-order food, collect dishes
    if state.get("want_preorder") is True:
        matched = match_menu_items_from_text(db, text)
        unavailable_hits = []
        for item, qty in matched:
            avail, reason = compute_menu_item_availability(item)
            if not avail:
                unavailable_hits.append(f"{item.name} ({reason})")
                continue
            existing_entry = next(
                (x for x in state["selected_items"] if x["menu_item_id"] == item.id), None
            )
            if existing_entry:
                existing_entry["quantity"] += qty
            else:
                state["selected_items"].append(
                    {
                        "menu_item_id": item.id,
                        "name": item.name,
                        "quantity": qty,
                        "price": item.price,
                    }
                )

        if any(k in lower for k in ["confirm", "done", "finalize", "book now", "checkout"]) and state["selected_items"]:
            pass  # proceed to confirm below
        elif not state["selected_items"] or (matched and not any(k in lower for k in ["confirm", "done", "book now"])):
            state["step"] = "SELECT_DISHES"
            recs = get_customer_recommendations(db, existing_customer, limit=4)
            avail_names = [r["name"] for r in recs]
            cart_txt = ""
            if state["selected_items"]:
                cart_lines = ", ".join(f"{x['quantity']}x {x['name']}" for x in state["selected_items"])
                cart_txt = f"\nCurrent pre-order cart: **{cart_lines}**.\nSay **'Confirm Booking'** when ready or add another dish!"
            unavail_txt = f"\n⚠️ Unavailable right now: {', '.join(unavailable_hits)}." if unavailable_hits else ""
            reply = (
                "Tell me which dishes you'd like to pre-order (you can tap any suggestion below): "
                + ", ".join(f"{r['emoji']} {r['name']} (₹{r['price']:.0f})" for r in recs)
                + unavail_txt
                + cart_txt
            )
            quick = (["Confirm Booking"] if state["selected_items"] else []) + avail_names[:3] + ["Switch to Table-Only"]
            if "switch to table-only" in lower:
                state["want_preorder"] = False
                state["selected_items"] = []
            else:
                save_session(row, state, text, reply)
                db.commit()
                return {
                    "reply": reply,
                    "state": state,
                    "quick_replies": quick,
                    "booking_created": None,
                }

    # Finalize and create the reservation (+ optional pre-order) in DB!
    table_obj = db.query(RestaurantTable).filter(RestaurantTable.table_code == state["table_code"]).first()
    if not table_obj:
        state["table_code"] = None
        save_session(row, state, text, "Let's pick an available table again.")
        db.commit()
        return {"reply": "Please select a table.", "state": state, "quick_replies": ["T1", "T2"], "booking_created": None}

    # Re-verify slot is still Green right before commit
    conflict = (
        db.query(Reservation)
        .filter(
            Reservation.table_id == table_obj.id,
            Reservation.booking_date == state["booking_date"],
            Reservation.time_slot == state["time_slot"],
            Reservation.status.in_(["CONFIRMED", "SEATED"]),
        )
        .first()
    )
    if conflict:
        state["table_code"] = None
        reply = f"Oops! {table_obj.table_code} was just booked by another guest. Let's pick another Green table!"
        save_session(row, state, text, reply)
        db.commit()
        return {"reply": reply, "state": state, "quick_replies": ["T1", "T2", "T3"], "booking_created": None}

    customer = upsert_customer_by_phone(
        db,
        full_name=state["customer_name"],
        phone=state["customer_phone"],
        increment_visit=False,
    )
    loyalty_snapshot = compute_loyalty_offer(customer, 100.0)
    prior_visits = customer.visit_count
    customer.visit_count += 1
    customer.loyalty_points += 10
    customer.last_visit_at = datetime.now(timezone.utc)
    booking_type = "TABLE_PLUS_PREORDER" if state.get("want_preorder") and state.get("selected_items") else "TABLE_ONLY"
    reservation = Reservation(
        customer_id=customer.id,
        table_id=table_obj.id,
        booking_date=state["booking_date"],
        time_slot=state["time_slot"],
        party_size=state.get("party_size") or min(table_obj.capacity, 2),
        booking_type=booking_type,
        status="CONFIRMED",
        booked_via="CHATBOT",
        active_slot_key=f"{table_obj.id}:{state['booking_date']}:{state['time_slot']}",
        notes="Booked via Embedded AI Chatbot",
    )
    db.add(reservation)
    db.flush()

    created_order_data = None
    depleted_ids = []
    if booking_type == "TABLE_PLUS_PREORDER":
        resolved_items, depleted_ids = validate_and_deduct_inventory(db, state["selected_items"])
        est_prep, _ = estimate_order_prep_minutes(db, resolved_items)
        subtotal = sum(item.price * qty for item, qty in resolved_items)
        # Apply loyalty based on prior visit count before this booking
        orig_visits = customer.visit_count
        customer.visit_count = prior_visits
        loyalty = compute_loyalty_offer(customer, subtotal)
        customer.visit_count = orig_visits
        total = max(0.0, round(subtotal - loyalty["discount_amount"], 2))

        order = Order(
            order_code="TEMP",
            order_type="SCHEDULED_PREORDER",
            reservation_id=reservation.id,
            table_id=table_obj.id,
            customer_id=customer.id,
            customer_name_snapshot=customer.full_name,
            customer_phone_snapshot=customer.phone,
            scheduled_date=state["booking_date"],
            scheduled_time_slot=state["time_slot"],
            estimated_prep_minutes=est_prep,
            subtotal_amount=subtotal,
            discount_amount=loyalty["discount_amount"],
            total_amount=total,
            loyalty_offer_applied=loyalty["offer_label"],
            status="PENDING",
            pre_order_verified=False,
            notes="Pre-ordered via AI Booking Chatbot",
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
        created_order_data = serialize_order(order)

    db.refresh(reservation)
    reservation_data = serialize_reservation(reservation)

    order_summary = ""
    if created_order_data:
        order_summary = (
            f"\nPre-Order **{created_order_data['order_code']}** sent to Kitchen & Admin "
            f"(Total: **₹{created_order_data['total_amount']:.2f}**, Est. Prep: **~{created_order_data['estimated_prep_minutes']} mins**)."
        )

    reply = (
        f"✅ **Booking Confirmed!**\n"
        f"• Guest: **{customer.full_name}** ({customer.phone}) — Visit #{customer.visit_count}\n"
        f"• Table: **{table_obj.table_code}** ({table_obj.label})\n"
        f"• Time: **{state['booking_date']} at {format_slot_label(state['time_slot'])}**\n"
        f"• Type: **{'Table + Pre-Order Food' if booking_type == 'TABLE_PLUS_PREORDER' else 'Table-Only Booking'}**"
        f"{order_summary}\n\n"
        f"Your table is now marked **Red (Already Booked)** in real time. Say **'New booking'** anytime to start another!"
    )

    # Reset state for next booking while remembering customer name/phone
    state["step"] = "COMPLETED"
    state["completed_reservation_id"] = reservation.id
    state["time_slot"] = None
    state["table_code"] = None
    state["want_preorder"] = None
    state["selected_items"] = []

    save_session(row, state, text, reply)
    db.commit()

    return {
        "reply": reply,
        "state": state,
        "quick_replies": ["New booking", "Show healthy menu"],
        "booking_created": {
            "reservation": reservation_data,
            "order": created_order_data,
            "depleted_ingredient_ids": depleted_ids,
        },
    }
