# Backend

Serviço FastAPI responsável pela autorização, integração com o Evolution, processamento de eventos, regras de acompanhamento e registro de envios.

| Caminho a criar na etapa correspondente | Responsabilidade |
| --- | --- |
| `app/` | API, casos de uso, persistência e adaptador do Evolution. |
| `migrations/` | Migrações versionadas do PostgreSQL. |
| `tests/` | Testes das regras de negócio e das integrações. Fixtures sanitizadas do provedor ficam em `tests/fixtures/evolution/`. |

Em `FU-01`, `GET /health` e `HEAD /health` confirmam que o FastAPI responde pelo domínio público. Na rede privada, o Compose usa `GET /internal/health` para consultar o PostgreSQL com o usuário da aplicação. Essa rota retorna `503` se o banco estiver indisponível. Suba o serviço pelo [Docker Compose](../infra/README.md#executar-localmente) e consulte o [contrato das rotas de saúde](../docs/contratos.md#saúde-da-aplicação).
