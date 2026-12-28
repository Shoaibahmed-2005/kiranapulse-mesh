CREATE TABLE admin_export_log (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    admin_id uuid NOT NULL REFERENCES platform_admins(user_id),
    dataset text NOT NULL CHECK (dataset IN ('customers', 'selling-stores', 'partners')),
    row_count integer NOT NULL CHECK (row_count >= 0),
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE admin_export_log ENABLE ROW LEVEL SECURITY;
