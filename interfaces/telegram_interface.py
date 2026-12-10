# aria/interfaces/telegram_interface.py
#
# Interface Telegram d'ARIA.
#
# Responsabilité : transformer les events Telegram en Event typés,
# appeler kernel.handle_event(), et envoyer la réponse.
#
# Ce module ne contient aucune logique métier.
# Il sait lire les types Telegram (texte, photo, document) et envoyer
# les réponses appropriées (texte, photo).
#
# Gestion de la concurrence : un Lock par user_id évite les
# réponses entrelacées si l'utilisateur envoie plusieurs messages rapides.

from telegram import (
    BotCommand, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, ReactionTypeEmoji, Update, WebAppInfo,
)
from telegram.constants import ChatAction
from telegram.error import NetworkError, TelegramError
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    MessageReactionHandler,
    filters,
)

from collections import defaultdict
import asyncio
import io
import re
from pathlib import Path

import chess.pgn

from config import config
from interfaces import meta_commands
from interfaces.base_interface import BaseInterface
from memory.writer import (
    delete_consigne,
    delete_fact,
    update_chess_game_cadence,
    update_chess_game_result,
    update_message_feedback,
    write_conversation_reset,
    write_consigne,
    write_sent_message,
)
from core.event import Event, EventType
from files.extract import extract_text
from logger import get_logger

log = get_logger(__name__)

# Retry des envois sur erreur réseau : 3 tentatives, attentes 2 s puis 4 s.
# Doublon possible si Telegram a reçu le message mais que la réponse s'est
# perdue en route — accepté (sprint 21, Q3).
SEND_ATTEMPTS = 3
SEND_BACKOFF_SECONDS = (2, 4)

# Préfixe de la réponse non livrée, renvoyée avant la réponse suivante (sprint 29).
UNDELIVERED_NOTICE = "⚠️ Ma réponse précédente n'avait pas pu partir :"

# Signal d'attente pendant le traitement (sprint 30, #103) : indicateur
# « écrit… » renvoyé toutes les 4 s (Telegram l'efface après 5 s), et un
# seul message d'attente si le traitement dépasse 20 s (sprint 31, #111).
TYPING_REFRESH_SECONDS = 4
WAIT_NOTICE_SECONDS = 20
WAIT_NOTICE = "⏳ Je travaille dessus, ça peut prendre jusqu'à 2 minutes."

# Documents reçus (sprint 42) : au-delà de 20 Mo, la Bot API refuse le
# téléchargement ; on répond directement, sans kernel.
MAX_FILE_BYTES = 20 * 1024 * 1024
FILE_TOO_BIG = "Fichier trop gros : je ne peux lire que les fichiers de 20 Mo au plus."
# Annonce d'un .pgn de plusieurs parties : le bilan groupé arrive à la fin.
PGN_MULTI_NOTICE = ("♟ {n} parties trouvées : je les analyse toutes et je t'envoie "
                    "le bilan groupé à la fin (≈ 2 min par partie).")

# PGN collé trop long (> 4 096 caractères, fréquent avec les horloges) : le
# client Telegram le découpe en plusieurs messages (sprint 51). Un texte dont
# l'en-tête [Result "X"] existe mais qui ne finit pas par X est un fragment :
# on le garde et on y recolle les messages suivants. Sans suite au bout de
# PGN_FRAGMENT_WAIT secondes, le texte gardé est traité tel quel.
PGN_FRAGMENT_WAIT = 10
_RESULT_HEADER_RE = re.compile(r'\[Result "([^"]+)"\]')


def _is_pgn_fragment(text: str) -> bool:
    """True si le texte annonce un résultat PGN sans finir par lui (suite à venir)."""
    results = _RESULT_HEADER_RE.findall(text)
    return bool(results) and not text.rstrip().endswith(results[-1])


def _glue(head: str, tail: str) -> str:
    """Recolle deux morceaux d'un PGN coupé par Telegram.

    La coupure tombe n'importe où, même au milieu d'un coup (« N » | « xe5 ») :
    on recolle bout à bout. Si elle est tombée sur un espace que Telegram a
    retiré, il faut le remettre. On garde la jointure qui se lit sans erreur.
    """
    for sep in ("", " "):
        game = chess.pgn.read_game(io.StringIO(head + sep + tail))
        if game is not None and not game.errors:
            return head + sep + tail
    return head + tail


# Sprint 71 : ligne de légende posée par le router d'échecs (même préfixe que
# ANALYSIS_LINK_PREFIX de chess_router), transformée ici en bouton.
ANALYSIS_LINK_PREFIX = "♟ Voir l'analyse : "


