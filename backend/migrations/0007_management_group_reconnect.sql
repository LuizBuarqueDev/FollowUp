ALTER TABLE management_groups
    ADD COLUMN checked_connection_at timestamptz,
    ADD COLUMN missing_connection_at timestamptz;

UPDATE management_groups AS group_link
SET checked_connection_at = instance.connected_at
FROM whatsapp_instances AS instance
WHERE instance.id = group_link.instance_id AND group_link.archived_at IS NULL;
