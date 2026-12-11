CREATE SEQUENCE seller_username_seq START WITH 1001;

ALTER TABLE sellers
    ADD COLUMN username text NOT NULL DEFAULT ('vendedor-' || nextval('seller_username_seq')) UNIQUE,
    ADD COLUMN password_hash text;

ALTER SEQUENCE seller_username_seq OWNED BY sellers.username;

CREATE TABLE seller_sessions (
    token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
    seller_id uuid NOT NULL REFERENCES sellers (id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);

CREATE INDEX seller_sessions_expiry_idx ON seller_sessions (expires_at);
CREATE INDEX seller_sessions_seller_idx ON seller_sessions (seller_id);
