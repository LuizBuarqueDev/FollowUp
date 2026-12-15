from decimal import Decimal
from math import ceil
from uuid import UUID

from app.followups.queue import waiting_entries


MAX_MESSAGE_BYTES = 4000
MAX_FOOTER_BYTES = 64
INACTIVE_FOLLOWUP_MESSAGES = {
    "sent": "O acompanhamento de {name} já foi enviado.",
    "cancelled": "O acompanhamento de {name} foi cancelado.",
    "failed": "O envio do acompanhamento de {name} falhou.",
    "uncertain": "O envio do acompanhamento de {name} está em revisão.",
}


def remaining_label(seconds: Decimal, state: str) -> str:
    if state == "blocked":
        return "Aguardando autorização"
    if state == "processing":
        return "Envio em processamento"
    if seconds <= 0:
        return "Prazo vencido"

    minutes, seconds = divmod(ceil(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    if days:
        return f"{days} d {hours} h" if hours else f"{days} d"
    if hours:
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    if minutes:
        return f"{minutes} min {seconds} s" if seconds else f"{minutes} min"
    return f"{seconds} s"


def empty_queue_text(name: str | None, state: str | None, cancel_requested: bool) -> str:
    if name is None or state is None:
        return "Fila de espera vazia."
    message = INACTIVE_FOLLOWUP_MESSAGES.get(state)
    if message is None and cancel_requested:
        message = "O cancelamento do acompanhamento de {name} foi solicitado."
    return f"Fila de espera vazia.\n{message.format(name=name)}" if message else "Fila de espera vazia."


def format_phone(phone: str) -> str:
    if phone.startswith("+55") and len(phone) in (13, 14):
        return f"{phone[:3]} {phone[3:5]} {phone[5:-4]} {phone[-4:]}"
    return phone


def waiting_list_text(db, seller_id: UUID, *, header: str = "") -> str | None:
    rows = waiting_entries(db, seller_id, MAX_MESSAGE_BYTES // 10)
    if not rows:
        return None

    lines = [f"{header}\n\nFila de espera" if header else "Fila de espera"]
    used_bytes = len(lines[0].encode())
    for name, phone, reference, state, seconds, _ in rows:
        line = f"• F{reference} — {name} ({format_phone(phone)}) — {remaining_label(seconds, state)}"
        used_bytes += 1 + len(line.encode())
        if used_bytes > MAX_MESSAGE_BYTES - MAX_FOOTER_BYTES:
            break
        lines.append(line)
    omitted = rows[0][-1] - (len(lines) - 1)
    if omitted:
        lines.append(f"Mais {omitted} na fila.")
    return "\n".join(lines)
