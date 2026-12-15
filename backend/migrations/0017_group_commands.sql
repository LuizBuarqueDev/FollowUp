ALTER TABLE contact_receipts
    ADD COLUMN command_result text CHECK (command_result IN ('help', 'updated', 'removed', 'usage', 'not_found', 'not_editable')),
    ALTER COLUMN followup_id DROP NOT NULL,
    ADD CONSTRAINT contact_receipts_command_target_check CHECK (
        CASE WHEN command_result IN ('help', 'usage', 'not_found') THEN followup_id IS NULL ELSE followup_id IS NOT NULL END
    );
