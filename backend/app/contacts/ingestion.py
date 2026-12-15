from uuid import UUID

from psycopg import Connection

from app.contacts import repository
from app.contacts.cards import contacts_from_message, group_message
from app.contacts.command_messages import GroupCommand, group_command
from app.core.database import connect, notify_work
from app.followups import group_command_repository
from app.followups.timing import followup_delay_minutes


def ingest_group_message(payload: dict) -> None:
    event = group_message(payload)
    if event is None:
        return
    with connect() as db:
        scope = repository.lock_authorized_group(db, event)
        if scope is None:
            return
        command = group_command(event)
        if command is not None:
            apply_group_command(db, scope, event.message_id, command)
            return
        contacts = contacts_from_message(event.data)
        if not contacts:
            return

        _, seller_id, _ = scope
        event_id = repository.register_message(db, scope, event.message_id, event_type="forwarded_contact")
        if event_id is None:
            return
        delay_minutes = followup_delay_minutes(db)
        first_followup_id, first_is_new = repository.register_contact(db, seller_id, contacts[0], delay_minutes)
        for contact in contacts[1:]:
            repository.register_contact(db, seller_id, contact, delay_minutes)
        repository.queue_receipt(db, event_id, seller_id, first_followup_id, new_customer=first_is_new)
        notify_work(db)


def apply_group_command(
    db: Connection, scope: tuple[UUID, UUID, UUID], message_id: str, command: GroupCommand,
) -> None:
    event_id = repository.register_message(db, scope, message_id, event_type="group_command")
    if event_id is None:
        return

    _, seller_id, _ = scope
    followup_id = None
    if command.kind in ("help", "list", "usage"):
        result = command.kind
    else:
        if command.reference is not None:
            followup_id = group_command_repository.followup_by_reference(db, seller_id, command.reference)
        elif command.quoted_message_id is not None and command.quoted_phone is not None:
            followup_id = group_command_repository.followup_by_shared_card(db, scope, command.quoted_message_id, command.quoted_phone)
        if followup_id is None:
            result = "not_found"
        elif command.kind == "remove":
            removed = group_command_repository.cancel_queued_followup(db, seller_id, followup_id)
            result = "removed" if removed else "not_editable"
        else:
            assert command.days is not None
            changed = group_command_repository.change_deadline(db, seller_id, followup_id, command.days)
            result = "updated" if changed else "not_editable"

    repository.queue_receipt(db, event_id, seller_id, followup_id, command_result=result)
    notify_work(db)
