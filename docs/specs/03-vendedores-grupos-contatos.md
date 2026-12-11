# 03 · Vendedores, grupos e contatos

Módulos 4, 5 e 6 · Tarefas `FU-03`, `FU-04` e `FU-05`

## Vendedores

- Registrar o nome do vendedor, o telefone vinculado, a data de cadastro e as relações com instância e grupo. A habilitação administrativa do vendedor e o estado da conexão são independentes.
- Restringir cada leitura e alteração ao seu vendedor. Desativar ou arquivar preserva clientes, agendamentos e histórico. Um vendedor desativado fica inelegível a novos cadastros, comandos e envios.
- Permitir que um administrador autenticado cadastre, liste, desative, reative e exclua contas pelo painel. A exclusão arquiva a conta. A desativação e o arquivamento encerram as sessões do vendedor.
- O vendedor entra com o nome cadastrado, salvo sem acentos. A unicidade considera contas ativas e desativadas e ignora diferenças de maiúsculas e minúsculas. Se cadastros antigos ficarem com o mesmo nome após a migração, o mais antigo mantém o nome e os demais recebem o próximo número disponível ao final. O administrador gera a primeira senha ou uma substituta pelo painel. A janela mostra apenas a senha de oito dígitos, uma única vez e com opção de copiar. Uma nova senha revoga as sessões anteriores. O acesso do vendedor limita-se à conexão do WhatsApp, com QR Code solicitado automaticamente após o login.

## Grupos de gerenciamento

- Após a primeira conexão confirmada, criar um grupo por vendedor pelo Evolution. Usar o título `Gerenciador de Clientes — <nome>` e definir uma descrição que instrua o vendedor a encaminhar contatos escolhidos para acompanhamento.
- Persistir o identificador do grupo antes de enviar a mensagem de boas-vindas. A mensagem explica o encaminhamento e informa o prazo padrão vigente. Em caso de reentrega do evento ou reconexão, reutilizar o grupo vinculado e preservar o resultado do envio das instruções.
- Se o resultado da criação ou do envio das instruções for incerto, consultar o provedor quando possível ou encaminhar para revisão operacional. Preservar o estado até confirmar o resultado antes de repetir uma ação externa.
- Processar mensagens apenas do grupo associado à instância e de remetentes autorizados. O vendedor titular é o único remetente autorizado no MVP. Diferenciar mensagens dele de respostas do próprio FollowUp por identificadores rastreáveis mesmo quando ambos usam a mesma sessão. Validar essa distinção antes de habilitar o processamento real.

## Cadastro de contatos

- Aceitar um cartão de contato encaminhado que o adaptador reconheça no payload da versão adotada. Validar a indicação de encaminhamento e os campos usados para extrair e normalizar o telefone. Texto avulso, contatos inválidos, mensagens privadas e eventos de outros grupos ficam fora do fluxo de cadastro.
- Registrar o evento, o contato e o agendamento inicial de forma atômica. O cadastro guarda nome, telefone, vendedor e data de inclusão. A confirmação no grupo informa o contato cadastrado e seu prazo após a gravação.
- Para um contato já cadastrado pelo mesmo vendedor, informar a situação atual e preservar vencimento e histórico. Permitir o mesmo telefone em cadastros de vendedores distintos. O encaminhamento, por si só, mantém o consentimento pendente.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| VEN-01 | Cadastrar dois vendedores e comprovar o isolamento de clientes, grupos e histórico, inclusive em tentativas de consulta ou alteração cruzada. |
| VEN-02 | Desativar um vendedor com histórico e acompanhar a preservação dos registros e o bloqueio de novos efeitos. |
| GRP-01 | Conectar a conta, verificar título, descrição, vínculo e mensagem de boas-vindas. Reentregar o evento e reconectar a conta mantendo um único grupo. |
| GRP-02 | Enviar eventos de outro grupo, remetente não autorizado, conversa privada e resposta do FollowUp. Verificar a ausência de processamento de negócio em todos eles. |
| CT-01 | Encaminhar cartão de contato e verificar nome, telefone normalizado, vendedor, data, agendamento inicial e confirmação no grupo. Enviar texto com telefone e verificar que o cadastro continua igual. |
| CT-02 | Reentregar o mesmo evento e depois encaminhar novamente o mesmo contato. O primeiro vendedor permanece com um cadastro e seu vencimento original. O segundo pode cadastrar o mesmo telefone de forma independente. |
