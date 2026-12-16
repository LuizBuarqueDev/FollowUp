FROM evoapicloud/evolution-api:v2.3.8

RUN apk add --no-cache nginx python3 py3-pip tini tzdata

COPY backend/requirements.txt /tmp/followup-requirements.txt
RUN python3 -m venv /opt/followup-venv \
    && /opt/followup-venv/bin/pip install --no-cache-dir -r /tmp/followup-requirements.txt

COPY infra/evolution/*.cjs /evolution/followup/
RUN node /evolution/followup/patch-upsert.cjs --loopback \
    && node --check /evolution/dist/main.js \
    && node --check /evolution/dist/main.mjs \
    && rm -rf /evolution/prisma/migrations \
    && cp -r /evolution/prisma/postgresql-migrations /evolution/prisma/migrations \
    && DATABASE_PROVIDER=postgresql npm run db:generate

WORKDIR /srv/followup
COPY backend/app/ ./app/
COPY backend/migrations/ ./migrations/
COPY infra/render/run.py ./run.py
COPY infra/render/nginx.conf /etc/nginx/nginx.conf

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 10000
ENTRYPOINT ["/sbin/tini", "--", "/opt/followup-venv/bin/python", "/srv/followup/run.py"]
