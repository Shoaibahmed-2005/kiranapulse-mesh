ALTER TABLE stores
    ADD COLUMN IF NOT EXISTS address_line text,
    ADD COLUMN IF NOT EXISTS area_label text,
    ADD COLUMN IF NOT EXISTS pincode varchar(10),
    ADD COLUMN IF NOT EXISTS relay_radius_m integer NOT NULL DEFAULT 1000,
    ADD COLUMN IF NOT EXISTS location_updated_at timestamptz NOT NULL DEFAULT clock_timestamp();

ALTER TABLE stores
    DROP CONSTRAINT IF EXISTS stores_relay_radius_check;

ALTER TABLE stores
    ADD CONSTRAINT stores_relay_radius_check CHECK (relay_radius_m BETWEEN 500 AND 3000);

CREATE INDEX IF NOT EXISTS idx_stores_lat_lng ON stores (latitude, longitude);

-- Allow dual seller + partner role on merchant_memberships
ALTER TABLE merchant_memberships
    DROP CONSTRAINT IF EXISTS merchant_memberships_portal_role_check;

ALTER TABLE merchant_memberships
    ADD CONSTRAINT merchant_memberships_portal_role_check
    CHECK (portal_role IN ('seller', 'partner', 'both'));

-- Populate canonical Triplicane addresses
UPDATE stores
SET address_line = COALESCE(address_line, 'Triplicane High Road, near Big Mosque'),
    area_label = COALESCE(area_label, 'Triplicane, Chennai'),
    pincode = COALESCE(pincode, '600005')
WHERE slug = 'senthil-stores';

UPDATE stores
SET address_line = COALESCE(address_line, 'Pycrofts Road, Triplicane'),
    area_label = COALESCE(area_label, 'Triplicane, Chennai'),
    pincode = COALESCE(pincode, '600005')
WHERE slug = 'murugan-provision';

UPDATE stores
SET address_line = COALESCE(address_line, 'Bharathi Salai, Triplicane'),
    area_label = COALESCE(area_label, 'Triplicane, Chennai'),
    pincode = COALESCE(pincode, '600005')
WHERE slug = 'lakshmi-super-mart';
