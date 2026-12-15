import re
from typing import NamedTuple

from app.contacts.cards import MESSAGE_ID, GroupMessage, contacts_from_message


MAX_DEADLINE_DAYS = 3650
MAX_REFERENCE = 2**63 - 1
COMMAND_PREFIX = re.compile(r"^/?(PRAZO|ADIAR)(?:\s|$)", re.IGNORECASE | re.ASCII)
COMMAND_ARGS = re.compile(r"\s+([0-9]{1,4})(?:\s+dias?)?(?:\s+F([1-9][0-9]{0,18}))?", re.IGNORECASE | re.ASCII)


class DeadlineCommand(NamedTuple):
    extend: bool
    days: int | None
    reference: int | None = None
    quoted_message_id: str | None = None
    quoted_phone: str | None = None


def deadline_command(event: GroupMessage) -> DeadlineCommand | None:
    body = event.data.get("message")
    if event.data.get("messageType") != "conversation" or not isinstance(body, dict):
        return None
    text = body.get("conversation")
    if not isinstance(text, str):
        return None
    text = text.strip()
    prefix = COMMAND_PREFIX.match(text)
    if prefix is None:
        return None

    extend = prefix[1].upper() == "ADIAR"
    args = COMMAND_ARGS.fullmatch(text, prefix.end(1))
    if args is None or not 1 <= (days := int(args[1])) <= MAX_DEADLINE_DAYS:
        return DeadlineCommand(extend, None)
    if args[2]:
        reference = int(args[2])
        return DeadlineCommand(extend, days, reference) if reference <= MAX_REFERENCE else DeadlineCommand(extend, None)

    context = event.data.get("contextInfo")
    if not isinstance(context, dict) or context.get("remoteJid") not in (None, event.group_jid):
        return DeadlineCommand(extend, None)
    message_id = context.get("stanzaId")
    quoted = context.get("quotedMessage")
    if not isinstance(message_id, str) or not MESSAGE_ID.fullmatch(message_id) or not isinstance(quoted, dict):
        return DeadlineCommand(extend, None)
    card_type = "contactMessage" if "contactMessage" in quoted else "contactsArrayMessage"
    contacts = contacts_from_message({"messageType": card_type, "message": quoted})
    if len(contacts) != 1:
        return DeadlineCommand(extend, None)
    return DeadlineCommand(extend, days, quoted_message_id=message_id, quoted_phone=contacts[0].phone)
