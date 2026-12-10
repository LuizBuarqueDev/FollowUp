# Arquitetura inicial

O FastAPI é responsável pelas regras de negócio. O PostgreSQL mantém o estado durável. O Coolify aciona a execução periódica, e o Evolution mantém as sessões e executa operações do WhatsApp.

```mermaid
flowchart LR
    Vendedor[Navegador do vendedor] -->|carrega a página| Vercel[Next.js na Vercel]
    Vendedor -->|resolve o hostname da API| DNS[DuckDNS]
    DNS -.->|IPv4 público| VPS[VPS Oracle]
    Vendedor -->|HTTPS com credencial temporária| VPS
    subgraph Host[Servidor local gerenciado pelo Coolify]
        Proxy[Proxy do Coolify] -->|hostname da API, porta interna 8080| Ingresso[Nginx]
        Ingresso -->|conexão e saúde pública| API[FastAPI]
        API --> DB[(PostgreSQL)]
        API -->|instância, QR, grupo e envio| Evolution[Evolution API]
        Evolution -->|webhook privado| API
        Scheduler[Tarefa agendada do Coolify] -->|chama a API interna| API
    end
    VPS -->|tráfego web pelo WireGuard| Proxy
    Evolution <-->|sessões dos vendedores| WhatsApp
    Operacao[Operação administrativa] -->|acesso privado| API
```

O navegador carrega a página na Vercel e usa o hostname DuckDNS da API. O DuckDNS aponta para o IPv4 público da VPS Oracle, que encaminha o tráfego web pelo WireGuard ao proxy do Coolify. O proxy seleciona o Nginx do FollowUp pelo hostname. Os [contratos](contratos.md) especificam a autenticação de cada fluxo.

| Componente | Limite de responsabilidade |
| --- | --- |
| Next.js | Conexão e reconexão do vendedor. A página recebe apenas estado e QR da sessão autorizada. |
| FastAPI | Identidade, autorização, validação de eventos, configuração, operações administrativas, reserva e execução de envios. |
| PostgreSQL | Vínculos por vendedor, deduplicação de eventos, registro de consentimento e estado dos agendamentos e tentativas. |
| Evolution API | Criação e consulta de instâncias, QR Code, eventos do WhatsApp, operações de grupo e envio. O FastAPI isola suas particularidades em um adaptador. |
| Redis | Cache do Evolution. O backend usa uma base lógica distinta para QR Codes temporários e limite de chamadas da conexão. |
| Coolify | Implanta a stack, encaminha o hostname da API para o Nginx e executa tarefas agendadas dentro dos containers do projeto. |
| DuckDNS, VPS Oracle e WireGuard | O DuckDNS resolve o hostname público. A VPS recebe as requisições e encaminha o tráfego web até o servidor local pelo WireGuard. |
| Nginx | Aplica os limites de rota e método antes do FastAPI. |

## Limites de acesso

- Associar o hostname público apenas ao serviço `ingress` no Coolify. O Nginx permite `GET` e `HEAD` no caminho exato `/health`. A conexão usa o caminho exato `/v1/connection` com `GET`, `POST` e `OPTIONS` para o preflight de CORS. Configurar a origem da Vercel explicitamente e manter a autenticação das operações de conexão no FastAPI.
- Restringir webhook, processamento de acompanhamentos, saúde administrativa, ferramentas de documentação e operação à rede privada. Usar usuários e credenciais de banco restritos a cada serviço que precisar do PostgreSQL.
- Resolver o vínculo do vendedor antes de chamar o domínio. Na entrada por grupo, conferir instância, grupo e remetente e descartar conteúdo que esteja fora do fluxo autorizado antes da persistência.

## Decisões para o MVP

- A página usa link temporário emitido pela operação. O acesso administrativo é privado, com a forma de operação definida durante as primeiras entregas.
- A tarefa agendada do Coolify chama o FastAPI no próprio container do backend. O backend concentra as reservas, as chamadas ao Evolution e a classificação de resultados incertos.
- O desenvolvimento do domínio pode usar um adaptador simulado enquanto o ambiente do Evolution é validado. Os nomes e payloads brutos externos ficam encapsulados no adaptador da versão fixada.
- A estratégia de produção com Evolution é avaliada no piloto. Caso a Plataforma do WhatsApp Business seja adotada, um envio fora da janela de 24 horas requer um modelo aprovado. [Política de Mensagens do WhatsApp Business](https://business.whatsapp.com/policy?lang=pt_BR).
