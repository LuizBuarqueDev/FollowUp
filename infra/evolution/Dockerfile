FROM evoapicloud/evolution-api:v2.3.8

COPY group-scope.cjs patch-upsert.cjs /evolution/followup/
RUN node /evolution/followup/patch-upsert.cjs \
    && node --check /evolution/dist/main.js \
    && node --check /evolution/dist/main.mjs
