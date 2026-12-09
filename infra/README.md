# Infraestrutura

O [Compose de implantação](compose.yaml) sobe FastAPI, PostgreSQL, n8n, Evolution API, Redis e Nginx. O PostgreSQL tem um banco e um usuário por serviço. O Redis sustenta o cache do Evolution em rede dedicada, e a página do vendedor fica na Vercel. O conector do Cloudflare Tunnel tem um Compose separado e pode ser configurado depois que os serviços privados estiverem saudáveis. A [especificação de infraestrutura](../docs/specs/01-infraestrutura.md) reúne os critérios de aceite.

## Executar localmente

No diretório `infra`, copie `.env.example` para `.env`. Preencha as quatro senhas de banco, `EVOLUTION_API_KEY` e `N8N_ENCRYPTION_KEY` com valores independentes. `openssl rand -hex 32` gera um valor compatível com cada campo. Guarde a chave de criptografia do n8n com o conjunto de segredos restauráveis. Ela vincula as credenciais armazenadas no banco à instalação.

```sh
docker compose -p followup-local -f compose.yaml -f compose.local.yaml config --quiet
docker compose -p followup-local -f compose.yaml -f compose.local.yaml up --build -d --wait
docker compose -p followup-local -f compose.yaml -f compose.local.yaml ps
```

A sobreposição local publica somente o Nginx em `127.0.0.1:8080`. Nesta etapa, `/v1/connection` é encaminhado e o FastAPI responde `404` até `FU-02`. As demais rotas retornam `404` no próprio Nginx. Um método fora de `GET`, `POST` e `OPTIONS` em `/v1/connection` retorna `405`.

## Implantar na VM com Coolify

1. Registre a versão do Coolify, a arquitetura, os recursos disponíveis e o disco livre, incluindo folga para os volumes e backups. Meça CPU e memória com `docker stats --no-stream` e o espaço com `df -h` no host de destino.
2. Crie uma aplicação **Docker Compose** a partir deste repositório. Configure `/infra` em **Base Directory** e `/compose.yaml` em **Docker Compose Location**. Confira o Compose processado, inclusive os contextos de build, a montagem dos volumes e os limites de memória. [Docker Compose no Coolify](https://coolify.io/docs/applications/builds/docker-compose).
3. Configure as variáveis de `.env.example` no Coolify e deixe os domínios públicos da aplicação vazios. Faça o deploy e verifique a saúde dos seis serviços.
4. Verifique os volumes após um redeploy e após o reinício da VM durante a homologação. Preserve os volumes ao recriar os containers. O PostgreSQL cria os usuários e bancos na primeira inicialização. Em uma falha durante essa primeira inicialização, corrija a causa e execute `/docker-entrypoint-initdb.d/10-followup.sh` no terminal privado do serviço `postgres` para completar o provisionamento. A rotação de uma senha existente requer atualizar o papel no PostgreSQL e sincronizar a variável correspondente.

## Conectar o Cloudflare Tunnel

1. Após o deploy da stack, identifique na VM o nome Docker da rede `edge` do FollowUp. `docker network ls --filter label=com.docker.compose.network=edge` lista redes Compose com esse nome lógico. Se houver mais de uma, confira a rede ligada ao container `ingress` do FollowUp.
2. Para usar o [Compose do conector](compose.tunnel.yaml) em uma aplicação separada no mesmo Coolify, configure `/infra` em **Base Directory** e `/compose.tunnel.yaml` em **Docker Compose Location**. Preencha `CLOUDFLARE_TUNNEL_TOKEN` com o token do túnel e `FOLLOWUP_TUNNEL_NETWORK` com o nome Docker encontrado. Se já tiver um conector, basta dar a ele acesso a essa rede e manter sua saída para a internet.
3. No Cloudflare, configure o hostname público da API com origem `http://followup-ingress:8080`. Depois de confirmar a conexão do túnel, verifique pelo hostname público que as rotas internas retornam `404` e que `PUT /v1/connection` retorna `405`. Valide a conexão completa com a Vercel quando `FU-02` estiver disponível. [Rotas públicas do Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/concepts/routing/).

## Backup e restauração

No Coolify, crie uma tarefa em **Scheduled Tasks** para o container `postgres` com o comando `/usr/local/bin/followup-backup` e a frequência `0 3 * * *`. O horário usa o fuso configurado no servidor de implantação. Execute a primeira tarefa manualmente e confira o caminho retornado. O tempo limite deve comportar os três dumps. [Tarefas agendadas no Coolify](https://coolify.io/docs/core/automation/scheduled-tasks/create-a-task).

Para rodar o mesmo backup localmente, use `docker compose -p followup-local -f compose.yaml -f compose.local.yaml exec -T postgres followup-backup`. A rotina grava os três bancos em formato customizado no volume `postgres_backups`. Cada lote finalizado inclui `SHA256SUMS`. Cópias interrompidas podem deixar um diretório `.partial.*`. Copie os lotes finalizados para armazenamento privado fora da VM e defina a retenção conforme o espaço e o período de recuperação necessários.

Use um projeto Docker Compose separado para ensaiar a recuperação. O exemplo abaixo parte de um lote copiado do serviço de origem e roda no diretório `infra` em um shell compatível com `sh`. Substitua `backup-dir` pelo diretório local do lote e use um nome de projeto que ainda esteja livre.

```sh
docker compose -p followup-restore -f compose.yaml up --build -d --wait postgres
docker compose -p followup-restore -f compose.yaml cp ./backup-dir postgres:/tmp/followup-restore
docker compose -p followup-restore -f compose.yaml exec -T postgres sh -ec '
  cd /tmp/followup-restore
  sha256sum -c SHA256SUMS
  for database in followup n8n evolution; do
    pg_restore --exit-on-error --single-transaction --username=followup_admin \
      --dbname="$database" "$database.dump"
  done
'
```

Confira os registros esperados em cada banco restaurado. Para recuperar também sessões e workflows, faça cópias consistentes dos volumes `evolution_instances` e `n8n_data` com os respectivos serviços parados, preserve suas permissões e restaure-os junto com os dumps correspondentes. Recupere a mesma `N8N_ENCRYPTION_KEY` antes de iniciar o n8n. Redis é cache descartável.
