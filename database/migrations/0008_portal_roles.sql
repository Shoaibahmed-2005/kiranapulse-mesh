ALTER TABLE merchant_memberships
    ADD COLUMN portal_role text NOT NULL DEFAULT 'seller'
    CHECK (portal_role IN ('seller', 'partner'));
