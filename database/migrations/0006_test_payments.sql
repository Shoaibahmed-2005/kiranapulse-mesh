CREATE TABLE test_payments (
    order_id uuid PRIMARY KEY REFERENCES orders(id),
    provider_order_id text UNIQUE NOT NULL,
    provider_payment_id text UNIQUE,
    amount_paise bigint NOT NULL CHECK (amount_paise > 0),
    commission_bps integer NOT NULL CHECK (commission_bps BETWEEN 0 AND 10000),
    commission_paise bigint NOT NULL CHECK (commission_paise BETWEEN 0 AND amount_paise),
    captured_at timestamptz,
    CHECK ((provider_payment_id IS NULL) = (captured_at IS NULL))
);

ALTER TABLE test_payments ENABLE ROW LEVEL SECURITY;
