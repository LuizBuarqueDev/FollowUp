import json
import os
import re
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class EvolutionUnavailable(RuntimeError):
    pass


class EvolutionHTTPError(EvolutionUnavailable):
    def __init__(self, status_code: int):
        super().__init__(f"Unexpected Evolution HTTP status {status_code}")
        self.status_code = status_code


GROUP_SUBJECT_MAX_LENGTH = 100
GROUP_LIST_TIMEOUT_SECONDS = 45
GROUP_JID = re.compile(r"[0-9]+(?:-[0-9]+)?@g\.us")
PHONE_JID = re.compile(r"([1-9][0-9]{1,14})(?::[0-9]+)?@s\.whatsapp\.net")
LID_JID = re.compile(r"[0-9]+(?::[0-9]+)?@lid")


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(
    path: str, payload: dict | None = None, *, method: str | None = None,
    missing_allowed: bool = False, timeout_seconds: int = 5,
):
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
        req = Request(f"{base_url}{path}", headers=headers, data=data, method=method)
        with build_opener(ProxyHandler({}), NoRedirects()).open(req, timeout=timeout_seconds) as response:
            body = response.read(262145)
            if len(body) > 262144:
                raise EvolutionUnavailable("Evolution response is too large")
            return json.loads(body)
    except HTTPError as error:
        error.close()
        if missing_allowed and error.code == 404:
            return None
        raise EvolutionHTTPError(error.code) from None
    except TimeoutError:
        raise EvolutionUnavailable("Evolution request timed out") from None
    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise EvolutionUnavailable("Evolution request timed out") from None
        raise EvolutionUnavailable("Evolution could not be reached") from None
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
    result = request(
        "/instance/create",
        {
            "instanceName": key,
            "integration": "WHATSAPP-BAILEYS",
            "qrcode": False,
            "readMessages": False,
            "readStatus": False,
            "syncFullHistory": False,
        },
    )
    instance = result.get("instance") if isinstance(result, dict) else None
    if not isinstance(instance, dict) or instance.get("instanceName") != key:
        raise EvolutionUnavailable("Unexpected Evolution instance creation response")


def instance_exists(key: str) -> bool:
    result = request(f"/instance/fetchInstances?{urlencode({'instanceName': key})}", missing_allowed=True)
    if result is None or result == []:
        return False
    if not isinstance(result, list) or len(result) != 1 or not isinstance(result[0], dict) or result[0].get("name") != key:
        raise EvolutionUnavailable("Unexpected Evolution instance list")
    return True


def delete_instance(key: str) -> None:
    if not instance_exists(key):
        return
    request(f"/instance/delete/{quote(key, safe='')}", method="DELETE", missing_allowed=True)
    if instance_exists(key):
        raise EvolutionUnavailable("Evolution is still removing the instance")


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
    match = PHONE_JID.fullmatch(jid) if isinstance(jid, str) else None
    if not match:
        raise EvolutionUnavailable("Evolution has not provided a phone JID")
    return f"+{match[1]}"


def confirmed_owner(key: str, phone: str) -> bool:
    return instance_state(key) == "open" and owner_phone(key) == phone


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


def management_group_subject(name: str) -> str:
    return f"Gerenciador de Clientes — {name}"[:GROUP_SUBJECT_MAX_LENGTH].rstrip()


def create_management_group(key: str, subject: str, description: str, owner: str) -> str:
    result = request(
        f"/group/create/{quote(key, safe='')}",
        {
            "subject": subject[:GROUP_SUBJECT_MAX_LENGTH].rstrip(),
            "description": description,
            "participants": [owner.removeprefix("+")],
        },
    )
    group_id = result.get("id") if isinstance(result, dict) else None
    if not isinstance(group_id, str) or not GROUP_JID.fullmatch(group_id):
        raise EvolutionUnavailable("Unexpected Evolution group response")
    return group_id


def participating_groups(key: str) -> dict[str, str | None]:
    groups = request(
        f"/group/fetchAllGroups/{quote(key, safe='')}?getParticipants=false",
        timeout_seconds=GROUP_LIST_TIMEOUT_SECONDS,
    )
    if not isinstance(groups, list):
        raise EvolutionUnavailable("Unexpected Evolution group list")
    subjects = {}
    for group in groups:
        jid = group.get("id") if isinstance(group, dict) else None
        if not isinstance(jid, str) or not GROUP_JID.fullmatch(jid):
            raise EvolutionUnavailable("Unexpected Evolution group in list")
        subject = group.get("subject")
        subjects[jid] = subject if isinstance(subject, str) else None
    return subjects


def group_is_accessible(key: str, group_id: str) -> bool:
    payload = request(
        f"/group/findGroupInfos/{quote(key, safe='')}?{urlencode({'groupJid': group_id})}",
        missing_allowed=True,
    )
    if payload is None:
        return False
    if not isinstance(payload, dict) or payload.get("id") != group_id:
        raise EvolutionUnavailable("Unexpected Evolution group lookup response")
    return True


def send_group_text(key: str, group_id: str, text: str) -> str:
    result = request(f"/message/sendText/{quote(key, safe='')}", {"number": group_id, "text": text})
    message_key = result.get("key") if isinstance(result, dict) else None
    if not isinstance(message_key, dict) or message_key.get("remoteJid") != group_id:
        raise EvolutionUnavailable("Unexpected Evolution group message destination")
    return accepted_message_id(message_key)


def send_customer_text(key: str, phone: str, text: str) -> str:
    number = phone.removeprefix("+")
    result = request(f"/message/sendText/{quote(key, safe='')}", {"number": number, "text": text})
    message_key = result.get("key") if isinstance(result, dict) else None
    if not isinstance(message_key, dict):
        raise EvolutionUnavailable("Unexpected Evolution customer message response")
    destination = message_key.get("remoteJid")
    if not isinstance(destination, str) or not (PHONE_JID.fullmatch(destination) or LID_JID.fullmatch(destination)):
        raise EvolutionUnavailable("Unexpected Evolution customer message destination")
    destinations = set()
    for jid in (message_key.get("remoteJid"), message_key.get("remoteJidAlt")):
        match = PHONE_JID.fullmatch(jid) if isinstance(jid, str) else None
        if match:
            destinations.add(match[1])
    if destinations != {number}:
        raise EvolutionUnavailable("Unexpected Evolution customer message destination")
    return accepted_message_id(message_key)


def accepted_message_id(message_key: dict) -> str:
    message_id = message_key.get("id")
    if message_key.get("fromMe") is not True or not isinstance(message_id, str) or not 1 <= len(message_id) <= 128:
        raise EvolutionUnavailable("Unexpected Evolution group message response")
    if "\x00" in message_id:
        raise EvolutionUnavailable("Invalid Evolution group message identifier")
    return message_id
