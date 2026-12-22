-- 003_stores_inventory_events.sql
CREATE TABLE IF NOT EXISTS vendors (
    vendor_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stores (
    store_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS store_inventory (
    store_id TEXT NOT NULL REFERENCES stores(store_id),
    item_id TEXT NOT NULL REFERENCES catalog_items(item_id),
    quantity_available INT NOT NULL CHECK (quantity_available >= 0),
    PRIMARY KEY (store_id, item_id)
);

CREATE TABLE IF NOT EXISTS inventory_reservations (
    reservation_id TEXT PRIMARY KEY,
    store_id TEXT NOT NULL REFERENCES stores(store_id),
    item_id TEXT NOT NULL REFERENCES catalog_items(item_id),
    quantity INT NOT NULL CHECK (quantity > 0),
    expires_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL
);
