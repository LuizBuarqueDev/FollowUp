# Infraestrutura

O [Compose de implantação](compose.yaml) sobe FastAPI, PostgreSQL, Evolution API, Redis e Nginx. O FastAPI e o Evolution têm bancos e usuários separados. O Redis sustenta o cache do Evolution em rede dedicada, e a página do vendedor fica na Vercel. A API usa um hostname DuckDNS que chega ao Coolify pela VPS Oracle e pelo WireGuard. A [especificação de infraestrutura](../docs/specs/01-infraestrutura.md) reúne os critérios de aceite.

## Executar localmente

No diretório `infra`, copie `.env.example` para `.env`. Preencha as três senhas de banco e `EVOLUTION_API_KEY` com valores independentes. `openssl rand -hex 32` gera um valor compatível com cada campo.

```sh
docker compose -p followup-local -f compose.yaml -f compose.local.yaml config --quiet
docker compose -p followup-local -f compose.yaml -f compose.local.yaml up --build -d --wait
docker compose -p followup-local -f compose.yaml -f compose.local.yaml ps
```

A sobreposição local publica somente o Nginx em `127.0.0.1:8080`. `GET /health` retorna `200` quando o FastAPI está respondendo. As rotas de conta exigem a chave de serviço do Next.js e a sessão nas operações protegidas. O endpoint legado `/v1/connection` atende os links antigos com a origem local `http://localhost:3000` por padrão. Caminhos fora da lista pública retornam `404` no Nginx.

## Implantar na VM com Coolify

