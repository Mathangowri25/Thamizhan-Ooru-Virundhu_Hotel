# Thamizhan Ooru Virundhu (தமிழன் ஊரு விருந்து) — Smart Restaurant Management & Pre-Order System

**Location:** 108 Sathy Main Road, Near Bus Stand, Gobichettipalayam, Erode, Tamil Nadu 638452  
**Rating:** 4.8 ★ (2,480+ Guest Reviews)  
**Working Hours:** 06:30 AM – 10:30 PM (Monday – Sunday)  
**Tamil Hospitality Quote:** *"உண்டி கொடுத்தோர் உயிர் கொடுத்தோரே" — விருந்தோம்பல் தமிழர் பண்பாடு!*

An integrated, real-time restaurant management, live kitchen display, table reservation, and AI-assisted pre-ordering platform built with **4 separate FastAPI backends**, **4 separate 3D-gesture responsive React frontends**, **WebSockets**, **PostgreSQL / SQLite**, **189 verified food photographs**, and a **looping culinary showcase video**.

---

## Table of Contents
1. [Architecture Overview](#1-architecture-overview)
2. [Directory Structure](#2-directory-structure)
3. [Role-Based Authentication & Database Schema](#3-role-based-authentication--database-schema)
4. [Core Portal Features](#4-core-portal-features)
5. [Smart Enhancements](#5-smart-enhancements)
6. [3D Gesture UI, Video & 210-Dish Photo Catalog](#6-3d-gesture-ui-video--210-dish-photo-catalog)
7. [API & WebSocket Reference](#7-api--websocket-reference)
8. [Prerequisites & Installation (`uv` + `npm`)](#8-prerequisites--installation-uv--npm)
9. [How to Run Locally](#9-how-to-run-locally)
10. [Demo Credentials](#10-demo-credentials)
11. [Running Automated Tests](#11-running-automated-tests)
12. [Production Deployment Guide](#12-production-deployment-guide)

---

## 1. Architecture Overview

Each user role runs on its own independent **React + Vite frontend** and its own independent **FastAPI backend service**, while sharing a unified relational database and real-time **cross-service WebSocket event relay**:

| Portal | Frontend App | Frontend Port | Backend Service | Backend Port | Purpose |
|---|---|---|---|---|---|
| **Waiter** | `frontends/waiter_app` | `5174` | `backends/waiter_backend` | `8001` | Menu + health benefits, customer capture, dynamic prep & ₹ bill, simultaneous dispatch to Chef & Admin |
| **Chef (Kitchen)** | `frontends/chef_app` | `5175` | `backends/chef_backend` | `8002` | 2 segregated queues (Dine-In/QR vs Scheduled Pre-Orders), duration acceptance, pre-order verification |
| **Customer & Overview** | `frontends/customer_app` | `5176` | `backends/customer_backend` | `8003` | Hotel overview, 210-dish photo menu, Red/Green 7-table floor plan, visit history, AI Booking Chatbot, QR self-ordering |
| **Admin / Manager** | `frontends/admin_app` | `5177` | `backends/admin_backend` | `8004` | Restricted login (Max 2 Admins), unified order tracking, consumption logs, staff metrics, inventory sync, table QR codes |

### Real-Time Cross-Service WebSocket Sync
When any backend mutates state (e.g., Waiter `:8001` places an order, Customer `:8003` books a table via UI or AI Chatbot, Chef `:8002` accepts/completes a dish, or Admin `:8004` toggles an ingredient out of stock), `ws_manager.broadcast()` in `backend/app/websocket_manager.py`:
1. Broadcasts immediately to WebSocket clients connected to that backend.
2. Relays the event via `/internal/broadcast` to sibling backend ports (`8001`–`8004`) so all 4 portals update in real time without page refresh.

---

## 2. Directory Structure

```text
smart-restaurant-system/
├── README.md
├── start_all.ps1                     # One-click PowerShell launcher for all 4 backends + 4 frontends
│
├── backend/                          # Shared Python core, uv environment, DB models & tests
│   ├── pyproject.toml                # uv project manifest (Python >= 3.12)
│   ├── uv.lock                       # Locked dependency tree
│   ├── .python-version               # Pinned to 3.12
│   ├── requirements.txt
│   ├── .env.example                  # DATABASE_URL, JWT_SECRET, optional OPENAI_API_KEY
│   ├── database/
│   │   └── schema.sql                # Reference PostgreSQL DDL schema
│   ├── tests/
│   │   └── test_api.py               # End-to-end API & feature integration tests
│   └── app/
│       ├── config.py                 # App settings, MAX_ADMINS=2, operating hours (06:00–23:00)
│       ├── database.py               # SQLAlchemy 2.0 engine (PostgreSQL or zero-config SQLite fallback)
│       ├── models.py                 # ORM models (Waiter, Chef, Customer, Admin, Menu, Tables, Orders, etc.)
│       ├── schemas.py                # Pydantic v2 request/response contracts
│       ├── security.py               # Argon2 password hashing & PyJWT role-based guards
│       ├── websocket_manager.py      # Multi-channel WebSocket manager + cross-service relay
│       ├── seed.py                   # Idempotent seed: hotel info, 7 tables, 11 ingredients, 210 dishes, demo users
│       ├── main.py                   # Unified FastAPI app (also used for test suite)
│       ├── routers/
│       │   ├── auth.py               # Separate Waiter, Chef, Customer, Admin (Max 2) auth endpoints
│       │   ├── restaurant.py         # Hotel info, menu, Red/Green table slot checks, order estimate preview
│       │   ├── waiter.py             # Customer phone lookup, dine-in order creation & waiter count tracking
│       │   ├── chef.py               # Segregated queues, accept duration, pre-order verification, status updates
│       │   ├── customer.py           # Reservations, visit history, recommendations, Table QR self-ordering
│       │   ├── admin.py              # Unified dashboard, inventory-to-menu sync, staff metrics, QR metadata
│       │   └── chatbot.py            # Embedded AI Booking Chatbot endpoints
│       └── services/
│           ├── kitchen_service.py    # Dynamic prep-time calculation, inventory deduction, loyalty tiers
│           └── chatbot_service.py    # Stateful conversational booking & pre-order NLP agent
│
├── backends/                         # 4 separate standalone FastAPI entrypoints
│   ├── waiter_backend/main.py        # Port 8001
│   ├── chef_backend/main.py          # Port 8002
│   ├── customer_backend/main.py      # Port 8003
│   └── admin_backend/main.py         # Port 8004
│
├── frontends/                        # 4 separate React + Vite apps (npm workspaces)
│   ├── package.json
│   ├── shared_ui/                    # Reusable 3D gesture & hotel components shared across portals
│   │   ├── theme.css                 # Fixed laptop/mobile responsive layout, 3D tilt & Ken Burns animations
│   │   ├── api.js                    # REST fetch helper, per-role token storage, WebSocket hook
│   │   ├── Tilt3DCard.jsx            # Interactive mouse & touch 3D perspective card with specular glare
│   │   ├── HotelOverviewSection.jsx  # Hotel info, rating, location, Tamil quote, looping video & specials
│   │   ├── HotelFooter.jsx           # Gobichettipalayam contact footer & cross-portal links
│   │   ├── MenuCatalogBrowser.jsx    # Search, 34 category tabs, specialty filter, 3D photo dish cards
│   │   ├── PortalAuthCard.jsx        # Role-specific Sign-Up/Login + Max-2 Admin slot counter
│   │   ├── FloorPlanGrid.jsx         # 7-table interactive Red/Green floor plan
│   │   └── ChatbotWidget.jsx         # Embedded bottom-right AI Booking Concierge widget
│   ├── waiter_app/                   # Port 5174 (Waiter Portal)
│   ├── chef_app/                     # Port 5175 (Chef Kitchen Portal)
│   ├── customer_app/                 # Port 5176 (Overview + Menu + Pre-Order + AI Chatbot + QR Menu)
│   └── admin_app/                    # Port 5177 (Admin Command Center)
│
└── shared_media/                     # Local high-res food photography & video served by all 4 frontends
    ├── dishes/                       # 189 JPEG images (188 unique dish photos + hero_virundhu.jpg)
    └── videos/
        └── virundhu_showcase.webm    # Looping Ken Burns culinary showcase video
```

---

## 3. Role-Based Authentication & Database Schema

Each user group uses its own dedicated database table and authentication flow:

| Role | Table | Sign-Up & Login Policy | Tracked Accountability |
|---|---|---|---|
| **Waiter** | `waiters` | Individual Sign-Up & Login | Tracks `orders_booked_count` per waiter |
| **Chef** | `chefs` | Individual Sign-Up & Login | Tracks `dishes_accepted_count` & `dishes_completed_count`; logs `chef_id` & `completed_by_chef_id` on orders |
| **Customer** | `customers` | One-Time Sign-Up & Returning Login (phone or email) | Tracks `visit_count`, `loyalty_points`, past reservations, and itemized food order history |
| **Admin** | `admins` | **Restricted Sign-Up (Max 2 Admins)** | Blocks registration (`403 Forbidden`) once 2 admins exist in `admins` |

Core domain tables: `restaurant_info`, `restaurant_tables`, `ingredients`, `menu_items`, `menu_item_ingredients`, `reservations` (with unique active slot constraint `uq_table_date_slot`), `orders`, `order_items`, and `chat_sessions`.

---

## 4. Core Portal Features

### A. Shared Overview & Footer (Present on All 4 Portals)
- Displays **Thamizhan Ooru Virundhu (தமிழன் ஊரு விருந்து)** overview, **Gobichettipalayam** location, **4.8 ★ (2,480+ Reviews)** rating, **06:30 AM – 10:30 PM** working hours, the Tamil quote, **Hotel Special Dishes**, and a **looping culinary showcase video**.
- Includes a shared **Footer** with full address, phone (`+91 98422 77450`), email (`virundhu@thamizhanooru.in`), hours, and portal links.

### B. Waiter Portal (`http://localhost:5174`)
- Displays full menu with real dish photos, `₹` prices, and health benefits.
- Captures customer **phone number**, **name**, and **table number**; automatically looks up returning customers to preview their loyalty tier.
- Displays live **dynamic prep duration** and **estimated total bill**, then dispatches orders simultaneously to Chef and Admin while incrementing the waiter's `orders_booked_count`.

### C. Chef (Kitchen) Portal (`http://localhost:5175`)
- **Two Segregated Queues**:
  1. **Waiter Dine-In & QR Orders** (immediate table service)
  2. **Scheduled Pre-Orders** (timed advance reservations)
- **Duration Acceptance**: Chefs receive real-time WebSocket toast notifications and accept/commit preparation duration (`ACCEPTED` → `PREPARING` → `READY` → `COMPLETED`).
- **Pre-Order Verification**: Dedicated **Verify Pre-Order** workflow ensuring advance bookings are verified and prepared on schedule for customer arrival.

### D. Customer Pre-Order & Overview Portal (`http://localhost:5176`)
- **Floor Plan (7 Tables Total)**:
  - `T1`–`T6`: 6 small round tables (up to 5 chairs each)
  - `T7`: 1 large family banquet table (up to 10 members)
- **Time-Slot & Color-Coded Availability**: Operating hours `06:30 AM – 10:30 PM` with hourly booking slots. **Green = Available**, **Red = Already Booked** (updates live via WebSockets).
- **Flexible Booking Options**: Choose **Table-Only Booking** or **Table + Pre-Order Food**.
- **Customer Visit History**: Returning customers view visit counts, loyalty tier progress, past booking dates/times, tables booked, and itemized food orders.
- **Embedded AI Booking Chatbot**: Bottom-right conversational concierge that greets guests, checks live Red/Green availability, extracts name/phone/time slot/table from natural language, applies loyalty offers, answers health-benefit/menu queries, and confirms Table-Only or Table + Pre-Order reservations directly in the database.

### E. Admin / Manager Dashboard (`http://localhost:5177`)
- **Unified Order Tracking**: Live Waiter dine-in, Scheduled Pre-Orders, and Table QR add-on orders in one table.
- **Reservation & Consumption Logs**: Tracks booked tables, arrival slots, customer visit counts, and itemized orders.
- **Staff & Customer Metrics**: Waiter orders-booked leaderboard, Chef accepted/completed counts, and Customer total spend.
- **Inventory & Menu Sync Console** + **Printable Table QR Codes** for all 7 tables.

---

## 5. Smart Enhancements

1. **Table-Side QR Code Self-Ordering (`/table/:qrToken`)**: Every table (`T1`–`T7`) has a unique QR code generated in the Admin portal linking to `http://localhost:5176/table/<qr_token>` so seated guests can view dish photos & health benefits and send add-on orders directly to the kitchen.
2. **Automated Inventory & Menu Sync**: Each menu item maps to kitchen ingredients in `menu_item_ingredients`. Marking an ingredient out of stock (or depleting stock to `0`) automatically marks affected dishes **Out of Stock / Unavailable** across Waiter, Customer Pre-Order, QR Menu, and AI Chatbot in real time via WebSockets.
3. **History-Driven Loyalty Offers**:
   - `1–2` prior visits: **5% Off** (*Welcome Back Member*)
   - `3–4` prior visits: **10% Off** (*Gold Regular*)
   - `5+` prior visits: **15% Off** (*Platinum Patron*)
   - Plus personalized dish recommendations ranked from the customer's past order history.
4. **Dynamic Kitchen Prep-Time Estimation**: `kitchen_service.py` calculates `estimated_prep_minutes` from dish base prep time, multi-dish concurrency buffer, and active kitchen workload (`active_dishes / active_chefs`) with `LOW` / `MODERATE` / `HIGH` load indicators.

---

## 6. 3D Gesture UI, Video & 210-Dish Photo Catalog

- **3D Gesture Cards**: `Tilt3DCard.jsx` tracks pointer/touch coordinates for smooth 3D perspective tilt and dynamic specular lighting on both desktop mouse and mobile touchscreens.
- **Responsive Fixed-Fit Layout**: `theme.css` enforces `max-width: 100vw; overflow-x: hidden`, centered `1280px` desktop grids, and mobile-optimized stacked views (`<= 680px`) with swipeable category pills.
- **210 Menu Entries Across 34 Categories** (every dish paired with a real local photograph in `shared_media/dishes/`):
  - `Breakfast`, `Dosa`, `Tiffin`, `Lunch`, `Rice`, `Non-Veg`, `Egg`, `Dinner`, `Veg Side`, `Non-Veg Side`, `Snacks`, `Beverages`, `Desserts`, `Traditional Food`, `Traditional Rice`, `Traditional Veg`, `Traditional Non-Veg`, `Fish`, `Special`, `Sides`, `Fried Rice`, `Noodles`, `Rolls`, `Burgers`, `Sandwich`, `Pizza`, `Fast Food`, `North Indian`, `Gravies`, `Biryani`, `Chinese`, `Tandoori`, `Continental`, `Seafood`.

---

## 7. API & WebSocket Reference

- **Auth**: `POST /api/auth/{waiter|chef|customer|admin}/{signup|login}`, `GET /api/auth/me`, `GET /api/auth/admin/slots`
- **Restaurant**: `GET /api/restaurant/info`, `GET /api/restaurant/menu`, `GET /api/restaurant/tables?booking_date=YYYY-MM-DD&time_slot=HH:MM`, `POST /api/restaurant/estimate-order`
- **Waiter (`8001`)**: `GET /api/waiter/customer-lookup?phone=...`, `GET /api/waiter/orders`, `POST /api/waiter/orders`
- **Chef (`8002`)**: `GET /api/chef/queues`, `POST /api/chef/orders/{id}/accept`, `POST /api/chef/orders/{id}/verify-preorder`, `PATCH /api/chef/orders/{id}/status`
- **Customer & QR (`8003`)**: `GET /api/customer/history`, `GET /api/customer/recommendations`, `POST /api/customer/reservations`, `GET /api/qr/{qr_token}`, `POST /api/qr/{qr_token}/order`
- **AI Chatbot (`8003`)**: `POST /api/chatbot/message`, `POST /api/chatbot/reset`
- **Admin (`8004`)**: `GET /api/admin/dashboard`, `GET /api/admin/inventory`, `PATCH /api/admin/inventory/{id}`, `PATCH /api/admin/menu/{id}/toggle`, `GET /api/admin/qr-codes`
- **WebSockets**: `ws://127.0.0.1:{8001..8004}/ws/{waiter|chef|customer|admin|public}`

---

## 8. Prerequisites & Installation (`uv` + `npm`)

- **Python 3.12+** with [`uv`](https://docs.astral.sh/uv/)
- **Node.js 20+** and `npm`
- **PostgreSQL** (optional for local dev; defaults to SQLite `backend/smart_restaurant.db`)

Install backend dependencies into `backend/.venv`:
```powershell
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\backend
uv sync
```

Install frontend dependencies across all 4 workspace apps:
```powershell
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\frontends
npm.cmd install
```

---

## 9. How to Run Locally

### Option A: Launch All 4 Backends + 4 Frontends Together
```powershell
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system
.\start_all.ps1
```
*(If PowerShell ExecutionPolicy blocks `.ps1`, run `powershell -ExecutionPolicy Bypass -File .\start_all.ps1`.)*

### Option B: Launch Manually in Separate Terminals

**Backends** (run from `backends/<service>_backend` using `..\..\backend\.venv\Scripts\python.exe`):
```powershell
# Terminal 1 — Waiter Backend (:8001)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\backends\waiter_backend
..\..\backend\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8001

# Terminal 2 — Chef Backend (:8002)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\backends\chef_backend
..\..\backend\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8002

# Terminal 3 — Customer Backend (:8003)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\backends\customer_backend
..\..\backend\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8003

# Terminal 4 — Admin Backend (:8004)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\backends\admin_backend
..\..\backend\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8004
```

**Frontends** (use `npm.cmd` in Windows PowerShell):
```powershell
# Terminal 5 — Waiter Frontend (http://localhost:5174)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\frontends\waiter_app
npm.cmd run dev

# Terminal 6 — Chef Frontend (http://localhost:5175)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\frontends\chef_app
npm.cmd run dev

# Terminal 7 — Customer & Overview Frontend (http://localhost:5176)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\frontends\customer_app
npm.cmd run dev

# Terminal 8 — Admin Frontend (http://localhost:5177)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\frontends\admin_app
npm.cmd run dev
```

---

## 10. Demo Credentials

| Role | Identifier | Password | Notes |
|---|---|---|---|
| **Waiter** | `senthil@thamizhanooru.in` | `waiter123` | Pre-seeded waiter (`orders_booked_count = 2`) |
| **Chef** | `arumugam@thamizhanooru.in` | `chef123` | Pre-seeded master chef |
| **Customer** | `9876543210` | `customer123` | Aarav Natarajan (`4` visits, `10%` loyalty active) |
| **Admin** | `admin@thamizhanooru.in` | `admin123` | `1` of `2` admin slots used (`1` slot open to test Max-2 rule) |

---

## 11. Running Automated Tests

```powershell
# Backend API integration tests (6 end-to-end test cases)
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\backend
uv run --no-sync python tests\test_api.py

# Production build check for all 4 React frontends
cd C:\Users\Mathan\.gemini\antigravity\scratch\smart-restaurant-system\frontends
npm.cmd --workspace=waiter_app run build
npm.cmd --workspace=chef_app run build
npm.cmd --workspace=customer_app run build
npm.cmd --workspace=admin_app run build
```

---

## 12. Production Deployment Guide

1. **Shared PostgreSQL Database**: Set `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/thamizhan_virundhu` and a strong `JWT_SECRET` across all 4 backend services (`backend/database/schema.sql` contains the reference PostgreSQL schema).
2. **Build Frontends**: Run `npm.cmd --workspace=<app> run build` for each of the 4 apps to produce static `dist/` folders (with `shared_media/` bundled). Update cross-portal URLs in `frontends/shared_ui/HotelFooter.jsx` and `frontends/admin_app/src/App.jsx` from `localhost` to your production domains.
3. **Single VPS / VM (Recommended — Ubuntu + Nginx + systemd)**:
   - Run the 4 Uvicorn backends on `127.0.0.1:8001–8004` (preserving local cross-backend WebSocket relay).
   - Serve each app's `dist/` via Nginx and proxy `/api/` and `/ws/` (with `Upgrade` / `Connection: upgrade` headers) to its corresponding backend port.
   - Enable HTTPS (`certbot --nginx`) so `wss://` WebSockets and mobile QR scanning work cleanly.
4. **Multi-Container / PaaS Deployment**: If deploying the 4 backends onto separate hosts (Render, Railway, Fly.io), point all 4 to the same managed PostgreSQL instance and replace the `127.0.0.1` ports in `backend/app/websocket_manager.py` with environment-configured sibling service URLs.
