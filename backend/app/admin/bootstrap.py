import argparse
from getpass import getpass

from psycopg.errors import UniqueViolation

from app.admin.auth import create_admin


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a FollowUp administrator")
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    password = getpass("Senha do administrador: ")
    if password != getpass("Repita a senha: "):
        parser.error("As senhas precisam coincidir")
    try:
        create_admin(args.email, password)
    except UniqueViolation:
        parser.error("Já existe um administrador com esse e-mail")
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
