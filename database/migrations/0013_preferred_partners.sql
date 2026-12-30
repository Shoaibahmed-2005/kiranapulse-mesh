CREATE TABLE IF NOT EXISTS store_partner_preferences (
    selling_store_id bigint NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    partner_store_id bigint NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (selling_store_id, partner_store_id),
    CHECK (selling_store_id <> partner_store_id)
);

ALTER TABLE store_partner_preferences ENABLE ROW LEVEL SECURITY;

-- Add selection_mode for map-targeted / preferred / auto relay auditability
ALTER TABLE relay_attempts
    ADD COLUMN IF NOT EXISTS selection_mode text NOT NULL DEFAULT 'auto'
    CHECK (selection_mode IN ('map_targeted', 'preferred', 'auto'));
