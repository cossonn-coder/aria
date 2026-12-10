# tests/interfaces/test_telegram_interface.py
#
# Sprint 21 (#62) : send() réessaie un envoi Telegram après une erreur
# réseau transitoire au lieu de perdre la réponse.
# Sprint 30 : signal d'attente (#103), photo en échec sautée (#104).

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from telegram.error import TimedOut

from core.event import EventType
from interfaces import telegram_interface
from interfaces.telegram_interface import TelegramInterface


@pytest.fixture(autouse=True)
def feedback_writer():
    # Sprint 67 : chaque envoi est noté dans aria_feedback ; jamais de vraie écriture en test.
    with patch("interfaces.telegram_interface.write_sent_message", MagicMock()) as sent, \
            patch("interfaces.telegram_interface.update_message_feedback", MagicMock()) as feedback:
        yield sent, feedback


@pytest.mark.asyncio
async def test_send_text_retries_after_timeout():
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    # Premier appel : timeout réseau ; second : succès.
    iface.app.bot.send_message = AsyncMock(side_effect=[TimedOut(), None])

    with patch("interfaces.telegram_interface.asyncio.sleep", new=AsyncMock()) as sleep:
        await iface.send(42, "bonjour")

    assert iface.app.bot.send_message.await_count == 2
    sleep.assert_awaited_once_with(2)


@pytest.mark.asyncio
async def test_send_images_text_sends_photos_then_text(tmp_path):
    # Sprint 26 : images_text → une photo par image, puis le texte.
    paths = []
    for i in range(2):
        p = tmp_path / f"pos{i}.png"
        p.write_bytes(b"png")
        paths.append(str(p))
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    calls = []
    iface.app.bot.send_photo = AsyncMock(side_effect=lambda **kw: calls.append("photo"))
    iface.app.bot.send_message = AsyncMock(side_effect=lambda **kw: calls.append("text"))

    await iface.send(42, {
        "type": "images_text",
        "images": [{"path": p, "caption": "Position"} for p in paths],
        "text": "explication",
    })

    assert calls == ["photo", "photo", "text"]


@pytest.mark.asyncio
async def test_analysis_link_line_becomes_button(tmp_path):
    # Sprint 71 : la ligne « ♟ Voir l'analyse : <url> » quitte la légende et devient un bouton.
    path = tmp_path / "curve.png"
    path.write_bytes(b"png")
    url = "https://t.me/aria_bot?startapp=0123456789abcdef"
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_photo = AsyncMock()

    await iface.send(42, {
        "type": "images_text",
        "images": [{"path": str(path), "caption": f"Partie contre Ami\nBilan : bien.\n♟ Voir l'analyse : {url}"}],
        "text": "",
    })

    kwargs = iface.app.bot.send_photo.await_args.kwargs
    assert kwargs["caption"] == "Partie contre Ami\nBilan : bien."
    button = kwargs["reply_markup"].inline_keyboard[0][0]
    assert (button.text, button.url) == ("♟ Voir l'analyse", url)
    iface.app.bot.send_message.assert_not_called()


@pytest.mark.asyncio
async def test_send_failure_is_kept_and_delivered_before_next_reply():
    # Sprint 29 : réessais épuisés → pas d'exception, réponse mise en attente,
    # puis livrée (après avertissement) avant la réponse suivante.
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock(side_effect=[TimedOut()] * 3)

    with patch("interfaces.telegram_interface.asyncio.sleep", new=AsyncMock()):
        await iface.send(42, "perdue")

    sent = []
    iface.app.bot.send_message = AsyncMock(side_effect=lambda **kw: sent.append(kw["text"]))
    await iface.send(42, "courante")

    assert sent == [
        "⚠️ Ma réponse précédente n'avait pas pu partir :",
        "perdue",
        "courante",
    ]


# ── Sprint 30 (#103) : signal d'attente pendant le traitement ────────────────

def _waiting_iface(delay):
    """Interface dont le kernel met `delay` secondes à répondre."""
    async def slow_handle_event(event):
        await asyncio.sleep(delay)
        return "réponse"
    kernel = MagicMock()
    kernel.handle_event = slow_handle_event
    iface = TelegramInterface(kernel=kernel, token="x")
    iface.app = MagicMock()
    iface.app.bot.send_chat_action = AsyncMock()
    iface.app.bot.send_message = AsyncMock()
    return iface


