ALTER TABLE contact_receipts
    ADD COLUMN deadline_result text CHECK (deadline_result IN ('updated', 'usage', 'not_found', 'not_editable')),
    ALTER COLUMN followup_id DROP NOT NULL,
    ADD CONSTRAINT contact_receipts_deadline_target_check CHECK (
        CASE WHEN deadline_result IN ('usage', 'not_found') THEN followup_id IS NULL ELSE followup_id IS NOT NULL END
    );
