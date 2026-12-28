CREATE TABLE orders (
    id uuid PRIMARY KEY,
    customer_id uuid NOT NULL,
    store_id bigint NOT NULL REFERENCES stores(id),
    request_id uuid NOT NULL,
    fulfillment text NOT NULL CHECK (fulfillment IN ('pickup', 'delivery')),
    status text NOT NULL CHECK (status IN ('sourcing', 'confirmed', 'ready', 'completed', 'cancelled')),
    total_paise bigint NOT NULL CHECK (total_paise > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (customer_id, request_id)
);

CREATE TABLE order_lines (
    order_id uuid NOT NULL REFERENCES orders(id),
    product_id bigint NOT NULL REFERENCES products(id),
    quantity integer NOT NULL CHECK (quantity > 0),
    price_paise integer NOT NULL CHECK (price_paise > 0),
    reserved_store_id bigint,
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (reserved_store_id, product_id) REFERENCES inventory(store_id, product_id)
);

CREATE INDEX orders_store_idx ON orders (store_id, created_at DESC);

ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_lines ENABLE ROW LEVEL SECURITY;
