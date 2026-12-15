# 05 · Comandos e administração

Módulo 9 · Tarefa `FU-08`

O grupo de gerenciamento é a interface de operação do vendedor. O backend aplica as mesmas validações de instância, grupo e remetente usadas no cadastro de contatos.

## Comandos do vendedor

| Comando | Comportamento |
| --- | --- |
| `30` | Respondendo ao cartão, muda o vencimento para daqui a 30 dias. Com referência da fila, use `30 F123`. Também aceita `ALTERAR 30` e `PRAZO 30`. |
| `rm` | Respondendo ao cartão, retira o acompanhamento da fila e apaga os dados após concluir o cancelamento. Para cadastrar novamente, compartilhe o cartão. Com referência da fila, use `rm F123`. Também aceita `REMOVER`. |
| `ls` | Mostra a fila atual, ordenada pelo vencimento, sem precisar responder a um cartão. Também aceita `LISTAR`. |
| `?` | Mostra a lista de comandos. Também aceita `AJUDA`. A mesma lista aparece nas boas-vindas de um grupo novo. |

O prazo aceita de 1 a 3.650 dias de 24 horas. A fila mostra o código do acompanhamento, o nome, o telefone e o tempo restante. O código é único no escopo do vendedor. O cartão citado deve ser aquele que originou o acompanhamento vigente. Um cartão ambíguo ou uma referência inválida gera orientação. O prazo pode ser alterado quando o acompanhamento aguarda envio ou autorização. A remoção cancela o que ainda não foi enviado. Uma tentativa incerta fica disponível até ser conciliada. Após alterar ou remover, a resposta mostra a fila atualizada.

## Operação administrativa

O painel autenticado começa em `FU-03` com o ciclo de vida dos vendedores e a geração de senhas. Em `FU-08`, completar as configurações de prazo global e de modelos, o gerenciamento de instâncias e a consulta de falhas de envio. A operação registra e revoga o consentimento por vendedor e cliente. Deve guardar a origem e a data da autorização com uma referência mínima de evidência e verificar o efeito da revogação sobre o agendamento. O formato operacional do registro deve ser validado antes de usar contatos reais.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| CMD-01 | Criar um grupo e conferir a lista nas boas-vindas. No grupo vinculado, pedir `?` e `ls`, alterar um prazo e remover um acompanhamento por resposta ao cartão ou pelo código da fila. Conferir a lista atualizada, com nome, telefone, código e tempo restante. |
| CMD-02 | Reentregar comandos de alteração e remoção e verificar um único efeito. Compartilhar novamente um cartão removido e conferir a exclusão dos dados anteriores, o novo prazo e o consentimento pendente. Testar valores inválidos, citações de outros grupos, códigos de outros vendedores e acompanhamentos em envio ou revisão. |
| ADM-01 | Com credencial administrativa, configurar prazo e modelo, desativar e reativar vendedor, gerar senha e consultar estado da instância e falhas de envio. Verificar que a sessão do vendedor é recusada nessas operações. |
