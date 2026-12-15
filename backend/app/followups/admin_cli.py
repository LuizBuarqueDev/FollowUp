import argparse
import re
from pathlib import Path
from uuid import UUID

from app.core.database import connect
from app.followups.administration import admin_id, read_status, reconcile, record_consent, save_template


PHONE = re.compile(r"\+[1-9][0-9]{1,14}")


def show_status(db, seller_id: UUID, phone: str) -> None:
    (state, due_at), attempt = read_status(db, seller_id, phone)
    print(f"Estado: {state}. Vencimento: {due_at:%d/%m/%Y %H:%M:%S} (Brasília).")
    if attempt:
        print(f"Última tentativa: {attempt[0]} ({attempt[1]}). Motivo: {attempt[2] or '-'}.")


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
