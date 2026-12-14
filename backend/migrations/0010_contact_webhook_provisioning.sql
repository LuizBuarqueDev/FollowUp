ALTER TABLE whatsapp_instances
    ADD COLUMN contact_webhook_token_hash bytea CHECK (octet_length(contact_webhook_token_hash) = 32),
    ADD COLUMN contact_webhook_configured_at timestamptz,
    ADD COLUMN contact_webhook_next_attempt_at timestamptz NOT NULL DEFAULT now(),
    ADD COLUMN contact_webhook_paused boolean NOT NULL DEFAULT false;
