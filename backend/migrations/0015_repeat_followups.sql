ALTER TABLE followups DROP CONSTRAINT followups_customer_id_key;

CREATE INDEX followups_customer_reference_idx ON followups (customer_id, reference DESC);
CREATE UNIQUE INDEX followups_one_unfinished_per_customer_idx ON followups (customer_id) WHERE state <> 'sent';