@pytest.mark.asyncio
async def test_long_processing_sends_wait_notice_once(monkeypatch):
    monkeypatch.setattr(telegram_interface, "TYPING_REFRESH_SECONDS", 0.01)
    monkeypatch.setattr(telegram_interface, "WAIT_NOTICE_SECONDS", 0.05)
    iface = _waiting_iface(0.2)

    result = await iface._handle_with_waiting(42, event=MagicMock())
    await asyncio.sleep(0.1)  # aucune tâche d'attente ne survit à la réponse

    assert result == "réponse"
    assert iface.app.bot.send_chat_action.await_count >= 1
    iface.app.bot.send_message.assert_awaited_once_with(
        chat_id=42, text=telegram_interface.WAIT_NOTICE,
    )


@pytest.mark.asyncio
async def test_short_processing_sends_no_wait_notice(monkeypatch):
    monkeypatch.setattr(telegram_interface, "TYPING_REFRESH_SECONDS", 0.01)
    monkeypatch.setattr(telegram_interface, "WAIT_NOTICE_SECONDS", 0.05)
    iface = _waiting_iface(0.01)

    await iface._handle_with_waiting(42, event=MagicMock())
    await asyncio.sleep(0.1)

    iface.app.bot.send_message.assert_not_awaited()


# ── Sprint 30 (#104) : photo en échec définitif sautée ───────────────────────

@pytest.mark.asyncio
async def test_images_text_failed_photo_is_skipped_text_still_sent(tmp_path):
    p = tmp_path / "pos.png"
    p.write_bytes(b"png")
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_photo = AsyncMock(side_effect=TimedOut())
    iface.app.bot.send_message = AsyncMock()

    with patch("interfaces.telegram_interface.asyncio.sleep", new=AsyncMock()):
        await iface.send(42, {
            "type": "images_text",
            "images": [{"path": str(p), "caption": "Position"}],
            "text": "explication",
        })

    iface.app.bot.send_message.assert_awaited_once_with(chat_id=42, text="explication")


@pytest.mark.asyncio
async def test_submit_text_from_thread_goes_through_kernel_and_send(monkeypatch):
    # Sprint 39, tronçon 02 : l'échiquier envoie un PGN comme un message de Nico.
    monkeypatch.setattr(telegram_interface.config, "allowed_user_id", 777)
    kernel = MagicMock()
    kernel.handle_event = AsyncMock(return_value="analyse")
    iface = TelegramInterface(kernel=kernel, token="x")
    iface.app = MagicMock()
    iface.app.bot.send_chat_action = AsyncMock()
    iface.send = AsyncMock()
    iface.loop = asyncio.get_running_loop()

    pgn = '[White "nico"]\n\n1. e4 e5 *'
    assert await asyncio.to_thread(iface.submit_text, pgn) is True
    for _ in range(100):
        if iface.send.await_count:
            break
        await asyncio.sleep(0.01)

    event = kernel.handle_event.await_args.args[0]
    assert event.content == pgn
    assert event.user_id == "777"
    iface.send.assert_awaited_once_with(777, "analyse")


def test_submit_text_without_loop_returns_false():
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    assert iface.submit_text("1. e4 *") is False


# ── Sprint 40 (#131) : filtre utilisateur et métacommandes ──────────────────

def _update_from(user_id, text="bonjour"):
    """Update Telegram minimal : message texte privé de user_id."""
    from datetime import datetime
    from telegram import Chat, Message, Update, User
    user = User(id=user_id, first_name="x", is_bot=False)
    message = Message(
        message_id=1, date=datetime.now(), chat=Chat(id=user_id, type="private"),
        from_user=user, text=text,
    )
    return Update(update_id=1, message=message)


def _command_update(chat_id=42):
    update = MagicMock()
    update.effective_chat.id = chat_id
    return update


def test_text_from_other_user_is_not_handled(monkeypatch):
    # Seul ALLOWED_USER_ID atteint _handle_message (donc le kernel).
    monkeypatch.setattr(telegram_interface.config, "allowed_user_id", 777)
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface._add_handlers()
    text_handler = iface.app.add_handler.call_args_list[0].args[0]

    assert not text_handler.check_update(_update_from(999))
    assert text_handler.check_update(_update_from(777))


@pytest.mark.asyncio
async def test_help_command_lists_commands():
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock()

    await iface._cmd_help(_command_update(), None)

    text = iface.app.bot.send_message.await_args.kwargs["text"]
    for name in telegram_interface.meta_commands.COMMANDS:
        assert f"/{name}" in text


