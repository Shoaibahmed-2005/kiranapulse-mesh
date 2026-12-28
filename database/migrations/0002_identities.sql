CREATE TABLE merchant_memberships (
    user_id uuid NOT NULL,
    store_id bigint NOT NULL REFERENCES stores(id),
    PRIMARY KEY (user_id, store_id)
);

CREATE INDEX merchant_memberships_store_idx ON merchant_memberships (store_id);

CREATE TABLE platform_admins (
    user_id uuid PRIMARY KEY
);

ALTER TABLE merchant_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_admins ENABLE ROW LEVEL SECURITY;
