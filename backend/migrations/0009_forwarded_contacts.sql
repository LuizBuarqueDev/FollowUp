CREATE TABLE customers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id uuid NOT NULL REFERENCES sellers (id),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 120),
    phone_e164 text NOT NULL CHECK (phone_e164 ~ '^[+][1-9][0-9]{1,14}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (id, seller_id),
    UNIQUE (seller_id, phone_e164)
);

CREATE TABLE followups (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id uuid NOT NULL,
    customer_id uuid NOT NULL UNIQUE,
    reference bigint GENERATED ALWAYS AS IDENTITY,
    due_at timestamptz NOT NULL,
    state text NOT NULL DEFAULT 'pending'
        CHECK (state IN ('pending', 'blocked', 'processing', 'sent', 'uncertain', 'failed', 'cancelled')),
    FOREIGN KEY (customer_id, seller_id) REFERENCES customers (id, seller_id),
    UNIQUE (id, seller_id),
    UNIQUE (seller_id, reference)
);

CREATE INDEX followups_pending_idx ON followups (due_at) WHERE state = 'pending';

ALTER TABLE management_groups
    ADD CONSTRAINT management_groups_id_instance_seller_key UNIQUE (id, instance_id, seller_id);

CREATE TABLE processed_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id uuid NOT NULL,
    instance_id uuid NOT NULL,
    group_id uuid NOT NULL,
    event_type text NOT NULL,
    dedupe_key text NOT NULL CHECK (length(dedupe_key) BETWEEN 1 AND 128),
    processed_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (group_id, instance_id, seller_id)
        REFERENCES management_groups (id, instance_id, seller_id),
    UNIQUE (id, seller_id),
    UNIQUE (instance_id, event_type, dedupe_key)
);

CREATE TABLE contact_receipts (
    event_id uuid PRIMARY KEY,
    seller_id uuid NOT NULL,
    followup_id uuid NOT NULL,
    new_customer boolean NOT NULL,
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'sending', 'accepted', 'review', 'skipped')),
    provider_message_id text CHECK (length(provider_message_id) BETWEEN 1 AND 128),
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (event_id, seller_id) REFERENCES processed_events (id, seller_id),
    FOREIGN KEY (followup_id, seller_id) REFERENCES followups (id, seller_id),
    CHECK ((state = 'accepted') = (provider_message_id IS NOT NULL))
);

CREATE INDEX contact_receipts_pending_idx ON contact_receipts (next_attempt_at) WHERE state = 'pending';
CREATE INDEX contact_receipts_message_idx ON contact_receipts (seller_id, provider_message_id)
    WHERE provider_message_id IS NOT NULL;
