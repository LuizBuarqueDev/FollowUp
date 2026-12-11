ALTER TABLE management_groups
    ADD COLUMN archived_at timestamptz,
    DROP CONSTRAINT management_groups_seller_id_key,
    DROP CONSTRAINT management_groups_instance_id_key;

CREATE UNIQUE INDEX management_groups_current_seller_key
    ON management_groups (seller_id) WHERE archived_at IS NULL;

CREATE UNIQUE INDEX management_groups_current_instance_key
    ON management_groups (instance_id) WHERE archived_at IS NULL;

DROP INDEX management_groups_pending_idx;

CREATE INDEX management_groups_pending_idx ON management_groups (next_attempt_at)
    WHERE archived_at IS NULL AND state IN ('pending', 'linked');