@pytest.mark.asyncio
async def test_board_https_sends_web_app_button(monkeypatch):
    # Sprint 41 : URL https → bouton Mini App vers l'échiquier.
    url = "https://aria.example.ts.net"
    monkeypatch.setattr(telegram_interface.config, "board_url", url)
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock()

    await iface._cmd_board(_command_update(), None)

    kwargs = iface.app.bot.send_message.await_args.kwargs
    button = kwargs["reply_markup"].inline_keyboard[0][0]
    assert button.web_app.url == url


@pytest.mark.asyncio
async def test_board_http_sends_plain_link(monkeypatch):
    # Sprint 41 : URL http → lien texte, pas de bouton (refusé par Telegram).
    url = "http://192.168.1.124:5002"
    monkeypatch.setattr(telegram_interface.config, "board_url", url)
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock()

    await iface._cmd_board(_command_update(), None)

    kwargs = iface.app.bot.send_message.await_args.kwargs
    assert kwargs["text"] == url
    assert "reply_markup" not in kwargs


@pytest.mark.asyncio
async def test_reboot_writes_marker_and_stops(monkeypatch, tmp_path):
    marker = tmp_path / "aria" / "reboot_pending"
    monkeypatch.setattr(telegram_interface, "REBOOT_MARKER", marker)
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock()

    await iface._cmd_reboot(_command_update(), None)

    assert marker.exists()
    assert iface.restart_requested is True
    iface.app.stop_running.assert_called_once()


@pytest.mark.asyncio
async def test_post_init_with_marker_announces_back(monkeypatch, tmp_path):
    marker = tmp_path / "reboot_pending"
    marker.touch()
    monkeypatch.setattr(telegram_interface, "REBOOT_MARKER", marker)
    monkeypatch.setattr(telegram_interface.config, "allowed_user_id", 777)
    # Sprint 71 : _post_init pose config.bot_username, restauré après le test.
    monkeypatch.setattr(telegram_interface.config, "bot_username", "")
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    application = MagicMock()
    application.bot.username = "aria_bot"
    application.bot.set_my_commands = AsyncMock()
    application.bot.send_message = AsyncMock()

    await iface._post_init(application)

    application.bot.send_message.assert_awaited_once_with(chat_id=777, text="✅ De retour.")
    assert not marker.exists()
    application.bot.set_my_commands.assert_awaited_once()
    assert telegram_interface.config.bot_username == "aria_bot"


@pytest.mark.asyncio
async def test_again_resends_last_kernel_reply():
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    sent = []
    iface.app.bot.send_message = AsyncMock(side_effect=lambda **kw: sent.append(kw["text"]))

    await iface.send(42, "réponse du kernel")
    await iface._cmd_help(_command_update(), None)
    await iface._cmd_again(_command_update(), None)

    assert sent[-1] == "réponse du kernel"


@pytest.mark.asyncio
async def test_oublie_writes_reset_marker_with_chat_key(monkeypatch):
    written = []
    monkeypatch.setattr(telegram_interface, "write_conversation_reset", written.append)
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock()

    await iface._cmd_oublie(_command_update(chat_id=42), MagicMock(args=[]))

    assert written == ["42"]
    text = iface.app.bot.send_message.await_args.kwargs["text"]
    assert text == telegram_interface.meta_commands.FORGET_TEXT


@pytest.mark.asyncio
async def test_oublie_n_deletes_fact(monkeypatch):
    """Sprint 77 : /oublie 2 retire le 2e fait de /faits, sans toucher à la conversation."""
    deleted, resets = [], []
    monkeypatch.setattr(telegram_interface, "delete_fact", deleted.append)
    monkeypatch.setattr(telegram_interface, "write_conversation_reset", resets.append)
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock()
    iface.bridge = MagicMock()
    iface.bridge.load_facts.return_value = [
        {"id": "semantic_faits_a", "text": "a", "timestamp": "t"},
        {"id": "semantic_faits_b", "text": "code 8426", "timestamp": "t"},
    ]

    await iface._cmd_oublie(_command_update(chat_id=42), MagicMock(args=["2"]))

    assert deleted == ["semantic_faits_b"] and resets == []
    text = iface.app.bot.send_message.await_args.kwargs["text"]
    assert text == "🗑️ Fait 2 oublié : « code 8426 »"


