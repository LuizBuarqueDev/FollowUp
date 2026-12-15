from app.contacts import repository
from app.contacts.cards import contacts_from_message, group_message
from app.core.database import connect, notify_work
from app.followups.timing import followup_delay_minutes


def ingest_group_contacts(payload: dict) -> None:
    event = group_message(payload)
    if event is None:
        return
    with connect() as db:
        scope = repository.lock_authorized_group(db, event)
        if scope is None:
            return
        contacts = contacts_from_message(event.data)
        if not contacts:
            return
        _, seller_id, _ = scope
        event_id = repository.register_message(db, scope, event.message_id)
        if event_id is None:
            return
        delay_minutes = followup_delay_minutes(db)
        repository.register_contact(db, seller_id, event_id, contacts[0], delay_minutes)
        for position, contact in enumerate(contacts[1:], start=1):
            item_event_id = repository.register_message_item(db, scope, f"{event_id}:{position}")
            repository.register_contact(db, seller_id, item_event_id, contact, delay_minutes)
        notify_work(db)
