# 01 · Infraestrutura e implantação

Módulo 1 · Tarefa `FU-01`

## Requisitos

- Executar FastAPI, Evolution API, n8n e PostgreSQL em uma aplicação Docker Compose no Coolify da VM existente. Incluir Redis quando a versão escolhida ou o modo de execução adotado depender dele. A Vercel hospeda o frontend.
- Versionar o Compose no repositório e configurar as credenciais reais no Coolify. Registrar antes da implantação a versão do Coolify, o sistema, a arquitetura, a CPU, a memória e o espaço disponível da VM.
- Fixar as versões das imagens, documentar as dependências de cada serviço e configurar verificações de saúde, reinicialização automática e limites de memória aplicados pelo runtime.
- Usar volumes para PostgreSQL, sessões do Evolution e estado do n8n conforme a configuração adotada. Documentar o que precisa de backup além do banco para restaurar as sessões e os workflows.
- Manter o PostgreSQL, o Redis, o Evolution Manager e o editor do n8n acessíveis pela rede interna ou por acesso administrativo privado. Usar Cloudflare Tunnel para encaminhar somente o contrato público de conexão pelo proxy de entrada descrito na [arquitetura](../arquitetura.md).
- Programar backup do PostgreSQL. O procedimento de restauração deve usar um destino separado, verificar o conteúdo recuperado e explicar como restaurar as dependências persistentes dos demais serviços.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| INF-01 | Subir a stack no Coolify, validar as verificações de saúde e conferir que portas administrativas estão inacessíveis pela internet. |
| INF-02 | Realizar um redeploy pelo Coolify e confirmar a preservação dos volumes. Na homologação, reiniciar a VM e verificar que os containers voltam sem intervenção e que os registros de teste continuam disponíveis. |
| INF-03 | Gerar um backup com dados fictícios, restaurá-lo em ambiente separado e validar os registros recuperados. |
| INF-04 | Registrar limites aplicados e CPU, RAM e disco observados na VM com Coolify em repouso e sob carga representativa. |

O [roteiro](../roadmap.md) prevê uma medição inicial e outra com o fluxo completo na VM. A validação no Core 2 Duo se aplica se esse equipamento também for usado para hospedar o FollowUp.
