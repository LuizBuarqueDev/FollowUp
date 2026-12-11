CREATE FUNCTION seller_name_without_accents(value text)
RETURNS text
LANGUAGE sql
IMMUTABLE
STRICT
RETURN normalize(
    regexp_replace(normalize(btrim(value), NFD), U&'([A-Za-z])[\0300-\036f]+', '\1', 'g'),
    NFC
);

LOCK TABLE sellers IN ACCESS EXCLUSIVE MODE;

UPDATE sellers
SET name = left(seller_name_without_accents(name), 120)
WHERE name <> seller_name_without_accents(name);

DO $$
DECLARE
    seller record;
    suffix text;
    suffix_number integer;
    candidate text;
BEGIN
    FOR seller IN
        SELECT id, name FROM (
            SELECT id, name, created_at, row_number() OVER (
                PARTITION BY lower(name) ORDER BY created_at, id
            ) AS position
            FROM sellers WHERE status <> 'archived'
        ) AS ranked
        WHERE position > 1
        ORDER BY created_at, id
    LOOP
        suffix_number := 2;
        LOOP
            suffix := ' ' || suffix_number;
            candidate := rtrim(left(seller.name, 120 - length(suffix))) || suffix;
            EXIT WHEN NOT EXISTS (
                SELECT 1 FROM sellers WHERE status <> 'archived' AND lower(name) = lower(candidate)
            );
            suffix_number := suffix_number + 1;
        END LOOP;
        UPDATE sellers SET name = candidate WHERE id = seller.id;
    END LOOP;
END
$$;

CREATE UNIQUE INDEX sellers_operational_name_key ON sellers (lower(name))
    WHERE status <> 'archived';

ALTER TABLE sellers
    ADD CONSTRAINT sellers_name_without_accents CHECK (name = seller_name_without_accents(name)),
    DROP COLUMN username;
