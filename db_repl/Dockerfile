FROM postgres:17.12
COPY replication.sh /usr/local/bin/replication.sh
RUN chmod +x /usr/local/bin/replication.sh
ENTRYPOINT ["/usr/local/bin/replication.sh"]
CMD ["postgres"]
