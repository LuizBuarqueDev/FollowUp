#!/bin/sh
set -eu

if [ "$(id -u)" -eq 0 ]; then
    exec gosu postgres "$0" "$@"
fi

umask 077
export PGPASSWORD="$POSTGRES_PASSWORD"

staging_dir=$(mktemp -d /backups/.partial.XXXXXX)
trap 'rm -rf -- "$staging_dir"' EXIT
trap 'exit 1' HUP INT TERM

for database in followup n8n evolution; do
    pg_dump --host=127.0.0.1 --username="$POSTGRES_USER" --no-password \
        --format=custom --file="$staging_dir/$database.dump" --dbname="$database"
    pg_restore --list "$staging_dir/$database.dump" > /dev/null
done

(cd "$staging_dir" && sha256sum followup.dump n8n.dump evolution.dump > SHA256SUMS)

stamp=$(date -u +%Y%m%dT%H%M%SZ)
backup_dir="/backups/backup-$stamp-${staging_dir##*.}"
mv -- "$staging_dir" "$backup_dir"
printf '%s\n' "$backup_dir"
