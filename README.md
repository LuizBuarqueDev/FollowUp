# FollowUp

O FollowUp agenda mensagens de acompanhamento pelo WhatsApp do vendedor. O vendedor conecta sua conta em uma página simples, encaminha os contatos que quer acompanhar ao seu grupo de gerenciamento e consulta ou altera os prazos pelo próprio grupo. O prazo inicial é de 14 dias. O envio acontece automaticamente quando o prazo vence e a sessão do vendedor está disponível.

A infraestrutura de `FU-01` está implementada e validada localmente. A VM existente com Coolify é o destino previsto para os serviços de backend, e a página do vendedor será hospedada na Vercel. [Implantação e verificação](infra/README.md).

## Onde começar

| Documento | Conteúdo |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Instruções para agentes que vão trabalhar no repositório. |
| [Roteiro de desenvolvimento](docs/roadmap.md) | Tarefas, dependências, critérios de entrega e validações externas. |
| [Especificações do MVP](docs/specs/README.md) | Requisitos e critérios de aceite dos dez módulos. |
| [Arquitetura](docs/arquitetura.md) | Responsabilidades dos serviços e limites de acesso. |
| [Modelo de dados](docs/modelo-de-dados.md) | Entidades, vínculos e estados no PostgreSQL. |
| [Contratos de integração](docs/contratos.md) | Interfaces da página de conexão, do webhook e da tarefa agendada no Coolify. |

## Estrutura do repositório

| Pasta | Responsabilidade |
| --- | --- |
| [backend/](backend/README.md) | FastAPI, regras de negócio, migrações e testes de backend. |
| [frontend/](frontend/README.md) | Página de conexão em Next.js, React e TypeScript na Vercel. |
| [infra/](infra/README.md) | Docker Compose para o Coolify, entrada via DuckDNS, VPS Oracle e WireGuard, backup e restauração. |
| [docs/](docs/specs/README.md) | Especificações, contratos e decisões de projeto. |
