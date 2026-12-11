# Backend

Serviço FastAPI responsável pela autorização, integração com o Evolution, processamento de eventos, regras de acompanhamento e registro de envios.

| Caminho | Responsabilidade |
| --- | --- |
| `app/` | API, casos de uso, persistência e adaptador do Evolution. |
| `migrations/` | Migrações versionadas do PostgreSQL. |
| `tests/` | Diretório previsto para testes das regras de negócio e fixtures sanitizadas. |

Em `FU-01`, `GET /health` e `HEAD /health` confirmam que o FastAPI responde pelo domínio público. Na rede privada, o Compose usa `GET /internal/health` para consultar o PostgreSQL com o usuário da aplicação. Essa rota retorna `503` se o banco estiver indisponível. Suba o serviço pelo [Docker Compose](../infra/README.md#executar-localmente) e consulte o [contrato das rotas de saúde](../docs/contratos.md#saúde-da-aplicação).

## Cadastro e conexão em FU-02

Configure `FOLLOWUP_FRONTEND_ORIGIN` no backend com a origem do frontend, por exemplo `https://followup-exemplo.vercel.app`. A mesma origem determina os links emitidos e a permissão de CORS. A configuração local usa `http://localhost:3000`.

No terminal privado do container `backend`, cadastre um vendedor e emita um link para o ID retornado.

```sh
python -m app.sellers create --name "Vendedor de teste"
python -m app.sellers issue-link <ID_DO_VENDEDOR> --ttl-minutes 30
```

O link é exibido no terminal para envio privado ao destinatário. A emissão de um novo link revoga os anteriores ainda válidos daquele vendedor. A aplicação guarda o hash e a validade da credencial no PostgreSQL.

O container aplica as migrações pendentes em ordem antes de iniciar o FastAPI. As migrações registradas em `schema_migrations` são preservadas nos backups do banco da aplicação. Confira o [contrato público de conexão](../docs/contratos.md#conexão-com-o-whatsapp).

## Administração de vendedores

Configure a mesma chave de serviço `FOLLOWUP_ADMIN_API_KEY` no Coolify e na Vercel como variável exclusiva do servidor. Use uma chave aleatória independente das demais credenciais, por exemplo gerada com `openssl rand -hex 32`.

Após o deploy aplicar as migrações, crie o primeiro administrador no terminal privado e interativo do container `backend`. O comando solicita a senha sem exibi-la. Use entre 15 e 128 caracteres.

```sh
python -m app.admin.bootstrap --email admin@example.invalid
```

Abra `/admin/login` no endereço do frontend. Cada vendedor, inclusive um cadastro anterior, recebe um usuário único. No menu da conta, use **Gerar senha** para criar o acesso ou **Gerar nova senha** para substituí-lo. O painel exibe a senha apenas na emissão. O vendedor ativo usa `/seller/login` para entrar e gerar o próprio link. Administradores adicionais são criados pelo mesmo comando privado. [Contrato administrativo](../docs/contratos.md#administração-de-vendedores).
