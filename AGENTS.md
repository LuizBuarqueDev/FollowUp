# Instruções para agentes do FollowUp

Responda e documente em português do Brasil. Use nomes de código e de contratos em inglês, conforme os documentos do projeto.

## Antes de implementar

1. Localize a tarefa no [roteiro](docs/roadmap.md) e leia suas dependências e critérios de aceite. Para uma demanda nova, use o [modelo de tarefa](docs/templates/tarefa.md) quando for preciso registrar decisões ou dividir o trabalho.
2. Leia a [especificação do módulo](docs/specs/README.md) e consulte [arquitetura](docs/arquitetura.md), [dados](docs/modelo-de-dados.md) e [contratos](docs/contratos.md) conforme as interfaces afetadas.
3. Distinga as regras do produto das decisões iniciais de implementação e das validações pendentes. Ao mudar um contrato ou comportamento, atualize o documento responsável e os consumidores afetados na mesma entrega.

## Regras transversais

- Resolva o vendedor no backend a partir da identidade autenticada ou da instância registrada. Em operações do grupo, confirme também o grupo vinculado e o remetente autorizado antes de consultar ou alterar dados.
- Descarte mensagens privadas, eventos de outros grupos e respostas do próprio FollowUp antes de acionar regras de negócio. Use fixtures sanitizadas com contas e contatos fictícios.
- Mantenha os agendamentos e o histórico no PostgreSQL. Uma tarefa agendada do Coolify dispara o processamento periódico, e o backend decide elegibilidade, reserva, retentativa e resultado.
- Trate reentrega, chamadas concorrentes e reinícios como caminhos esperados. Confirme a origem e o formato dos eventos no Evolution fixado antes de mapear o payload para o domínio.
- Proteja QR Codes, tokens, credenciais e dados pessoais. Use referências e dados fictícios em commits, logs e evidências de validação.

## Ao entregar uma tarefa

- Execute as verificações disponíveis para os critérios afetados. Para integração, exercite primeiro o contrato com serviço simulado ou fixture e registre a validação real quando ela fizer parte do aceite.
- Registre o ID da tarefa, o comportamento entregue, os resultados observados e as validações que ainda dependem de contas, serviços ou hardware. Atualize o roteiro ao concluir a entrega.
