CREATE TABLE sellers (
    id uuid PRIMARY KEY,
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 120),
    phone_e164 text CHECK (phone_e164 ~ '^[+][1-9][0-9]{1,14}$'),
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'disabled', 'archived')),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX sellers_operational_phone_key
    ON sellers (phone_e164)
    WHERE phone_e164 IS NOT NULL AND status <> 'archived';

CREATE TABLE whatsapp_instances (
    id uuid PRIMARY KEY,
    seller_id uuid NOT NULL UNIQUE REFERENCES sellers (id),
    provider_instance_key text NOT NULL UNIQUE,
    connection_status text NOT NULL DEFAULT 'idle'
        CHECK (connection_status IN ('idle', 'awaiting_scan', 'connected', 'disconnected', 'error')),
    connected_at timestamptz,
    last_status_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE connection_tokens (
    token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
    seller_id uuid NOT NULL REFERENCES sellers (id),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz
);

CREATE INDEX connection_tokens_seller_idx ON connection_tokens (seller_id) WHERE revoked_at IS NULL;
