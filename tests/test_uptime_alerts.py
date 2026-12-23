"""Avisos de UptimeRobot: Telegram siempre; la caída, además, sin leer en el inbox.

Caso real del 2026-12-23: el aviso de la caída de api.presupuestor.com llegó a las 11:20 y el
clasificador lo archivó en «Notificaciones» sin que nadie lo viera.
"""

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from gmail_inbox_bot.actions import PROCESSED_TAGS
from gmail_inbox_bot.mail_processing import apply_pre_filters

DOWN = (
    "<p>Presupuestor API Health (VPS) is down.</p><p>Monitor name</p>"
    "<p>Presupuestor API Health (VPS)</p><p>Checked URL</p>"
    "<p>https://api.presupuestor.com/health</p><p>Root cause</p><p>Connection Timeout</p>"
    "<p>Incident started at</p><p>2026-12-23 10:20:18</p><p>Location</p><p>Ashburn, USA</p>"
)
UP = (
    "<p>Presupuestor API Health (VPS) is up.</p><p>Checked URL</p>"
    "<p>https://api.presupuestor.com/health</p><p>Root cause</p><p>Connection Timeout</p>"
    "<p>Incident started at</p><p>2026-12-23 10:20:18</p><p>Resolved at</p>"
    "<p>2026-12-23 10:25:22</p><p>Duration</p><p>5 minutes and 4 seconds</p><p>Location</p>"
)
CONFIG = Path(__file__).resolve().parent.parent / "config" / "jesus82c.yml"


@pytest.fixture
def production_config():
    """La regla se prueba con el YAML real, no con una copia."""
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8"))


def _alert(make_email, subject, body, sender="alert@uptimerobot.com"):
    msg = make_email(sender_address=sender, subject=subject)
    msg["body"] = {"content": body}
    return msg


@patch("gmail_inbox_bot.uptime_alerts.enviar_mensaje_telegram")
def test_down_notifies_and_stays_unread_in_inbox(send, graph, production_config, make_email):
    msg = _alert(make_email, "Monitor is DOWN: Presupuestor API Health (VPS)", DOWN)

    result, name = apply_pre_filters(graph, production_config, msg, dry_run=False)

    text = send.call_args.args[0]
    assert "CAÍDO" in text and "Presupuestor API Health (VPS)" in text
    assert "https://api.presupuestor.com/health" in text and "Connection Timeout" in text
    assert "11:20" in text  # hora de Madrid; el correo la trae en UTC
    assert send.call_args.kwargs["nivel"] == "error"
    kwargs = graph.update_email.call_args.kwargs
    assert kwargs["is_read"] is False
    # Sin un tag de procesado, el correo sin leer se volvería a avisar en cada poll.
    assert set(kwargs["add_categories"]) & PROCESSED_TAGS
    graph.move_email.assert_not_called()
    assert "uptime_alert" in result and "UptimeRobot" in name


@patch("gmail_inbox_bot.uptime_alerts.enviar_mensaje_telegram")
def test_up_notifies_duration_and_is_archived(send, graph, production_config, make_email):
    msg = _alert(make_email, "Monitor is UP: Presupuestor API Health (VPS)", UP)

    apply_pre_filters(graph, production_config, msg, dry_run=False)

    text = send.call_args.args[0]
    assert "recuperado" in text and "5 minutes and 4 seconds" in text
    assert send.call_args.kwargs["nivel"] == "ok"
    assert graph.update_email.call_args.kwargs["is_read"] is True
    assert graph.move_email.call_args.args[2] == "Notificaciones"


@patch("gmail_inbox_bot.uptime_alerts.enviar_mensaje_telegram")
def test_down_without_details_still_notifies(send, graph, production_config, make_email):
    msg = _alert(make_email, "Monitor is DOWN: API & web", "")

    apply_pre_filters(graph, production_config, msg, dry_run=False)

    # Una línea, sin campos vacíos y sin escapar: lo hace enviar_mensaje_telegram.
    assert send.call_args.args[0] == "🚨 <b>CAÍDO: API & web</b>"
    assert graph.update_email.call_args.kwargs["is_read"] is False


@patch("gmail_inbox_bot.uptime_alerts.enviar_mensaje_telegram")
@pytest.mark.parametrize(
    ("subject", "sender"),
    [
        ("Monthly uptime report - November 2026", "info@uptimerobot.com"),
        ("SSL certificate expires soon: Tuli", "alert@uptimerobot.com"),
        ("Monitor is DOWN: otro servicio", "avisos@example.com"),
        ("Monitor is DOWN: suplantado", "alert@uptimerobot.com.example.net"),
    ],
)
def test_other_mail_follows_the_classifier(
    send, graph, production_config, make_email, subject, sender
):
    msg = _alert(make_email, subject, "", sender=sender)

    assert apply_pre_filters(graph, production_config, msg, dry_run=False) is None
    send.assert_not_called()


@patch("gmail_inbox_bot.uptime_alerts.enviar_mensaje_telegram")
def test_dry_run_does_not_notify_or_touch_mail(send, graph, production_config, make_email):
    msg = _alert(make_email, "Monitor is DOWN: API", DOWN)

    apply_pre_filters(graph, production_config, msg, dry_run=True)

    send.assert_not_called()
    graph.update_email.assert_not_called()


@patch("gmail_inbox_bot.uptime_alerts.enviar_mensaje_telegram")
def test_email_values_cannot_inject_links(send, graph, production_config, make_email):
    link = '<a href="https://malo.example">API</a>'
    body = f"Checked URL {link} Root cause {link} Incident started at 2026-12-23 10:20:18 Location"
    msg = _alert(make_email, f"Monitor is DOWN: {link}", body.replace("<", "&lt;"))

    apply_pre_filters(graph, production_config, msg, dry_run=False)

    assert "<a" not in send.call_args.args[0]