1. Registre a versão do Coolify, a arquitetura, os recursos disponíveis e o disco livre, incluindo folga para os volumes e backups. Meça CPU e memória com `docker stats --no-stream` e o espaço com `df -h` no host de destino.
2. Crie uma aplicação **Docker Compose** a partir deste repositório. Configure `/infra` em **Base Directory** e `/compose.yaml` em **Docker Compose Location**. Confira o Compose processado, inclusive os contextos de build, a montagem dos volumes e os limites de memória. [Docker Compose no Coolify](https://coolify.io/docs/applications/builds/docker-compose).
3. Configure as variáveis de `.env.example` no Coolify. Em `FOLLOWUP_FRONTEND_ORIGIN`, informe a origem HTTPS do frontend na Vercel. Para habilitar o painel, configure a mesma `FOLLOWUP_ADMIN_API_KEY` no Coolify e como variável de servidor na Vercel. Faça o deploy e verifique a saúde dos cinco serviços antes de associar o domínio público ao serviço `ingress`.
4. Verifique os volumes após um redeploy e após o reinício da VM durante a homologação. Preserve os volumes ao recriar os containers. O PostgreSQL cria os usuários e bancos na primeira inicialização. Em uma falha durante essa primeira inicialização, corrija a causa e execute `/docker-entrypoint-initdb.d/10-followup.sh` no terminal privado do serviço `postgres` para completar o provisionamento. A rotação de uma senha existente requer atualizar o papel no PostgreSQL e sincronizar a variável correspondente.

## Publicar a API com DuckDNS, Oracle e WireGuard

1. Aponte o subdomínio DuckDNS da API para o IPv4 público da VPS Oracle. Se automatizar a atualização do endereço, configure-a para informar o IPv4 da VPS. [Especificação do DuckDNS](https://www.duckdns.org/spec.jsp).
2. Reutilize o encaminhamento web da VPS para o proxy do Coolify no servidor local via WireGuard. Confira se as regras da Oracle e do firewall permitem as portas web do encaminhamento. Mantenha o painel, o banco e as portas dos containers no acesso privado. [Rede e segurança na Oracle Cloud](https://docs.oracle.com/en-us/iaas/Content/Network/Concepts/waystosecure.htm).
3. Em **Domains**, associe o subdomínio ao serviço `ingress` e selecione a porta interna `8080`, com o caminho vazio. Se a VPS repassa o tráfego TCP das portas `80` e `443` ao Coolify, configure o domínio com HTTPS no Coolify para que seu proxy emita o certificado. Se a VPS já termina o HTTPS e repassa HTTP pelo WireGuard, configure a rota correspondente como HTTP no Coolify, preserve o cabeçalho `Host` no proxy da VPS e evite redirecionar o trecho interno novamente para HTTPS. [Domínios e HTTPS no Coolify](https://coolify.io/docs/core/networking/domains#route-to-a-port-or-path).
4. Aplique a rota e teste de uma rede externa. O nome deve resolver para o IPv4 público da VPS, e o certificado deve ser válido para o hostname DuckDNS. Use a URL pública em HTTPS na Vercel e valide o fluxo completo quando `FU-02` estiver disponível.

Substitua `followup-exemplo.duckdns.org` pelo hostname cadastrado ao rodar os testes.

```sh
dig +short A followup-exemplo.duckdns.org
curl -i https://followup-exemplo.duckdns.org/health
curl -i -X PUT https://followup-exemplo.duckdns.org/v1/connection
curl -i https://followup-exemplo.duckdns.org/internal/health
```

O teste espera `200` com `{"status":"ok"}` em `/health`, `405` para o `PUT` e `404` na rota de saúde interna.

## Provisionar grupos de gerenciamento

No piloto de `FU-04`, mantenha o webhook global desligado e deixe as instâncias de teste sem webhook de mensagens. O backend usa as consultas de conexão para provisionar o grupo. O Compose desativa a persistência de mensagens no Evolution, e as instâncias novas são criadas com leitura automática e sincronização de histórico completo desligadas.

O próprio serviço `backend` inicia o executor de grupos. Em um novo ambiente, aplique as migrações e inicie a API normalmente. O comando padrão da imagem já aplica as migrações antes de iniciar o FastAPI. O processamento retoma o trabalho salvo no PostgreSQL após reinícios.

Após publicar a versão com executor integrado, pareie um vendedor de teste pelo QR Code. Confirme no WhatsApp o grupo, os participantes, a descrição e uma única mensagem de boas-vindas. Se o ambiente já tem a tarefa **Provisionar grupos do FollowUp** no Coolify, desative essa tarefa depois de confirmar o executor na API. [Gerenciar tarefas no Coolify](https://coolify.io/docs/core/automation/scheduled-tasks/manage-tasks).

Para testar a substituição automática, saia do grupo de teste no WhatsApp e reconecte pelo QR Code. Se o Evolution indicar ausência em dois ciclos com intervalo de ao menos 30 segundos, o executor cria outro grupo. Com o grupo salvo acessível, ele mantém o vínculo. Para uma operação manual, consulte o UUID no menu **Ver UUID** do vendedor e use o terminal privado do `backend`.

Se a execução sinalizar `review_create` ou `review_welcome`, confira primeiro no WhatsApp se a operação ocorreu. Para resolver `review_create`, confirme qual grupo apareceu no WhatsApp e use `python -m app.management_groups --seller-id UUID_DO_VENDEDOR --adopt-group JID_DO_GRUPO`. A operação confere a participação do titular. Ao restaurar um grupo conhecido, preserva as boas-vindas que já foram aceitas. Se você conferiu no WhatsApp que nenhum grupo apareceu, use `python -m app.management_groups --seller-id UUID_DO_VENDEDOR --retry-reviewed-create`. A retentativa para e mostra os identificadores quando encontra grupos candidatos. Encaminhe casos de `review_welcome` para revisão operacional.

Se o vendedor saiu do grupo que aparece como `complete`, use o comando abaixo no terminal privado do `backend`, com o WhatsApp conectado. Troque `UUID_DO_VENDEDOR` pelo UUID copiado do painel.

```sh
python -m app.management_groups --seller-id UUID_DO_VENDEDOR --replace-missing
```

O executor mantém o vínculo enquanto o vendedor ainda participa do grupo. Se as consultas ao Evolution confirmarem a perda de acesso, o comando arquiva o vínculo anterior e provisiona outro grupo para o mesmo vendedor.

O comando diferencia uma falha ao confirmar o titular de uma falha ao consultar a lista de grupos. A lista usa um timeout de 45 segundos, pois o Evolution consulta a foto de cada grupo ao montar a resposta. Se a consulta falhar, o vínculo permanece salvo. [Implementação da listagem no Evolution](https://github.com/evolution-foundation/evolution-api/blob/182c255ae351ff31043d7d6b872799b809338c42/src/api/integrations/channel/whatsapp/whatsapp.baileys.service.ts).

## Testar o cadastro de contatos

O banco novo do Compose local começa com um prazo de dois minutos para novos agendamentos. Em outros ambientes, o prazo padrão começa em 14 dias. Se o ambiente já tinha `FOLLOWUP_TEST_FOLLOWUP_MINUTES`, o backend importa esse valor na primeira inicialização do registro e passa a ler o PostgreSQL. O teste de `FU-05` verifica o vencimento gravado e a fila atualizada no grupo. O envio ao cliente pertence a `FU-07`.

O backend cria o segredo do webhook na primeira inicialização e o reutiliza do PostgreSQL. Ao mudar de servidor, mova o banco e os dados do Evolution para preservar os vendedores e seus vínculos. O backend configura o endereço interno e a autenticação do webhook sozinho. Para usar eventos fictícios sem parear o WhatsApp, faça a chamada privada autenticada dentro do ambiente de teste. [Contrato do webhook](../docs/contratos.md#webhook-do-evolution).

A imagem do Evolution é construída pelo Compose a partir da versão fixada. Antes de interpretar a mensagem, ela pergunta à API privada qual é o grupo vigente para a instância. O Evolution compara o ID da mensagem localmente. A imagem mantém o webhook global, a gravação de conversas e de mensagens e os logs em disco desativados. O endpoint de escopo permanece na rede privada. [Ponto de entrada de mensagens no Evolution](https://github.com/evolution-foundation/evolution-api/blob/182c255ae351ff31043d7d6b872799b809338c42/src/api/integrations/channel/whatsapp/whatsapp.baileys.service.ts#L1005-L1028).

Com o serviço saudável, a API configura automaticamente a assinatura privada dos vendedores ativos com WhatsApp conectado, titular confirmado e grupo vinculado. Isso vale também para vendedores cadastrados depois do deploy. O executor reaplica a credencial após um novo pareamento e tenta novamente após falhas temporárias.

Pelo WhatsApp do vendedor, use **Contato → Compartilhar** ou **Encaminhar** para enviar cartões fictícios ao grupo vinculado. Use um único telefone por cartão. Confira a fila ordenada pelo prazo, o vencimento no PostgreSQL e o descarte de mensagens privadas, de outro grupo, de outro remetente e do próprio FollowUp. Registre os resultados de `VAL-02` usando somente dados fictícios. Durante a homologação, o terminal privado do `backend` permite pausar uma instância e retomar a assinatura depois.

```sh
python -m app.contact_webhook disable --seller-id UUID_DO_VENDEDOR
python -m app.contact_webhook enable --seller-id UUID_DO_VENDEDOR
```

Para alterar o prazo de teste ou voltar ao prazo normal, execute uma das opções no terminal privado do `backend`. A alteração é gravada no banco e vale para novos cadastros.

```sh
python -m app.followup_timing --test-minutes 2
python -m app.followup_timing --use-default
```

## Testar o envio de acompanhamentos

O executor inicia junto com a API. Use um número de teste autorizado a receber o acompanhamento. No terminal privado do `backend`, confirme o prazo de teste com `python -m app.followup_timing --test-minutes 2` antes de compartilhar o cartão. O prazo vale para novos agendamentos, inclusive para um contato compartilhado novamente após um envio aceito.

Após receber a confirmação no grupo, registre a autorização com o administrador cadastrado e a referência da evidência. Use a mesma combinação de vendedor e telefone para conferir o resultado.

```sh
python -m app.followup_admin --admin-email ADMIN_EMAIL consent granted --seller-id UUID_DO_VENDEDOR --phone +15550109001 --source teste --evidence REFERENCIA_DA_AUTORIZACAO
python -m app.followup_admin --admin-email ADMIN_EMAIL status --seller-id UUID_DO_VENDEDOR --phone +15550109001
```

Se os dois minutos já passaram, o item autorizado fica elegível no próximo ciclo. O estado `sent` confirma que o Evolution aceitou a mensagem. Confira o recebimento no WhatsApp de teste. Para revogar a autorização, use `consent revoked` com a mesma identificação e a referência da revogação.

O executor de limpeza remove os dados dos contatos com acompanhamento encerrado. Depois de `rm`, um novo compartilhamento cadastra o contato novamente e exige autorização própria. O botão **Desvincular WhatsApp** elimina a instância e os registros do grupo e da fila, e conserva a conta no painel. **Excluir conta** no painel elimina também o cadastro do vendedor. A política de retenção das cópias de segurança é configurada separadamente da limpeza do banco ativo.

Para trocar o texto, use `template --file CAMINHO_DO_TEXTO_UTF8` no mesmo comando privado. Cada edição cria uma versão. Se uma tentativa ficar em `uncertain`, consulte sua referência com `status` e use `reconcile accepted` ou `reconcile not-accepted` com `--attempt-id` e `--evidence` após confirmar o resultado no provedor.

## Backup e restauração

No Coolify, configure uma tarefa em **Scheduled Tasks** para o container `postgres` com o comando `/usr/local/bin/followup-backup`. Para executar às 03h no horário de Brasília, use `0 6 * * *` se o servidor estiver em UTC. Execute a primeira tarefa manualmente e confira o caminho retornado. O tempo limite deve comportar os dois dumps. [Tarefas agendadas no Coolify](https://coolify.io/docs/core/automation/scheduled-tasks/create-a-task).

Para rodar o mesmo backup localmente, use `docker compose -p followup-local -f compose.yaml -f compose.local.yaml exec -T postgres followup-backup`. A rotina grava os bancos `followup` e `evolution` em formato customizado no volume `postgres_backups`. Cada lote finalizado inclui `SHA256SUMS`. Cópias interrompidas podem deixar um diretório `.partial.*`. Copie os lotes finalizados para armazenamento privado fora da VM e defina a retenção conforme o espaço e o período de recuperação necessários.

Use um projeto Docker Compose separado para ensaiar a recuperação. O exemplo abaixo parte de um lote copiado do serviço de origem e roda no diretório `infra` em um shell compatível com `sh`. Substitua `backup-dir` pelo diretório local do lote e use um nome de projeto que ainda esteja livre.

```sh
docker compose -p followup-restore -f compose.yaml up --build -d --wait postgres
docker compose -p followup-restore -f compose.yaml cp ./backup-dir postgres:/tmp/followup-restore
docker compose -p followup-restore -f compose.yaml exec -T postgres sh -ec '
  cd /tmp/followup-restore
  sha256sum -c SHA256SUMS
  for database in followup evolution; do
    pg_restore --exit-on-error --single-transaction --username=followup_admin \
      --dbname="$database" "$database.dump"
  done
'
```

Confira os registros esperados em cada banco restaurado. Para recuperar também as sessões, copie o volume `evolution_instances` com o Evolution parado, preserve suas permissões e restaure-o junto com o dump correspondente. Redis é cache descartável.
