#!/bin/bash
set -e

: "${REPL_PASSWORD:?REPL_PASSWORD is required}"

install -d -m 700 -o postgres -g postgres "$PGDATA"

umask 077
password=${REPL_PASSWORD//\\/\\\\}
password=${password//:/\\:}

printf 'db:5432:replication:repl_user:%s\n' "$password" \
    > /var/lib/postgresql/.pgpass

chown postgres:postgres /var/lib/postgresql/.pgpass
chmod 600 /var/lib/postgresql/.pgpass

if [ ! -s "$PGDATA/PG_VERSION" ]; then

    echo "Waiting for master..."

    until pg_isready -h db -p 5432; do
        sleep 2
    done

    echo "Creating replica..."

    gosu postgres pg_basebackup \
        -R -P -X stream -w \
        -D "$PGDATA" \
        -d "host=db port=5432 user=repl_user passfile=/var/lib/postgresql/.pgpass application_name=db_repl"

    echo "Replica created successfully"

else
    echo "Existing database found"
fi

echo "Starting PostgreSQL replica..."

exec docker-entrypoint.sh "$@"
