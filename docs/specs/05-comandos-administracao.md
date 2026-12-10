# 05 · Comandos e administração

Módulo 9 · Tarefa `FU-08`

O grupo de gerenciamento é a interface de operação do vendedor. O backend aplica as mesmas validações de instância, grupo e remetente usadas no cadastro de contatos.

## Comandos do vendedor

| Comando | Comportamento |
| --- | --- |
| `AJUDA` | Mostra os comandos e como selecionar um cliente. |
| `LISTAR` | Lista os acompanhamentos do vendedor com nome, referência, estado e vencimento. |
| `PRAZO <dias> <ref>` | Define o vencimento para o instante de aceitação do comando mais o número de dias informado. Exemplo `PRAZO 30 F123`. |
| `ADIAR <dias> <ref>` | Soma o número de dias ao vencimento já registrado. Exemplo `ADIAR 7 F123`. |
| `REMOVER <ref>` | Cancela o acompanhamento futuro e preserva o histórico. Exemplo `REMOVER F123`. |
| `MODELO` | Exibe o modelo de acompanhamento vigente. |

Os dias devem ser inteiros positivos dentro do limite aceito pelo backend. A referência retornada por `LISTAR` é única no escopo do vendedor. Comandos com referência ausente, ambígua, inválida ou de outro vendedor respondem com orientação sem alterar registros. Um acompanhamento em envio ou reconciliação requer tratamento da operação antes de aceitar alteração de prazo. A remoção vale para o trabalho ainda não disparado e preserva o registro de tentativas em curso. A sintaxe com referência de `LISTAR` é uma decisão inicial do MVP.

## Operação administrativa

O painel autenticado começa em `FU-03` com o ciclo de vida dos vendedores e a emissão de links. Em `FU-08`, completar as configurações de prazo global e de modelos, o gerenciamento de instâncias e a consulta de falhas de envio. A operação registra e revoga o consentimento por vendedor e cliente. Deve guardar a origem e a data da autorização com uma referência mínima de evidência e verificar o efeito da revogação sobre o agendamento. O formato operacional do registro deve ser validado antes de usar contatos reais.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| CMD-01 | Executar os seis comandos pelo grupo vinculado e conferir as respostas e os registros alterados no escopo correto. |
| CMD-02 | Repetir um evento de `ADIAR` e verificar uma única alteração. Testar ausência de referência, referência de outro vendedor e valor de dias inválido sem alteração de registros. |
| ADM-01 | Com credencial administrativa, configurar prazo e modelo, desativar e reativar vendedor, emitir link e consultar estado da instância e falhas de envio. Verificar que a credencial de conexão do vendedor é recusada nessas operações. |
