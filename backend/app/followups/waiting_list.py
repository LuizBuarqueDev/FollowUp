from decimal import Decimal
from math import ceil
from uuid import UUID

from app.followups.queue import waiting_entries


MAX_MESSAGE_BYTES = 4000
MAX_FOOTER_BYTES = 64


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


def waiting_list_text(db, seller_id: UUID) -> str:
    rows = waiting_entries(db, seller_id, MAX_MESSAGE_BYTES // 10)
    if not rows:
        return "Fila de espera vazia."

    lines = ["Fila de espera"]
    used_bytes = len(lines[0].encode())
    for name, state, seconds, _ in rows:
        line = f"• {name} — {remaining_label(seconds, state)}"
        used_bytes += 1 + len(line.encode())
        if used_bytes > MAX_MESSAGE_BYTES - MAX_FOOTER_BYTES:
            break
        lines.append(line)
    omitted = rows[0][3] - (len(lines) - 1)
    if omitted:
        lines.append(f"Mais {omitted} na fila.")
    return "\n".join(lines)
