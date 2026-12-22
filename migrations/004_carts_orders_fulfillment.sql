-- 004_carts_orders_fulfillment.sql
CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
    customer_id TEXT NOT NULL REFERENCES customer_profiles(customer_id),
    total_cents BIGINT NOT NULL CHECK (total_cents >= 0),
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS order_fulfillment_legs (
    leg_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(order_id),
    fulfillment_type TEXT NOT NULL,
    external_dispatch_id TEXT,
    status TEXT NOT NULL
);
