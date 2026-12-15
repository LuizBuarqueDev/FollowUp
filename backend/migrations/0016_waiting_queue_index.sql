CREATE INDEX followups_waiting_seller_idx ON followups (seller_id)
    WHERE cancel_requested_at IS NULL AND state IN ('pending', 'processing', 'blocked');
