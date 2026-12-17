import os
import re
import signal
import subprocess
import sys
from time import monotonic, sleep
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import urlopen

import psycopg


EVOLUTION_ROOT = "/evolution"
CALLBACK_URL = "http://127.0.0.1:8000/internal/v1/webhooks/evolution"
EVOLUTION_URL = "http://127.0.0.1:8080"

PRISMA_MIGRATION_HINTS = {
    "P1000": "Confira o usuário e a senha do PostgreSQL na URI do Render.",
    "P1001": "Confira se o projeto está ativo e se o host e a porta do Session pooler estão corretos.",
    "P1002": "O PostgreSQL foi alcançado, mas a operação excedeu o tempo limite.",
    "P1003": "Confira o nome do banco na URI do Render.",
    "P1010": "Confira as permissões do usuário no banco e no esquema evolution_api.",
    "P1011": "Confira a configuração TLS da conexão PostgreSQL.",
    "P1013": "Confira a URI PostgreSQL e a codificação dos caracteres reservados na senha.",
    "P3005": "O esquema evolution_api já contém objetos sem histórico de migração reconhecido.",
    "P3009": "Existe uma migração anterior do Evolution marcada como falha.",
    "P3018": "O PostgreSQL rejeitou uma migração do Evolution.",
}


def evolution_database_url() -> str:
    url = os.getenv("EVOLUTION_DATABASE_URL") or os.environ["FOLLOWUP_DATABASE_URL"]
    parts = urlsplit(url)
    parameters = dict(parse_qsl(parts.query, keep_blank_values=True))
    parameters.update(schema="evolution_api", connection_limit="4")
    return parts._replace(query=urlencode(parameters)).geturl()


def cache_url(database: int) -> str:
    return urlsplit(os.environ["RENDER_KEY_VALUE_URL"])._replace(path=f"/{database}").geturl()


def evolution_environment() -> dict[str, str]:
    return dict(
        os.environ,
        AUTHENTICATION_API_KEY=os.environ["EVOLUTION_API_KEY"],
        AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES="false",
        SERVER_PORT="8080",
        SERVER_URL=EVOLUTION_URL,
        FOLLOWUP_EVOLUTION_WEBHOOK_URL=CALLBACK_URL,
        FOLLOWUP_EVOLUTION_SCOPE_TIMEOUT_MS="8000",
        DATABASE_PROVIDER="postgresql",
        DATABASE_CONNECTION_URI=evolution_database_url(),
        DATABASE_CONNECTION_CLIENT_NAME="followup_evolution",
        DATABASE_SAVE_DATA_INSTANCE="true",
        DATABASE_SAVE_DATA_NEW_MESSAGE="false",
        DATABASE_SAVE_MESSAGE_UPDATE="false",
        DATABASE_SAVE_DATA_CONTACTS="false",
        DATABASE_SAVE_DATA_CHATS="false",
        DATABASE_SAVE_DATA_LABELS="false",
        DATABASE_SAVE_DATA_HISTORIC="false",
        DATABASE_SAVE_IS_ON_WHATSAPP="false",
        CACHE_REDIS_ENABLED="true",
        CACHE_REDIS_URI=cache_url(0),
        CACHE_REDIS_PREFIX_KEY="followup",
        CACHE_REDIS_SAVE_INSTANCES="false",
        CACHE_LOCAL_ENABLED="false",
        WEBHOOK_GLOBAL_ENABLED="false",
        CHATWOOT_ENABLED="false",
        OPENAI_ENABLED="false",
        S3_ENABLED="false",
        TYPEBOT_ENABLED="false",
        DIFY_ENABLED="false",
        EVOAI_ENABLED="false",
        LOG_LEVEL="ERROR",
        TELEMETRY="false",
        NODE_OPTIONS="--max-old-space-size=240",
    )


def migrate_evolution(environment: dict[str, str]) -> None:
    print("Aplicando migrações do Evolution")
    result = subprocess.run(
        ["node", "node_modules/prisma/build/index.js", "migrate", "deploy", "--schema", "prisma/postgresql-schema.prisma"],
        cwd=EVOLUTION_ROOT, env=environment,
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        encoding="utf-8", errors="replace",
    )
    if result.returncode == 0:
        return

    # Prisma can include connection details and SQL in its error output.
    match = re.search(r"^Error:\s+(P[0-9]{4})\b", result.stderr, re.MULTILINE)
    if not match:
        raise RuntimeError(f"Migração do Evolution falhou (saída {result.returncode}, sem código Prisma).")

    code = match.group(1)
    hint = PRISMA_MIGRATION_HINTS.get(code, "Consulte a referência de erros do Prisma.")
    if code == "P1002" and "advisory lock" in result.stderr.lower():
        hint = "O Prisma excedeu o prazo para obter o bloqueio de migração. Confira se há outra migração em execução."
    raise RuntimeError(f"Migração do Evolution falhou ({code}). {hint}")


def check_processes(processes: dict[str, subprocess.Popen]) -> None:
    for name, process in processes.items():
        if (status := process.poll()) is not None:
            raise RuntimeError(f"{name} encerrou com código {status}")


def wait_http(url: str, processes: dict[str, subprocess.Popen]) -> None:
    deadline = monotonic() + 300
    while monotonic() < deadline:
        check_processes(processes)
        try:
            with urlopen(url, timeout=5):
                return
        except OSError:
            sleep(2)
    raise RuntimeError("Serviço interno não iniciou no prazo esperado")


def shutdown(signum, frame) -> None:
    raise SystemExit(0)


def main() -> None:
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    processes = {}
    try:
        evolution_env = evolution_environment()
        backend_env = dict(
            os.environ,
            FOLLOWUP_EVOLUTION_URL=EVOLUTION_URL,
            FOLLOWUP_EVOLUTION_WEBHOOK_URL=CALLBACK_URL,
            FOLLOWUP_REDIS_URL=cache_url(1),
        )
        migrate_evolution(evolution_env)
        print("Aplicando migrações do FollowUp")
        subprocess.run([sys.executable, "-m", "app.migrate"], env=backend_env, check=True)
        processes["FastAPI"] = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            env=backend_env,
        )
        wait_http("http://127.0.0.1:8000/internal/health", processes)
        processes["Evolution"] = subprocess.Popen(
            ["node", "dist/main"], cwd=EVOLUTION_ROOT, env=evolution_env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        wait_http(EVOLUTION_URL, processes)
        processes["Nginx"] = subprocess.Popen(["nginx", "-g", "daemon off;"])
        print("FollowUp pronto na porta 10000")
        while True:
            check_processes(processes)
            sleep(1)
    except (KeyError, OSError, psycopg.Error, RuntimeError, subprocess.CalledProcessError) as error:
        if isinstance(error, RuntimeError):
            print(error, file=sys.stderr)
        else:
            print(f"Falha no deploy do FollowUp ({type(error).__name__})", file=sys.stderr)
        raise SystemExit(1) from None
    finally:
        for process in reversed(list(processes.values())):
            if process.poll() is None:
                process.terminate()
        for process in processes.values():
            try:
                process.wait(timeout=12)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    main()
