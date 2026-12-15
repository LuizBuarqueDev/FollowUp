import argparse

from app.admin.repository import active_admin_id
from app.core.database import connect
from app.sellers.service import create_seller


def main() -> None:
    parser = argparse.ArgumentParser(description="Gerenciar vendedores pelo terminal privado")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("--name", required=True)
    create.add_argument("--admin-email")
    args = parser.parse_args()

    creator_id = None
    if args.admin_email is not None:
        with connect() as db:
            creator_id = active_admin_id(db, args.admin_email)
        if creator_id is None:
            parser.error("Administrador ativo não encontrado.")

    try:
        print(create_seller(args.name, created_by_admin_id=creator_id))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
