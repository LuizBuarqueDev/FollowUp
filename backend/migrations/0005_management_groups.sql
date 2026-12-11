ALTER TABLE whatsapp_instances
    ADD CONSTRAINT whatsapp_instances_id_seller_key UNIQUE (id, seller_id);

CREATE TABLE management_groups (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id uuid NOT NULL UNIQUE REFERENCES sellers (id),
    instance_id uuid NOT NULL UNIQUE,
    provider_group_id text UNIQUE CHECK (provider_group_id ~ '^[0-9]+(-[0-9]+)?@g[.]us$'),
    welcome_message_id text CHECK (length(welcome_message_id) BETWEEN 1 AND 128),
    state text NOT NULL DEFAULT 'pending',
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (instance_id, seller_id) REFERENCES whatsapp_instances (id, seller_id),
    CHECK (
        (state IN ('pending', 'creating', 'review_create')
            AND provider_group_id IS NULL AND welcome_message_id IS NULL)
        OR (state IN ('linked', 'sending', 'review_welcome')
            AND provider_group_id IS NOT NULL AND welcome_message_id IS NULL)
        OR (state = 'complete' AND provider_group_id IS NOT NULL AND welcome_message_id IS NOT NULL)
    )
);

CREATE INDEX management_groups_pending_idx ON management_groups (next_attempt_at)
    WHERE state IN ('pending', 'linked');

CREATE TABLE global_settings (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    default_followup_days integer NOT NULL DEFAULT 14 CHECK (default_followup_days > 0)
);

INSERT INTO global_settings DEFAULT VALUES;
