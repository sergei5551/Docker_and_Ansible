#!/bin/bash
set -e

: "${REPL_PASSWORD:?REPL_PASSWORD is required}"

psql -v ON_ERROR_STOP=1 \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" <<'SQL'

\getenv repl_password REPL_PASSWORD

CREATE ROLE repl_user WITH REPLICATION LOGIN PASSWORD :'repl_password';

SQL

echo "host replication repl_user samenet scram-sha-256" \
    >> "$PGDATA/pg_hba.conf"

echo "Replication configured successfully"