@pytest.mark.asyncio
async def test_issue_cadence_and_outcome_same_game(monkeypatch):
    """Sprint 78 : /issue X longue défaite corrige cadence et issue de la même fiche."""
    cadences, results = [], []
    monkeypatch.setattr(telegram_interface, "update_chess_game_cadence", lambda *a: cadences.append(a))
    monkeypatch.setattr(telegram_interface, "update_chess_game_result", lambda *a: results.append(a))
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock()
    iface.bridge = MagicMock()
    iface.bridge.load_chess_games.return_value = [
        {"id": "g1", "opponent": "GianLuca", "date": "2026.12.08", "nico_color": "white"},
    ]

    await iface._cmd_issue(_command_update(chat_id=42), MagicMock(args=["GianLuca", "longue", "défaite"]))

    assert cadences == [("g1", "longue")] and results == [("g1", "0-1", "loss")]
    text = iface.app.bot.send_message.await_args.kwargs["text"]
    assert text == ("✅ Cadence corrigée : contre GianLuca (2026-12-08) → longue.\n"
                    "✅ Issue corrigée : contre GianLuca (2026-12-08) → défaite.")


# ── Sprint 42 : aiguillage des documents reçus ──────────────────────────────

def _document_update(file_name, mime_type, data, file_size=None, caption=None):
    """Update factice : document dont le téléchargement écrit `data`."""
    async def _download(custom_path):
        Path(custom_path).write_bytes(data)
        return custom_path
    tg_file = MagicMock()
    tg_file.download_to_drive = AsyncMock(side_effect=_download)
    update = MagicMock()
    update.effective_user.id = 777
    update.effective_chat.id = 42
    update.message.caption = caption
    document = update.message.document
    document.file_name = file_name
    document.mime_type = mime_type
    document.file_size = len(data) if file_size is None else file_size
    document.file_unique_id = "uid"
    document.get_file = AsyncMock(return_value=tg_file)
    return update


def _document_iface(monkeypatch, tmp_path):
    monkeypatch.setattr(telegram_interface.config, "file_receive_dir", str(tmp_path))
    kernel = MagicMock()
    kernel.handle_event = AsyncMock(return_value="réponse")
    iface = TelegramInterface(kernel=kernel, token="x")
    iface.app = MagicMock()
    iface.app.bot.send_chat_action = AsyncMock()
    iface.app.bot.send_message = AsyncMock()
    return iface, kernel


@pytest.mark.asyncio
async def test_document_too_big_answers_without_kernel(monkeypatch, tmp_path):
    iface, kernel = _document_iface(monkeypatch, tmp_path)
    update = _document_update("gros.pdf", "application/pdf", b"x", file_size=21 * 1024 * 1024)

    await iface._handle_document(update, None)

    kernel.handle_event.assert_not_awaited()
    update.message.document.get_file.assert_not_awaited()
    iface.app.bot.send_message.assert_awaited_once_with(chat_id=42, text=telegram_interface.FILE_TOO_BIG)


@pytest.mark.asyncio
async def test_document_image_becomes_image_event(monkeypatch, tmp_path):
    iface, kernel = _document_iface(monkeypatch, tmp_path)

    await iface._handle_document(_document_update("photo.png", "image/png", b"png", caption="c'est quoi ?"), None)

    event = kernel.handle_event.await_args.args[0]
    assert event.type == EventType.IMAGE
    assert event.content == {"file_path": str(tmp_path / "uid_photo.png"), "caption": "c'est quoi ?"}


@pytest.mark.asyncio
async def test_document_pgn_goes_as_text_with_caption(monkeypatch, tmp_path):
    iface, kernel = _document_iface(monkeypatch, tmp_path)
    pgn = '[White "nico"]\n\n1. e4 e5 *'

    await iface._handle_document(
        _document_update("Ma partie.PGN", "application/octet-stream", pgn.encode(), caption="analyse"), None,
    )

    event = kernel.handle_event.await_args.args[0]
    assert event.type == EventType.TEXT
    assert event.content == f"analyse\n\n{pgn}"


@pytest.mark.asyncio
async def test_document_pgn_several_games_announced(monkeypatch, tmp_path):
    iface, kernel = _document_iface(monkeypatch, tmp_path)
    pgn = '[White "a"]\n\n1. e4 e5 *\n\n[White "b"]\n\n1. d4 d5 *'

    await iface._handle_document(_document_update("p.pgn", "application/octet-stream", pgn.encode()), None)

    iface.app.bot.send_message.assert_any_await(
        chat_id=42, text=telegram_interface.PGN_MULTI_NOTICE.format(n=2))
    kernel.handle_event.assert_awaited_once()


