ALTER TABLE contact_receipts
    DROP CONSTRAINT contact_receipts_command_result_check,
    DROP CONSTRAINT contact_receipts_command_target_check,
    ADD CONSTRAINT contact_receipts_command_result_check
        CHECK (command_result IN ('help', 'list', 'updated', 'removed', 'usage', 'not_found', 'not_editable')),
    ADD CONSTRAINT contact_receipts_command_target_check CHECK (
        CASE WHEN command_result IN ('help', 'list', 'usage', 'not_found') THEN followup_id IS NULL ELSE followup_id IS NOT NULL END
    );
