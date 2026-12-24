"""Action router — config-driven email action dispatcher."""

import html
from pathlib import Path

from .logger import setup_logger

log = setup_logger("gmail_inbox_bot.actions", "logs/app.log")

TAG_REPLIED = "RESPONDIDO IA"
TAG_FORWARDED = "REENVIADO IA"
TAG_DRAFT_REPLY = "BORRADOR RESPUESTA IA"
TAG_DRAFT_FORWARD = "BORRADOR REENVIO IA"
TAG_PENDING_ATTACH = "PENDIENTE ADJUNTO"
TAG_PENDING_MANAGE = "PENDIENTE GESTIONAR"
TAG_ERROR = "ERROR IA"
TAG_REVIEW = "REVISAR IA"
# Las etiquetas de respuesta ya no se ponen, pero siguen en correos antiguos: no reprocesarlos.
PROCESSED_TAGS = {
    TAG_REPLIED,
    TAG_FORWARDED,
    TAG_DRAFT_REPLY,
    TAG_DRAFT_FORWARD,
    TAG_PENDING_ATTACH,
    TAG_PENDING_MANAGE,
    TAG_ERROR,
    TAG_REVIEW,
}


def already_processed(email_msg: dict) -> bool:
    markers = email_msg.get("labels") or email_msg.get("categories", [])
    return bool(set(markers) & PROCESSED_TAGS)


_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SIGNATURE_FILE = str(_PROJECT_ROOT / "templates" / "signature.html")

# Cache: path -> html content
_signature_cache: dict[str, str] = {}


def _load_signature(config: dict) -> str:
    sig_file = config.get("signature_file", DEFAULT_SIGNATURE_FILE)
    if not sig_file:
        return ""
    if sig_file in _signature_cache:
        return _signature_cache[sig_file]
    try:
        sig_html = Path(sig_file).read_text(encoding="utf-8")
        result = "<br><br>" + sig_html
    except FileNotFoundError:
        log.warning("Signature file not found: %s", sig_file)
        result = ""
    _signature_cache[sig_file] = result
    return result


def _classification_banner(classification: dict, is_draft: bool) -> str:
    """Build an HTML banner with the AI classification reason for draft review.

    Only returns content when is_draft=True, so the banner never leaks
    into emails that are actually sent.
    """
    if not is_draft:
        return ""
    categoria = classification.get("categoria", "")
    razon = classification.get("razon_clasificacion", "")
    if not razon and not categoria:
        return ""
    parts: list[str] = []
    if categoria:
        parts.append(f"<b>Categor\u00eda:</b> {html.escape(categoria)}")
    if razon:
        parts.append(f"<b>Motivo:</b> {html.escape(razon)}")
    return (
        '<div style="background:#e8f4fd;border:1px solid #0078d4;padding:12px;'
        "margin-bottom:12px;border-radius:4px;font-family:Calibri,Arial,sans-serif;"
        'font-size:13px;">'
        "<b>&#x1F916; Clasificaci\u00f3n IA</b><br>" + "<br>".join(parts) + "</div>"
    )


# --- Handlers ---


def _handle_forward(graph, user_email, msg_id, rule, config, classification, dry_run):
    dest = rule["destination"]
    if dry_run:
        return f"[DRY-RUN] forward -> {dest['address']}"
    banner = _classification_banner(classification, graph.draft_mode)
    signature = _load_signature(config)
    graph.forward_email(
        user_email,
        msg_id,
        dest["name"],
        dest["address"],
        body_prefix=banner,
        body_suffix=signature,
    )
    tag = TAG_DRAFT_FORWARD if graph.draft_mode else TAG_FORWARDED
    graph.update_email(user_email, msg_id, is_read=True, add_categories=[tag])
    mode = "draft forward" if graph.draft_mode else "forwarded"
    return f"{mode} -> {dest['address']}"


def _handle_silent(graph, user_email, msg_id, dry_run, categoria):
    if dry_run:
        return f"[DRY-RUN] silent ({categoria})"
    graph.update_email(user_email, msg_id, is_read=True)
    return f"silent ({categoria})"


def _handle_delete(graph, user_email, msg_id, dry_run, categoria):
    if dry_run:
        return f"[DRY-RUN] delete ({categoria})"
    graph.delete_email(user_email, msg_id)
    return f"deleted ({categoria})"


def _handle_move(graph, user_email, msg_id, rule, dry_run, categoria, parent_folder=None):
    folder = rule.get("folder", "")
    if dry_run:
        return f"[DRY-RUN] move -> '{folder}' ({categoria})"
    graph.update_email(user_email, msg_id, is_read=True)
    graph.move_email(user_email, msg_id, folder, parent_folder=parent_folder)
    return f"moved -> '{folder}' ({categoria})"


def _handle_tag(graph, user_email, msg_id, rule, dry_run, categoria):
    tag = rule.get("tag", TAG_PENDING_MANAGE)
    is_read = rule.get("is_read", True)
    if dry_run:
        return f"[DRY-RUN] tag {tag} ({categoria})"
    graph.update_email(user_email, msg_id, is_read=is_read, add_categories=[tag])
    result = f"tagged {tag} ({categoria})"
    if not is_read:
        result += " [marked unread]"
    return result