@pytest.mark.asyncio
async def test_document_other_becomes_file_event(monkeypatch, tmp_path):
    iface, kernel = _document_iface(monkeypatch, tmp_path)

    await iface._handle_document(_document_update("mon rapport.txt", "text/plain", b"texte"), None)

    event = kernel.handle_event.await_args.args[0]
    assert event.type == EventType.FILE
    assert event.content == {
        "file_path": str(tmp_path / "uid_mon_rapport.txt"),
        "file_name": "mon rapport.txt",
        "caption": None,
    }


# ── Sprint 51 : PGN collé découpé en plusieurs messages par Telegram ─────────

def _text_update(text, message_id):
    update = MagicMock()
    update.effective_user.id = 7
    update.effective_chat.id = 42
    update.message.text = text
    update.message.message_id = message_id
    return update


@pytest.mark.asyncio
async def test_pgn_split_in_two_messages_is_glued_back():
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface._process_text = AsyncMock()
    # Coupure au milieu d'un coup, comme au run live (« N » | « xe5 »).
    head = '[White "Nico"]\n[Black "X"]\n[Result "1-0"]\n\n1. e4 e5 2. N'
    tail = "f3 Nc6 3. Bb5 1-0"

    await iface._handle_message(_text_update(head, 1), None)
    iface._process_text.assert_not_awaited()
    await iface._handle_message(_text_update(tail, 2), None)

    iface._process_text.assert_awaited_once_with("7", 42, head + tail)
    assert iface.pgn_fragments == {}


def test_glue_restores_space_dropped_at_cut():
    head = '[White "Nico"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3'
    tail = "Nc6 3. Bb5 1-0"
    assert telegram_interface._glue(head, tail) == f"{head} {tail}"


@pytest.mark.asyncio
async def test_parties_details_sends_html_with_mini_app_links():
    # Sprint 65 (62-3) : /parties details → HTML, lignes de partie en liens Mini App.
    bridge = MagicMock()
    bridge.load_chess_games.return_value = [{
        "id": "chess_game_0123456789abcdef", "nico_color": "white", "outcome": "win",
        "opening": "Italian Game", "opponent": "adv", "date": "2026.11.04",
    }]
    iface = TelegramInterface(kernel=MagicMock(), token="x", bridge=bridge)
    iface.app = MagicMock()
    iface.app.bot.username = "aria_bot"
    iface.app.bot.send_message = AsyncMock()
    context = MagicMock()
    context.args = ["details", "tout"]

    await iface._cmd_parties(_command_update(), context)

    kwargs = iface.app.bot.send_message.await_args.kwargs
    assert kwargs["parse_mode"] == "HTML"
    assert '<a href="https://t.me/aria_bot?startapp=0123456789abcdef">' in kwargs["text"]


# ── Sprint 67 : retours 👍 / 👎 sur les messages envoyés ─────────────────────

@pytest.mark.asyncio
async def test_sent_text_is_noted_with_its_request(feedback_writer):
    sent, _ = feedback_writer
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock(return_value=MagicMock(message_id=7, text="ok", caption=None, photo=None))
    iface.current_request[42] = "salut"

    await iface.send(42, "ok")

    sent.assert_called_once_with(42, 7, "ok", "text", "salut")


@pytest.mark.asyncio
async def test_reaction_updates_feedback(feedback_writer):
    from telegram import ReactionTypeEmoji
    _, feedback = feedback_writer
    iface = TelegramInterface(kernel=MagicMock(), token="x")
    update = MagicMock()
    update.message_reaction.chat.id = 42
    update.message_reaction.message_id = 7
    update.message_reaction.new_reaction = (ReactionTypeEmoji("👎"),)

    await iface._handle_reaction(update, None)

    feedback.assert_called_once_with(42, 7, "👎")


@pytest.mark.asyncio
async def test_reply_with_emoji_notes_comment_not_kernel(feedback_writer):
    _, feedback = feedback_writer
    kernel = MagicMock()
    kernel.handle_event = AsyncMock()
    iface = TelegramInterface(kernel=kernel, token="x")
    iface.app = MagicMock()
    iface.app.bot.send_message = AsyncMock()
    context = MagicMock()
    context.bot.id = 999
    update = _text_update("👎 trop long", 3)
    update.message.reply_to_message.from_user.id = 999
    update.message.reply_to_message.message_id = 7

    await iface._handle_message(update, context)

    feedback.assert_called_once_with(42, 7, "👎", comment="trop long")
    kernel.handle_event.assert_not_called()
    iface.app.bot.send_message.assert_awaited_once_with(chat_id=42, text=telegram_interface.FEEDBACK_ACK)
