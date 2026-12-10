FROM python:3.13.18-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv/followup

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --no-create-home followup

COPY app/ ./app/
COPY migrations/ ./migrations/

USER followup
CMD ["sh", "-ec", "python -m app.migrate && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
