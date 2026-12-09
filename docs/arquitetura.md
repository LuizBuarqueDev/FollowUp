# Arquitetura inicial

O FastAPI é responsável pelas regras de negócio. O PostgreSQL mantém o estado durável. O n8n aciona a execução periódica, e o Evolution mantém as sessões e executa operações do WhatsApp.

```mermaid
flowchart LR
    Vendedor[Navegador do vendedor] -->|carrega a página| Vercel[Next.js na Vercel]
    Vendedor -->|HTTPS com credencial temporária| Tunnel[Cloudflare Tunnel]
    subgraph Host[Servidor local gerenciado pelo Coolify]
        Connector[cloudflared] -->|rede Docker edge| Ingresso[Proxy de entrada]
        Ingresso -->|somente conexão| API[FastAPI]
        API --> DB[(PostgreSQL)]
        API -->|instância, QR, grupo e envio| Evolution[Evolution API]
        Evolution -->|webhook privado| API
        N8N[n8n] -->|aciona processamento periódico| API
    end
    Tunnel -->|requisição pelo túnel estabelecido| Connector
    Evolution <-->|sessões dos vendedores| WhatsApp
    Operacao[Operação administrativa] -->|acesso privado| API
```

O navegador carrega a página na Vercel e chama o hostname da API na Cloudflare. O conector abre o túnel a partir do servidor local, e a Cloudflare usa essa conexão para entregar as requisições ao FollowUp. Os [contratos](contratos.md) especificam a autenticação de cada fluxo.

| Componente | Limite de responsabilidade |
| --- | --- |
| Next.js | Conexão e reconexão do vendedor. A página recebe apenas estado e QR da sessão autorizada. |
| FastAPI | Identidade, autorização, validação de eventos, configuração, operações administrativas, reserva e execução de envios. |
| PostgreSQL | Vínculos por vendedor, deduplicação de eventos, registro de consentimento e estado dos agendamentos e tentativas. |
| n8n | Cadência, acionamento e monitoramento da execução. Chama o FastAPI em rede privada com credencial própria. |
| Evolution API | Criação e consulta de instâncias, QR Code, eventos do WhatsApp, operações de grupo e envio. O FastAPI isola suas particularidades em um adaptador. |
| Redis | Dependência opcional conforme os requisitos da versão e da configuração escolhidas. |
| Coolify | Implanta e opera a stack de backend a partir do Docker Compose versionado. |
| Cloudflare Tunnel e proxy de entrada | O Tunnel publica o hostname da API. O proxy aplica a lista de rotas e métodos públicos antes do FastAPI. |

## Limites de acesso

- Encaminhar o hostname público do Tunnel ao proxy de entrada da stack. Liberar o caminho exato `/v1/connection` nos métodos `GET`, `POST` e `OPTIONS` para o preflight de CORS. Configurar a origem da Vercel explicitamente e manter a autenticação das operações `GET` e `POST` no FastAPI.
- Restringir webhook, endpoints internos do n8n, saúde administrativa, ferramentas de documentação e operação à rede privada. Usar usuários e credenciais de banco restritos a cada serviço que precisar do PostgreSQL.
- Resolver o vínculo do vendedor antes de chamar o domínio. Na entrada por grupo, conferir instância, grupo e remetente e descartar conteúdo que esteja fora do fluxo autorizado antes da persistência.

## Decisões para o MVP

- A página usa link temporário emitido pela operação. O acesso administrativo é privado, com a forma de operação definida durante as primeiras entregas.
- O n8n chama o FastAPI para processar lotes. O backend concentra o acesso ao domínio e as chamadas ao Evolution, inclusive a classificação de resultados incertos.
- O desenvolvimento do domínio pode usar um adaptador simulado enquanto o ambiente do Evolution é validado. Os nomes e payloads brutos externos ficam encapsulados no adaptador da versão fixada.
- A estratégia de produção com Evolution é avaliada no piloto. Caso a Plataforma do WhatsApp Business seja adotada, um envio fora da janela de 24 horas requer um modelo aprovado. [Política de Mensagens do WhatsApp Business](https://business.whatsapp.com/policy?lang=pt_BR).
