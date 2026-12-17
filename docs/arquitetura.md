# Arquitetura inicial

O FastAPI é responsável pelas regras de negócio e inicia os executores da aplicação. O PostgreSQL mantém o estado durável. O Coolify hospeda a stack, e o Evolution mantém as sessões e executa operações do WhatsApp.

```mermaid
flowchart LR
    Vendedor[Navegador do vendedor] -->|cookie de sessão| Vercel[Next.js na Vercel]
    Vercel -->|resolve o hostname da API| DNS[DuckDNS]
    DNS -.->|IPv4 público| VPS[VPS Oracle]
    subgraph Host[Servidor local gerenciado pelo Coolify]
        Proxy[Proxy do Coolify] -->|hostname da API, porta interna 8080| Ingresso[Nginx]
        Ingresso -->|conexão, saúde e administração autenticada| API[FastAPI]
        API --> DB[(PostgreSQL)]
        API -->|instância, QR, grupo e envio| Evolution[Evolution API]
        Evolution -->|webhook privado| API
    end
    VPS -->|tráfego web pelo WireGuard| Proxy
    Evolution <-->|sessões dos vendedores| WhatsApp
    Operacao[Navegador do administrador] -->|cookie de sessão| Vercel
    Vercel -->|HTTPS com chave de serviço e sessão| VPS
```

O navegador carrega a página na Vercel, e o servidor Next.js chama a API pelo hostname DuckDNS. O DuckDNS aponta para o IPv4 público da VPS Oracle, que encaminha o tráfego web pelo WireGuard ao proxy do Coolify. O proxy seleciona o Nginx do FollowUp pelo hostname. Os [contratos](contratos.md) especificam a autenticação de cada fluxo.

O perfil gratuito no Render reúne Nginx, FastAPI e Evolution em um serviço web. A Vercel usa o endereço HTTPS do Render. O webhook do Evolution usa o loopback e o cache usa a rede privada do Render. O FastAPI e o Evolution acessam o PostgreSQL do Supabase por uma conexão TLS em modo sessão. O [guia do perfil Render](../infra/render/README.md) descreve o deploy e a migração.

O backend organiza código por responsabilidade em `backend/app`. `main.py` compõe as rotas e inicia os executores. Os pacotes mantêm administração, vendedores, conexão com o WhatsApp, contatos e acompanhamentos em módulos próprios. A infraestrutura compartilhada fica em `core` e as proteções e verificações HTTP comuns ficam em `http`. [Mapa de módulos do backend](../backend/README.md#organização).

Cada módulo separa os pontos de entrada dos serviços, dos repositórios PostgreSQL e dos adaptadores externos. O serviço mantém a transação aberta durante as operações que precisam confirmar ou falhar juntas. O repositório encapsula as consultas e bloqueios usados nessa transação. Workers chamam os mesmos serviços de suas áreas.

| Componente | Limite de responsabilidade |
| --- | --- |
| Next.js | Página de conexão do vendedor e painel de administração. O servidor Next.js intermedeia as chamadas autenticadas. |
| FastAPI | Identidade, autorização, validação de eventos, configuração, operações administrativas, reserva e execução de envios. |
| PostgreSQL | Vínculos por vendedor, deduplicação de eventos, registro de consentimento e estado dos agendamentos e tentativas. |
| Evolution API | Criação e consulta de instâncias, QR Code, eventos do WhatsApp, operações de grupo e envio. O FastAPI isola suas particularidades em um adaptador. |
| Redis | Cache do Evolution. O backend usa uma base lógica distinta para QR Codes temporários e limite de chamadas da conexão. |
| Coolify | Implanta a stack, encaminha o hostname da API para o Nginx e executa tarefas agendadas dentro dos containers do projeto. |
| DuckDNS, VPS Oracle e WireGuard | O DuckDNS resolve o hostname público. A VPS recebe as requisições e encaminha o tráfego web até o servidor local pelo WireGuard. |
| Nginx | Aplica os limites de rota e método antes do FastAPI. |

## Limites de acesso

- Associar o hostname público apenas ao serviço `ingress` no Coolify. O Nginx permite `GET` e `HEAD` em `/health`. Os links antigos usam `/v1/connection` com a origem da Vercel autorizada para CORS.
- O Nginx permite as rotas de contas listadas no contrato e o FastAPI exige a chave de serviço do Next.js e valida a sessão para cada operação protegida. Restringir webhook, processamento de acompanhamentos, saúde interna, ferramentas de documentação e criação de administradores à rede privada.
- Resolver o vínculo do vendedor antes de chamar o domínio. Na entrada por grupo, conferir instância, grupo e remetente e descartar conteúdo que esteja fora do fluxo autorizado antes da persistência.

## Decisões para o MVP

- A área do vendedor usa a sessão autenticada para solicitar o QR Code ao servidor Next.js, que encaminha a operação ao FastAPI. O FastAPI valida senhas, sessões e permissões dos dois tipos de conta.
- O FastAPI inicia o executor de grupos em segundo plano. O PostgreSQL acorda o executor após a confirmação do pareamento por QR Code e guarda os trabalhos pendentes para retomada após falhas ou reinícios. O backend gera e guarda a credencial do webhook no PostgreSQL e configura a assinatura de mensagens por instância quando o vendedor tem conexão confirmada e grupo vinculado. O backend concentra as reservas, as chamadas ao Evolution e a classificação de resultados incertos.
- O FastAPI inicia também o executor de acompanhamentos, que retoma os itens vencidos a partir do PostgreSQL e registra o resultado do envio pelo Evolution.
- A imagem do Evolution consulta a API privada de escopo enviando só o ID da instância. O backend resolve o grupo vigente, o Evolution compara o ID da mensagem localmente e o backend valida novamente o remetente na ingestão.
- Alterações e remoções solicitadas pelo vendedor no grupo passam pela mesma autenticação da ingestão de contatos. O agendamento e a intenção de responder são gravados juntos, e o executor lê a fila atual depois da confirmação da transação.
- O desenvolvimento do domínio pode usar um adaptador simulado enquanto o ambiente do Evolution é validado. Os nomes e payloads brutos externos ficam encapsulados no adaptador da versão fixada.
- A estratégia de produção com Evolution é avaliada no piloto. Caso a Plataforma do WhatsApp Business seja adotada, um envio fora da janela de 24 horas requer um modelo aprovado. [Política de Mensagens do WhatsApp Business](https://business.whatsapp.com/policy?lang=pt_BR).
