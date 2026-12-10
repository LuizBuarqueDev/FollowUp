# Frontend

Aplicação Next.js com React e TypeScript. A página mostra o QR Code, consulta a sessão e orienta o vendedor até a confirmação da conexão. Ela usa o [contrato com o FastAPI](../docs/contratos.md#conexão-com-o-whatsapp) e mantém o token temporário só em memória. A identificação do vendedor e as permissões são verificadas pelo FastAPI.

## Desenvolvimento local

Use Node.js 24 e npm. Em `frontend/`, copie `.env.example` para `.env.local` e configure `NEXT_PUBLIC_API_BASE_URL` com a origem da API a testar.

```sh
npm ci
npm run dev
```

Abra [a página local](http://localhost:3000). A raiz orienta a abrir um link individual de conexão. Um link de teste tem a forma `http://localhost:3000/#token=<token-encoded>` e requer uma API que implemente `GET` e `POST /v1/connection` com a origem local autorizada em CORS.

Para verificar o código, execute `npm run typecheck` e `npm run build`.

## Vercel

Use o preset **Next.js**, o diretório raiz `frontend` e configure `NEXT_PUBLIC_API_BASE_URL=https://luiz-followup-api.duckdns.org`. A API deve autorizar a origem final da Vercel em CORS antes da homologação do fluxo de conexão.
