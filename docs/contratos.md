# Contratos de integração

Contratos iniciais do FollowUp. Os nomes abaixo pertencem à aplicação. A versão fixa do Evolution e seus payloads externos são selecionados e verificados nas [validações do roteiro](roadmap.md#validações-externas).

## Saúde da aplicação

| Método e rota | Acesso | Resultado |
| --- | --- | --- |
| `GET /health` | Público | `200` com `{"status":"ok"}` e `Cache-Control: no-store` quando o FastAPI está respondendo. |
| `HEAD /health` | Público | Mesmo status e cabeçalhos do `GET`, sem corpo. |
| `GET /internal/health` | Rede privada | `200` quando o FastAPI consegue consultar o PostgreSQL ou `503` se a consulta falhar. |

A verificação pública do Coolify indica a disponibilidade do processo FastAPI. No Render, o Nginx usa a prontidão do banco para o `/health` que a plataforma monitora e reutiliza por até um minuto a última resposta `200`. Depois desse prazo, a próxima requisição consulta o banco novamente. O proxy encaminha falhas assim que detectadas, e `/internal/health` permanece com acesso privado.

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
| `DELETE /v1/admin/sellers/{id}` | Revoga o acesso e solicita a exclusão definitiva da conta e dos dados vinculados. Retorna `204`. |
| `POST /v1/admin/sellers/{id}/password` | Gera senha de oito dígitos para vendedor ativo ou desativado. Retorna apenas `password` (texto, incluindo zeros iniciais) nessa resposta e revoga as credenciais anteriores. |

Desativar ou arquivar revoga as sessões e os links antigos ainda válidos na mesma transação. Reativar permite que o vendedor entre novamente. O FastAPI retorna `403` se a chave de serviço for recusada, `401` para login ou sessão inválidos, `409` para uma operação bloqueada pelo estado da conta e `429` para excesso de tentativas de login.

Ao criar um vendedor pela rota administrativa, o FastAPI grava `created_by_admin_id` a partir da sessão autenticada. A lista administrativa inclui `created_by_admin_id` e `created_by_admin_email` em cada item. Os dois campos têm valor `null` para cadastros sem autoria registrada.

## Área do vendedor

O servidor Next.js usa a mesma chave de serviço. A sessão do vendedor fica em um cookie separado do administrativo e expira após oito horas. O FastAPI usa a sessão para identificar o vendedor em cada operação. As respostas usam `Cache-Control: no-store`.

| Método e rota | Resultado |
| --- | --- |
| `POST /v1/seller/session` | Recebe `name` e `password`. O nome ignora acentos, diferenças entre maiúsculas e minúsculas e espaços nas extremidades. Retorna `session_token` e `max_age` para vendedor ativo. |
| `GET /v1/seller/session` | Retorna `name` e `whatsapp_unlinked` da conta autenticada. |
| `DELETE /v1/seller/session` | Revoga a sessão do vendedor e retorna `204`. |
| `GET` e `POST /v1/seller/connection` | Consultam o estado ou iniciam a conexão por QR Code da conta autenticada. |
| `DELETE /v1/seller/connection` | Solicita a desvinculação definitiva da instância e a limpeza da fila e dos vínculos de grupo. Retorna `204` e mantém a conta do vendedor. |
| `PATCH /v1/seller/connection` | Permite iniciar um novo pareamento. Retorna `409` enquanto a limpeza anterior estiver pendente e `204` quando a conexão puder ser iniciada. |

## Provisionamento de grupos

O backend registra o grupo pendente quando confirma uma conexão após emitir um QR Code para o vendedor. A mesma transação notifica o executor em segundo plano do FastAPI após o commit. O executor consulta os trabalhos pendentes na inicialização e em intervalos de até cinco segundos quando está livre, inclusive após perda de uma notificação. O bloqueio no PostgreSQL evita que instâncias da API ou uma execução manual processem o mesmo trabalho em paralelo. Antes de cada ação, o backend confirma com o Evolution que a instância continua aberta e pertence ao número vinculado. [Notificações do PostgreSQL](https://www.postgresql.org/docs/17/sql-notify.html).

O comando privado `python -m app.management_groups` está disponível para operação manual. A opção `--seller-id` restringe a execução a um cadastro.

O adaptador usa `POST /group/create/{instance}` com `subject`, `description` e o próprio número vinculado em `participants`. A resposta fornece o identificador `id` do grupo. Depois de gravá-lo, o adaptador usa `POST /message/sendText/{instance}` com o identificador do grupo em `number` e grava o `key.id` da resposta quando o destino retornado confere com o grupo vinculado. A confirmação representa a aceitação pelo Evolution. [Criação de grupo no Evolution](https://github.com/evolution-foundation/evolution-api/blob/182c255ae351ff31043d7d6b872799b809338c42/src/validate/group.schema.ts), [envio de texto no Evolution](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/message/sendText/%3Ainstance/post).

As intenções `creating` e `sending` são persistidas antes de cada ação. O grupo confirmado fica em `linked` até o envio de boas-vindas, que conclui o fluxo em `complete`. Se uma chamada de consulta falhar antes da ação, o backend aguarda o próximo ciclo elegível. Se a resposta de criação ou envio for incerta ou a execução for interrompida durante uma intenção, o caso passa para `review_create` ou `review_welcome` para conferência operacional.

O executor verifica um grupo concluído quando a instância registra um novo pareamento por QR Code. O backend confirma o titular e procura o ID salvo em `GET /group/fetchAllGroups/{instance}?getParticipants=false`, com um timeout de 45 segundos. Se a lista omitir o ID, consulta `GET /group/findGroupInfos/{instance}` com o ID exato. Uma confirmação de presença em qualquer consulta mantém o grupo. A substituição automática exige duas verificações de ausência no mesmo pareamento, em ciclos distintos e separadas por ao menos 30 segundos. Se uma consulta falhar, a verificação daquele pareamento termina como inconclusiva e mantém o vínculo. [Lista de grupos no Evolution](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/group/fetchAllGroups/%3Ainstance/get), [consulta de um grupo no Evolution](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/group/findGroupInfos/%3Ainstance/get).

A opção privada `--replace-missing` exige `--seller-id` e faz uma verificação de presença usando as mesmas consultas. Quando confirma a ausência, o backend confere a elegibilidade do cadastro no PostgreSQL, arquiva o vínculo anterior e registra a nova intenção na mesma transação. A criação e as boas-vindas seguem o fluxo normal. As opções privadas `--adopt-group` e `--retry-reviewed-create` resolvem um cadastro em `review_create` após conferência no WhatsApp.

## Webhook do Evolution

Na primeira inicialização, o FastAPI gera a credencial interna do webhook e a guarda no PostgreSQL. A API reutiliza a credencial ao reiniciar ou restaurar esse banco. O executor configura `MESSAGES_UPSERT` por instância para vendedores ativos, com WhatsApp conectado, grupo vigente e titular confirmado no Evolution. Instâncias existentes e novas seguem a mesma regra. O webhook global fica desligado. O executor retoma falhas pendentes e reaplica a configuração após um novo QR Code ou mudança da credencial do banco. Quando um vendedor é desativado, o executor encerra a assinatura que registrou para a instância. O comando privado `app.contact_webhook` permite pausar ou retomar uma instância individual. [Procedimento de homologação](../infra/README.md#testar-o-cadastro-de-contatos).

| Rota privada | Credencial | Resposta |
| --- | --- | --- |
| `POST /internal/v1/webhooks/evolution/scope` | Rede privada e `X-FollowUp-Webhook-Token`. Corpo com `instance`. | `200` retorna o ID `group` vigente da instância ativa. `404` indica escopo indisponível e `503` indica falha temporária. |
| `POST /internal/v1/webhooks/evolution` | Rede privada e cabeçalho `X-FollowUp-Webhook-Token` com a credencial que o backend configura no Evolution. | `204` para evento aceito, ignorado ou já processado. `400` para JSON inválido, `403` para credencial recusada, `413` acima de 64 KiB e `503` se a persistência falhar. |

O adaptador verifica a origem e valida os metadados mínimos do envelope. Para mensagens, resolve a instância, exige um vendedor ativo e uma assinatura sem pausa operacional, compara o ID do chat com o ID exato do grupo vigente (`archived_at IS NULL`) e valida a autoria do titular. Se a verificação falhar, descarta o evento sem interpretar ou registrar o conteúdo, baixar mídias, confirmar leitura ou responder. Só depois dessas verificações o adaptador interpreta o tipo de conteúdo. Para estado de conexão, conserva identificadores e ordenação quando o provedor os oferecer. Se o evento puder estar fora de ordem ou desatualizado, consulta a situação atual antes de alterar a associação.

A imagem do Evolution filtra `messages.upsert` antes de interpretar o conteúdo ou publicar o webhook. Descarta mensagens privadas e de outros participantes usando só a chave do evento. Para mensagens do titular em um grupo, consulta o grupo autorizado enviando só o ID da instância ao FastAPI. A comparação com o grupo da mensagem acontece no próprio Evolution. O banco resolve o vínculo vigente em cada consulta, inclusive para grupos criados ou recriados depois da implantação. Uma recusa ou indisponibilidade encerra o processamento do evento na origem. O webhook de entrada valida novamente o escopo e o titular. O armazenamento de mensagens e a leitura automática permanecem desligados no Evolution. [Ponto de entrada do evento na versão fixada](https://github.com/evolution-foundation/evolution-api/blob/182c255ae351ff31043d7d6b872799b809338c42/src/api/integrations/channel/whatsapp/whatsapp.baileys.service.ts#L1005-L1028).

No Render, a URL do webhook usa o loopback do container. O FastAPI e o filtro em Evolution leem `FOLLOWUP_EVOLUTION_WEBHOOK_URL`. Ao migrar o banco, o worker aplica a URL atual às assinaturas com endereço gerenciado de um dos perfis. [Perfil gratuito no Render](../infra/render/README.md)

Eventos com efeito durável usam chave de deduplicação estável dentro da instância, definida por tipo com base no identificador ou na semântica observada na versão adotada. O processamento do cadastro e dos comandos grava a chave e a alteração no mesmo commit. A criação de grupo e as respostas do bot exigem intenções identificáveis separadas da transação de entrada.

Em `FU-05`, o receptor aceita `messages.upsert` com `key.fromMe` verdadeiro e exige o telefone do titular em `key.participant`, `key.participantAlt` ou `sender`. O Evolution preenche `sender` com a identidade da conta vinculada. Ele serve como evidência de autoria quando `key.fromMe` já confirmou que a mensagem saiu dessa conta, inclusive quando o participante vem só como `@lid`. Telefones divergentes ou autoria sem telefone verificável são descartados. Após confirmar o grupo vigente, o receptor aceita `contactMessage` e `contactsArrayMessage` enviados pelo compartilhamento de contatos ou por encaminhamento. Cada cartão válido deve conter um vCard de telefone único. O backend ignora cartões inválidos e deduplica telefones dentro da mensagem. [Envelope da revisão fixada do Evolution](https://github.com/evolution-foundation/evolution-api/blob/182c255ae351ff31043d7d6b872799b809338c42/src/api/services/channel.service.ts#L406-L433) · [Estrutura do cartão no Baileys](https://github.com/WhiskeySockets/Baileys/blob/v7.0.0-rc.9/WAProto/WAProto.proto#L2244-L2254).

O identificador da mensagem deduplica a entrada inteira. O backend grava os cadastros, agendamentos e a intenção de responder no grupo na mesma transação. A resposta consulta a fila após o commit e mostra o nome, telefone, referência `F<número>` e tempo restante. Os próximos vencimentos aparecem primeiro, seguidos dos itens vencidos com o estado da espera. Enquanto o contato está na fila ou tem um envio em revisão, outro cartão preserva o agendamento. Após o encerramento definitivo, a limpeza apaga o cadastro, os eventuais registros de consentimento e as tentativas do cliente. Um novo compartilhamento cria um agendamento com o prazo vigente. Os identificadores técnicos sem acompanhamento vinculado são eliminados após sete dias. Eventos com horário de mensagem anterior à janela são descartados. Se o texto da fila exceder 4.000 bytes, a resposta informa quantos itens ficam além dos exibidos.

Em `FU-08`, o receptor aceita os [comandos básicos](specs/05-comandos-administracao.md#comandos-do-vendedor) quando `data.messageType` é `conversation`. Para uma resposta ao cartão, `data.contextInfo.stanzaId` identifica a mensagem citada e `data.contextInfo.quotedMessage` traz o cartão para conferir o telefone. A referência `F<número>` seleciona um agendamento pelo código no escopo do vendedor. O webhook grava o identificador do comando, o efeito e a intenção de responder na mesma transação. O texto bruto do comando e o cartão citado ficam fora dos registros. [Normalização na revisão fixada do Evolution](https://github.com/evolution-foundation/evolution-api/blob/182c255ae351ff31043d7d6b872799b809338c42/src/api/integrations/channel/whatsapp/whatsapp.baileys.service.ts#L4288-L4326).

O prazo em `contact_service_settings.test_followup_minutes`, quando definido, vale para novos cadastros de teste. Um banco novo no Compose local começa com dois minutos. O backend importa uma configuração legada de teste ao inicializar o registro pela primeira vez. Sem prazo de teste gravado, vale `global_settings.default_followup_days`. Os acompanhamentos existentes preservam seus vencimentos.

## Processamento periódico de acompanhamentos

O FastAPI inicia o executor de acompanhamentos em segundo plano. A cada cinco segundos, ele pode reservar até cinco itens vencidos no PostgreSQL, com reserva de dois minutos. O cartão no grupo de gerenciamento agenda o envio para o vencimento. O envio verifica o vendedor ativo, a sessão do titular, o modelo vigente e eventuais cancelamentos e revogações. A reserva também inclui itens no estado legado `blocked`. A recuperação de uma reserva expirada usa o estado da tentativa durável.

```json
{
  "sent": 1,
  "deferred": 1,
  "failed": 0,
  "uncertain": 1
}
```

O executor registra no Uvicorn o total de acompanhamentos reservados no ciclo e os contadores por resultado. `deferred` indica retorno à fila, e `uncertain` indica conciliação pendente. Para cada telefone de um vendedor, o banco permite um único agendamento fora dos estados `sent` e `cancelled`. A chave da tentativa identifica a intenção antes da chamada ao Evolution. A reserva exclui acompanhamentos com tentativa aberta, já aceita ou em conciliação, e o PostgreSQL impede registrar mais de uma intenção nesses estados para o mesmo acompanhamento. Um aceite do provedor deve identificar a mensagem e o telefone esperado. Um `429` explícito permite até duas retentativas com espera de 60 e 120 segundos. `401` e `403` do provedor encerram a tentativa por acesso recusado. Timeout, resposta ambígua e queda com tentativa aberta exigem conciliação. Identificadores de clientes, conteúdo da mensagem e credenciais ficam fora dos logs operacionais. [Contrato de envio do Evolution](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/message/sendText/%3Ainstance/post).

O comando privado `app.followup_admin` consulta o agendamento mais recente, seleciona uma nova versão do modelo e concilia tentativas com evidência operacional. O comando também aceita registros opcionais de consentimento por vendedor e telefone em formato internacional. [Como testar o envio](../infra/README.md#testar-o-envio-de-acompanhamentos).
