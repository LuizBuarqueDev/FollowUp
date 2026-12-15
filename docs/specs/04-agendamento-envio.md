# 04 · Agendamento e envio

Módulos 7 e 8 · Tarefas `FU-06` e `FU-07`

## Agendamento

- Criar um agendamento no cadastro de um cliente, incluindo um novo compartilhamento depois de um encerramento definitivo. Calcular o vencimento a partir do compartilhamento e do prazo global, que começa em 14 dias corridos. Armazenar instantes em UTC e tratar cada dia de prazo como 24 horas no MVP. Alterações globais afetam novos agendamentos. Alterações individuais seguem a [especificação de comandos](05-comandos-administracao.md).
- O ambiente local inicializa o banco com um prazo de dois minutos para novos agendamentos de teste. O ajuste de teste fica no PostgreSQL e pode ser alterado pelo [comando do backend](../../infra/README.md#testar-o-cadastro-de-contatos). Agendamentos já gravados preservam o vencimento original.
- O PostgreSQL guarda o vencimento (`due_at`) e o instante da próxima retentativa (`next_attempt_at`), quando aplicável. Um executor iniciado pelo FastAPI aciona o [processamento periódico em lotes](../contratos.md#processamento-periódico-de-acompanhamentos).
- A reserva de um item é atômica, com prazo de expiração para recuperação. Apenas o processamento que ainda detém a reserva pode registrar a tentativa de envio. A reserva expirada pode voltar à fila se a tentativa externa ainda não tiver sido registrada.

## Envio

- Na hora de disparar, verificar novamente vendedor habilitado, consentimento válido, estado do acompanhamento e sessão conectada. Usar a instância vinculada ao vendedor e o modelo configurado pelo administrador. O envio elegível é automático.
- Manter pendente e reagendar a verificação quando a sessão estiver desconectada. Para falhas temporárias com rejeição confirmada, a política de retentativa deve estabelecer intervalo, limite e tratamento da falha definitiva. Agendamentos vencidos sem consentimento ficam bloqueados até existir autorização válida. Uma revogação cancela o trabalho ainda não enviado e impede novos disparos enquanto uma tentativa em curso aguarda resultado. A última verificação antes da chamada externa considera a revogação e os pedidos de cancelamento.
- Gravar a intenção de envio com identificador próprio antes da chamada externa. Ao receber confirmação de aceite do provedor, registrar sua referência quando disponível e encerrar o agendamento como `sent`. Registrar a condição de entrega separadamente se o provedor oferecer confirmação específica.
- Em timeout com aceite desconhecido, ou recuperação após queda com uma tentativa externa aberta, registrar `uncertain`. A operação deve reconciliar o resultado usando evidência do provedor ou tratar a pendência manualmente. A retentativa automática exige evidência de que a mensagem anterior não foi aceita.
- Cada agendamento admite um envio aceito. Após o encerramento definitivo, o executor remove os dados de contato e acompanhamento. Um novo compartilhamento cria um agendamento com consentimento pendente. O executor verifica o consentimento vigente antes de cada envio.
- Excluir da reserva qualquer acompanhamento com tentativa aceita, aberta ou em conciliação, inclusive quando o item reaparecer na fila.
- Durante o piloto, registrar a autorização pelo comando privado `app.followup_admin`. Se o prazo de dois minutos já passou quando a autorização for concedida, o executor reavalia o item no ciclo seguinte. A configuração do prazo continua no PostgreSQL.

## Mensagem padrão

> Olá, tudo bem?
>
> Gostaria de saber se ainda tem interesse em dar continuidade à nossa negociação.
>
> Fico à disposição!

O deploy ativa esta versão nas instalações que usam o padrão do sistema. Mensagens configuradas por administradores permanecem vigentes. O registro da versão de uma tentativa permanece enquanto ela for necessária ao processamento ou à conciliação.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| AGE-01 | Criar agendamento com prazo curto em teste e confirmar que o executor do backend o processa no primeiro ciclo após o vencimento. Reiniciar antes do vencimento e confirmar que o mesmo item é retomado. |
| AGE-02 | Disparar dois ciclos concorrentes para o mesmo item e confirmar uma única reserva válida. Expirar uma reserva sem tentativa aberta e verificar a retomada. |
| ENV-01 | Realizar envio elegível pela conta vinculada e registrar o aceite do provedor. Repetir a consulta e observar um único envio. Confirmar o recebimento com uma conta de teste no piloto. |
| ENV-02 | Testar envio vencido com sessão desconectada, vendedor desativado, consentimento pendente e consentimento revogado. Confirmar zero chamadas externas nesses cenários e retentativa apenas quando elegível. |
| ENV-03 | Simular rejeição temporária confirmada, falha definitiva e timeout com aceite desconhecido. Conferir retentativa programada, registro da falha e reconciliação sem reenvio automático, respectivamente. Repetir o último cenário com queda entre a chamada e a gravação do resultado. |
