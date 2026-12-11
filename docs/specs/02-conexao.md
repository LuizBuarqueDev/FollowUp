# 02 · Conexão com o WhatsApp

Módulos 2 e 3 · Tarefa `FU-02`

## Fluxo

1. O vendedor abre o link de conexão individual emitido pela operação ou pela própria área do vendedor autenticado. O backend identifica o vendedor por essa credencial temporária.
2. Ao iniciar a conexão, o backend reserva um identificador estável para a instância do vendedor e cria ou recupera a instância correspondente no Evolution.
3. A página exibe o QR Code retornado pelo backend, consulta o estado e solicita outro QR Code após a expiração. Após escanear, o vendedor vê a confirmação quando o backend confirmar a conexão e vincular o número.
4. Se a sessão cair, o backend atualiza o estado. O vendedor pode reconectar a mesma instância com um link válido. A troca do número originalmente vinculado fica sob controle administrativo. Se o número já estiver em outro vínculo operacional, o backend recusa a nova associação e preserva o vínculo existente.

O QR Code e o estado ficam disponíveis apenas para a credencial temporária daquele vendedor. A página exibe os estados inicial, aguardando leitura, conectado, desconectado, erro e link expirado, seguindo o [contrato de conexão](../contratos.md#conexão-com-o-whatsapp). A interface é dedicada à conexão.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| CON-01 | Conectar duas contas a partir de links distintos e confirmar que número, estado e sessão ficam associados ao vendedor correto. |
| CON-02 | Expirar o QR Code e confirmar que a página solicita outro. Expirar a credencial de conexão e confirmar que a página orienta o vendedor a obter um novo link. |
| CON-03 | Desconectar e reconectar a mesma conta, preservando a associação. Repetir chamadas simultâneas de conexão e observar uma instância por vendedor. |
| CON-04 | Completar o fluxo pelo navegador, inclusive nos estados de espera e sucesso. Verificar que a página e suas respostas expõem somente o estado e o QR da sessão autorizada, sem credenciais administrativas. |
