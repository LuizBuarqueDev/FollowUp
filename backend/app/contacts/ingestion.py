from app.contacts.cards import Contact, GroupMessage, contacts_from_message, group_message
from app.core.database import APP_WORK_CHANNEL, connect
from app.followups.timing import followup_delay_minutes


def authorized_group(db, event: GroupMessage):
    owner = db.execute(
        """
        SELECT instance.id, seller.id FROM whatsapp_instances AS instance
        JOIN sellers AS seller ON seller.id = instance.seller_id
        JOIN management_groups AS group_link ON group_link.instance_id = instance.id
        WHERE instance.provider_instance_key = %s AND seller.phone_e164 = %s AND seller.status = 'active'
            AND NOT instance.contact_webhook_paused
            AND group_link.provider_group_id = %s AND group_link.archived_at IS NULL
        FOR UPDATE OF seller
        """,
        (event.instance_key, event.sender_phone, event.group_jid),
    ).fetchone()
    if owner is None:
        return None
    instance_id, seller_id = owner
    group = db.execute(
        """
        SELECT id FROM management_groups
        WHERE instance_id = %s AND provider_group_id = %s AND archived_at IS NULL
            AND welcome_message_id IS DISTINCT FROM %s
            AND NOT EXISTS (
                SELECT 1 FROM contact_receipts
                WHERE seller_id = %s AND provider_message_id = %s
            )
        """,
        (instance_id, event.group_jid, event.message_id, seller_id, event.message_id),
    ).fetchone()
    return (instance_id, seller_id, group[0]) if group else None


def ingest_group_contacts(payload: dict) -> None:
    event = group_message(payload)
    if event is None:
        return
    with connect() as db:
        scope = authorized_group(db, event)
        if scope is None:
            return
        contacts = contacts_from_message(event.data)
        if not contacts:
            return
        instance_id, seller_id, group_id = scope
        received = db.execute(
            """
            INSERT INTO processed_events (instance_id, seller_id, group_id, event_type, dedupe_key)
            VALUES (%s, %s, %s, 'forwarded_contact', %s)
            ON CONFLICT (instance_id, event_type, dedupe_key) DO NOTHING RETURNING id
            """,
            (instance_id, seller_id, group_id, event.message_id),
        ).fetchone()
        if received is None:
            return
        event_id = received[0]
        delay_minutes = followup_delay_minutes(db)
        register_contact(db, seller_id, event_id, contacts[0], delay_minutes)
        for position, contact in enumerate(contacts[1:], start=1):
            (item_event_id,) = db.execute(
                """
                INSERT INTO processed_events (instance_id, seller_id, group_id, event_type, dedupe_key)
                VALUES (%s, %s, %s, 'shared_contact_item', %s) RETURNING id
                """,
                (instance_id, seller_id, group_id, f"{event_id}:{position}"),
            ).fetchone()
            register_contact(db, seller_id, item_event_id, contact, delay_minutes)
        db.execute("SELECT pg_notify(%s, '')", (APP_WORK_CHANNEL,))


def register_contact(db, seller_id, event_id, contact: Contact, delay_minutes: int) -> None:
    customer = db.execute(
        """
        INSERT INTO customers (seller_id, name, phone_e164) VALUES (%s, %s, %s)
        ON CONFLICT (seller_id, phone_e164) DO NOTHING RETURNING id, created_at
        """,
        (seller_id, contact.name, contact.phone),
    ).fetchone()
    if customer:
        followup = db.execute(
            """
            INSERT INTO followups (seller_id, customer_id, due_at)
            VALUES (%s, %s, %s + %s * interval '1 minute') RETURNING id
            """,
            (seller_id, customer[0], customer[1], delay_minutes),
        ).fetchone()
    else:
        followup = db.execute(
            """
            SELECT followup.id FROM customers AS customer
            JOIN followups AS followup ON followup.customer_id = customer.id
            WHERE customer.seller_id = %s AND customer.phone_e164 = %s
            """,
            (seller_id, contact.phone),
        ).fetchone()
    if followup is None:
        raise RuntimeError("Missing contact follow-up data")

    db.execute(
        "INSERT INTO contact_receipts (event_id, seller_id, followup_id, new_customer) VALUES (%s, %s, %s, %s)",
        (event_id, seller_id, followup[0], customer is not None),
    )
