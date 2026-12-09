# Workflows do n8n

Diretório das exportações dos workflows que acionam o processamento periódico. Mantenha cada exportação em JSON e documente a cadência, a credencial necessária por nome e o procedimento de importação, ativação e teste.

Em `FU-06`, adicione `workflows/process-followups.json` para chamar a [API interna de agendamento](../docs/contratos.md#processamento-periódico-pelo-n8n). O workflow usa credencial configurada no ambiente e o backend mantém o estado dos agendamentos.
