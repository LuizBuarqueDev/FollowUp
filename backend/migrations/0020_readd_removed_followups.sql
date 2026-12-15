CREATE UNIQUE INDEX followups_one_current_per_customer_idx ON followups (customer_id)
    WHERE state NOT IN ('sent', 'cancelled');

DROP INDEX followups_one_unfinished_per_customer_idx;

CREATE INDEX contact_receipts_removed_followup_idx ON contact_receipts (followup_id)
    WHERE command_result = 'removed';
