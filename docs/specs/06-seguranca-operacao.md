# 06 · Segurança, monitoramento e recuperação

Módulo 10 · Tarefa `FU-09` e critérios transversais

## Proteção dos fluxos

- Validar origem, estrutura, tamanho e vínculo de instância antes de processar webhooks. Usar rede privada e autenticação compatível com a versão fixada do Evolution, conforme o [contrato de integração](../contratos.md#webhook-do-evolution).
- Manter credenciais administrativas e sessões em serviços de servidor com acesso restrito. Aplicar expiração e limitação de tentativas na conexão pública. Separar as credenciais de operação e integração.
- Armazenar somente os dados necessários ao acompanhamento. Excluir conteúdos de conversas, QR Codes, segredos e telefones de logs e evidências de teste. Restringir acesso aos backups e aos registros operacionais.
- Filtrar o grupo vigente no próprio Evolution antes de encaminhar o webhook. Enviar só o ID da instância na consulta ao backend e comparar o grupo localmente. Em caso de falha de autorização, interromper o processamento na origem.
- Apagar os dados identificáveis de contatos ao concluir definitivamente o acompanhamento. Manter temporariamente só os identificadores técnicos necessários para deduplicação e as tentativas que ainda exigem conciliação.

## Sinais operacionais

| Evento | Evidência esperada |
| --- | --- |
| Sessão desconectada | Estado atualizado por vendedor e visibilidade para reconexão. |
| Falha de envio ou resultado incerto | Identificador da tentativa, motivo sanitizado, estado e ação operacional. |
| Falha no processamento de contato | Identificador do evento e motivo de rejeição sem o conteúdo do contato. |
| Falha ou ausência prolongada do executor de acompanhamentos | Histórico dos ciclos do backend com horário, resultado e alerta. |
| PostgreSQL ou Evolution indisponível | Verificação de saúde, falhas registradas e alerta acionável. |

## Critérios de aceite

| ID | Verificação |
| --- | --- |
| SEG-01 | Acessar a implantação a partir da internet e comprovar que somente o contrato público autorizado está acessível. Enviar webhook sem a autenticação exigida e comprovar rejeição sem efeito de negócio. |
| OPS-01 | Simular os eventos da tabela e comprovar que a operação consegue localizá-los com os identificadores de correlação e com dados sensíveis protegidos. |
| OPS-02 | Simular queda com agendamentos pendentes e com tentativa sem resultado. Reiniciar, verificar a preservação do histórico e recuperar o processamento conforme o estado de cada item. |
| OPS-03 | Restaurar backup em ambiente separado e verificar vínculos entre vendedores, instâncias, grupos, clientes e agendamentos. Validar a recuperação dos componentes persistentes documentados em `FU-01`. |
