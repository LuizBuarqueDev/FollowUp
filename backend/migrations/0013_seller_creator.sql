ALTER TABLE sellers ADD COLUMN created_by_admin_id uuid REFERENCES admins (id) ON DELETE RESTRICT;

CREATE INDEX sellers_creator_idx ON sellers (created_by_admin_id) WHERE created_by_admin_id IS NOT NULL;
