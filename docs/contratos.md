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
| `POST /v1/connection` | Inicia ou retoma a conexão. Reutiliza a instância reservada ao vendedor e o QR ainda válido. Gera outro QR se necessário. Retorna `200` com o estado atual. |
| `GET /v1/connection` | Consulta o estado e o QR válido, quando disponível, com `200`. A consulta pode atualizar o estado e confirmar o número no PostgreSQL. A criação da instância e a solicitação de QR são iniciadas pelo `POST`. |

O link inicial usa um token opaco e temporário no fragmento da URL, no formato `https://<frontend>/#token=<token-encoded>`. A operação codifica o token como valor do parâmetro `token`. O navegador lê o token, retira-o da URL e o mantém em memória durante a sessão. Cada chamada usa `Authorization: Bearer <token>`. O backend guarda apenas o hash, vincula o token a um vendedor e valida seu prazo, revogação e habilitação do vendedor. As respostas incluem `Cache-Control: no-store`. A página consulta periodicamente até a confirmação e usa `POST` quando o QR expira. Após perder a sessão do navegador, o vendedor pode reabrir o link enquanto válido.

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

O limite é de 40 chamadas autenticadas por vendedor por minuto, com `Retry-After` no retorno `429`. O QR fica disponível no Redis por até 20 segundos por imagem recebida, e o backend evita renovar a validade da mesma imagem. O backend confirma a sessão quando o Evolution informa estado aberto e identifica o número da conta. Um número já vinculado a outro vendedor operacional ou diferente do número associado àquele vendedor resulta em `error` e preserva os vínculos registrados. A origem autorizada em CORS é definida por `FOLLOWUP_FRONTEND_ORIGIN`. O cadastro e a emissão de links ficam disponíveis no painel e no [comando privado de operação](../backend/README.md#cadastro-e-conexão-em-fu-02).

## Administração de vendedores

O servidor Next.js envia `X-FollowUp-Admin-Key` em todas as chamadas. Após o login, envia também `Authorization: Bearer <session_token>`. O navegador recebe a sessão em cookie `HttpOnly`, `Secure` em produção e `SameSite=Lax`. O FastAPI guarda o hash da sessão, que expira após oito horas, e valida se o administrador continua habilitado. As respostas administrativas usam `Cache-Control: no-store`.

| Método e rota | Resultado |
| --- | --- |
| `POST /v1/admin/session` | Recebe `email` e `password` e retorna `session_token` e `max_age`. O login aplica limite global e por e-mail. |
| `DELETE /v1/admin/session` | Revoga a sessão autenticada e retorna `204`. |
| `GET /v1/admin/sellers` | Retorna `admin_email`, `items` e `total`. Aceita `status`, `limit` e `offset`. |
| `POST /v1/admin/sellers` | Recebe `name`, cria o vendedor e retorna `201` com `id`. |
| `PATCH /v1/admin/sellers/{id}` | Recebe `status` como `active` ou `disabled` e retorna `204`. |
| `DELETE /v1/admin/sellers/{id}` | Arquiva a conta, preserva os registros e retorna `204`. |
| `POST /v1/admin/sellers/{id}/connection-link` | Recebe `ttl_minutes`, com padrão de 30 minutos, e retorna `url` para o vendedor ativo. |
| `POST /v1/admin/sellers/{id}/password` | Gera senha para vendedor ativo ou desativado e retorna `username` e `password` apenas nessa resposta. Revoga as sessões e links anteriores. |

Desativar ou arquivar revoga as sessões do vendedor e os links válidos na mesma transação. Reativar um vendedor desativado permite emitir outro link. O FastAPI retorna `403` se a chave de serviço for recusada, `401` para login ou sessão inválidos, `409` para uma operação bloqueada pelo estado da conta e `429` para excesso de tentativas de login. A lista de vendedores retorna `username` e `has_password`.

## Área do vendedor

O servidor Next.js usa a mesma chave de serviço. A sessão do vendedor fica em um cookie separado do administrativo e expira após oito horas. O FastAPI usa a sessão para identificar o vendedor em cada operação. As respostas usam `Cache-Control: no-store`.

| Método e rota | Resultado |
| --- | --- |
| `POST /v1/seller/session` | Recebe `username` e `password`. Retorna `session_token` e `max_age` para vendedor ativo. |
| `GET /v1/seller/session` | Retorna `name` e `username` da conta autenticada. |
| `DELETE /v1/seller/session` | Revoga a sessão do vendedor e retorna `204`. |
| `POST /v1/seller/connection-link` | Retorna `url` do novo link de 30 minutos para a conta autenticada e revoga o anterior. |

## Webhook do Evolution

| Rota privada | Credencial | Resposta |
| --- | --- | --- |
| `POST /internal/v1/webhooks/evolution` | Origem em rede privada e autenticação de serviço suportada pela versão ou pelo ingresso de rede. | `204` para evento aceito, ignorado ou já processado após resultado durável. `400` para conteúdo inválido, `401` ou `403` para acesso recusado e `503` se a persistência falhar. |

O adaptador verifica a origem e o envelope, resolve o identificador da instância e normaliza apenas os campos usados naquele tipo de evento. Para mensagens de grupo, preserva identificadores de mensagem, grupo e remetente, o instante original e o tipo de conteúdo. O negócio considera apenas o grupo vinculado e o remetente autorizado. Para estado de conexão, conserva identificadores e ordenação quando o provedor os oferecer. Se o evento puder estar fora de ordem ou desatualizado, consulta a situação atual antes de alterar a associação.

Eventos com efeito durável usam chave de deduplicação estável dentro da instância, definida por tipo com base no identificador ou na semântica observada na versão adotada. O processamento do cadastro e dos comandos grava a chave e a alteração no mesmo commit. A criação de grupo e as respostas do bot exigem intenções identificáveis separadas da transação de entrada. A ingestão descarta mensagens privadas sem registrar o conteúdo ou disparar fluxos.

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
