"""Avisos de UptimeRobot por Telegram.

El email era el único aviso de caída de todos los proyectos y el clasificador lo archivaba en
«Notificaciones» (56 caídas en 120 días; entre ellas, api.presupuestor.com el 2026-12-23).
"""

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .telegram import enviar_mensaje_telegram

_SUBJECT = re.compile(r"monitor is (down|up):\s*(.+)", re.IGNORECASE)


def _field(text: str, label: str, following: str) -> str:
    match = re.search(rf"{label}\s+(.+?)\s+(?:{following})", text)
    return match.group(1)[:200] if match else ""


def _madrid_time(value: str) -> str:
    """Hora de Madrid de una fecha del correo, que viene en UTC."""
    try:
        moment = datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return value
    return moment.astimezone(ZoneInfo("Europe/Madrid")).strftime("%d/%m %H:%M")


def notify_uptime(subject: str, body_text: str) -> bool:
    """Avisa por Telegram y devuelve True si el servicio está caído.

    Un asunto que no se entiende cuenta como caída: se avisa y el correo queda a la vista.
    """
    match = _SUBJECT.search(subject)
    down = match is None or match.group(1).lower() == "down"
    monitor = match.group(2).strip() if match else subject
    # enviar_mensaje_telegram conserva los <a href>: un correo falso no debe poder meter enlaces.
    neutral = str.maketrans("<>", "‹›")
    monitor = monitor.translate(neutral)
    text = " ".join(body_text.split()).translate(neutral)
    details = {
        "URL": _field(text, "Checked URL", "Root cause|Incident started at"),
        "Causa": _field(text, "Root cause", "Incident started at"),
        "Desde": _madrid_time(
            _field(text, "Incident started at", r"Resolved at|Location|Duration")
        ),
        "Duración": _field(text, "Duration", "Location|View incident"),
    }
    title = f"🚨 <b>CAÍDO: {monitor}</b>" if down else f"✅ <b>{monitor} recuperado</b>"
    lines = [title] + [f"<b>{label}:</b> {value}" for label, value in details.items() if value]
    enviar_mensaje_telegram(
        "\n".join(lines), referencia="uptime_alert", nivel="error" if down else "ok"
    )
    return down
