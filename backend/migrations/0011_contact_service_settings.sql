CREATE TABLE contact_service_settings (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    webhook_token text NOT NULL CHECK (webhook_token ~ '^[0-9a-f]{64}$'),
    test_followup_minutes integer CHECK (test_followup_minutes > 0)
);
