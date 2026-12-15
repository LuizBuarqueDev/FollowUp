# Modelo inicial do PostgreSQL

O esquema abaixo descreve as entidades e as restrições que as migrações devem garantir. Os campos de estado podem ser implementados com tipos ou constraints compatíveis com as migrações do projeto.

| Entidade | Campos e restrições principais |
| --- | --- |
| `admins` | `id`, `email` único normalizado, `password_hash` com Argon2id, `enabled` e `created_at`. |
| `admin_sessions` | `token_hash` único, `admin_id` e `expires_at`. O logout remove o registro da sessão. |
| `sellers` | `id`, `name` sem acentos para login, `password_hash` com Argon2id após emissão, `phone_e164` após conexão, `status` (`active`, `disabled`, `archived`), `created_at` e `created_by_admin_id`. A chave estrangeira do autor aponta para `admins.id` e é nula quando o cadastro não tem autoria registrada. O nome e o número vinculado são únicos entre vendedores ativos e desativados, com comparação de nome sem distinção entre maiúsculas e minúsculas. |
| `seller_sessions` | `token_hash` único, `seller_id` e `expires_at`. Senha nova, desativação e arquivamento revogam todas as sessões do vendedor. |
| `whatsapp_instances` | `id`, `seller_id` único, `provider_instance_key` único, `connection_status`, `connected_at`, `last_status_at`, `qr_pairing_pending` e `qr_paired_at`. O cadastro também guarda a assinatura de mensagens por instância, com o hash da última credencial aplicada (`contact_webhook_token_hash`), o horário da confirmação (`contact_webhook_configured_at`), a próxima tentativa e a pausa operacional. A sessão do provedor fica em armazenamento privado do Evolution. |
| `connection_tokens` | Credenciais dos links anteriores, com `seller_id`, `token_hash` único, `expires_at` e `revoked_at`. QR Codes são temporários e ficam fora do histórico de negócio. |
| `management_groups` | `id`, `seller_id`, `instance_id`, `provider_group_id` único quando confirmado, `welcome_message_id`, `state`, `next_attempt_at` e `archived_at`. Uma chave estrangeira composta exige que a instância pertença ao vendedor. Há um vínculo vigente por vendedor e por instância, identificado por `archived_at IS NULL`. Os campos `checked_connection_at` e `missing_connection_at` registram qual pareamento já foi tratado e em qual pareamento houve a primeira confirmação de ausência. Vínculos substituídos preservam o grupo e a mensagem de boas-vindas anteriores. |
| `customers` | `id`, `seller_id`, `name`, `phone_e164`, `created_at`. Unicidade em `(seller_id, phone_e164)`. O estado atual de acompanhamento é consultado em `followups`. |
| `customer_consents` | `seller_id`, `customer_id`, ação registrada (`granted`, `revoked`), `occurred_at`, origem, referência mínima de evidência e autor do registro. Sem autorização válida, o consentimento é pendente. |
| `followups` | `id`, `seller_id`, `customer_id`, `reference` única por vendedor, `due_at`, `state`, `next_attempt_at`, `cancel_requested_at`, identificação e expiração da reserva. Cada cliente pode ter vários acompanhamentos no histórico e no máximo um com estado diferente de `sent` e `cancelled`. |
| `message_templates` | `id` da versão, `body`, data de criação e administrador responsável pela edição. A configuração global aponta para a versão vigente. |
| `message_logs` | UUID da tentativa, `seller_id`, `instance_id`, `followup_id`, versão do modelo, estado, referência externa, motivo sanitizado e datas. A tentativa em revisão guarda o autor e a referência da evidência ao ser conciliada. As confirmações operacionais do grupo ficam em `contact_receipts`. |
| `global_settings` | Registro único com `default_followup_days` inicial de `14` e `followup_template_id` apontando para a versão vigente. |
| `contact_service_settings` | Registro único com o segredo do webhook privado, gerado pelo backend, e o prazo opcional de teste em minutos. O segredo fica nas cópias protegidas do banco. As respostas administrativas e os logs ficam sem seu valor. |
| `processed_events` | `instance_id`, `event_type`, `dedupe_key`, `processed_at` e resultado mínimo. Unicidade em `(instance_id, event_type, dedupe_key)`. Para cartões no grupo, o evento da mensagem inteira deduplica os cadastros e a resposta com a fila. O tipo `shared_contact_item` identifica confirmações do fluxo anterior. |
| `contact_receipts` | Resposta no grupo, com `event_id` único, `seller_id`, acompanhamento do primeiro cartão válido ou selecionado por comando, indicação de cadastro novo, estado, próxima tentativa e identificador de mensagem aceito pelo Evolution. Respostas de comando guardam o código `command_result`. Ajuda, listagem e respostas sem alvo dispensam `followup_id`. As chaves estrangeiras exigem que o evento e eventual acompanhamento pertençam ao mesmo vendedor. |

## Integridade

- Usar chaves estrangeiras e, nas relações que incluem `seller_id`, garantir correspondência com o titular do registro pai. Uma inserção cruzada de cliente, instância, grupo ou acompanhamento deve falhar mesmo com identificadores válidos.
- Manter os dados operacionais enquanto o trabalho pode ser retomado ou exige conciliação. Após encerramento definitivo, apagar contato, consentimento, agendamento e tentativas. Desvincular o WhatsApp elimina a instância, os vínculos de grupo e a fila do vendedor. A exclusão administrativa elimina também a conta. Vínculos de grupos substituídos são apagados depois que o substituto estiver concluído.
- Após apagar um acompanhamento, manter temporariamente os identificadores técnicos da mensagem e da resposta para deduplicação. Remover esses sinais após sete dias quando a resposta estiver concluída e o acompanhamento já estiver desvinculado.
- Desativar a conta administrativa quando houver vendedores associados a ela como autor. A chave estrangeira impede a exclusão do autor para preservar o vínculo de criação.
- Indexar os campos de estado e datas usados para buscar trabalho vencido. Reservar itens e registrar mudanças de estado de forma atômica, inclusive quando dois ciclos estiverem ativos.

## Estados do acompanhamento

| Estado | Significado |
| --- | --- |
| `pending` | Aguardando vencimento, reconexão, reativação do vendedor ou retentativa confirmadamente segura. |
| `blocked` | O vencimento chegou e falta consentimento válido. Uma autorização válida permite reavaliar o item, desde que ele não tenha sido cancelado. |
| `processing` | Reservado por uma execução. Pode ter uma tentativa de envio registrada. |
| `sent` | Provedor confirmou o aceite. Eventual comprovante de entrega fica no registro da mensagem. |
| `uncertain` | Uma tentativa aberta precisa de conciliação antes de qualquer novo disparo. |
| `failed` | Falha definitiva ou limite de retentativas aplicável atingido. |
| `cancelled` | Trabalho futuro encerrado e elegível para limpeza. |

Em uma recuperação, `processing` com reserva expirada e sem tentativa aberta volta para `pending`. Se houver cancelamento solicitado, o destino nesse caso é `cancelled`. Com tentativa aberta, vai para `uncertain` e preserva o pedido de cancelamento. Uma resolução de `uncertain` só libera um novo disparo após evidência de que o provedor não aceitou a tentativa anterior e nova verificação da elegibilidade. Se o provedor rejeitou a tentativa e existe pedido de cancelamento, encerrar como `cancelled`. Se houve aceite, registrar `sent`. A limpeza processa os estados definitivos `sent`, `failed` e `cancelled`.
