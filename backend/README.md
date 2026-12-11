# Backend

Serviço FastAPI responsável pela autorização, integração com o Evolution, processamento de eventos, regras de acompanhamento e registro de envios.

| Caminho | Responsabilidade |
| --- | --- |
| `app/` | API, casos de uso, persistência e adaptador do Evolution. |
| `migrations/` | Migrações versionadas do PostgreSQL. |
| `tests/` | Diretório previsto para testes das regras de negócio e fixtures sanitizadas. |

Em `FU-01`, `GET /health` e `HEAD /health` confirmam que o FastAPI responde pelo domínio público. Na rede privada, o Compose usa `GET /internal/health` para consultar o PostgreSQL com o usuário da aplicação. Essa rota retorna `503` se o banco estiver indisponível. Suba o serviço pelo [Docker Compose](../infra/README.md#executar-localmente) e consulte o [contrato das rotas de saúde](../docs/contratos.md#saúde-da-aplicação).

## Cadastro e conexão em FU-02

Os vendedores são cadastrados no painel. Para cadastrar pelo terminal privado do container `backend`, use:

```sh
python -m app.sellers create --name "Vendedor de teste"
```

O container aplica as migrações pendentes em ordem antes de iniciar o FastAPI. As migrações registradas em `schema_migrations` são preservadas nos backups do banco da aplicação. Confira o [contrato público de conexão](../docs/contratos.md#conexão-com-o-whatsapp).

## Administração de vendedores

Configure a mesma chave de serviço `FOLLOWUP_ADMIN_API_KEY` no Coolify e na Vercel como variável exclusiva do servidor. Use uma chave aleatória independente das demais credenciais, por exemplo gerada com `openssl rand -hex 32`.

Após o deploy aplicar as migrações, crie o primeiro administrador no terminal privado e interativo do container `backend`. O comando solicita a senha sem exibi-la. Use entre 15 e 128 caracteres.

```sh
python -m app.admin.bootstrap --email admin@example.invalid
```

Abra `/admin/login` no endereço do frontend. O painel salva o nome que o vendedor usará para entrar sem acentos. Se o nome já estiver em uso, cadastre um nome que diferencie a conta, como o nome completo. No menu da conta, use **Gerar senha** ou **Gerar nova senha**. A janela mostra apenas a senha de oito dígitos e o botão de cópia. Ao entrar em `/seller/login`, o vendedor ativo vê o QR Code automaticamente ou a confirmação de que já está conectado. Administradores adicionais são criados pelo mesmo comando privado. [Contrato administrativo](../docs/contratos.md#administração-de-vendedores).

A migração de vendedores antigos remove os acentos e os códigos de acesso gerados. Se houver nomes iguais entre contas ativas e desativadas, a conta mais antiga mantém o nome e as demais recebem números ao final, como `Joao 2`. O painel exibe os nomes atualizados. As senhas, os vínculos e o histórico são preservados.

## Grupos de gerenciamento

O processo FastAPI inicia o executor de grupos em segundo plano. O PostgreSQL guarda o trabalho do pareamento por QR Code, o vínculo do grupo e a aceitação da mensagem de boas-vindas. O comando privado `python -m app.management_groups --seller-id UUID_DO_VENDEDOR` permite executar o processamento manualmente para um vendedor. Consulte o [procedimento de homologação](../infra/README.md#provisionar-grupos-de-gerenciamento).