def _split_analysis_link(caption: str) -> tuple[str, str | None]:
    """Retire de la légende la ligne « ♟ Voir l'analyse : <url> ».

    Retourne (légende sans la ligne, url), ou (légende intacte, None) sans ligne de lien.
    """
    lines = caption.split("\n")
    for i, line in enumerate(lines):
        if line.startswith(ANALYSIS_LINK_PREFIX):
            return "\n".join(lines[:i] + lines[i + 1:]), line.removeprefix(ANALYSIS_LINK_PREFIX).strip()
    return caption, None


# Marqueur posé par /reboot, lu au démarrage suivant pour annoncer le retour
# (sprint 40). Constante module : surchargée en test.
REBOOT_MARKER = Path.home() / ".aria" / "reboot_pending"

# Retour par réponse (sprint 67) : une réponse à un message d'ARIA qui commence
# par l'un de ces emojis note réaction + commentaire au lieu de partir au kernel.
FEEDBACK_EMOJIS = ("👍", "👎")
FEEDBACK_ACK = "📝 Retour noté."


def _log_external_failure(future):
    """Journalise l'exception d'un traitement lancé par submit_text."""
    exc = future.exception()
    if exc is not None:
        log.error("telegram_external failed: %s", type(exc).__name__, exc_info=exc)


