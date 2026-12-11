ALTER TABLE whatsapp_instances
    ADD COLUMN qr_pairing_pending boolean NOT NULL DEFAULT false,
    ADD COLUMN qr_paired_at timestamptz;
