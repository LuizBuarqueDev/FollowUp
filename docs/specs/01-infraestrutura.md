# 01 · Infraestrutura e implantação

Módulo 1 · Tarefa `FU-01`

## Requisitos

- Executar FastAPI, Evolution API, n8n e PostgreSQL em containers gerenciados por Docker Compose no Ubuntu Server. Incluir Redis quando a versão escolhida ou o modo de execução adotado depender dele. Usar a Vercel para a implantação pública do frontend.
- Fixar as versões das imagens, documentar as dependências de cada serviço e configurar verificações de saúde, reinicialização automática e limites de memória aplicados pelo runtime.
- Usar volumes para PostgreSQL, sessões do Evolution e estado do n8n conforme a configuração adotada. Documentar o que precisa de backup além do banco para restaurar as sessões e os workflows.
- Manter o PostgreSQL, o Redis, o Evolution Manager e o editor do n8n acessíveis pela rede interna ou por acesso administrativo privado. Usar Cloudflare Tunnel para encaminhar as rotas públicas do backend descritas na [arquitetura](../arquitetura.md).
- Programar backup do PostgreSQL. O procedimento de restauração deve usar um destino separado, verificar o conteúdo recuperado e explicar como restaurar as dependências persistentes dos demais serviços.

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| INF-01 | Subir a stack, validar as verificações de saúde e conferir que portas administrativas estão inacessíveis pela internet. |
| INF-02 | Reiniciar o host e confirmar que os containers voltam sem intervenção e que os registros e volumes de teste foram preservados. |
| INF-03 | Gerar um backup com dados fictícios, restaurá-lo em ambiente separado e validar os registros recuperados. |
| INF-04 | Registrar limites aplicados e CPU, RAM e disco observados no host alvo em repouso e sob carga representativa. |

`INF-04` depende de acesso ao Core 2 Duo. O [roteiro](../roadmap.md) separa essa medição da montagem inicial da stack.
