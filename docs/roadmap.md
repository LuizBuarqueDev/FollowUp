# Roteiro de desenvolvimento

Cada tarefa referencia o aceite correspondente e pode ser entregue em etapas menores que mantenham os contratos testáveis. A criação e o vínculo do vendedor no backend começam em `FU-02`, e `FU-03` completa as regras de ciclo de vida e o isolamento dos dados.

`FU-01` está implantada no Coolify do servidor local. A rotina de backup diário está configurada para 03h no horário de Brasília. A stack do projeto contém FastAPI, PostgreSQL, Evolution API, Redis e Nginx.

Os testes de desenvolvimento confirmaram o isolamento de bancos e rotas, a persistência após recriar os containers e a restauração em outro projeto Docker. A rota DuckDNS → VPS Oracle → WireGuard → Coolify foi validada por HTTPS com certificado confiável, retorno `405` em `HEAD /v1/connection` e bloqueio de `/internal/health` com `404`. Na homologação, seguem pendentes a verificação após reinício do servidor local, a persistência das regras de encaminhamento após reinício da VPS e a medição sob carga representativa. [Procedimento de implantação](../infra/README.md#implantar-na-vm-com-coolify).

Na validação local da rota pública `/health`, `GET` e `HEAD` retornaram `200` pelo Nginx. Com o PostgreSQL parado, o `GET /health` continuou respondendo `200`, e a checagem privada retornou `503`. Após implantar a revisão `67c6b28` no Coolify, `GET` e `HEAD /health` retornaram `200` por HTTPS no domínio DuckDNS. O acesso público a `/internal/health` retornou `404`.

| ID | Entrega | Depende de | Aceite |
| --- | --- | --- | --- |
| `FU-01` | Definir Compose, versões, redes, persistência, limites e rotina de backup. Validar a stack localmente e implantar na VM com Coolify para homologação inicial. | Acesso à VM na etapa de implantação | [INF-01 a INF-03](specs/01-infraestrutura.md#critérios-de-aceite) |
| `FU-02` | Criar cadastro mínimo de vendedor e emissão de link, implementar conexão e reconexão por QR com a página Next.js. | `FU-01` | [CON-01 a CON-04](specs/02-conexao.md#critérios-de-aceite) |
| `FU-03` | Entregar painel de vendedores, senhas de exibição única e login com QR Code automático. Completar vínculo, ciclo de vida, propriedade e isolamento dos dados. | `FU-02` | [VEN-01 e VEN-02](specs/03-vendedores-grupos-contatos.md#critérios-de-aceite) |
| `FU-04` | Provisionar grupo, registrar o vínculo e enviar instruções após a conexão. Validar o escopo de eventos autorizados. | `FU-03`, `VAL-01` e evidências de autoria da `VAL-02` | [GRP-01 e GRP-02](specs/03-vendedores-grupos-contatos.md#critérios-de-aceite) |
| `FU-05` | Normalizar cartões encaminhados, deduplicar o cadastro e gravar o agendamento inicial junto ao contato. | `FU-04`, `VAL-02` | [CT-01 e CT-02](specs/03-vendedores-grupos-contatos.md#critérios-de-aceite) |
| `FU-06` | Criar consulta e reserva de vencidos no backend e configurar a tarefa periódica no Coolify. Exercitar a execução com adaptador simulado. | `FU-05` | [AGE-01 e AGE-02](specs/04-agendamento-envio.md#critérios-de-aceite) |
| `FU-07` | Integrar envio, modelo inicial, registro administrativo mínimo de consentimento, histórico e política de retentativa e conciliação. | `FU-06` | [ENV-01 a ENV-03](specs/04-agendamento-envio.md#critérios-de-aceite) |
| `FU-08` | Implementar os comandos do grupo e completar as operações administrativas privadas. | `FU-07` | [CMD-01, CMD-02 e ADM-01](specs/05-comandos-administracao.md#critérios-de-aceite) |
| `FU-09` | Instrumentar alertas e validar acesso, falhas, reinício e restauração. Medir recursos na VM com Coolify. | `FU-08`, `VAL-04` | [SEG-01 e OPS-01 a OPS-03](specs/06-seguranca-operacao.md#critérios-de-aceite), [INF-04](specs/01-infraestrutura.md#critérios-de-aceite) |

Em `FU-03` e `FU-04`, verifique antecipadamente o isolamento das entidades e fluxos já disponíveis. Complete os cenários de aceite que dependem de clientes e histórico assim que `FU-05` e `FU-07` disponibilizarem esses registros. As dependências do roteiro representam a ordem de integração das entregas. Provas com serviços simulados podem avançar enquanto o ambiente externo estiver pendente.

Em `FU-02`, o frontend Next.js de conexão e reconexão está no diretório `frontend/`. O build de produção e a checagem de tipos passaram. No Chromium, uma API simulada confirmou a leitura e remoção do token do fragmento, a exibição e a renovação do QR Code, a confirmação de conexão, a reconexão, os estados HTTP `401`, `403`, `429` e `503` e a exibição em tela móvel.

O deploy do commit `40491fe` falhou após a compilação com `STATIC_BUILD_NO_OUT_DIR`. O arquivo `frontend/vercel.json` define o preset Next.js e o diretório de saída padrão. O CLI da Vercel 68.9.0 gerou `.vercel/output` em Linux com essas definições, mesmo com um projeto simulado configurado com saída `public`. A publicação da correção na Vercel está pendente.

A organização interna do frontend de `FU-02` separa a rota, os componentes compartilhados e os módulos de apresentação, sessão e API da conexão. CSS Modules mantêm os estilos próximos dos componentes. O build e a checagem de tipos passaram, o Chromium repetiu o fluxo com a API simulada e as capturas de referência de desktop e celular ficaram idênticas.

O serviço de conexão concentra a credencial, os métodos HTTP e a validação da resposta do FastAPI. Os hooks cuidam do link temporário e da sessão. Após essa separação, o build e a checagem de tipos passaram, e os testes no Chromium com API simulada confirmaram também a rejeição de QR externo e de estado desconhecido, a retentativa de consulta e a retomada da conexão.

O backend de `FU-02` implementa cadastro mínimo, emissão e revogação de links, migrações e `/v1/connection`. Em Docker local, PostgreSQL, Redis, FastAPI e Nginx com um Evolution simulado validaram autenticação, CORS, renovação de QR, chamadas simultâneas, recuperação após falha na criação, reconexão e isolamento de números entre dois vendedores. O Chromium também percorreu a página Next.js integrada a essa stack. No Evolution real v2.3.8, a criação de instância sem pareamento, a consulta de estado e os campos da lista de instâncias foram confirmados. A homologação de `CON-01` a `CON-04` depende da publicação no Coolify e na Vercel com CORS configurado e de duas contas de teste reais do WhatsApp.

Em `FU-03`, o painel Material UI permite cadastrar, listar, desativar, reativar e arquivar vendedores e emitir links de conexão. O TypeScript e o empacotamento com o CLI da Vercel 68.9.0 passaram após a correção das propriedades do Material UI. No Chromium com FastAPI, PostgreSQL, Redis e Nginx locais, passaram o login, o fluxo de gerenciamento, a revogação imediata dos links e o logout. A API também foi verificada quanto ao limite de tentativas de login, à separação de credenciais e à preservação do vínculo da instância após arquivar. A publicação do painel depende do deploy corrigido, da configuração da chave de serviço e da criação do primeiro administrador. Os casos de aceite que usam clientes, grupos e histórico de envios seguem as dependências do roteiro.

Ainda em `FU-03`, o painel passou a emitir senhas de vendedores com exibição única. A migração de cadastros existentes, o armazenamento de hash Argon2id e a revogação de sessões foram validados.

O fluxo atual de `FU-03` gera senhas de oito dígitos com botão de cópia e solicita o QR Code automaticamente após o login. A emissão de links foi removida. Links antigos seguem válidos até expirar ou serem revogados. O build, o TypeScript e o teste no Chromium com Evolution simulado passaram. Foram validados zeros à esquerda, a cópia da senha, a renovação do QR, o reaproveitamento de uma conexão aberta, o isolamento de duas contas e a revogação de sessões ao trocar a senha. A publicação dessa alteração e a homologação com contas reais de WhatsApp seguem pendentes.

Em `FU-03`, a região do QR Code na página inicial abre o login do vendedor. O build passou e o Chromium confirmou a navegação por clique e teclado.

O login de `FU-03` usa o nome cadastrado, salvo sem acentos, e a janela de geração mostra apenas a senha e a ação de cópia. A página inicial, os formulários, o painel e os estados da conexão ganharam ícones. Passaram o build, a checagem de tipos e os testes locais da migração com homônimos, da preservação de senhas e vínculos, da remoção dos códigos antigos e do cadastro concorrente. No Chromium, passaram o login com e sem acentos, a cópia da senha e a geração automática do QR Code com Evolution simulado.

O responsável confirmou o login do vendedor e o fluxo do QR Code no ambiente implantado. A homologação de isolamento com duas contas reais segue pendente.

O painel de `FU-03` exibe o UUID completo do vendedor e formata telefones brasileiros com espaços. O Chromium confirmou a exibição em desktop e celular com dados fictícios, incluindo telefones de oito e nove dígitos, número internacional e conta sem telefone.

No painel de `FU-03`, o UUID fica no menu **Ver UUID**, com botão de cópia na janela. O Chromium confirmou a cópia do identificador completo, a navegação por teclado e a exibição em celular para contas ativas e arquivadas.

Em `FU-04`, o comando privado do backend provisiona o grupo de um vendedor ativo com conexão confirmada e grava o vínculo antes de enviar as boas-vindas. O PostgreSQL e o Evolution simulado confirmaram o isolamento entre dois vendedores, título, descrição, boas-vindas, reconexão e exclusão mútua de execuções simultâneas. Também foram testadas a espera após falha de consulta e a revisão após resposta ambígua ou interrupção durante o envio. O responsável confirmou que o grupo de um vendedor foi criado no WhatsApp real. A composição do grupo, as permissões e a recuperação após resposta ambígua seguem pendentes na `VAL-01`. A ingestão e o aceite de `GRP-02` dependem das evidências de origem e autoria da `VAL-02`. [Procedimento de homologação e tarefa do Coolify](../infra/README.md#provisionar-grupos-de-gerenciamento).

O escopo de `GRP-02` exige validar a instância, o ID exato do grupo e a autoria do titular antes de interpretar o conteúdo. O piloto de criação do grupo mantém a entrada de mensagens desabilitada. Na validação local, o backend e o Nginx responderam `404` ao POST de um evento fictício de conversa privada. A configuração de criação de instância foi verificada com chamada simulada, com leitura automática e sincronização do histórico completo desligadas.

No piloto de `FU-04`, o vínculo continuou como `complete` depois que o grupo foi apagado no WhatsApp. A opção `--replace-missing` verifica se o titular ainda participa do grupo e, quando confirma a saída, mantém o vínculo anterior no histórico e provisiona outro. Os testes locais passaram com uma base que já tinha grupos, Evolution simulado, falha de consulta, titular divergente e chamadas concorrentes. A substituição ainda precisa ser validada no WhatsApp real.

Uma tentativa de substituição no piloto de `FU-04` falhou na verificação do Evolution antes de trocar o vínculo. A consulta da lista passou a usar um timeout de 45 segundos e a informar separadamente falhas de conexão e de listagem. No teste local, uma lista que levou 5,3 segundos permitiu concluir a substituição. Uma falha do Evolution e uma desativação durante a consulta preservaram o vínculo. Após a publicação, o comando manual de substituição retornou `complete` no ambiente real. A primeira criação pela tarefa agendada do Coolify segue pendente de validação.

No WhatsApp real, a primeira tentativa manual de substituição terminou em `complete` e a segunda entrou em `review_create`. O executor de `FU-04` passou a revalidar o grupo após uma nova conexão confirmada e a substituí-lo após duas verificações de ausência. Nos testes locais, o PostgreSQL e o Evolution simulado confirmaram a preservação de grupos acessíveis, a criação única de um substituto, o reinício da verificação após falha e a recuperação de um vínculo conhecido em revisão.

No ambiente implantado, a recuperação de `review_create` terminou em `complete`. O Evolution retornou o grupo vinculado e o PostgreSQL registrou a aceitação das boas-vindas. A tarefa **Provisionar grupos do FollowUp** ficou ativa a cada minuto no container `backend` e sua primeira execução automática terminou em sucesso.

No teste real de saída do grupo e reconexão pelo QR Code, a tarefa do Coolify verificou a ausência em dois ciclos elegíveis e concluiu a recriação cerca de três minutos após a reconexão. O Evolution confirmou acesso ao novo grupo. O PostgreSQL preservou o vínculo anterior no histórico e registrou as boas-vindas para o único grupo vigente.

O intervalo mínimo entre as verificações foi reduzido para 30 segundos. Com PostgreSQL e Evolution simulado, o ciclo que chegou 49 segundos após a primeira confirmação já criou um único substituto. Esse intervalo reproduz o que foi observado entre dois ciclos no teste real. A medição em produção com o novo intervalo segue pendente.

Em `FU-04`, a criação e a verificação automáticas passaram a depender de um QR Code emitido pelo FollowUp e de seu pareamento confirmado. O teste com PostgreSQL, Redis e Evolution simulado confirmou a primeira criação, o reaproveitamento de um grupo acessível, a substituição após novo pareamento e o encerramento de uma verificação inconclusiva. A retomada da conexão sem QR Code e os ciclos sem trabalho registrado ficaram sem chamadas ao Evolution. A validação dessa mudança no Coolify segue pendente.

O FastAPI passou a iniciar o executor de grupos no próprio processo. Um teste HTTP com PostgreSQL, Redis e Evolution simulado confirmou o disparo após o commit do pareamento, a resposta da API antes da criação do grupo, a exclusão mútua com uma execução manual e a retomada de trabalho pendente após reiniciar. A publicação dessa mudança e a desativação da tarefa antiga de grupos no Coolify seguem pendentes.

## Validações externas

| ID | Quando | Evidência de conclusão |
| --- | --- | --- |
| `VAL-01` | Após a primeira conexão real, antes de concluir `FU-04`. | Versão e cenário registrados. Confirmar criação de grupo, participantes mínimos, permissões, identificador retornado e possibilidade de localizar o grupo após resposta ambígua. A [referência de criação de grupo do Evolution](https://skmtc.dev/evolution-foundation/apis/evolution-api-3/docs/group/create/:instance/post) lista participantes no contrato. A composição efetivamente permitida precisa de teste. |
| `VAL-02` | Assim que houver grupo de teste e antes de habilitar a ingestão real em `FU-05`. | Usar contas de teste e dados fictícios para validar cartão encaminhado, texto, conversa privada, outro grupo, autoria do titular e mensagens do FollowUp na mesma sessão. Confirmar a origem do evento, a identificação da conversa e do remetente, a deduplicação e o descarte fora do grupo vinculado antes de registrar conteúdo. [Referência de webhooks do Evolution](https://github.com/evolution-foundation/evolution-docs/blob/main/docs/02-Configuration/Webhooks.md). |
| `VAL-03` | Após `FU-07`, antes de habilitar o envio em produção. | Confirmar o recebimento de um follow-up após 14 dias com contas de teste autorizadas, verificar a sessão, o consentimento e o comportamento do provedor. Registrar o método de consentimento e revogação do piloto e a decisão sobre o uso do Evolution para produção. |
| `VAL-04` | Iniciar em `FU-01` e repetir com a stack completa. | Rodar na VM com Coolify e registrar CPU, RAM e disco em repouso e durante conexão, recebimento de eventos, agendamento e envio. Comparar com a capacidade instalada e verificar persistência em redeploy e reinício. Repetir a medição no Core 2 Duo se ele for usado como host. |

A preparação local de `FU-01` pode avançar antes do acesso à VM. O aceite da tarefa inclui o deploy de teste no Coolify. A homologação de produção inclui a publicação da página na Vercel, as quatro validações externas e os casos de recuperação de `FU-09`.