class TelegramInterface(BaseInterface):

    def __init__(self, kernel, token: str, bridge=None):
        super().__init__(kernel)
        self.token = token
        # MempalaceBridge dédié aux métacommandes /status et /parties
        # (sprint 40), en lecture seule, construit par bot.py.
        self.bridge = bridge
        # Un lock par user_id — sérialise les messages d'un même utilisateur
        self.user_locks = defaultdict(asyncio.Lock)
        # Dernière réponse non livrée par chat_id, en RAM (perdue au
        # redémarrage, accepté). Livrée avant la réponse suivante.
        self.undelivered = {}
        # Boucle asyncio de PTB, connue une fois start() lancé (sprint 39) :
        # submit_text s'en sert pour traiter un texte venu d'un autre thread.
        self.loop = None
        # Dernière réponse du kernel livrée, par chat_id, en RAM : /again la
        # renvoie (sprint 40). Les sorties de métacommandes n'y passent pas.
        self.last_reply = {}
        # Posé par /reboot : bot.py sort alors en code 1, systemd relance.
        self.restart_requested = False
        # Fragment de PGN en attente de sa suite, par chat_id : (texte, tâche
        # de traitement différé). En RAM (sprint 51).
        self.pgn_fragments = {}
        # Demande en cours de traitement, par chat_id (sprint 67) : notée avec
        # chaque message envoyé, pour juger une réponse avec sa question.
        # Un décalage entre deux messages très rapprochés est accepté.
        self.current_request = {}

    def start(self):
        self.app = ApplicationBuilder().token(self.token).post_init(self._post_init).build()
        self._add_handlers()

        # Erreurs non rattrapées (getUpdates en échec, envoi définitivement
        # échoué) : une ligne WARNING au lieu d'une trace ERROR complète.
        self.app.add_error_handler(self._on_error)

        # Retries de bootstrap infinis : PTB réessaie indéfiniment l'initialisation
        # (get_me) au lieu de lever et de tuer le process au démarrage.
        # ALL_TYPES : sans lui, Telegram n'envoie pas les réactions (sprint 67).
        self.app.run_polling(bootstrap_retries=-1, allowed_updates=Update.ALL_TYPES)

    def _add_handlers(self):
        """Branche messages, photos et métacommandes, filtrés sur Nico seul."""
        # Le bot n'est pas public : tout autre compte est ignoré (sprint 40).
        only_nico = filters.User(user_id=config.allowed_user_id)

        # Messages texte
        self.app.add_handler(
            MessageHandler(only_nico & filters.TEXT & ~filters.COMMAND, self._handle_message)
        )

        # Photos envoyées par l'utilisateur
        self.app.add_handler(
            MessageHandler(only_nico & filters.PHOTO, self._handle_photo)
        )

        # Documents (fichiers) envoyés par l'utilisateur (sprint 42)
        self.app.add_handler(
            MessageHandler(only_nico & filters.Document.ALL, self._handle_document)
        )

        # Métacommandes : une méthode _cmd_<nom> par entrée de COMMANDS.
        for name in meta_commands.COMMANDS:
            self.app.add_handler(
                CommandHandler(name, getattr(self, f"_cmd_{name}"), filters=only_nico)
            )

        # Réactions 👍 / 👎 de Nico sur les messages d'ARIA (sprint 67).
        self.app.add_handler(
            MessageReactionHandler(
                self._handle_reaction, user_id=config.allowed_user_id,
                # Filtre par utilisateur : PTB exige d'exclure les réactions anonymes (comptes).
                message_reaction_types=MessageReactionHandler.MESSAGE_REACTION_UPDATED,
            )
        )

        # Demande d'origine des métacommandes, notée en un seul endroit : groupe -1,
        # traité avant le CommandHandler de la commande (sprint 67).
        self.app.add_handler(
            MessageHandler(only_nico & filters.COMMAND, self._note_command), group=-1
        )

    async def _note_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Mémorise la commande reçue comme demande d'origine des messages qui suivent."""
        self.current_request[update.effective_chat.id] = update.message.text

    async def _post_init(self, application):
        """
        post_init PTB : boucle mémorisée, commandes déclarées à Telegram,
        annonce du retour si le démarrage fait suite à un /reboot.
        """
        await self._remember_loop(application)
        # Nom du bot pour les liens vers l'échiquier écrits par le router d'échecs (sprint 71).
        config.bot_username = application.bot.username
        await application.bot.set_my_commands(
            [BotCommand(name, description) for name, description in meta_commands.COMMANDS.items()]
        )
        if REBOOT_MARKER.exists():
            await application.bot.send_message(
                chat_id=config.allowed_user_id, text=meta_commands.BACK_TEXT,
            )
            REBOOT_MARKER.unlink()
            log.info("meta_reboot back")

    async def _remember_loop(self, application):
        """post_init PTB : mémorise la boucle qui fait tourner le bot."""
        self.loop = asyncio.get_running_loop()

    async def _on_error(self, update, context: ContextTypes.DEFAULT_TYPE):
        """Error handler PTB : journalise l'erreur en une ligne, sans trace."""
        err = context.error
        log.warning("telegram error: %s: %s", type(err).__name__, err)

    # =========================================================
    # HANDLERS ENTRANTS
    # =========================================================

    async def _handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Reçoit un message texte, crée un Event TEXT, attend la réponse."""

        # Trace de réception — sert à diagnostiquer un éventuel double
        # traitement d'un même update (#63).
        log.info(
            "telegram_update update_id=%s message_id=%s type=text",
            update.update_id, update.message.message_id,
        )

        user_id, chat_id = str(update.effective_user.id), update.effective_chat.id
        text = update.message.text

        # Réponse 👍 / 👎 à un message d'ARIA : retour noté, pas de conversation (sprint 67).
        replied = update.message.reply_to_message
        if (text.startswith(FEEDBACK_EMOJIS) and replied is not None
                and replied.from_user is not None and replied.from_user.id == context.bot.id):
            emoji = next(e for e in FEEDBACK_EMOJIS if text.startswith(e))
            comment = text[len(emoji):].strip()
            await asyncio.to_thread(update_message_feedback, chat_id, replied.message_id, emoji, comment=comment)
            log.info("feedback_comment chat_id=%s message_id=%s reaction=%s chars=%d",
                     chat_id, replied.message_id, emoji, len(comment))
            # Envoi direct, hors _deliver : l'accusé n'est pas un message à juger.
            await self.app.bot.send_message(chat_id=chat_id, text=FEEDBACK_ACK)
            return

        pending = self.pgn_fragments.pop(chat_id, None)
        if pending is not None:
            pending_text, timer = pending
            timer.cancel()
            text = _glue(pending_text, text)
        if _is_pgn_fragment(text):
            log.info("telegram_pgn_fragment chat_id=%s chars=%d", chat_id, len(text))
            timer = asyncio.create_task(self._flush_pgn_fragment(user_id, chat_id))
            self.pgn_fragments[chat_id] = (text, timer)
            return
        await self._process_text(user_id, chat_id, text)

    async def _flush_pgn_fragment(self, user_id: str, chat_id: int):
        """Sans suite dans le délai, traite le fragment gardé tel quel."""
        await asyncio.sleep(PGN_FRAGMENT_WAIT)
        text, _ = self.pgn_fragments.pop(chat_id)
        log.warning("telegram_pgn_fragment incomplete chat_id=%s chars=%d", chat_id, len(text))
        await self._process_text(user_id, chat_id, text)

    async def _process_text(self, user_id: str, chat_id: int, text: str):
        """Traite un texte de l'utilisateur : kernel sous verrou, puis envoi de la réponse."""
        self.current_request[chat_id] = text
        async with self.user_locks[user_id]:
            event = Event.create(
                event_type=EventType.TEXT,
                user_id=user_id,
                content=text,
                metadata={"chat_id": chat_id},
            )
            result = await self._handle_with_waiting(chat_id, event)

        await self.send(chat_id, result)

    async def _handle_reaction(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Réaction de Nico sur un message (sprint 67) : posée sur la fiche du message,
        sans réponse. Dernier emoji de la liste ; "" si retirée ou emoji personnalisé.
        """
        reaction = update.message_reaction
        chat_id, message_id = reaction.chat.id, reaction.message_id
        last = reaction.new_reaction[-1] if reaction.new_reaction else None
        emoji = last.emoji if isinstance(last, ReactionTypeEmoji) else ""
        await asyncio.to_thread(update_message_feedback, chat_id, message_id, emoji)
        log.info("feedback_reaction chat_id=%s message_id=%s reaction=%s", chat_id, message_id, emoji)

    # =========================================================
    # ENTRÉE EXTERNE (échiquier, sprint 39)
    # =========================================================

    def submit_text(self, text: str) -> bool:
        """
        Fait traiter un texte comme un message de Nico, depuis un autre thread.

        Même chemin qu'un message Telegram (verrou, kernel, envoi) dans le chat
        privé de Nico (chat_id = user_id = ALLOWED_USER_ID). N'attend pas la
        fin du traitement. False si la boucle PTB n'est pas encore lancée.
        """
        log.info("telegram_external source=board chars=%d", len(text))
        if self.loop is None:
            return False
        chat_id = config.allowed_user_id
        future = asyncio.run_coroutine_threadsafe(
            self._process_text(str(chat_id), chat_id, text), self.loop,
        )
        # Sans ce callback, une exception du traitement resterait dans le future, muette.
        future.add_done_callback(_log_external_failure)
        return True

    async def _handle_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Reçoit une photo Telegram, télécharge le fichier, crée un Event IMAGE.

        photo[-1] = résolution maximale disponible.
        La caption éventuelle (texte accompagnant la photo) est transmise
        dans le content pour que le router vision puisse l'utiliser.
        """

        # Trace de réception (#63), cf. _handle_message.
        log.info(
            "telegram_update update_id=%s message_id=%s type=photo",
            update.update_id, update.message.message_id,
        )

        user_id = str(update.effective_user.id)
        chat_id = update.effective_chat.id
        self.current_request[chat_id] = update.message.caption or "(photo)"

        async with self.user_locks[user_id]:
            photo = update.message.photo[-1]
            file = await photo.get_file()

            # Téléchargement dans received_images/ — pas à la racine du projet
            image_receive_dir = Path(config.image_receive_dir)
            image_receive_dir.mkdir(parents=True, exist_ok=True)
            dest = image_receive_dir / f"{file.file_id}.jpg"
            file_path = await file.download_to_drive(custom_path=dest)

            event = Event.create(
                event_type=EventType.IMAGE,
                user_id=user_id,
                content={
                    "file_path": str(file_path),
                    "caption": update.message.caption,
                },
                metadata={"chat_id": chat_id},
            )
            result = await self._handle_with_waiting(chat_id, event)

        await self.send(chat_id, result)

    async def _handle_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Reçoit un document Telegram et l'aiguille selon son type (sprint 42) :

          > 20 Mo   → refus direct, sans téléchargement ni kernel
          .pgn      → texte (légende en tête) traité comme un message
          image/*   → Event IMAGE, même chemin qu'une photo
          autre     → Event FILE, lu comme une URL (FILE_READ)

        Nom téléchargé sans espace : le marqueur de lecture partielle
        relu par « lis la suite » s'arrête au premier espace.
        """

        # Trace de réception (#63), cf. _handle_message.
        log.info(
            "telegram_update update_id=%s message_id=%s type=document",
            update.update_id, update.message.message_id,
        )

        user_id = str(update.effective_user.id)
        chat_id = update.effective_chat.id
        document = update.message.document
        caption = update.message.caption
        # Un .pgn la remplace par son texte dans _process_text.
        self.current_request[chat_id] = f"(fichier {document.file_name}) {caption or ''}".strip()

        if document.file_size and document.file_size > MAX_FILE_BYTES:
            await self._deliver(chat_id, FILE_TOO_BIG)
            return

        file = await document.get_file()
        file_receive_dir = Path(config.file_receive_dir)
        file_receive_dir.mkdir(parents=True, exist_ok=True)
        file_name = (document.file_name or "fichier").replace(" ", "_")
        dest = file_receive_dir / f"{document.file_unique_id}_{file_name}"
        file_path = str(await file.download_to_drive(custom_path=dest))

        # PGN : même chemin qu'un PGN collé (detect_pgn → CHESS_ANALYSIS).
        if file_name.lower().endswith(".pgn"):
            pgn = extract_text(file_path)
            n_games = sum(1 for line in pgn.splitlines() if line.strip().startswith("[White "))
            if n_games >= 2:
                await self._deliver(chat_id, PGN_MULTI_NOTICE.format(n=n_games))
            await self._process_text(user_id, chat_id, f"{caption}\n\n{pgn}" if caption else pgn)
            return

        if (document.mime_type or "").startswith("image/"):
            event_type = EventType.IMAGE
            content = {"file_path": file_path, "caption": caption}
        else:
            event_type = EventType.FILE
            content = {"file_path": file_path, "file_name": document.file_name, "caption": caption}

        async with self.user_locks[user_id]:
            event = Event.create(
                event_type=event_type,
                user_id=user_id,
                content=content,
                metadata={"chat_id": chat_id},
            )
            result = await self._handle_with_waiting(chat_id, event)

        await self.send(chat_id, result)

    # =========================================================
    # MÉTACOMMANDES (sprint 40)
    # =========================================================
    # Hors kernel et hors historique : réponse livrée par _deliver, sans
    # toucher last_reply (/again ne renvoie jamais une sortie de commande).

    async def _cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=help")
        await self._deliver(update.effective_chat.id, meta_commands.help_text())

    async def _cmd_board(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=board")
        chat_id = update.effective_chat.id
        url = meta_commands.board_text()
        # Sprint 41 : en HTTPS (tailscale serve), bouton Mini App qui ouvre
        # l'échiquier dans Telegram. En http, Telegram refuse un bouton
        # web_app : on garde le lien texte.
        if not url.startswith("https://"):
            await self._deliver(chat_id, url)
            return
        markup = InlineKeyboardMarkup(
            [[InlineKeyboardButton("♟ Ouvrir l'échiquier", web_app=WebAppInfo(url=url))]]
        )
        await self._send_with_retry(
            chat_id,
            lambda: self.app.bot.send_message(chat_id=chat_id, text=url, reply_markup=markup),
        )

    async def _cmd_again(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=again")
        chat_id = update.effective_chat.id
        await self._deliver(chat_id, self.last_reply.get(chat_id, meta_commands.NOTHING_TO_RESEND))

    async def _cmd_reboot(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Réponse, marqueur, arrêt du polling. bot.py sort ensuite en code 1
        et systemd (Restart=on-failure) relance le service.
        """
        log.info("meta_command name=reboot")
        await self._deliver(update.effective_chat.id, meta_commands.REBOOT_TEXT)
        REBOOT_MARKER.parent.mkdir(parents=True, exist_ok=True)
        REBOOT_MARKER.touch()
        self.restart_requested = True
        log.info("meta_reboot requested")
        self.app.stop_running()

    # Consultations (tronçon 02) : lectures bloquantes courtes via to_thread.

    async def _cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=status")
        status = await asyncio.to_thread(meta_commands.read_status, self.bridge)
        await self._deliver(update.effective_chat.id, meta_commands.status_text(status))

    async def _cmd_logs(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=logs")
        n = meta_commands.logs_count(context.args)
        lines = await asyncio.to_thread(meta_commands.journal_lines, n)
        await self._deliver(update.effective_chat.id, meta_commands.logs_text(lines))

    async def _cmd_errors(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=errors")
        lines = await asyncio.to_thread(meta_commands.journal_lines, meta_commands.JOURNAL_SCAN)
        await self._deliver(update.effective_chat.id, meta_commands.errors_text(lines))

    async def _cmd_llm(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=llm")
        lines = await asyncio.to_thread(meta_commands.journal_lines, meta_commands.JOURNAL_SCAN)
        await self._deliver(update.effective_chat.id, meta_commands.llm_text(lines))

    async def _cmd_intents(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=intents")
        data = await asyncio.to_thread(meta_commands.read_intents)
        await self._deliver(update.effective_chat.id, meta_commands.intents_text(data))

    async def _cmd_parties(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=parties")
        games = await asyncio.to_thread(self.bridge.load_chess_games)
        query, period, cadence, details, worst, time_loss = meta_commands.parse_period_args(context.args or [])
        games = meta_commands.filter_cadence(games, cadence)
        if time_loss:
            # « temps » (sprint 79) : prioritaire sur « pire », requête ignorée, période par défaut « tout ».
            text = meta_commands.time_losses_text(games, period=period or "all", link=self._game_url)
            await self._deliver_html(update.effective_chat.id, text)
            return
        if worst:
            # « pire » (sprint 74) : période par défaut « tout », non « jour ».
            text = meta_commands.worst_games_text(games, query, period=period or "all", link=self._game_url)
            await self._deliver_html(update.effective_chat.id, text)
            return
        period = period or "day"
        if query:
            text = meta_commands.parties_opening_text(games, query, period=period, link=self._game_url)
        else:
            text = meta_commands.parties_text(games, period=period, details=details, link=self._game_url)
        await self._deliver_html(update.effective_chat.id, text)

    async def _cmd_ouvertures(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=ouvertures")
        games = await asyncio.to_thread(self.bridge.load_chess_games)
        # « details » ne concerne que /parties : ignoré ici.
        query, period, cadence, _, worst, _ = meta_commands.parse_period_args(context.args or [])
        games = meta_commands.filter_cadence(games, cadence)
        period = period or "all"
        if worst and query:
            # /ouvertures pire <nom> = /parties pire <nom> (sprint 74).
            text = meta_commands.worst_games_text(games, query, period=period, link=self._game_url)
            await self._deliver_html(update.effective_chat.id, text)
        elif worst:
            text = await asyncio.to_thread(meta_commands.worst_openings_text, games, period=period)
            await self._deliver(update.effective_chat.id, text)
        elif query:
            text = meta_commands.parties_opening_text(games, query, period=period, link=self._game_url)
            await self._deliver_html(update.effective_chat.id, text)
        else:
            # Précision par ouverture (sprint 74) : rejeu des parties, quelques secondes hors boucle.
            text = await asyncio.to_thread(meta_commands.openings_text, games, period=period)
            await self._deliver(update.effective_chat.id, text)

    async def _cmd_precision(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=precision")
        games = await asyncio.to_thread(self.bridge.load_chess_games)
        axis, query, color, period, cadence, worst = meta_commands.parse_precision_args(context.args or [])
        games = meta_commands.filter_cadence(games, cadence)
        # Rejeu des parties (sprint 74) : quelques secondes, hors boucle Telegram.
        text = await asyncio.to_thread(meta_commands.precision_text, games, axis, query, color, period,
                                       worst=worst)
        await self._deliver(update.effective_chat.id, text)

    def _game_url(self, game: dict) -> str:
        """Lien Mini App principale qui ouvre l'échiquier ARIA sur la fiche (sprint 65, 62-3) :
        start_param = id de fiche sans « chess_game_ » (16 hex)."""
        return f"https://t.me/{self.app.bot.username}?startapp={game['id'].removeprefix('chess_game_')}"

    async def _cmd_oublie(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Sans argument : marqueur de coupure ; la clé est str(chat_id), la même
        que celle de l'historique lu par llm_router (metadata chat_id).
        /oublie N (sprint 77) : retire le N-ième fait de /faits.
        """
        log.info("meta_command name=oublie")
        chat_id = update.effective_chat.id
        if context.args:
            await self._forget_fact(chat_id, context.args)
            return
        key = str(chat_id)
        await asyncio.to_thread(write_conversation_reset, key)
        log.info("meta_oublie key=%s", key)
        await self._deliver(chat_id, meta_commands.FORGET_TEXT)

    async def _forget_fact(self, chat_id: int, args: list[str]):
        """/oublie N : supprime le fait n° N (ordre de /faits) par delete_fact."""
        number = meta_commands.parse_oublie_args(args)
        if number is None:
            await self._deliver(chat_id, meta_commands.OUBLIE_USAGE)
            return
        facts = await asyncio.to_thread(self.bridge.load_facts)
        if not 1 <= number <= len(facts):
            await self._deliver(chat_id, meta_commands.no_fact_text(number))
            return
        fact = facts[number - 1]
        await asyncio.to_thread(delete_fact, fact["id"])
        log.info("meta_oublie fact id=%s", fact["id"])
        await self._deliver(chat_id, meta_commands.fact_forgotten_text(number, fact["text"]))

    async def _cmd_issue(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Corrige result / outcome et/ou la cadence (sprint 74, les deux en un appel au
        sprint 78) de la fiche la plus récente contre l'adversaire nommé."""
        log.info("meta_command name=issue")
        chat_id = update.effective_chat.id
        parsed = meta_commands.parse_issue_args(context.args or [])
        if parsed is None:
            await self._deliver(chat_id, meta_commands.ISSUE_USAGE)
            return
        opponent, outcome, cadence = parsed
        games = await asyncio.to_thread(self.bridge.load_chess_games)
        game = meta_commands.latest_game_against(games, opponent)
        if game is None:
            await self._deliver(chat_id, meta_commands.no_game_against_text(opponent))
            return
        # Sprint 78 : les deux corrections en un appel, sur la même fiche.
        lines = []
        if cadence:
            await asyncio.to_thread(update_chess_game_cadence, game["id"], cadence)
            log.info("meta_issue doc_id=%s cadence=%s", game["id"], cadence)
            lines.append(meta_commands.cadence_text(game, cadence))
        if outcome:
            result = meta_commands.result_for(outcome, game["nico_color"])
            await asyncio.to_thread(update_chess_game_result, game["id"], result, outcome)
            log.info("meta_issue doc_id=%s outcome=%s", game["id"], outcome)
            lines.append(meta_commands.issue_text(game, outcome))
        await self._deliver(chat_id, "\n".join(lines))

    async def _cmd_consigne(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Ajoute une consigne durable, ou retire la N-ième de /consignes."""
        log.info("meta_command name=consigne")
        chat_id = update.effective_chat.id
        parsed = meta_commands.parse_consigne_args(context.args or [])
        if parsed is None:
            await self._deliver(chat_id, meta_commands.CONSIGNE_USAGE)
            return
        action, value = parsed
        if action == "add":
            doc_id = await asyncio.to_thread(write_consigne, value)
            log.info("meta_consigne add id=%s", doc_id)
            consignes = await asyncio.to_thread(self.bridge.load_consignes)
            await self._deliver(chat_id, meta_commands.consigne_added_text(len(consignes), value))
            return
        consignes = await asyncio.to_thread(self.bridge.load_consignes)
        number = int(value)
        if not 1 <= number <= len(consignes):
            await self._deliver(chat_id, meta_commands.no_consigne_text(value))
            return
        consigne = consignes[number - 1]
        await asyncio.to_thread(delete_consigne, consigne["id"])
        log.info("meta_consigne remove id=%s", consigne["id"])
        await self._deliver(chat_id, meta_commands.consigne_removed_text(number, consigne["text"]))

    async def _cmd_consignes(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=consignes")
        consignes = await asyncio.to_thread(self.bridge.load_consignes)
        await self._deliver(update.effective_chat.id, meta_commands.consignes_text(consignes))

    async def _cmd_faits(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info("meta_command name=faits")
        facts = await asyncio.to_thread(self.bridge.load_facts)
        await self._deliver(update.effective_chat.id, meta_commands.facts_text(facts))

    # =========================================================
    # SIGNAL D'ATTENTE
    # =========================================================

    async def _handle_with_waiting(self, chat_id: int, event: Event):
        """
        Appelle le kernel en tenant l'utilisateur informé de l'attente.

        Deux tâches tournent pendant le traitement : l'indicateur « écrit… »
        renouvelé, et le message d'attente unique après WAIT_NOTICE_SECONDS.
        Elles sont annulées dès que le kernel rend la main (réponse ou
        exception), avant l'envoi de la réponse.
        """
        waiting = [
            asyncio.create_task(self._keep_typing(chat_id)),
            asyncio.create_task(self._notice_after_delay(chat_id)),
        ]
        try:
            return await self.kernel.handle_event(event)
        finally:
            for task in waiting:
                task.cancel()
            await asyncio.gather(*waiting, return_exceptions=True)

    async def _keep_typing(self, chat_id: int):
        """Renvoie l'indicateur « écrit… » jusqu'à annulation."""
        while True:
            try:
                await self.app.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
            except TelegramError as e:
                log.warning("telegram typing indicator failed: %s, chat_id=%s", type(e).__name__, chat_id)
            await asyncio.sleep(TYPING_REFRESH_SECONDS)

    async def _notice_after_delay(self, chat_id: int):
        """Envoie le message d'attente une seule fois, si le traitement dure."""
        await asyncio.sleep(WAIT_NOTICE_SECONDS)
        try:
            await self.app.bot.send_message(chat_id=chat_id, text=WAIT_NOTICE)
        except TelegramError as e:
            log.warning("telegram wait notice failed: %s, chat_id=%s", type(e).__name__, chat_id)

    # =========================================================
    # ENVOI SORTANT
    # =========================================================

    async def _send_with_retry(self, chat_id: int, make_call):
        """
        Exécute un envoi Telegram, réessayé sur NetworkError (TimedOut inclus).

        make_call est une fabrique de coroutine : chaque tentative recrée
        l'appel (et rouvre le fichier pour une photo). Après la dernière
        tentative, l'exception remonte jusqu'à l'error handler.
        """
        for attempt in range(1, SEND_ATTEMPTS + 1):
            try:
                msg = await make_call()
            except NetworkError as e:
                if attempt == SEND_ATTEMPTS:
                    raise
                log.warning(
                    "telegram send failed (attempt %d/%d): %s, chat_id=%s",
                    attempt, SEND_ATTEMPTS, type(e).__name__, chat_id,
                )
                await asyncio.sleep(SEND_BACKOFF_SECONDS[attempt - 1])
                continue
            # Chaque message envoyé est noté pour recevoir un retour 👍 / 👎 (sprint 67).
            if msg is not None:
                await asyncio.to_thread(
                    write_sent_message, chat_id, msg.message_id, msg.text or msg.caption or "",
                    "photo" if msg.photo else "text", self.current_request.get(chat_id, ""),
                )
            return msg

    async def send(self, chat_id: int, message):
        """
        Envoie la réponse du kernel, précédée de la réponse en attente.

        Si une réponse précédente n'avait pas pu partir, elle est livrée
        d'abord, après un avertissement. Si l'envoi échoue définitivement
        (réessais épuisés), la réponse courante est mémorisée pour le
        prochain envoi au lieu de remonter jusqu'à l'error handler.
        """
        pending = self.undelivered.pop(chat_id, None)
        try:
            if pending is not None:
                await self._deliver(chat_id, UNDELIVERED_NOTICE)
                await self._deliver(chat_id, pending)
            await self._deliver(chat_id, message)
            self.last_reply[chat_id] = message
        except NetworkError as e:
            log.error(
                "telegram send gave up after %d attempts: %s, chat_id=%s — réponse mise en attente",
                SEND_ATTEMPTS, type(e).__name__, chat_id,
            )
            # Une seule réponse en attente par chat : la plus récente écrase.
            self.undelivered[chat_id] = message

    async def _deliver_html(self, chat_id: int, text: str):
        """
        Envoie un texte HTML Telegram (liens de parties, sprint 65), aperçu de lien
        désactivé. Découpe par lignes (morceaux ≤ 4096) pour ne jamais couper une balise.
        """
        chunks = [""]
        for line in text.split("\n"):
            if chunks[-1] and len(chunks[-1]) + 1 + len(line) > 4096:
                chunks.append(line)
            else:
                chunks[-1] = f"{chunks[-1]}\n{line}" if chunks[-1] else line
        for chunk in chunks:
            await self._send_with_retry(chat_id, lambda chunk=chunk: self.app.bot.send_message(
                chat_id=chat_id,
                text=chunk,
                parse_mode="HTML",
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            ))

    async def _deliver(self, chat_id: int, message):
        """
        Envoie une réponse du kernel à l'utilisateur Telegram.

        Gère trois cas :
        - dict {"type": "image", "path": ..., "caption": ...}
            → send_photo() avec le fichier local
        - dict générique
            → extraction du champ "text" ou str()
        - str
            → send_message() direct
        - dict {"type": "images_text", "images": [...], "text": ...}
            → une send_photo() par image, puis le texte (sprint 26)
        """

        # ── Résultat texte + images (coach d'échecs) ─────────────────────────
        # Photos d'abord, puis le texte par le chemin texte ci-dessous.
        if isinstance(message, dict) and message.get("type") == "images_text":
            for image in message.get("images", []):
                path = image.get("path", "")
                # Sprint 71 : la ligne du lien vers l'échiquier devient un bouton sous la photo.
                caption, url = _split_analysis_link(image.get("caption", "") or "")
                markup = (InlineKeyboardMarkup([[InlineKeyboardButton("♟ Voir l'analyse", url=url)]])
                          if url else None)
                if not (path and Path(path).exists()):
                    log.warning("telegram images_text: image introuvable, ignorée: %s", path)
                    continue

                # Fichier rouvert à chaque tentative (cf. cas image ci-dessous).
                async def _send_photo(path=path, caption=caption, markup=markup):
                    with open(path, "rb") as photo:
                        return await self.app.bot.send_photo(
                            chat_id=chat_id,
                            photo=photo,
                            caption=caption[:1024] if caption else None,
                            reply_markup=markup,
                        )
                # Photo en échec définitif : sautée, la suite part quand même (#104).
                try:
                    await self._send_with_retry(chat_id, _send_photo)
                except NetworkError as e:
                    log.warning(
                        "telegram images_text: photo non envoyée, ignorée: %s (%s)",
                        path, type(e).__name__,
                    )
            message = message.get("text", "")

        # ── Résultat image ───────────────────────────────────────────────────
        if isinstance(message, dict) and message.get("type") == "image":
            path = message.get("path", "")
            caption = message.get("caption", "") or ""

            if path and Path(path).exists():
                # Fichier rouvert à chaque tentative : un handle déjà lu
                # ne peut pas être renvoyé.
                async def _send_photo():
                    with open(path, "rb") as photo:
                        return await self.app.bot.send_photo(
                            chat_id=chat_id,
                            photo=photo,
                            caption=caption[:1024] if caption else None,
                        )
                await self._send_with_retry(chat_id, _send_photo)
                return

            # Fichier introuvable — on envoie le path en texte (debug)
            await self._send_with_retry(chat_id, lambda: self.app.bot.send_message(
                chat_id=chat_id,
                text=f"Image générée mais fichier introuvable : {path}",
            ))
            return

        # ── Résultat texte ───────────────────────────────────────────────────
        if isinstance(message, dict):
            text = message.get("text") or str(message)
        else:
            text = str(message)

        # Telegram limite à 4096 caractères par message
        # On découpe proprement sans couper au milieu d'un mot
        MAX = 4096
        chunks = [text[i:i+MAX] for i in range(0, len(text), MAX)]
        for chunk in chunks:
            await self._send_with_retry(chat_id, lambda: self.app.bot.send_message(
                chat_id=chat_id,
                text=chunk,
            ))