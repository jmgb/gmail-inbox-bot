"""Tests for actions.py — the config-driven routing engine."""

from gmail_inbox_bot.actions import (
    TAG_DRAFT_FORWARD,
    TAG_DRAFT_REPLY,
    TAG_ERROR,
    TAG_FORWARDED,
    TAG_PENDING_ATTACH,
    TAG_PENDING_MANAGE,
    TAG_REPLIED,
    _load_signature,
    _signature_cache,
    already_processed,
    execute,
)

# ---------- already_processed ----------


class TestAlreadyProcessed:
    def test_no_tags(self, email_msg):
        assert already_processed(email_msg) is False

    def test_respondido_tag(self, email_msg):
        email_msg["categories"] = [TAG_REPLIED]
        assert already_processed(email_msg) is True

    def test_reenviado_tag(self, email_msg):
        email_msg["categories"] = [TAG_FORWARDED]
        assert already_processed(email_msg) is True

    def test_draft_reply_tag(self, email_msg):
        email_msg["categories"] = [TAG_DRAFT_REPLY]
        assert already_processed(email_msg) is True

    def test_draft_forward_tag(self, email_msg):
        email_msg["categories"] = [TAG_DRAFT_FORWARD]
        assert already_processed(email_msg) is True

    def test_pendiente_adjunto_tag(self, email_msg):
        email_msg["categories"] = [TAG_PENDING_ATTACH]
        assert already_processed(email_msg) is True

    def test_pendiente_gestionar_tag(self, email_msg):
        email_msg["categories"] = [TAG_PENDING_MANAGE]
        assert already_processed(email_msg) is True

    def test_error_tag(self, email_msg):
        email_msg["categories"] = [TAG_ERROR]
        assert already_processed(email_msg) is True

    def test_unrelated_tag_not_processed(self, email_msg):
        email_msg["categories"] = ["Urgente", "VIP"]
        assert already_processed(email_msg) is False

    def test_mixed_tags_one_match(self, email_msg):
        email_msg["categories"] = ["Urgente", TAG_REPLIED]
        assert already_processed(email_msg) is True

    def test_empty_categories_key(self):
        assert already_processed({"categories": []}) is False

    def test_missing_categories_key(self):
        assert already_processed({}) is False


# ---------- execute: forward (via routing) ----------


class TestExecuteForward:
    def test_forward_english(self, graph, config, email_msg):
        classification = {"categoria": "reenvio_ingles", "idioma": "inglés"}

        result = execute(graph, config, email_msg, classification)

        assert "jesus82c@gmail.com" in result
        graph.forward_email.assert_called_once()
        call_kwargs = graph.forward_email.call_args
        assert call_kwargs[1]["body_suffix"] is not None
        assert "aiship.co" in call_kwargs[1]["body_suffix"]
        graph.update_email.assert_called_once_with(
            "test@example.com",
            email_msg["id"],
            is_read=True,
            add_categories=[TAG_FORWARDED],
        )

    def test_forward_french(self, graph, config, email_msg):
        classification = {"categoria": "reenvio_frances", "idioma": "francés"}

        result = execute(graph, config, email_msg, classification)

        assert "jesus82c@gmail.com" in result
        graph.forward_email.assert_called_once()

    def test_forward_dry_run(self, graph, config, email_msg):
        classification = {"categoria": "reenvio_ingles", "idioma": "inglés"}

        result = execute(graph, config, email_msg, classification, dry_run=True)

        assert "[DRY-RUN]" in result
        assert "jesus82c@gmail.com" in result
        graph.forward_email.assert_not_called()
        graph.update_email.assert_not_called()

    def test_forward_draft_mode(self, graph, config, email_msg):
        graph.draft_mode = True
        classification = {"categoria": "reenvio_ingles", "idioma": "inglés"}

        result = execute(graph, config, email_msg, classification)

        assert "draft forward" in result
        graph.forward_email.assert_called_once()
        graph.update_email.assert_called_once_with(
            "test@example.com",
            email_msg["id"],
            is_read=True,
            add_categories=[TAG_DRAFT_FORWARD],
        )


# ---------- execute: silent (via routing) ----------


