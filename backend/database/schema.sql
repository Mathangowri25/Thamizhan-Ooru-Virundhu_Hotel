-- PostgreSQL Reference Schema for Smart Restaurant Management & Pre-Order System
-- Separate role-specific tables for Waiter, Chef, Customer, and Admin (Max 2 Admins)

CREATE TABLE IF NOT EXISTS waiters (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) UNIQUE NOT NULL,
    phone VARCHAR(30) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    orders_booked_count INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chefs (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) UNIQUE NOT NULL,
    specialty VARCHAR(120) NOT NULL DEFAULT 'Multi-Cuisine',
    password_hash VARCHAR(255) NOT NULL,
    dishes_accepted_count INTEGER NOT NULL DEFAULT 0,
    dishes_completed_count INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    phone VARCHAR(30) UNIQUE NOT NULL,
    email VARCHAR(160) UNIQUE,
    password_hash VARCHAR(255),
    visit_count INTEGER NOT NULL DEFAULT 0,
    loyalty_points INTEGER NOT NULL DEFAULT 0,
    is_registered BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_visit_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS admins (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS restaurant_tables (
    id SERIAL PRIMARY KEY,
    table_code VARCHAR(20) UNIQUE NOT NULL,
    label VARCHAR(80) NOT NULL,
    shape VARCHAR(20) NOT NULL, -- 'round' (6 tables x 5) or 'large' (1 table x 10)
    capacity INTEGER NOT NULL,
    qr_token VARCHAR(64) UNIQUE NOT NULL,
    zone VARCHAR(60) NOT NULL DEFAULT 'Main Dining Hall'
);

CREATE TABLE IF NOT EXISTS ingredients (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) UNIQUE NOT NULL,
    unit VARCHAR(30) NOT NULL DEFAULT 'portions',
    stock_quantity DOUBLE PRECISION NOT NULL DEFAULT 25.0,
    low_stock_threshold DOUBLE PRECISION NOT NULL DEFAULT 5.0,
    is_in_stock BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS menu_items (
    id SERIAL PRIMARY KEY,
    name VARCHAR(140) NOT NULL,
    category VARCHAR(60) NOT NULL,
    description TEXT NOT NULL,
    price DOUBLE PRECISION NOT NULL,
    base_prep_minutes INTEGER NOT NULL,
    health_benefits TEXT NOT NULL,
    calories INTEGER NOT NULL DEFAULT 350,
    dietary_tags VARCHAR(120) NOT NULL DEFAULT '',
    is_specialty BOOLEAN NOT NULL DEFAULT FALSE,
    is_available_manual BOOLEAN NOT NULL DEFAULT TRUE,
    emoji VARCHAR(16) NOT NULL DEFAULT '🍽️',
    image_url VARCHAR(255) NOT NULL DEFAULT '/images/dishes/hero_virundhu.jpg',
    CONSTRAINT uq_menu_category_name UNIQUE (category, name)
);

CREATE TABLE IF NOT EXISTS menu_item_ingredients (
    id SERIAL PRIMARY KEY,
    menu_item_id INTEGER NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    quantity_required DOUBLE PRECISION NOT NULL DEFAULT 1.0
);

CREATE TABLE IF NOT EXISTS reservations (
    id SERIAL PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    table_id INTEGER NOT NULL REFERENCES restaurant_tables(id),
    booking_date VARCHAR(10) NOT NULL,
    time_slot VARCHAR(10) NOT NULL,
    party_size INTEGER NOT NULL,
    booking_type VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'CONFIRMED',
    booked_via VARCHAR(20) NOT NULL DEFAULT 'PORTAL',
    active_slot_key VARCHAR(40),
    notes TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_table_date_slot UNIQUE (table_id, booking_date, time_slot, active_slot_key)
);

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    order_code VARCHAR(24) UNIQUE NOT NULL,
    order_type VARCHAR(30) NOT NULL,
    reservation_id INTEGER REFERENCES reservations(id),
    table_id INTEGER NOT NULL REFERENCES restaurant_tables(id),
    customer_id INTEGER REFERENCES customers(id),
    waiter_id INTEGER REFERENCES waiters(id),
    chef_id INTEGER REFERENCES chefs(id),
    completed_by_chef_id INTEGER REFERENCES chefs(id),
    customer_name_snapshot VARCHAR(120) NOT NULL,
    customer_phone_snapshot VARCHAR(30) NOT NULL,
    scheduled_date VARCHAR(10),
    scheduled_time_slot VARCHAR(10),
    estimated_prep_minutes INTEGER NOT NULL,
    accepted_prep_minutes INTEGER,
    subtotal_amount DOUBLE PRECISION NOT NULL,
    discount_amount DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    total_amount DOUBLE PRECISION NOT NULL,
    loyalty_offer_applied VARCHAR(160) NOT NULL DEFAULT '',
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    pre_order_verified BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    accepted_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS order_items (
    id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    menu_item_id INTEGER NOT NULL REFERENCES menu_items(id),
    quantity INTEGER NOT NULL DEFAULT 1,
    unit_price DOUBLE PRECISION NOT NULL,
    item_status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    accepted_by_chef_id INTEGER REFERENCES chefs(id),
    completed_by_chef_id INTEGER REFERENCES chefs(id)
);
