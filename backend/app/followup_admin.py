import argparse
import re
from pathlib import Path
from uuid import UUID

from app.database import connect


PHONE = re.compile(r"\+[1-9][0-9]{1,14}")


def admin_id(db, email: str) -> UUID:
    row = db.execute("SELECT id FROM admins WHERE email = %s AND enabled", (email.strip().lower(),)).fetchone()
    if row is None:
        raise ValueError("Administrador ativo não encontrado.")
    return row[0]


def customer_followup(db, seller_id: UUID, phone: str):
    row = db.execute(
        """
        SELECT c.id, f.id FROM customers c JOIN followups f ON f.customer_id = c.id AND f.seller_id = c.seller_id
        WHERE c.seller_id = %s AND c.phone_e164 = %s
        """,
        (seller_id, phone),
    ).fetchone()
    if row is None:
        raise ValueError("Contato desse vendedor ainda não cadastrado.")
    return row


def record_consent(db, seller_id: UUID, phone: str, action: str, source: str, evidence: str, actor_id: UUID) -> None:
    db.execute("SELECT id FROM sellers WHERE id = %s FOR UPDATE", (seller_id,))
    customer_id, followup_id = customer_followup(db, seller_id, phone)
    db.execute(
        "INSERT INTO customer_consents (seller_id, customer_id, action, source, evidence, admin_id) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (seller_id, customer_id, action, source, evidence, actor_id),
    )
    if action == 'granted':
        db.execute(
            "UPDATE followups SET state = 'pending', next_attempt_at = clock_timestamp() "
            "WHERE id = %s AND state = 'blocked' AND cancel_requested_at IS NULL",
            (followup_id,),
        )
    else:
        db.execute(
            """
            UPDATE followups SET cancel_requested_at = COALESCE(cancel_requested_at, clock_timestamp()),
                state = CASE WHEN state IN ('pending', 'blocked') THEN 'cancelled' ELSE state END
            WHERE id = %s AND state IN ('pending', 'blocked', 'processing', 'uncertain')
            """,
            (followup_id,),
        )


def reconcile(db, attempt_id: UUID, accepted: bool, evidence: str, actor_id: UUID) -> None:
    attempt = db.execute("SELECT seller_id, followup_id FROM message_logs WHERE id = %s", (attempt_id,)).fetchone()
    if attempt is None:
        raise ValueError("Tentativa não encontrada.")
    seller_id, followup_id = attempt
    db.execute("SELECT id FROM sellers WHERE id = %s FOR UPDATE", (seller_id,))
    followup = db.execute(
        "SELECT state, cancel_requested_at IS NOT NULL FROM followups WHERE id = %s FOR UPDATE", (followup_id,),
    ).fetchone()
    if followup[0] != 'uncertain':
        raise ValueError("O acompanhamento não está em revisão.")
    updated = db.execute(
        """
        UPDATE message_logs SET state = %s, reconciled_at = clock_timestamp(), reconciled_by = %s,
            reconciliation_evidence = %s WHERE id = %s AND state = 'uncertain'
        """,
        ('accepted' if accepted else 'rejected', actor_id, evidence, attempt_id),
    )
    if updated.rowcount != 1:
        raise ValueError("A tentativa não está em revisão.")
    followup_state = 'sent' if accepted else 'cancelled' if followup[1] else 'pending'
    db.execute(
        "UPDATE followups SET state = %s, next_attempt_at = clock_timestamp() WHERE id = %s",
        (followup_state, followup_id),
    )


def show_status(db, seller_id: UUID, phone: str) -> None:
    _, followup_id = customer_followup(db, seller_id, phone)
    state, due_at = db.execute(
        "SELECT state, due_at AT TIME ZONE 'America/Sao_Paulo' FROM followups WHERE id = %s", (followup_id,),
    ).fetchone()
    print(f"Estado: {state}. Vencimento: {due_at:%d/%m/%Y %H:%M:%S} (Brasília).")
    attempt = db.execute(
        "SELECT id, state, reason FROM message_logs WHERE followup_id = %s ORDER BY created_at DESC, id DESC LIMIT 1",
        (followup_id,),
    ).fetchone()
    if attempt:
        print(f"Última tentativa: {attempt[0]} ({attempt[1]}). Motivo: {attempt[2] or '-'}.")


def save_template(db, file: Path, actor_id: UUID) -> None:
    text = file.read_text(encoding="utf-8").strip()
    if not 1 <= len(text) <= 4096 or "\x00" in text:
        raise ValueError("Informe um modelo de texto com até 4096 caracteres.")
    (template_id,) = db.execute(
        "INSERT INTO message_templates (body, admin_id) VALUES (%s, %s) RETURNING id", (text, actor_id),
    ).fetchone()
    db.execute("UPDATE global_settings SET followup_template_id = %s WHERE singleton", (template_id,))


def main() -> None:
    parser = argparse.ArgumentParser(description="Administrar envios do FollowUp pelo terminal privado do backend")
    parser.add_argument("--admin-email", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    consent = commands.add_parser("consent")
    consent.add_argument("action", choices=("granted", "revoked"))
    consent.add_argument("--source", required=True)
    consent.add_argument("--evidence", required=True)
    status = commands.add_parser("status")
    for command in (consent, status):
        command.add_argument("--seller-id", type=UUID, required=True)
        command.add_argument("--phone", required=True)
    review = commands.add_parser("reconcile")
    review.add_argument("outcome", choices=("accepted", "not-accepted"))
    review.add_argument("--attempt-id", type=UUID, required=True)
    review.add_argument("--evidence", required=True)
    template = commands.add_parser("template")
    template.add_argument("--file", type=Path, required=True)
    args = parser.parse_args()
    if args.command in ("consent", "status") and not PHONE.fullmatch(args.phone):
        parser.error("Informe o telefone em formato internacional, começando com +.")
    if args.command in ("consent", "reconcile") and not 1 <= len(args.evidence.strip()) <= 250:
        parser.error("Informe uma referência de evidência de até 250 caracteres.")
    if args.command == "consent" and not 1 <= len(args.source.strip()) <= 100:
        parser.error("Informe a origem do consentimento em até 100 caracteres.")
    try:
        with connect() as db:
            actor_id = admin_id(db, args.admin_email)
            match args.command:
                case "consent":
                    record_consent(db, args.seller_id, args.phone, args.action, args.source.strip(), args.evidence.strip(), actor_id)
                case "reconcile":
                    reconcile(db, args.attempt_id, args.outcome == "accepted", args.evidence.strip(), actor_id)
                case "status":
                    show_status(db, args.seller_id, args.phone)
                case "template":
                    save_template(db, args.file, actor_id)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    if args.command != "status":
        print("Alteração registrada.")


if __name__ == "__main__":
    main()
