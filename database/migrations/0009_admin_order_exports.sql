ALTER TABLE admin_export_log
    DROP CONSTRAINT admin_export_log_dataset_check,
    ADD CONSTRAINT admin_export_log_dataset_check
        CHECK (dataset IN ('customers', 'selling-stores', 'partners', 'orders'));
