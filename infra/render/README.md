# FollowUp no Render gratuito

O [Blueprint](../../render.yaml) cria um serviço web e um Key Value gratuitos em Ohio. O serviço web executa Nginx, FastAPI e Evolution na mesma instância. Um projeto Supabase Free fornece o PostgreSQL. A Vercel serve o frontend.

```mermaid
flowchart LR
    Web[Vercel] -->|HTTPS| Nginx
    subgraph Render[Render]
        subgraph Servico[Serviço web Free]
            Nginx --> API[FastAPI]
            API --> Evolution[Evolution]
            Evolution -->|Webhook local| API
        end
        API --> Cache[(Key Value)]
        Evolution --> Cache
    end
    API -->|PostgreSQL com TLS| PG[(Supabase)]
    Evolution -->|PostgreSQL com TLS| PG
    Evolution <-->|Sessão WhatsApp| WhatsApp
```

O Nginx recebe tráfego público na porta `10000` e expõe as rotas de saúde, conexão e painel. O FastAPI e o Evolution escutam no loopback. O Key Value do Render guarda o cache temporário. Para iniciar com um projeto Supabase, o FastAPI usa o esquema `public` e o Evolution usa `evolution_api`, ambos no banco `postgres`. Os dois serviços compartilham a credencial do projeto nesse perfil. [Rede privada do Render](https://render.com/docs/private-network)

## Preparar o Supabase

1. Abra o projeto, acesse **Integrations → Data API** e desligue **Enable Data API**. O frontend usa o FastAPI e os processos do backend acessam o banco pela conexão PostgreSQL. [Configuração da Data API](https://supabase.com/docs/guides/api/securing-your-api#disable-the-data-api)
2. No botão **Connect**, escolha **Session pooler**. Copie a URI na porta `5432`, com host terminado em `.pooler.supabase.com`. Substitua `[YOUR-PASSWORD]` pela senha **do banco**. Se ela tiver caracteres reservados em URLs, codifique-os na senha da URI. Acrescente `?sslmode=require` ou use `&sslmode=require` quando a URI já tiver parâmetros. [Conexão do Render com Supabase](https://render.com/articles/how-to-connect-a-render-service-to-supabase-postgres)

O pooler em modo sessão mantém a conexão para `LISTEN` e para os bloqueios do PostgreSQL. O FastAPI configura seus timeouts na sessão aberta. [Modo sessão no Supabase](https://supabase.com/kb/troubleshooting/supavisor-and-connection-terminology-explained-9pr_ZO)

Use o banco principal do Supabase, que aparece como `main · Production` no painel. A branch `render` é selecionada no Render, que aplica as migrações durante a inicialização. A integração **GitHub → Deploy to production** do Supabase pode ficar desativada. [Integração GitHub do Supabase](https://supabase.com/docs/guides/deployment/branching/github-integration)

## Implantar

1. Depois de publicar a branch `render`, abra **New → Blueprint** no Render, selecione essa branch e revise os dois recursos com plano `free`.
2. Preencha os segredos no Render. Se o serviço já existir, edite os valores em **Environment** e sincronize o Blueprint da branch `render`. [Segredos em Blueprints](https://render.com/docs/blueprint-spec#prompting-for-secret-values)

   | Variável | Valor |
   | --- | --- |
   | `FOLLOWUP_DATABASE_URL` | URI TLS do Session pooler do Supabase. |
   | `FOLLOWUP_FRONTEND_ORIGIN` | Origem HTTPS da Vercel, sem caminho. |
   | `FOLLOWUP_ADMIN_API_KEY` | Mesma chave privada de servidor que a Vercel usa. Para uma chave nova, use `uv run --python 3.13 python -c "import secrets; print(secrets.token_hex(32))"`. |

3. Confirme `GET /health` e `HEAD /health` no endereço `onrender.com`. A inicialização aplica as migrações dos dois esquemas. A Vercel usa essa origem em `NEXT_PUBLIC_API_BASE_URL` e, se estiver definida, em `FOLLOWUP_API_BASE_URL`. Atualize as variáveis e faça o redeploy do frontend.
4. Para começar com dados novos, crie o primeiro administrador e entre no painel. Cadastre um vendedor de teste e confira QR Code, grupo, `ls` e um envio após o prazo. Ao usar o mesmo número de outro ambiente, mantenha um único Evolution ativo com essa sessão.

O Blueprint gera `EVOLUTION_API_KEY` e configura o endereço do cache. A URI do banco contém a senha e fica nas variáveis privadas do Render.

Para testar um envio em dois minutos, adicione `FOLLOWUP_TEST_FOLLOWUP_MINUTES=2` em **Environment** antes da primeira inicialização. O backend importa esse valor ao criar as configurações do banco.

### Diagnosticar falhas de migração

Os logs do Render indicam a etapa em execução. Se a migração do Evolution falhar, procure `Migração do Evolution falhou` e o código do Prisma. Confira a senha do banco para `P1000`, o estado do projeto e o endereço do Session pooler para `P1001` e os caracteres reservados na URI para `P1013`. A saída bruta do Prisma fica fora do log. [Referência de erros do Prisma](https://www.prisma.io/docs/orm/reference/error-reference)

## Criar o primeiro administrador no Windows

Depois de confirmar a saúde da API, execute na raiz do repositório. O comando pede a URI do banco e solicita a senha do administrador em seguida. Troque o e-mail do exemplo pelo seu.

```powershell
Push-Location backend
try {
    $connection = Read-Host "URI do Session pooler com TLS" -AsSecureString
    $env:FOLLOWUP_DATABASE_URL = [System.Net.NetworkCredential]::new('', $connection).Password
    uv run --python 3.13 --with-requirements requirements.txt python -m app.admin.bootstrap --email admin@example.invalid
} finally {
    Remove-Item Env:FOLLOWUP_DATABASE_URL -ErrorAction SilentlyContinue
    Pop-Location
}
```

## Dados e recuperação

Uma instalação nova começa com prazo padrão de 14 dias. Para preservar dados do Coolify, use o [backup da instalação antiga](../README.md#backup-e-restauração) e teste a restauração dos esquemas `public` e `evolution_api` em ambiente separado. Pause o executor antigo antes do backup final, confira as datas de vencimento e valide a sessão no destino antes de apontar a Vercel. Se precisar refazer o pareamento, use o mesmo número e confira a fila.

Para separar os componentes em dois projetos, adicione `EVOLUTION_DATABASE_URL` em **Environment** no Render com a URI TLS do Session pooler do segundo projeto. Configure essa separação antes da primeira conexão ou migre o esquema `evolution_api` em uma parada programada.

## Limites do perfil gratuito

- O serviço web tem **512 MB e 0,1 CPU** para os três processos. A capacidade com vendedores reais precisa ser medida no Render.
- O Render consulta `/health` a cada poucos segundos. O Nginx reutiliza por até um minuto a resposta bem-sucedida do FastAPI, reduzindo consultas ao PostgreSQL e entradas repetidas no log. Uma falha do banco pode levar até esse intervalo para aparecer na rota pública. [Checagens de saúde do Render](https://render.com/docs/health-checks)
- O Render suspende o serviço após **15 minutos sem tráfego de entrada**. Um monitor externo pode consultar `GET /health` em intervalos menores durante a janela de uso. Sem execução, o próximo ciclo só processa vencidos após a retomada e a confirmação da sessão. O limite de **750 horas por workspace** é compartilhado.
- O Supabase Free oferece **500 MB por projeto** e pode pausar projetos com uma semana de baixa atividade. Exporte dados que você precise preservar. O filesystem do serviço web e o Key Value Free são temporários. Teste a recuperação da sessão depois de uma suspensão ou redeploy. [Limites do Supabase](https://supabase.com/kb/faqs/platform/database-only-cost) · [Backups no Supabase](https://supabase.com/docs/guides/platform/backups)

[Limites do Render gratuito](https://render.com/docs/free) · [Planos e recursos de computação](https://render.com/docs/compute-plans)
