CREATE TABLE message_templates (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    body text NOT NULL CHECK (length(btrim(body)) BETWEEN 1 AND 4096),
    admin_id uuid REFERENCES admins (id),
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE global_settings ADD COLUMN followup_template_id bigint REFERENCES message_templates (id);
WITH initial_template AS (
    INSERT INTO message_templates (body) VALUES ($message$Olá, tudo bem?

Estou passando para retomar nosso contato e saber se ainda tem interesse em conversarmos sobre o que havíamos tratado.

Fico à disposição!$message$) RETURNING id
)
UPDATE global_settings SET followup_template_id = initial_template.id FROM initial_template WHERE singleton;
ALTER TABLE global_settings ALTER COLUMN followup_template_id SET NOT NULL;

CREATE TABLE customer_consents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    seller_id uuid NOT NULL,
    customer_id uuid NOT NULL,
    action text NOT NULL CHECK (action IN ('granted', 'revoked')),
    source text NOT NULL CHECK (length(btrim(source)) BETWEEN 1 AND 100),
    evidence text NOT NULL CHECK (length(btrim(evidence)) BETWEEN 1 AND 250),
    admin_id uuid NOT NULL REFERENCES admins (id),
    occurred_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (customer_id, seller_id) REFERENCES customers (id, seller_id)
);
CREATE INDEX customer_consents_latest_idx ON customer_consents (customer_id, id DESC);

ALTER TABLE followups
    ADD COLUMN next_attempt_at timestamptz NOT NULL DEFAULT now(),
    ADD COLUMN reservation_id uuid,
    ADD COLUMN reservation_expires_at timestamptz,
    ADD COLUMN cancel_requested_at timestamptz;
UPDATE followups SET state = 'uncertain' WHERE state = 'processing';
ALTER TABLE followups ADD CONSTRAINT followups_reservation_state_check CHECK (
    (state = 'processing' AND reservation_id IS NOT NULL AND reservation_expires_at IS NOT NULL)
    OR (state <> 'processing' AND reservation_id IS NULL AND reservation_expires_at IS NULL)
);
CREATE INDEX followups_expired_reservation_idx ON followups (reservation_expires_at) WHERE state = 'processing';

CREATE TABLE message_logs (
    id uuid PRIMARY KEY,
    seller_id uuid NOT NULL,
    instance_id uuid NOT NULL,
    followup_id uuid NOT NULL,
    template_id bigint NOT NULL REFERENCES message_templates (id),
    state text NOT NULL CHECK (state IN ('sending', 'accepted', 'rejected', 'uncertain', 'cancelled')),
    provider_message_id text CHECK (length(provider_message_id) BETWEEN 1 AND 128),
    reason text,
    created_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    reconciled_at timestamptz,
    reconciled_by uuid REFERENCES admins (id),
    reconciliation_evidence text CHECK (length(btrim(reconciliation_evidence)) BETWEEN 1 AND 250),
    FOREIGN KEY (followup_id, seller_id) REFERENCES followups (id, seller_id),
    FOREIGN KEY (instance_id, seller_id) REFERENCES whatsapp_instances (id, seller_id),
    CHECK ((state = 'sending') = (completed_at IS NULL))
);
CREATE INDEX message_logs_followup_idx ON message_logs (followup_id);
CREATE UNIQUE INDEX message_logs_open_idx ON message_logs (followup_id) WHERE state IN ('sending', 'uncertain', 'accepted');
