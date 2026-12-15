ALTER TABLE sellers
    ADD COLUMN whatsapp_unlinked boolean NOT NULL DEFAULT false,
    ADD COLUMN whatsapp_cleanup_requested_at timestamptz;

ALTER TABLE contact_receipts
    DROP CONSTRAINT contact_receipts_command_target_check,
    ADD CONSTRAINT contact_receipts_command_target_check CHECK (
        command_result NOT IN ('help', 'list', 'usage', 'not_found') OR followup_id IS NULL
    );

CREATE INDEX processed_events_expiry_idx ON processed_events (processed_at);
