import json
import os
import re
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class EvolutionUnavailable(RuntimeError):
    pass


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(path: str, payload: dict | None = None, *, missing_allowed: bool = False):
    base_url = os.getenv("FOLLOWUP_EVOLUTION_URL", "http://evolution:8080").rstrip("/")
    api_key = os.getenv("EVOLUTION_API_KEY")
    if not api_key:
        raise EvolutionUnavailable("Evolution credential is missing")

    headers = {"apikey": api_key, "Accept": "application/json"}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
    try:
        req = Request(f"{base_url}{path}", headers=headers, data=data)
        with build_opener(ProxyHandler({}), NoRedirects()).open(req, timeout=5) as response:
            body = response.read(262145)
            if len(body) > 262144:
                raise EvolutionUnavailable("Evolution response is too large")
            return json.loads(body)
    except HTTPError as error:
        error.close()
        if missing_allowed and error.code == 404:
            return None
        raise EvolutionUnavailable(f"Unexpected Evolution HTTP status {error.code}") from None
    except (HTTPException, OSError, ValueError):
        raise EvolutionUnavailable("Evolution request failed") from None


def instance_state(key: str) -> str | None:
    result = request(f"/instance/connectionState/{quote(key, safe='')}", missing_allowed=True)
    if result is None:
        return None
    instance = result.get("instance") if isinstance(result, dict) else None
    if not isinstance(instance, dict) or instance.get("instanceName") != key:
        raise EvolutionUnavailable("Unexpected Evolution instance")
    state = instance.get("state")
    if state not in (None, "close", "connecting", "open"):
        raise EvolutionUnavailable("Unknown Evolution state")
    return state


def create_instance(key: str) -> None:
    result = request("/instance/create", {"instanceName": key, "integration": "WHATSAPP-BAILEYS", "qrcode": False})
    instance = result.get("instance") if isinstance(result, dict) else None
    if not isinstance(instance, dict) or instance.get("instanceName") != key:
        raise EvolutionUnavailable("Unexpected Evolution instance creation response")


def owner_phone(key: str) -> str | None:
    result = request(f"/instance/fetchInstances?{urlencode({'instanceName': key})}")
    if not isinstance(result, list) or len(result) != 1:
        raise EvolutionUnavailable("Unexpected Evolution instance list")
    instance = result[0]
    if not isinstance(instance, dict) or instance.get("name") != key:
        raise EvolutionUnavailable("Unexpected Evolution owner instance")
    jid = instance.get("ownerJid")
    if instance.get("connectionStatus") != "open" or not jid:
        return None
    match = re.fullmatch(r"([1-9][0-9]{1,14})(?::[0-9]+)?@s\.whatsapp\.net", jid) if isinstance(jid, str) else None
    if not match:
        raise EvolutionUnavailable("Evolution has not provided a phone JID")
    return f"+{match[1]}"


def start_connection(key: str) -> str | None:
    result = request(f"/instance/connect/{quote(key, safe='')}")
    if not isinstance(result, dict) or result.get("error"):
        raise EvolutionUnavailable("Evolution did not start the connection")
    qr = result.get("qrcode", result)
    if not isinstance(qr, dict):
        raise EvolutionUnavailable("Unexpected Evolution QR response")
    image = qr.get("base64")
    if image is None:
        return None
    if not isinstance(image, str) or len(image) > 96000 or not re.fullmatch(
        r"data:image/png;base64,[A-Za-z0-9+/]+={0,2}", image
    ):
        raise EvolutionUnavailable("Unexpected Evolution QR format")
    return image
