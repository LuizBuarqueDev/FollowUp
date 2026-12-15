import re
from time import time
from typing import NamedTuple

from app.retention.repository import EVENT_RETENTION_DAYS
from app.whatsapp.evolution import GROUP_JID, PHONE_JID

INSTANCE_KEY = re.compile(r"followup-[0-9a-f]{32}")
MESSAGE_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
PHONE = re.compile(r"\+[1-9][0-9]{1,14}")


class GroupMessage(NamedTuple):
    instance_key: str
    group_jid: str
    sender_phone: str
    message_id: str
    data: dict


class Contact(NamedTuple):
    name: str
    phone: str


def group_message(payload: dict) -> GroupMessage | None:
    instance = payload.get("instance")
    data = payload.get("data")
    if (
        payload.get("event") != "messages.upsert"
        or not isinstance(instance, str)
        or not INSTANCE_KEY.fullmatch(instance)
        or not isinstance(data, dict)
    ):
        return None
    timestamp = data.get("messageTimestamp")
    if type(timestamp) is int and timestamp < time() - EVENT_RETENTION_DAYS * 86400:
        return None
    key = data.get("key")
    if not isinstance(key, dict) or key.get("fromMe") is not True:
        return None
    group = key.get("remoteJid")
    message_id = key.get("id")
    if (
        not isinstance(group, str) or not GROUP_JID.fullmatch(group)
        or not isinstance(message_id, str) or not MESSAGE_ID.fullmatch(message_id)
    ):
        return None

    phones = set()
    # Evolution's sender is the linked account, so it is only evidence of authorship after fromMe is checked.
    for jid in (key.get("participant"), key.get("participantAlt"), payload.get("sender")):
        match = PHONE_JID.fullmatch(jid) if isinstance(jid, str) else None
        if match:
            phones.add("+" + match[1])
    if len(phones) != 1:
        return None
    return GroupMessage(instance, group, phones.pop(), message_id, data)


def contacts_from_message(data: dict) -> list[Contact]:
    body = data.get("message")
    message_type = data.get("messageType")
    if not isinstance(body, dict) or message_type not in ("contactMessage", "contactsArrayMessage"):
        return []
    content = body.get(message_type)
    if not isinstance(content, dict):
        return []
    cards = [content] if message_type == "contactMessage" else content.get("contacts")
    if not isinstance(cards, list):
        return []
    contacts = {}
    for card in cards:
        if not isinstance(card, dict):
            continue
        contact = vcard_contact(card.get("vcard"), card.get("displayName"))
        if contact is not None:
            contacts.setdefault(contact.phone, contact)
    return list(contacts.values())


def vcard_contact(value: object, display_name: object) -> Contact | None:
    if not isinstance(value, str) or len(value) > 8192 or "\x00" in value:
        return None
    lines = re.sub(r"\r?\n[ \t]", "", value).strip().splitlines()
    if len(lines) < 3 or lines[0].upper() != "BEGIN:VCARD" or lines[-1].upper() != "END:VCARD":
        return None

    phones = set()
    full_name = ""
    for line in lines[1:-1]:
        header, delimiter, field = line.partition(":")
        name, *parameters = header.split(";")
        key = name.rsplit(".", 1)[-1].upper()
        if not delimiter:
            continue
        if key in ("BEGIN", "END"):
            return None
        if key == "FN":
            full_name = re.sub(r"\\([nN,;\\])", lambda match: " " if match[1] in "nN" else match[1], field)
        if key == "TEL":
            candidate = card_phone(field, parameters)
            if candidate is None:
                return None
            phones.add(candidate)

    name = display_name if isinstance(display_name, str) and display_name.strip() else full_name
    name = " ".join(name.split())
    if len(phones) != 1 or not 1 <= len(name) <= 120 or not name.isprintable():
        return None
    return Contact(name, phones.pop())


def card_phone(value: str, parameters: list[str]) -> str | None:
    waids = [entry.partition("=")[2].strip('"') for entry in parameters if entry.lower().startswith("waid=")]
    if len(waids) > 1:
        return None
    number = re.sub(r"[ ().-]", "", value.strip().removeprefix("tel:"))
    if waids:
        waid = "+" + waids[0]
        if not PHONE.fullmatch(waid) or (number.startswith("+") and number != waid):
            return None
        return waid
    return number if PHONE.fullmatch(number) else None
