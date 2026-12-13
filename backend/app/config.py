import os
from urllib.parse import urlsplit


def evolution_webhook_token() -> str | None:
    token = os.getenv("FOLLOWUP_EVOLUTION_WEBHOOK_TOKEN", "")
    return token if len(token) >= 32 else None


def frontend_origin() -> str | None:
    origin = os.getenv("FOLLOWUP_FRONTEND_ORIGIN", "").strip().rstrip("/")
    if not origin:
        return None

    url = urlsplit(origin)
    loopback = url.hostname in {"127.0.0.1", "localhost", "::1"}
    if (
        not url.hostname
        or url.username is not None
        or url.path
        or url.query
        or url.fragment
        or (url.scheme != "https" and not (url.scheme == "http" and loopback))
    ):
        raise ValueError("FOLLOWUP_FRONTEND_ORIGIN must be an HTTPS origin or local HTTP origin")
    return origin
