# Contratos de integração

Contratos iniciais do FollowUp. Os nomes abaixo pertencem à aplicação. A versão fixa do Evolution e seus payloads externos são selecionados e verificados nas [validações do roteiro](roadmap.md#validações-externas).

## Saúde da aplicação

| Método e rota | Acesso | Resultado |
| --- | --- | --- |
| `GET /health` | Público | `200` com `{"status":"ok"}` e `Cache-Control: no-store` quando o FastAPI está respondendo. |
| `HEAD /health` | Público | Mesmo status e cabeçalhos do `GET`, sem corpo. |
| `GET /internal/health` | Rede privada | `200` quando o FastAPI consegue consultar o PostgreSQL ou `503` se a consulta falhar. |

A verificação pública indica a disponibilidade do processo FastAPI. A prontidão do banco é verificada pela rota interna.

## Conexão com o WhatsApp

| Método e rota | Resultado |
| --- | --- |
| `POST /v1/seller/connection` | Inicia ou retoma a conexão. Reutiliza a instância reservada ao vendedor e o QR ainda válido. Gera outro QR se necessário. Retorna `200` com o estado atual. |
| `GET /v1/seller/connection` | Consulta o estado e o QR válido, quando disponível, com `200`. A consulta pode atualizar o estado e confirmar o número no PostgreSQL. A criação da instância e a solicitação de QR são iniciadas pelo `POST`. |

Após o login, a página chama automaticamente `POST /seller/connection` no Next.js. Esse endpoint lê o cookie do vendedor e encaminha a operação ao FastAPI com a chave de serviço e `Authorization: Bearer <session_token>`. A página consulta periodicamente até a confirmação e usa `POST` quando o QR expira. As respostas incluem `Cache-Control: no-store`. A rota `/v1/connection` atende links anteriores até expiração ou revogação, com CORS controlado por `FOLLOWUP_FRONTEND_ORIGIN`.

Formato para ambos os métodos:

```json
{
  "status": "awaiting_scan",
  "qr_code": {
    "image_data_url": "data:image/png;base64,AA==",
    "expires_at": "2030-01-01T12:01:00Z"
  }
}
```

O exemplo usa bytes ilustrativos. `status` pode ser `idle`, `awaiting_scan`, `connected`, `disconnected` ou `error`. `qr_code` é `null` quando o QR ainda está indisponível, venceu ou a sessão foi conectada. Se estiver `awaiting_scan` sem QR, a página pode repetir o `POST` com intervalo limitado. A autoridade sobre o estado é o backend. Tokens inválidos, revogados ou expirados retornam `401`, vendedor desativado retorna `403`, limite de chamadas retorna `429` e uma indisponibilidade temporária que inviabilize a operação retorna `503`.

O limite é de 40 chamadas autenticadas por vendedor por minuto, com `Retry-After` no FastAPI para o retorno `429`. O QR fica disponível no Redis por até 20 segundos por imagem recebida, e o backend evita renovar a validade da mesma imagem. O backend confirma a sessão quando o Evolution informa estado aberto e identifica o número da conta. Um número já vinculado a outro vendedor operacional ou diferente do número associado àquele vendedor resulta em `error` e preserva os vínculos registrados.

## Administração de vendedores

O servidor Next.js envia `X-FollowUp-Admin-Key` em todas as chamadas. Após o login, envia também `Authorization: Bearer <session_token>`. O navegador recebe a sessão em cookie `HttpOnly`, `Secure` em produção e `SameSite=Lax`. O FastAPI guarda o hash da sessão, que expira após oito horas, e valida se o administrador continua habilitado. As respostas administrativas usam `Cache-Control: no-store`.

| Método e rota | Resultado |
| --- | --- |
| `POST /v1/admin/session` | Recebe `email` e `password` e retorna `session_token` e `max_age`. O login aplica limite global e por e-mail. |
| `DELETE /v1/admin/session` | Revoga a sessão autenticada e retorna `204`. |
| `GET /v1/admin/sellers` | Retorna `admin_email`, `items` e `total`. Aceita `status`, `limit` e `offset`. Cada item inclui `name` e `has_password`. |
| `POST /v1/admin/sellers` | Recebe `name`, salva o nome sem acentos e retorna `201` com `id`. Retorna `409` se o nome normalizado já estiver em uso por conta ativa ou desativada. |
| `PATCH /v1/admin/sellers/{id}` | Recebe `status` como `active` ou `disabled` e retorna `204`. |
| `DELETE /v1/admin/sellers/{id}` | Arquiva a conta, preserva os registros e retorna `204`. |
| `POST /v1/admin/sellers/{id}/password` | Gera senha de oito dígitos para vendedor ativo ou desativado. Retorna apenas `password` (texto, incluindo zeros iniciais) nessa resposta e revoga as credenciais anteriores. |

Desativar ou arquivar revoga as sessões e os links antigos ainda válidos na mesma transação. Reativar permite que o vendedor entre novamente. O FastAPI retorna `403` se a chave de serviço for recusada, `401` para login ou sessão inválidos, `409` para uma operação bloqueada pelo estado da conta e `429` para excesso de tentativas de login.

## Área do vendedor

O servidor Next.js usa a mesma chave de serviço. A sessão do vendedor fica em um cookie separado do administrativo e expira após oito horas. O FastAPI usa a sessão para identificar o vendedor em cada operação. As respostas usam `Cache-Control: no-store`.

| Método e rota | Resultado |
| --- | --- |
| `POST /v1/seller/session` | Recebe `name` e `password`. O nome ignora acentos, diferenças entre maiúsculas e minúsculas e espaços nas extremidades. Retorna `session_token` e `max_age` para vendedor ativo. |
| `GET /v1/seller/session` | Retorna `name` da conta autenticada. |
| `DELETE /v1/seller/session` | Revoga a sessão do vendedor e retorna `204`. |
| `GET` e `POST /v1/seller/connection` | Consultam o estado ou iniciam a conexão por QR Code da conta autenticada. |

## Provisionamento de grupos

O backend registra o grupo pendente quando confirma uma conexão após emitir um QR Code para o vendedor. A mesma transação notifica o executor em segundo plano do FastAPI após o commit. O executor consulta os trabalhos pendentes na inicialização e em intervalos de até cinco segundos quando está livre, inclusive após perda de uma notificação. O bloqueio no PostgreSQL evita que instâncias da API ou uma execução manual processem o mesmo trabalho em paralelo. Antes de cada ação, o backend confirma com o Evolution que a instância continua aberta e pertence ao número vinculado. [Notificações do PostgreSQL](https://www.postgresql.org/docs/17/sql-notify.html).

O comando privado `python -m app.management_groups` está disponível para operação manual. A opção `--seller-id` restringe a execução a um cadastro.

O adaptador usa `POST /group/create/{instance}` com `subject`, `description` e o próprio número vinculado em `participants`. A resposta fornece o identificador `id` do grupo. Depois de gravá-lo, o adaptador usa `POST /message/sendText/{instance}` com o identificador do grupo em `number` e grava o `key.id` da resposta quando o destino retornado confere com o grupo vinculado. A confirmação representa a aceitação pelo Evolution. [Criação de grupo no Evolution](https://github.com/evolution-foundation/evolution-api/blob/182c255ae351ff31043d7d6b872799b809338c42/src/validate/group.schema.ts), [envio de texto no Evolution](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/message/sendText/%3Ainstance/post).

As intenções `creating` e `sending` são persistidas antes de cada ação. O grupo confirmado fica em `linked` até o envio de boas-vindas, que conclui o fluxo em `complete`. Se uma chamada de consulta falhar antes da ação, o backend aguarda o próximo ciclo elegível. Se a resposta de criação ou envio for incerta ou a execução for interrompida durante uma intenção, o caso passa para `review_create` ou `review_welcome` para conferência operacional.

O executor verifica um grupo concluído quando a instância registra um novo pareamento por QR Code. O backend confirma o titular e procura o ID salvo em `GET /group/fetchAllGroups/{instance}?getParticipants=false`, com um timeout de 45 segundos. Se a lista omitir o ID, consulta `GET /group/findGroupInfos/{instance}` com o ID exato. Uma confirmação de presença em qualquer consulta mantém o grupo. A substituição automática exige duas verificações de ausência no mesmo pareamento, em ciclos distintos e separadas por ao menos 30 segundos. Se uma consulta falhar, a verificação daquele pareamento termina como inconclusiva e mantém o vínculo. [Lista de grupos no Evolution](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/group/fetchAllGroups/%3Ainstance/get), [consulta de um grupo no Evolution](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/group/findGroupInfos/%3Ainstance/get).

A opção privada `--replace-missing` exige `--seller-id` e faz uma verificação de presença usando as mesmas consultas. Quando confirma a ausência, o backend confere a elegibilidade do cadastro no PostgreSQL, arquiva o vínculo anterior e registra a nova intenção na mesma transação. A criação e as boas-vindas seguem o fluxo normal. As opções privadas `--adopt-group` e `--retry-reviewed-create` resolvem um cadastro em `review_create` após conferência no WhatsApp.

## Webhook do Evolution

O receptor de `FU-05` fica desativado por padrão. O webhook global fica desligado e o FollowUp cria instâncias sem configurar webhook. O comando privado `app.contact_webhook` configura `MESSAGES_UPSERT` apenas na instância do vendedor selecionado, depois de confirmar o vínculo do grupo e o titular conectado. O provisionamento de grupos usa a confirmação da conexão no PostgreSQL. [Procedimento de homologação](../infra/README.md#testar-o-cadastro-de-contatos).

| Rota privada | Credencial | Resposta |
| --- | --- | --- |
| `POST /internal/v1/webhooks/evolution` | Rede privada e cabeçalho `X-FollowUp-Webhook-Token` igual a `FOLLOWUP_EVOLUTION_WEBHOOK_TOKEN`. | `204` para evento aceito, ignorado ou já processado. `400` para JSON inválido, `403` para credencial recusada, `404` quando desativado, `413` acima de 64 KiB e `503` se a persistência falhar. |

O adaptador verifica a origem e valida os metadados mínimos do envelope. Para mensagens, resolve a instância, exige um vendedor ativo, compara o ID do chat com o ID exato do grupo vigente (`archived_at IS NULL`) e valida a autoria do titular. Se a verificação falhar, descarta o evento sem interpretar ou registrar o conteúdo, baixar mídias, confirmar leitura ou responder. Só depois dessas verificações o adaptador interpreta o tipo de conteúdo. Para estado de conexão, conserva identificadores e ordenação quando o provedor os oferecer. Se o evento puder estar fora de ordem ou desatualizado, consulta a situação atual antes de alterar a associação.

O Evolution atua como dispositivo vinculado e pode receber eventos de outros chats. O webhook padrão permite selecionar tipos de evento. O filtro pelo ID exato do chat precisa ocorrer no ingresso privado, sem registrar o corpo bruto. Validar o descarte antes de habilitar uma assinatura de mensagens e manter o armazenamento de mensagens e a leitura automática desligados no Evolution. [Implementação do dispositivo vinculado](https://github.com/evolution-foundation/evolution-api/blob/182c255ae351ff31043d7d6b872799b809338c42/src/api/integrations/channel/whatsapp/whatsapp.baileys.service.ts), [configuração de webhooks do Evolution](https://github.com/evolution-foundation/evolution-docs/blob/main/docs/02-Configuration/Webhooks.md).

Eventos com efeito durável usam chave de deduplicação estável dentro da instância, definida por tipo com base no identificador ou na semântica observada na versão adotada. O processamento do cadastro e dos comandos grava a chave e a alteração no mesmo commit. A criação de grupo e as respostas do bot exigem intenções identificáveis separadas da transação de entrada.

Em `FU-05`, o receptor aceita `messages.upsert` com `key.fromMe` verdadeiro e exige o telefone do titular em `key.participant` ou `key.participantAlt`. Telefones divergentes ou autoria sem telefone verificável são descartados. Após confirmar o grupo vigente, o receptor aceita um `contactMessage` com marca de encaminhamento e vCard de telefone único. O identificador da mensagem, o cadastro, o primeiro agendamento e a intenção de confirmar no grupo são gravados juntos. A reentrega do mesmo evento preserva esses registros. Um novo encaminhamento para o mesmo vendedor preserva o contato e o vencimento e gera uma confirmação com o estado atual.

O prazo em minutos de `FOLLOWUP_TEST_FOLLOWUP_MINUTES`, quando configurado, vale para novos cadastros de teste. O Compose local usa dois minutos. Em outros ambientes, o prazo vem de `global_settings.default_followup_days` quando a variável está vazia.

## Processamento periódico pelo Coolify

| Rota privada | Credencial | Resposta |
| --- | --- | --- |
| `POST /internal/v1/followups/process` | Token de serviço no cabeçalho `Authorization`, fornecido ao container do backend pela variável `FOLLOWUP_SCHEDULER_TOKEN`. | `200` com contadores do lote, `401` ou `403` para acesso recusado e `503` quando o backend não puder processar ou registrar o lote com segurança. |

A chamada não tem corpo. Em `FU-06`, a tarefa programada executará `python -m app.run_followups` no container `backend`. O comando chamará a rota em `http://127.0.0.1:8000`, registrará os contadores e retornará erro se a chamada falhar. O FastAPI limita o lote, reserva os itens vencidos e aplica as regras de envio. O próximo ciclo respeita as reservas e tentativas já gravadas, inclusive após um timeout.

```json
{
  "claimed": 3,
  "sent": 1,
  "deferred": 1,
  "blocked": 0,
  "failed": 0,
  "uncertain": 1
}
```

`claimed` conta itens reservados pelo ciclo. Os demais campos contam resultados desse conjunto. `deferred` indica retorno à fila para novo processamento, `blocked` indica bloqueio por condição de elegibilidade e `uncertain` indica conciliação pendente. O erro de um item com resultado registrado aparece nos contadores do lote. Identificadores de clientes e conteúdo das mensagens ficam no backend.
