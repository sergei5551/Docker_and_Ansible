FROM postgres:17.12

COPY init.sql /docker-entrypoint-initdb.d/01-init.sql

COPY init-replication.sh /docker-entrypoint-initdb.d/02-replication.sh

RUN chmod +x /docker-entrypoint-initdb.d/02-replication.sh

CMD ["postgres", \
     "-c", "wal_level=replica", \
     "-c", "max_wal_senders=10", \
     "-c", "wal_log_hints=on", \
     "-c", "logging_collector=on", \
     "-c", "log_directory=log", \
     "-c", "log_replication_commands=on", \
     "-c", "log_connections=on", \
     "-c", "log_disconnections=on"]
