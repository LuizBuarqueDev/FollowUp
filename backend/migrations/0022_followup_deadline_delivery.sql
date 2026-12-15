CREATE INDEX followups_claimable_idx ON followups (due_at, id)
    WHERE state IN ('pending', 'blocked');

DROP INDEX followups_pending_idx;