class TestExecuteSilent:
    def test_spam_marks_read(self, graph, config, email_msg):
        classification = {"categoria": "spam", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert "silent" in result
        graph.update_email.assert_called_once_with(
            "test@example.com", email_msg["id"], is_read=True
        )
        graph.reply_to_email.assert_not_called()
        graph.forward_email.assert_not_called()

    def test_fuera_oficina_marks_read(self, graph, config, email_msg):
        classification = {"categoria": "fuera_oficina", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert "silent" in result
        assert "fuera_oficina" in result

    def test_spam_dry_run(self, graph, config, email_msg):
        classification = {"categoria": "spam", "idioma": "español"}

        result = execute(graph, config, email_msg, classification, dry_run=True)

        assert "[DRY-RUN]" in result
        graph.update_email.assert_not_called()


# ---------- execute: tag (pending attachment via routing) ----------


class TestExecuteTag:
    def test_informacion_general_tagged(self, graph, config, email_msg):
        classification = {"categoria": "informacion_general", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert TAG_PENDING_ATTACH in result
        graph.update_email.assert_called_once_with(
            "test@example.com",
            email_msg["id"],
            is_read=True,
            add_categories=[TAG_PENDING_ATTACH],
        )
        graph.reply_to_email.assert_not_called()

    def test_all_six_pending_categories(self, graph, config, email_msg):
        pending_cats = [
            "informacion_general",
            "live_sessions_info",
            "fechas_programa",
            "nivel_exigencia",
            "inscripcion_principiantes",
            "inscripcion_avanzadas",
        ]
        for cat in pending_cats:
            graph.reset_mock()
            graph.draft_mode = False
            classification = {"categoria": cat, "idioma": "español"}
            result = execute(graph, config, email_msg, classification)
            assert TAG_PENDING_ATTACH in result, f"Failed for {cat}"

    def test_pending_attachment_dry_run(self, graph, config, email_msg):
        classification = {"categoria": "fechas_programa", "idioma": "español"}

        result = execute(graph, config, email_msg, classification, dry_run=True)

        assert "[DRY-RUN]" in result
        assert TAG_PENDING_ATTACH in result
        graph.update_email.assert_not_called()


# ---------- execute: otros (tag via routing) ----------


class TestExecuteOtros:
    def test_otros_tagged_pendiente_gestionar(self, graph, config, email_msg):
        classification = {"categoria": "otros", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert TAG_PENDING_MANAGE in result
        graph.update_email.assert_called_once_with(
            "test@example.com",
            email_msg["id"],
            is_read=True,
            add_categories=[TAG_PENDING_MANAGE],
        )

    def test_otros_dry_run(self, graph, config, email_msg):
        classification = {"categoria": "otros", "idioma": "español"}

        result = execute(graph, config, email_msg, classification, dry_run=True)

        assert "[DRY-RUN]" in result
        graph.update_email.assert_not_called()


# ---------- execute: fallback ----------


class TestExecuteFallback:
    def test_unknown_categoria_fallback_to_pendiente(self, graph, config, email_msg):
        classification = {"categoria": "categoria_inventada", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert TAG_PENDING_MANAGE in result

    def test_missing_categoria_defaults_to_otros(self, graph, config, email_msg):
        classification = {"idioma": "español"}  # no "categoria" key

        result = execute(graph, config, email_msg, classification)

        # defaults to "otros" via .get("categoria", "otros") -> routing hit
        assert TAG_PENDING_MANAGE in result


# ---------- execute: new action types ----------


class TestExecuteDelete:
    def test_delete(self, graph, config, email_msg):
        config["routing"]["borrar_esto"] = {"action": "delete"}
        classification = {"categoria": "borrar_esto", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert "deleted" in result
        graph.delete_email.assert_called_once_with("test@example.com", email_msg["id"])

    def test_delete_dry_run(self, graph, config, email_msg):
        config["routing"]["borrar_esto"] = {"action": "delete"}
        classification = {"categoria": "borrar_esto", "idioma": "español"}

        result = execute(graph, config, email_msg, classification, dry_run=True)

        assert "[DRY-RUN]" in result
        assert "delete" in result
        graph.delete_email.assert_not_called()


class TestExecuteMove:
    def test_move(self, graph, config, email_msg):
        config["routing"]["mover_esto"] = {"action": "move", "folder": "Archivo"}
        classification = {"categoria": "mover_esto", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert "moved" in result
        assert "Archivo" in result
        graph.update_email.assert_called_once_with(
            "test@example.com", email_msg["id"], is_read=True
        )
        graph.move_email.assert_called_once_with(
            "test@example.com", email_msg["id"], "Archivo", parent_folder=None
        )

    def test_move_dry_run(self, graph, config, email_msg):
        config["routing"]["mover_esto"] = {"action": "move", "folder": "Archivo"}
        classification = {"categoria": "mover_esto", "idioma": "español"}

        result = execute(graph, config, email_msg, classification, dry_run=True)

        assert "[DRY-RUN]" in result
        graph.move_email.assert_not_called()


class TestExecuteTagAndMove:
    def test_tag_and_move(self, graph, config, email_msg):
        config["routing"]["interno"] = {
            "action": "tag_and_move",
            "tag": "INTERNO",
            "folder": "Internos",
        }
        classification = {"categoria": "interno", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert "tagged INTERNO" in result
        assert "Internos" in result
        graph.update_email.assert_called_once_with(
            "test@example.com",
            email_msg["id"],
            is_read=True,
            add_categories=["INTERNO"],
        )
        graph.move_email.assert_called_once_with(
            "test@example.com", email_msg["id"], "Internos", parent_folder=None
        )


# ---------- execute: generic folder on any action ----------


class TestGenericFolder:
    def test_forward_with_folder(self, graph, config, email_msg):
        config["routing"]["redirigir"] = {
            "action": "forward",
            "destination": {"name": "Test", "address": "test@test.com"},
            "folder": "Reenviados",
        }
        classification = {"categoria": "redirigir", "idioma": "español"}

        result = execute(graph, config, email_msg, classification)

        assert "Reenviados" in result
        graph.forward_email.assert_called_once()
        graph.move_email.assert_called_once_with(
            "test@example.com", email_msg["id"], "Reenviados", parent_folder=None
        )

    def test_no_folder_no_move(self, graph, config, email_msg):
        """Without a 'folder' field, no move happens."""
        classification = {"categoria": "spam", "idioma": "español"}

        execute(graph, config, email_msg, classification)

        graph.move_email.assert_not_called()


# ---------- execute: generic is_read override ----------


class TestGenericIsRead:
    def test_move_con_is_read_false_queda_sin_leer(self, graph, config, email_msg):
        """`newsletters` y `spam_sin_confirmar`: fuera del inbox, pero sin leer."""
        config["routing"]["x"] = {"action": "move", "folder": "Spam IA", "is_read": False}

        result = execute(graph, config, email_msg, {"categoria": "x"})

        assert "marked unread" in result
        graph.move_email.assert_called_once()
        # move marca leído y el override de la regla lo deshace después.
        calls = graph.update_email.call_args_list
        assert [c.kwargs["is_read"] for c in calls] == [True, False]

    def test_dry_run_no_toca_el_buzon(self, graph, config, email_msg):
        config["routing"]["x"] = {"action": "silent", "folder": "Archivo", "is_read": False}

        result = execute(graph, config, email_msg, {"categoria": "x"}, dry_run=True)

        assert "move -> 'Archivo'" in result
        assert "marked unread" in result
        graph.update_email.assert_not_called()
        graph.move_email.assert_not_called()

    def test_is_read_true_no_anade_la_marca(self, graph, config, email_msg):
        config["routing"]["x"] = {"action": "silent", "is_read": True}

        assert "marked unread" not in execute(graph, config, email_msg, {"categoria": "x"})


# ---------- Signature / footer ----------


class TestSignature:
    """Verify the aiship.co marketing footer appears in all outgoing emails."""

    def test_default_signature_contains_aiship(self):
        """Default signature file resolves and contains aiship.co branding."""
        _signature_cache.clear()
        sig = _load_signature({})
        assert "aiship.co" in sig

    def test_signature_disabled_with_empty_string(self):
        _signature_cache.clear()
        sig = _load_signature({"signature_file": ""})
        assert sig == ""

    def test_signature_cached_after_first_load(self):
        _signature_cache.clear()
        sig1 = _load_signature({})
        sig2 = _load_signature({})
        assert sig1 is sig2  # same object from cache

    def test_forward_body_suffix_contains_signature(self, graph, config, email_msg):
        _signature_cache.clear()
        classification = {"categoria": "reenvio_ingles", "idioma": "inglés"}
        execute(graph, config, email_msg, classification)
        suffix = graph.forward_email.call_args[1]["body_suffix"]
        assert "aiship.co" in suffix
