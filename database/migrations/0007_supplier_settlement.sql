ALTER TABLE relay_attempts ADD COLUMN unit_cost_paise integer CHECK (unit_cost_paise > 0);

CREATE TABLE supplier_payables (
    attempt_id uuid PRIMARY KEY REFERENCES relay_attempts(id),
    seller_id bigint NOT NULL REFERENCES stores(id),
    supplier_id bigint NOT NULL REFERENCES stores(id),
    amount_paise bigint NOT NULL CHECK (amount_paise > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (seller_id <> supplier_id)
);

CREATE INDEX supplier_payables_seller_idx ON supplier_payables(seller_id, created_at);
CREATE INDEX supplier_payables_supplier_idx ON supplier_payables(supplier_id, created_at);
ALTER TABLE supplier_payables ENABLE ROW LEVEL SECURITY;
