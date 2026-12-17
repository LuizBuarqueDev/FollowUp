# 01 · Infraestrutura e implantação

Módulo 1 · Tarefa `FU-01`

## Requisitos

- Executar FastAPI, Evolution API e PostgreSQL em uma aplicação Docker Compose no Coolify do servidor local. Incluir Redis quando a versão escolhida ou o modo de execução adotado depender dele. A Vercel hospeda o frontend.
- Versionar o Compose no repositório e configurar as credenciais reais no Coolify. Registrar antes da implantação a versão do Coolify, o sistema, a arquitetura, a CPU, a memória e o espaço disponível da VM.
- Fixar as versões das imagens, documentar as dependências de cada serviço e configurar verificações de saúde, reinicialização automática e limites de memória aplicados pelo runtime.
- Usar volumes para PostgreSQL e sessões do Evolution. Documentar a recuperação dos bancos e das sessões.
- Manter o PostgreSQL, o Redis, o Evolution Manager e o painel Coolify acessíveis pela rede interna ou por acesso administrativo privado. O hostname DuckDNS aponta para a VPS Oracle, que encaminha o tráfego web pelo WireGuard até o Coolify. O domínio público da API deve atingir apenas o proxy de entrada descrito na [arquitetura](../arquitetura.md).
- Programar backup do PostgreSQL. O procedimento de restauração deve usar um destino separado, verificar o conteúdo recuperado e explicar como restaurar as dependências persistentes dos demais serviços.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| INF-01 | Subir a stack no Coolify, confirmar os serviços saudáveis e testar de fora da rede local a resolução do hostname DuckDNS, o certificado HTTPS, a resposta `200` de `GET /health` e o bloqueio de rotas e portas administrativas. |
| INF-02 | Realizar um redeploy pelo Coolify e confirmar a preservação dos volumes. Na homologação, reiniciar a VM e verificar que os containers voltam sem intervenção e que os registros de teste continuam disponíveis. |
| INF-03 | Gerar um backup com dados fictícios, restaurá-lo em ambiente separado e validar os registros recuperados. |
| INF-04 | Registrar limites aplicados e CPU, RAM e disco observados na VM com Coolify em repouso e sob carga representativa. |

O [roteiro](../roadmap.md) prevê uma medição inicial e outra com o fluxo completo na VM. A validação no Core 2 Duo se aplica se esse equipamento também for usado para hospedar o FollowUp.

## Perfil gratuito no Render

O [Blueprint](../../render.yaml) provisiona um serviço web com Nginx, FastAPI e Evolution e um Key Value para cache. A conexão com o PostgreSQL do Supabase é configurada como segredo. A aceitação desse perfil inclui iniciar a imagem no limite de 512 MB e 0,1 CPU, validar o ingresso e a separação das rotas internas, restaurar a fila e as configurações e conferir pareamento e envio após a retomada do serviço. O [procedimento de implantação](../../infra/render/README.md) registra o efeito da suspensão por inatividade e as condições dos planos gratuitos.
