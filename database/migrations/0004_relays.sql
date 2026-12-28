CREATE TABLE relay_attempts (
    id uuid PRIMARY KEY,
    order_id uuid NOT NULL,
    product_id bigint NOT NULL,
    partner_id bigint NOT NULL REFERENCES stores(id),
    status text NOT NULL CHECK (status IN ('offered', 'accepted', 'declined', 'expired', 'cancelled')),
    expires_at timestamptz NOT NULL,
    FOREIGN KEY (order_id, product_id) REFERENCES order_lines(order_id, product_id),
    UNIQUE (order_id, product_id, partner_id)
);

CREATE UNIQUE INDEX relay_one_live_offer ON relay_attempts (order_id, product_id)
WHERE status = 'offered';

CREATE INDEX relay_partner_status ON relay_attempts (partner_id, status, expires_at);

ALTER TABLE relay_attempts ENABLE ROW LEVEL SECURITY;
