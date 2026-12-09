FROM postgres:17.10-alpine3.23

RUN mkdir /backups && chown postgres:postgres /backups && chmod 0700 /backups

COPY --chmod=0755 initialize.sh /docker-entrypoint-initdb.d/10-followup.sh
COPY --chmod=0755 backup.sh /usr/local/bin/followup-backup
