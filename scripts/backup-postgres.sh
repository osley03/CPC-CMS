#!/usr/bin/env bash
set -euo pipefail
: "${ICPCMS_BACKUP_RECIPIENT:?Set an approved age recipient}"
: "${ICPCMS_BACKUP_DIRECTORY:?Set an approved backup directory}"
umask 077
mkdir -p -- "$ICPCMS_BACKUP_DIRECTORY"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
temporary=$(mktemp -- "$ICPCMS_BACKUP_DIRECTORY/icpcms-$stamp-XXXXXXXX.partial")
trap 'rm -f -- "$temporary"' EXIT
docker compose -f docker-compose.production.yml exec -T db sh -c   'exec pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' |
  age --recipient "$ICPCMS_BACKUP_RECIPIENT" > "$temporary"
destination="${temporary%.partial}.dump.age"
mv -- "$temporary" "$destination"
trap - EXIT
printf '%s\n' "$destination"
