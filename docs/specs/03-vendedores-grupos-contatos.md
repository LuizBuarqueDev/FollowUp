# 03 · Vendedores, grupos e contatos

Módulos 4, 5 e 6 · Tarefas `FU-03`, `FU-04` e `FU-05`

## Vendedores

- Registrar o nome do vendedor, o telefone vinculado, a data de cadastro e as relações com instância e grupo. A habilitação administrativa do vendedor e o estado da conexão são independentes.
- Restringir cada leitura e alteração ao seu vendedor. A desativação suspende novos cadastros, comandos e envios e mantém os dados necessários à reativação.
- Permitir que um administrador autenticado cadastre, liste, desative, reative e exclua contas pelo painel. A exclusão encerra as sessões e apaga a conta e seus dados. A desvinculação intencional do WhatsApp apaga a instância, o grupo e a fila, e mantém o cadastro do vendedor.
- Registrar o administrador autenticado como autor do cadastro e exibir seu e-mail na gestão de vendedores. Cadastros antigos sem evidência de autoria aparecem como **Autor sem registro**.
- Oferecer a opção **Ver UUID** no menu do vendedor, com o identificador completo e um botão de cópia. Exibir o telefone brasileiro com espaços entre código do país, DDD e blocos do número local. A API conserva o telefone em E.164.
- O vendedor entra com o nome cadastrado, salvo sem acentos. A unicidade considera contas ativas e desativadas e ignora diferenças de maiúsculas e minúsculas. Se cadastros antigos ficarem com o mesmo nome após a migração, o mais antigo mantém o nome e os demais recebem o próximo número disponível ao final. O administrador gera a primeira senha ou uma substituta pelo painel. A janela mostra apenas a senha de oito dígitos, uma única vez e com opção de copiar. Uma nova senha revoga as sessões anteriores. O acesso do vendedor limita-se à conexão do WhatsApp, com QR Code solicitado automaticamente após o login.

## Grupos de gerenciamento

- Após o primeiro pareamento confirmado por QR Code, criar um grupo por vendedor pelo Evolution. Usar o título `Gerenciador de Clientes — <nome>`, respeitando o limite de 100 caracteres do WhatsApp, e definir uma descrição que instrua o vendedor a encaminhar contatos escolhidos para acompanhamento. [Central de Ajuda do WhatsApp](https://faq.whatsapp.com/3242937609289432/).
- Persistir o identificador do grupo antes de enviar a mensagem de boas-vindas. A mensagem explica o encaminhamento e informa o prazo padrão vigente. Em caso de reentrega do evento ou reconexão, reutilizar o grupo vinculado e preservar o resultado do envio das instruções.
- Se o resultado da criação ou do envio das instruções for incerto, consultar o provedor quando possível ou encaminhar para revisão operacional. Preservar o estado até confirmar o resultado antes de repetir uma ação externa.
- Na operação de substituição, verificar se o titular saiu do grupo salvo antes de provisionar outro. Manter o vínculo anterior enquanto ele for necessário para recuperar a operação e apagá-lo quando o grupo substituto estiver concluído.
- Após um novo pareamento confirmado por QR Code, o executor em segundo plano da API revisa o grupo existente. Se duas verificações em ciclos distintos indicarem que o grupo está inacessível, substituir o vínculo automaticamente. Uma reconexão sem novo QR Code fica fora do provisionamento.
- Usar apenas mensagens enviadas pelo titular no grupo de gerenciamento associado à sua instância. Validar o ID exato do grupo antes de interpretar o conteúdo. Descartar mensagens privadas e de outros grupos antes de extrair contatos, gravar conteúdo, fazer downloads, emitir confirmações de leitura ou responder. Diferenciar mensagens do titular de respostas do FollowUp por identificadores rastreáveis, inclusive quando ambos usam a mesma sessão. Manter a ingestão desabilitada até validar esses controles com contas de teste.

## Cadastro de contatos

- Ao iniciar, gerar a credencial interna do webhook ou recuperar a credencial que já estiver no PostgreSQL. Configurar automaticamente a assinatura por instância, para cada vendedor ativo que tenha titular confirmado, conexão aberta e grupo vinculado. Retomar a assinatura após um novo QR Code e respeitar a pausa operacional definida para uma instância.
- Aceitar cartões compartilhados pelo menu de contatos do WhatsApp e cartões encaminhados. Aceitar um cartão avulso ou uma lista. Validar os campos usados para extrair e normalizar o telefone e cadastrar cada telefone válido uma vez por mensagem. Texto avulso, cartões inválidos, mensagens privadas e eventos de outros grupos ficam fora do fluxo de cadastro.
- Registrar o evento, os contatos e os agendamentos iniciais de forma atômica. Depois da gravação, enviar uma mensagem com o nome, telefone, código do acompanhamento e tempo restante dos clientes na fila daquele vendedor. Apresentar os próximos vencimentos em ordem crescente, seguidos dos itens vencidos com o estado da espera.
- Para um contato já na fila do vendedor, preservar seu prazo. Quando o envio, o cancelamento ou a falha se tornar definitivo, apagar o cadastro do contato e os registros operacionais do acompanhamento. O próximo compartilhamento é um novo cadastro, com o prazo vigente e consentimento pendente. A mesma mensagem do WhatsApp é deduplicada por um registro técnico temporário. Permitir o mesmo telefone em cadastros de vendedores distintos.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| VEN-01 | Cadastrar dois vendedores e comprovar o isolamento de clientes, grupos e histórico, inclusive em tentativas de consulta ou alteração cruzada. |
| VEN-02 | Desativar um vendedor com histórico e acompanhar a preservação dos registros e o bloqueio de novos efeitos. |
| VEN-03 | Cadastrar vendedores com duas sessões administrativas e conferir o autor de cada cadastro na listagem. Verificar que cadastros antigos aparecem sem autor. |
| GRP-01 | Parear a conta por QR Code e verificar título, descrição, vínculo e boas-vindas. Reconectar sem QR Code e verificar que o executor não consulta grupos. Parear novamente com o grupo acessível para verificar que ele é reutilizado. Sair do grupo, parear pelo QR Code e verificar que a API executa um único provisionamento após confirmar a perda de acesso. Reiniciar a API com trabalho pendente e verificar a retomada. |
| GRP-02 | Enviar mensagens de teste no grupo vinculado, em outro grupo da mesma instância, em um grupo vinculado a outro vendedor e em conversa privada. Testar também remetente não autorizado, autoria incerta e resposta do FollowUp. Comprovar que só a mensagem do titular no grupo vinculado é processada e que as demais não geram leitura automática, registros de conteúdo, downloads ou respostas. |
| CT-01 | Compartilhar um cartão e uma lista pelo menu Contato e encaminhar um cartão de outra conversa. Verificar os cadastros válidos e únicos e uma resposta por mensagem com a fila ordenada e o tempo restante. Incluir um cartão repetido, um inválido e um texto com telefone para verificar o descarte. |
| CT-02 | Reentregar o mesmo evento e compartilhar o mesmo contato enquanto aguarda. Verificar um cadastro e um agendamento com o vencimento original. Após o encerramento, compartilhar novamente e conferir um novo cadastro, com novo prazo e consentimento pendente. O segundo vendedor pode cadastrar o mesmo telefone de forma independente. |
