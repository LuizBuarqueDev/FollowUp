# Infraestrutura

Diretório do Docker Compose, dos exemplos de configuração e dos procedimentos de implantação na VM existente com Coolify. A [especificação de infraestrutura](../docs/specs/01-infraestrutura.md) define os critérios que serão verificados na VM.

## Implantação prevista no Coolify

1. Em `FU-01`, criar `infra/compose.yaml` e `infra/.env.example` com os serviços, as referências às variáveis de ambiente, os volumes e as verificações de saúde. Validar o Compose localmente e documentar o backup e a restauração.
2. Criar uma aplicação com o build pack **Docker Compose** a partir deste repositório no Coolify. Para o caminho planejado, usar `/infra` em **Base Directory** e `/compose.yaml` em **Docker Compose Location**. Revisar como o Coolify resolveu os contextos de build e os volumes antes do primeiro deploy. [Docker Compose no Coolify](https://coolify.io/docs/applications/builds/docker-compose).
3. Configurar as credenciais reais nas variáveis da aplicação e manter os componentes na rede privada do recurso. Deixar os campos de domínio público vazios para a stack e evitar publicar portas no host. Revisar o Compose processado, a saúde e os volumes após o deploy. [Rede e volumes no Coolify](https://coolify.io/docs/applications/builds/docker-compose).
4. Configurar o hostname da API no Cloudflare Tunnel com o proxy de entrada como origem. O conector `cloudflared` precisa alcançar esse proxy pela rede privada. O proxy libera somente `/v1/connection`, inclusive o preflight do navegador, conforme a [arquitetura](../docs/arquitetura.md#limites-de-acesso). [Rotas públicas do Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/concepts/routing/).
5. Validar saúde, persistência em redeploy e restauração em `FU-01`. Quando a página e a rota de conexão estiverem disponíveis em `FU-02`, conferir o acesso HTTPS a partir da Vercel e confirmar que o editor do n8n, o Evolution Manager, as rotas administrativas e as portas do banco seguem privados.
