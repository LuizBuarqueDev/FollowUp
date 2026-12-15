import re
from typing import Literal, NamedTuple

from app.contacts.cards import MESSAGE_ID, GroupMessage, contacts_from_message
from app.followups.group_command_text import MAX_DEADLINE_DAYS


MAX_REFERENCE = 2**63 - 1
REFERENCE = r"F([1-9][0-9]{0,18})"
REMOVE_ARGS = re.compile(REFERENCE, re.IGNORECASE | re.ASCII)
DEADLINE_ARGS = re.compile(rf"([0-9]{{1,10}})(?:\s+dias?)?(?:\s+{REFERENCE})?", re.IGNORECASE | re.ASCII)


class GroupCommand(NamedTuple):
    kind: Literal["help", "list", "deadline", "remove", "usage"]
    days: int | None = None
    reference: int | None = None
    quoted_message_id: str | None = None
    quoted_phone: str | None = None


def group_command(event: GroupMessage) -> GroupCommand | None:
    body = event.data.get("message")
    if event.data.get("messageType") != "conversation" or not isinstance(body, dict):
        return None
    text = body.get("conversation")
    if not isinstance(text, str) or not (words := text.split(maxsplit=1)):
        return None
    keyword = words[0].removeprefix("/").casefold()
    if keyword in ("?", "ajuda"):
        return GroupCommand("help" if len(words) == 1 else "usage")
    if keyword in ("ls", "listar"):
        return GroupCommand("list" if len(words) == 1 else "usage")

    arguments = words[1].strip() if len(words) > 1 else ""
    if keyword in ("rm", "remover"):
        match = REMOVE_ARGS.fullmatch(arguments) if arguments else None
        if arguments and match is None:
            return GroupCommand("usage")
        return command_target(GroupCommand("remove"), event, match[1] if match else None)

    explicit = keyword in ("alterar", "prazo")
    match = DEADLINE_ARGS.fullmatch(arguments if explicit else text.strip())
    if match is None:
        return GroupCommand("usage") if explicit else None
    if not explicit and match[2] is None and quoted_target(event) is None:
        return None
    days = int(match[1])
    if not 1 <= days <= MAX_DEADLINE_DAYS:
        return GroupCommand("usage")
    return command_target(GroupCommand("deadline", days), event, match[2])


def command_target(command: GroupCommand, event: GroupMessage, reference: str | None) -> GroupCommand:
    if reference is not None:
        number = int(reference)
        return command._replace(reference=number) if number <= MAX_REFERENCE else GroupCommand("usage")
    quoted = quoted_target(event)
    if quoted is None:
        return GroupCommand("usage")
    return command._replace(quoted_message_id=quoted[0], quoted_phone=quoted[1])


def quoted_target(event: GroupMessage) -> tuple[str, str] | None:
    context = event.data.get("contextInfo")
    if not isinstance(context, dict) or context.get("remoteJid") not in (None, event.group_jid):
        return None
    message_id = context.get("stanzaId")
    quoted = context.get("quotedMessage")
    if not isinstance(message_id, str) or not MESSAGE_ID.fullmatch(message_id) or not isinstance(quoted, dict):
        return None
    card_type = "contactMessage" if "contactMessage" in quoted else "contactsArrayMessage"
    contacts = contacts_from_message({"messageType": card_type, "message": quoted})
    return (message_id, contacts[0].phone) if len(contacts) == 1 else None
