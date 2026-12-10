# Frontend

Aplicação Next.js com React e TypeScript. A página mostra o QR Code, consulta a sessão e orienta o vendedor até a confirmação da conexão. Ela usa o [contrato com o FastAPI](../docs/contratos.md#conexão-com-o-whatsapp) e mantém o token temporário só em memória. A identificação do vendedor e as permissões são verificadas pelo FastAPI.

## Estrutura

| Diretório | Responsabilidade |
| --- | --- |
| `app/` | Rotas, layout e variáveis de tema em `globals.css`. |
| `components/` | Componentes compartilhados, como o cabeçalho. |
| `features/admin/` | Login, painel de vendedores, ações e cliente da API executados no servidor. |
| `features/whatsapp-connection/components/` | Instruções, painel e composição do fluxo de conexão. |
| `features/whatsapp-connection/hooks/` | Leitura do link, estado da sessão, consultas periódicas e renovação do QR Code. |
| `features/whatsapp-connection/services/` | Chamadas ao FastAPI e validação das respostas de conexão. |

Os arquivos `*.module.css` ficam ao lado das telas e dos componentes que estilizam. Os tipos compartilhados da conexão ficam em `features/whatsapp-connection/connection-types.ts`.

## Desenvolvimento local

Use Node.js 24 e npm. Em `frontend/`, copie `.env.example` para `.env.local` e configure `NEXT_PUBLIC_API_BASE_URL` com a origem da API a testar.

```sh
npm ci
npm run dev
```

Abra [a página local](http://localhost:3000). A raiz orienta a abrir um link individual de conexão. Um link de teste tem a forma `http://localhost:3000/#token=<token-encoded>` e requer uma API que implemente `GET` e `POST /v1/connection` com a origem local autorizada em CORS.

Para verificar o código, execute `npm run typecheck` e `npm run build`.

## Vercel

Configure **Root Directory** como `frontend` e adicione `NEXT_PUBLIC_API_BASE_URL=https://luiz-followup-api.duckdns.org` nas variáveis do projeto. O arquivo `vercel.json` seleciona o preset **Next.js** e usa o diretório de saída padrão do framework. No painel, mantenha **Output Directory** sem configuração personalizada. A API deve autorizar a origem final da Vercel em CORS antes da homologação do fluxo de conexão.

## Painel administrativo

O painel fica em `/admin`, com login em `/admin/login`. Ele usa Material UI com o App Router, um tema em `features/admin/components/admin-theme.tsx` e ações do Next.js para chamar o FastAPI no servidor.

Na Vercel, configure `FOLLOWUP_ADMIN_API_KEY` como variável de ambiente do servidor com o mesmo valor do Coolify. Se precisar apontar apenas as ações administrativas para outra origem da API, configure `FOLLOWUP_API_BASE_URL` no servidor. Por padrão, elas usam `NEXT_PUBLIC_API_BASE_URL`. Para criar o primeiro administrador, siga as [instruções do backend](../backend/README.md#administração-de-vendedores).
