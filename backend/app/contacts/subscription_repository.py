from uuid import UUID

from psycopg import Connection


def lock_target(db: Connection, seller_id: UUID) -> tuple[str, str, str, str | None, str | None, bool, bool] | None:
    return db.execute(
        """
        SELECT instance.provider_instance_key, seller.status, instance.connection_status,
            seller.phone_e164, group_link.provider_group_id, instance.contact_webhook_paused,
            instance.contact_webhook_token_hash IS NOT NULL
        FROM whatsapp_instances AS instance
        JOIN sellers AS seller ON seller.id = instance.seller_id
        LEFT JOIN management_groups AS group_link ON group_link.instance_id = instance.id
            AND group_link.archived_at IS NULL
        WHERE seller.id = %s
        FOR UPDATE OF seller
        """,
        (seller_id,),
    ).fetchone()


def mark_configured(db: Connection, seller_id: UUID, token_hash: bytes | None, *, paused: bool) -> None:
    db.execute(
        """
        UPDATE whatsapp_instances SET contact_webhook_token_hash = %s,
            contact_webhook_configured_at = clock_timestamp(), contact_webhook_next_attempt_at = now(),
            contact_webhook_paused = %s
        WHERE seller_id = %s
        """,
        (token_hash, paused, seller_id),
    )


def due_subscriptions(db: Connection, token_hash: bytes, limit: int) -> list[UUID]:
    rows = db.execute(
        """
        SELECT instance.seller_id
        FROM whatsapp_instances AS instance
        JOIN sellers AS seller ON seller.id = instance.seller_id
        LEFT JOIN management_groups AS group_link ON group_link.instance_id = instance.id
            AND group_link.archived_at IS NULL
        WHERE NOT instance.contact_webhook_paused AND instance.contact_webhook_next_attempt_at <= now()
            AND (
                (seller.status = 'active' AND seller.phone_e164 IS NOT NULL
                    AND instance.connection_status = 'connected' AND group_link.provider_group_id IS NOT NULL
                    AND (instance.contact_webhook_token_hash IS DISTINCT FROM %s
                        OR instance.qr_paired_at > instance.contact_webhook_configured_at))
                OR (seller.status <> 'active' AND instance.contact_webhook_token_hash IS NOT NULL)
            )
        ORDER BY instance.contact_webhook_next_attempt_at, instance.seller_id LIMIT %s
        """,
        (token_hash, limit),
    ).fetchall()
    return [seller_id for (seller_id,) in rows]


def defer_subscription(db: Connection, seller_id: UUID) -> None:
    db.execute(
        "UPDATE whatsapp_instances SET contact_webhook_next_attempt_at = now() + interval '1 minute' "
        "WHERE seller_id = %s",
        (seller_id,),
    )
