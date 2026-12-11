# 02 · Conexão com o WhatsApp

Módulos 2 e 3 · Tarefa `FU-02`

## Fluxo

1. O vendedor entra em `/seller/login` com o nome cadastrado e a senha gerada no painel. O login aceita variações de acentos e de maiúsculas e minúsculas. A área do vendedor solicita a conexão automaticamente usando a sessão autenticada.
2. Ao iniciar a conexão, o backend reserva um identificador estável para a instância do vendedor e cria ou recupera a instância correspondente no Evolution.
3. A página exibe o QR Code retornado pelo backend, consulta o estado e solicita outro QR Code após a expiração. Após escanear, o vendedor vê a confirmação quando o backend confirmar a conexão e vincular o número.
4. Se a conexão cair, o backend atualiza o estado. O vendedor autenticado pode reconectar a mesma instância. A troca do número originalmente vinculado fica sob controle administrativo. Se o número já estiver em outro vínculo operacional, o backend recusa a nova associação e preserva o vínculo existente.

O QR Code e o estado ficam disponíveis para a sessão daquele vendedor. A página exibe os estados inicial, aguardando leitura, conectado, desconectado, erro e sessão expirada, seguindo o [contrato de conexão](../contratos.md#conexão-com-o-whatsapp). A interface é dedicada à conexão.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| CON-01 | Entrar em duas contas distintas e confirmar que o QR Code automático, o número, o estado e a sessão ficam associados ao vendedor correto. |
| CON-02 | Expirar o QR Code e confirmar que a página solicita outro. Expirar a sessão do vendedor e confirmar que a página solicita novo login. |
| CON-03 | Desconectar e reconectar a mesma conta, preservando a associação. Repetir chamadas simultâneas de conexão e observar uma instância por vendedor. |
| CON-04 | Completar o fluxo pelo navegador, inclusive nos estados de espera e sucesso. Verificar que a página e suas respostas expõem somente o estado e o QR da sessão autorizada, sem credenciais administrativas. |
