#!/bin/sh
set -eu

case "$EVOLUTION_DB_PASSWORD" in
  ''|*[!a-zA-Z0-9_-]*)
    printf '%s\n' 'EVOLUTION_DB_PASSWORD must contain only letters, digits, underscores, or hyphens.' >&2
    exit 1
    ;;
esac

psql --no-psqlrc --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<'SQL'
\getenv followup_password FOLLOWUP_DB_PASSWORD
\getenv n8n_password N8N_DB_PASSWORD
\getenv evolution_password EVOLUTION_DB_PASSWORD

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', name, password)
FROM (VALUES
    ('followup_app', :'followup_password'),
    ('n8n_app', :'n8n_password'),
    ('evolution_app', :'evolution_password')
) AS app_role(name, password)
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = name) \gexec

SELECT format('CREATE DATABASE %I OWNER %I', name, owner)
FROM (VALUES
    ('followup', 'followup_app'),
    ('n8n', 'n8n_app'),
    ('evolution', 'evolution_app')
) AS app_database(name, owner)
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = name) \gexec

REVOKE CONNECT, TEMPORARY ON DATABASE followup, n8n, evolution FROM PUBLIC;
SQL