def _handle_tag_and_move(graph, user_email, msg_id, rule, dry_run, categoria, parent_folder=None):
    tag = rule.get("tag", TAG_PENDING_MANAGE)
    folder = rule.get("folder", "")
    if dry_run:
        return f"[DRY-RUN] tag {tag} + move -> '{folder}' ({categoria})"
    graph.update_email(user_email, msg_id, is_read=True, add_categories=[tag])
    if folder:
        try:
            graph.move_email(user_email, msg_id, folder, parent_folder=parent_folder)
        except ValueError:
            log.warning(
                "⚠️ Carpeta '%s' no existe para %s — email etiquetado pero no movido",
                folder,
                user_email,
            )
            return f"tagged {tag} (folder '{folder}' not found) ({categoria})"
    return f"tagged {tag} + moved -> '{folder}' ({categoria})"


# --- Dispatcher ---

_HANDLERS = {
    "forward": lambda ctx: _handle_forward(
        ctx["graph"],
        ctx["user_email"],
        ctx["msg_id"],
        ctx["rule"],
        ctx["config"],
        ctx["classification"],
        ctx["dry_run"],
    ),
    "silent": lambda ctx: _handle_silent(
        ctx["graph"], ctx["user_email"], ctx["msg_id"], ctx["dry_run"], ctx["categoria"]
    ),
    "delete": lambda ctx: _handle_delete(
        ctx["graph"], ctx["user_email"], ctx["msg_id"], ctx["dry_run"], ctx["categoria"]
    ),
    "move": lambda ctx: _handle_move(
        ctx["graph"],
        ctx["user_email"],
        ctx["msg_id"],
        ctx["rule"],
        ctx["dry_run"],
        ctx["categoria"],
        parent_folder=ctx.get("parent_folder"),
    ),
    "tag": lambda ctx: _handle_tag(
        ctx["graph"],
        ctx["user_email"],
        ctx["msg_id"],
        ctx["rule"],
        ctx["dry_run"],
        ctx["categoria"],
    ),
    "tag_and_move": lambda ctx: _handle_tag_and_move(
        ctx["graph"],
        ctx["user_email"],
        ctx["msg_id"],
        ctx["rule"],
        ctx["dry_run"],
        ctx["categoria"],
        parent_folder=ctx.get("parent_folder"),
    ),
}


ROUTING_ACTIONS = frozenset(_HANDLERS)


def execute(
    graph,
    config: dict,
    email_msg: dict,
    classification: dict,
    dry_run: bool = False,
) -> str:
    """Execute the action for a classified email. Returns a short description."""
    user_email = config["email"]
    msg_id = email_msg["id"]
    categoria = classification.get("categoria", "otros")

    routing = config.get("routing", {})
    rule = routing.get(categoria)

    # No routing rule -> PENDIENTE GESTIONAR
    if not rule:
        log.warning("No routing for categoria=%s", categoria)
        pending_rule = {"tag": TAG_PENDING_MANAGE, "is_read": False}
        return _handle_tag(graph, user_email, msg_id, pending_rule, dry_run, categoria)

    action = rule.get("action", "tag")
    handler = _HANDLERS.get(action)
    if not handler:
        _subj = email_msg.get("subject", "?")[:80]
        _sender = email_msg.get("from", {}).get("emailAddress", {}).get("address", "?")
        _received = email_msg.get("receivedDateTime", "?")
        log.error(
            "[%s] Acción desconocida '%s' para categoria=%s — De: %s | Asunto: %s | Fecha: %s",
            user_email,
            action,
            categoria,
            _sender,
            _subj,
            _received,
        )
        pending_rule = {"tag": TAG_PENDING_MANAGE, "is_read": False}
        return _handle_tag(graph, user_email, msg_id, pending_rule, dry_run, categoria)

    parent_folder = config.get("parent_folder")
    ctx = {
        "graph": graph,
        "user_email": user_email,
        "msg_id": msg_id,
        "config": config,
        "classification": classification,
        "rule": rule,
        "dry_run": dry_run,
        "categoria": categoria,
        "parent_folder": parent_folder,
    }
    result = handler(ctx)

    # Generic post-action: move to folder if specified and not already handled
    actions_with_move = {"move", "tag_and_move"}
    if rule:
        folder = rule.get("folder")
        if folder and action not in actions_with_move:
            if dry_run:
                result += f" + move -> '{folder}'"
            else:
                graph.move_email(user_email, msg_id, folder, parent_folder=parent_folder)
                result += f" + moved -> '{folder}'"

        # Override read status (e.g. is_read: false to keep email unread for manual follow-up)
        # Skip for "tag" — _handle_tag already respects is_read from the rule.
        if "is_read" in rule and action != "tag":
            if not dry_run:
                graph.update_email(user_email, msg_id, is_read=rule["is_read"])
            if not rule["is_read"]:
                result += " [marked unread]"

    return result
