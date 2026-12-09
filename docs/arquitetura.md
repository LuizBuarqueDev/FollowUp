# Arquitetura inicial

O FastAPI é responsável pelas regras de negócio. O PostgreSQL mantém o estado durável. O n8n aciona a execução periódica, e o Evolution mantém as sessões e executa operações do WhatsApp.

```mermaid
flowchart LR
    Vendedor -->|abre link individual| Vercel[Next.js na Vercel]
    Vercel -->|HTTPS com credencial temporária| Tunnel[Cloudflare Tunnel]
    Tunnel -->|rotas públicas de conexão| API[FastAPI]
    API --> DB[(PostgreSQL)]
    API -->|instância, QR, grupo e envio| Evolution[Evolution API]
    Evolution -->|webhook privado| API
    Evolution <-->|sessões dos vendedores| WhatsApp
    N8N[n8n] -->|aciona processamento periódico| API
    Operacao[Operação administrativa] -->|acesso privado| API
```

No diagrama, a chamada à API parte da página executada no navegador e passa pelo Tunnel. Os [contratos](contratos.md) especificam a autenticação de cada fluxo.

| Componente | Limite de responsabilidade |
| --- | --- |
| Next.js | Conexão e reconexão do vendedor. A página recebe apenas estado e QR da sessão autorizada. |
| FastAPI | Identidade, autorização, validação de eventos, configuração, operações administrativas, reserva e execução de envios. |
| PostgreSQL | Vínculos por vendedor, deduplicação de eventos, registro de consentimento e estado dos agendamentos e tentativas. |
| n8n | Cadência, acionamento e monitoramento da execução. Chama o FastAPI em rede privada com credencial própria. |
| Evolution API | Criação e consulta de instâncias, QR Code, eventos do WhatsApp, operações de grupo e envio. O FastAPI isola suas particularidades em um adaptador. |
| Redis | Dependência opcional conforme os requisitos da versão e da configuração escolhidas. |

## Limites de acesso

- Expor pelo Tunnel somente o contrato de conexão em `/v1/connection`, com controle de rota e método no ingresso e validação pelo FastAPI. Configurar a origem da Vercel explicitamente para as chamadas do navegador.
- Restringir webhook, endpoints internos do n8n, saúde administrativa, ferramentas de documentação e operação à rede privada. Usar usuários e credenciais de banco restritos a cada serviço que precisar do PostgreSQL.
- Resolver o vínculo do vendedor antes de chamar o domínio. Na entrada por grupo, conferir instância, grupo e remetente e descartar conteúdo que esteja fora do fluxo autorizado antes da persistência.

## Decisões para o MVP

- A página usa link temporário emitido pela operação. O acesso administrativo é privado, com a forma de operação definida durante as primeiras entregas.
- O n8n chama o FastAPI para processar lotes. O backend concentra o acesso ao domínio e as chamadas ao Evolution, inclusive a classificação de resultados incertos.
- O desenvolvimento do domínio pode usar um adaptador simulado enquanto o ambiente do Evolution é validado. Os nomes e payloads brutos externos ficam encapsulados no adaptador da versão fixada.
- A estratégia de produção com Evolution é avaliada no piloto. Caso a Plataforma do WhatsApp Business seja adotada, um envio fora da janela de 24 horas requer um modelo aprovado. [Política de Mensagens do WhatsApp Business](https://business.whatsapp.com/policy?lang=pt_BR).
