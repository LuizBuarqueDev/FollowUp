# Backend

Serviço FastAPI responsável pela autorização, integração com o Evolution, processamento de eventos, regras de acompanhamento e registro de envios.

| Caminho a criar na etapa correspondente | Responsabilidade |
| --- | --- |
| `app/` | API, casos de uso, persistência e adaptador do Evolution. |
| `migrations/` | Migrações versionadas do PostgreSQL. |
| `tests/` | Testes das regras de negócio e das integrações. Fixtures sanitizadas do provedor ficam em `tests/fixtures/evolution/`. |

Em `FU-01`, o backend oferece `GET /internal/health` na rede privada. Ele consulta o PostgreSQL com o mesmo usuário da aplicação e retorna `503` se o banco estiver indisponível. Suba o serviço pelo [Docker Compose](../infra/README.md#executar-localmente). Os casos de uso começam em `FU-02`. Consulte o [modelo de dados](../docs/modelo-de-dados.md) e os [contratos](../docs/contratos.md).
