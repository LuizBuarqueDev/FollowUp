MAX_DEADLINE_DAYS = 3650

COMMAND_HELP = (
    "Para alterar ou remover, responda ao cartão do contato.\n"
    "• 30 (ou ALTERAR 30) — muda o prazo para 30 dias a partir de agora.\n"
    "• rm (ou REMOVER) — retira o acompanhamento da fila.\n"
    "• ls (ou LISTAR) — mostra a fila de espera.\n"
    "• ? (ou AJUDA) — mostra esta ajuda.\n\n"
    "Você também pode usar a referência que aparece na fila. Exemplo 30 F123 ou rm F123."
)
COMMAND_REPLIES = {
    "help": COMMAND_HELP,
    "usage": f"Confira o comando. O prazo aceita de 1 a {MAX_DEADLINE_DAYS} dias.\n\n{COMMAND_HELP}",
    "not_found": "Não encontrei esse acompanhamento neste grupo. Confira o cartão ou a referência na fila.",
    "not_editable": "Esse acompanhamento já saiu da fila, está em envio ou precisa de revisão.",
}
COMMAND_QUEUE_HEADERS = {"updated": "Vencimento atualizado.", "removed": "Acompanhamento removido da fila."}
