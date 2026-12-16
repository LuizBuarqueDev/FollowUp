# FollowUp no Render gratuito

O [Blueprint](../../render.yaml) cria três recursos gratuitos em Ohio. O serviço web executa Nginx, FastAPI e Evolution na mesma instância. O PostgreSQL e o Key Value são gerenciados e ficam na rede privada. A Vercel serve o frontend.

```mermaid
flowchart LR
    Web[Vercel] -->|HTTPS| Nginx
    subgraph Render[Render]
        subgraph Servico[Serviço web Free]
            Nginx --> API[FastAPI]
            API --> Evolution[Evolution]
            Evolution -->|Webhook local| API
        end
        API --> PG[(PostgreSQL)]
        Evolution --> PG
        API --> Cache[(Key Value)]
        Evolution --> Cache
    end
    Evolution <-->|Sessão WhatsApp| WhatsApp
```

O Nginx recebe tráfego público na porta `10000` e expõe as rotas de saúde, conexão e painel. O FastAPI e o Evolution escutam no loopback. O webhook e o filtro de mensagens ficam dentro do container. O Evolution usa sua rotina de sessão em PostgreSQL. O perfil gratuito usa uma instância PostgreSQL com os bancos lógicos `followup` e `evolution` e a credencial gerada pelo Render. A inicialização cria o segundo banco se necessário. O Key Value guarda cache temporário, com bases lógicas distintas para o FastAPI e o Evolution. [Rede privada do Render](https://render.com/docs/private-network) · [Vários bancos na mesma instância](https://render.com/docs/postgresql-creating-connecting#adding-multiple-databases-to-a-single-instance)

## Implantar

1. No Render, abra **New → Blueprint** e selecione o repositório e a branch que contém o `render.yaml`. Revise os três recursos com plano `free` antes de aplicar.
2. Informe `FOLLOWUP_FRONTEND_ORIGIN` com a origem HTTPS da Vercel. Informe `FOLLOWUP_ADMIN_API_KEY` com uma chave aleatória e configure a mesma chave nas variáveis de servidor da Vercel. O Blueprint gera `EVOLUTION_API_KEY` e injeta os endereços do banco e do cache.
3. Confirme `GET` e `HEAD /health` no endereço `onrender.com` e `404` para `/internal/health` e `/internal/v1/webhooks/evolution`. O serviço aplica as migrações de ambos os bancos na inicialização. Os logs do deploy indicam a disponibilidade sem capturar a saída do Evolution.
4. Para instalação nova, crie o primeiro administrador com o comando do backend abaixo. Para migração, restaure os bancos antes de trocar a origem da API na Vercel.
5. Na Vercel, atualize `NEXT_PUBLIC_API_BASE_URL` e, se estiver definida, `FOLLOWUP_API_BASE_URL` para a URL do Render. Faça o redeploy do frontend. Entre no painel, conecte um vendedor de teste e confira QR Code, grupo, `ls`, cartão sintético e envio após o prazo.

O plano gratuito do Render não oferece terminal no serviço web. Para executar um comando administrativo, permita temporariamente o seu IP na lista de acesso externo do PostgreSQL. Carregue o endereço **externo** do banco `followup` na variável local `FOLLOWUP_DATABASE_URL` com `sslmode=require` e use a imagem do backend. O comando solicita a senha de forma interativa. Remova o acesso externo depois da operação. [Acesso externo do Render Postgres](https://render.com/docs/postgresql-creating-connecting#restricting-external-access)

```sh
docker build -t followup-backend-local ./backend
docker run --rm -it -e FOLLOWUP_DATABASE_URL followup-backend-local \
  python -m app.admin.bootstrap --email admin@example.invalid
```

## Preservar os dados da instalação atual

O prazo padrão, o prazo de teste, o modelo vigente, as contas e os vencimentos da fila vêm do banco `followup`. Em uma instalação nova, o prazo padrão é 14 dias. O banco `evolution` contém os registros do provedor e as sessões que a versão fixada persiste em PostgreSQL.

1. Depois que o serviço do Render criar os bancos, suspenda o serviço web de destino. Antes do backup final, pare o FastAPI e o Evolution antigos para congelar a fila e a sessão. Mantenha a instalação antiga disponível para retorno durante a validação.
2. Use o [backup dos dois bancos no Coolify](../README.md#backup-e-restauração). Autorize temporariamente o acesso do seu IP ao banco de destino e restaure separadamente `followup.dump` e `evolution.dump` nos bancos correspondentes, com `pg_restore --exit-on-error --clean --if-exists --no-owner --no-privileges`. Guarde arquivos e credenciais em armazenamento privado.
3. Verifique vendedores, vínculos, modelo, horário dos próximos vencimentos e estados das tentativas antes de retomar o serviço web no Render. O backend atualiza seus webhooks gerenciados quando o endereço interno muda.
4. Verifique se o WhatsApp restaurou a sessão. Se precisar de QR Code, faça o pareamento com o mesmo número e confira o grupo e a fila. Depois de testar um envio, aponte a Vercel para o Render e feche o acesso externo ao PostgreSQL. Em caso de retorno, suspenda o Render antes de religar o executor antigo e concilie os envios ocorridos desde a cópia.

## Limites do perfil gratuito

- O serviço web tem **512 MB e 0,1 CPU** para os três processos. A capacidade com vendedores reais precisa ser medida no Render.
- O Render suspende o serviço após **15 minutos sem tráfego de entrada**. Um monitor externo pode consultar `GET /health` em intervalos menores durante a janela de uso. Sem execução, o próximo ciclo só processa vencidos após a retomada e a confirmação da sessão. O limite de **750 horas por workspace** é compartilhado.
- O PostgreSQL gratuito expira em **30 dias** e não tem backup automático. Exporte periodicamente os dois bancos e valide a restauração antes do vencimento. O filesystem do serviço web e o Key Value gratuito são temporários. Teste a recuperação da sessão depois de uma suspensão ou redeploy.

Para usar um PostgreSQL externo com os dois bancos, remova a seção `databases` do Blueprint e substitua `fromDatabase` de `FOLLOWUP_DATABASE_URL` por `sync: false`. Defina `EVOLUTION_DATABASE_URL` como outro segredo com a URL do banco `evolution`. Use conexões diretas com TLS. O cliente do FollowUp depende de uma conexão de sessão para `LISTEN` e para os bloqueios dos workers.

[Limites do Render gratuito](https://render.com/docs/free) · [Planos e recursos de computação](https://render.com/docs/compute-plans)
