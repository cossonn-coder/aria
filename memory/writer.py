# aria/memory/writer.py
#
# Couche d'écriture MemPalace — API explicite, wing/room non overridables.
#
# Remplaçant architectural de mempalace_writer.py (cohabitation en strangler
# pattern jusqu'à migration complète des callers, sprint 4).
#
# Garantie centrale :
#   Les champs structurels wing, room, type sont posés APRÈS le spread
#   de `extra`. Toute tentative de les overrider via extra est silencieusement
#   écrasée — le document atterrit toujours dans la bonne couche.
#   C'est le mécanisme anti-régression du bug W4 (sprint 3.1 / dette #11).
#
# Schéma ChromaDB obligatoire :
#   Métadonnées : str, int, float, bool, None uniquement.
#   Les datetime sont convertis en isoformat() avant stockage.

import hashlib
import json
import time
from datetime import datetime, timezone
from uuid import uuid4

from config import config
from images.image_types import ImageArtifact
from logger import get_logger
from mempalace.palace import get_collection

log = get_logger(__name__)


# ── Schéma ────────────────────────────────────────────────────────────────────

REQUIRED_FIELDS = {"wing", "room", "type"}


def _validate(meta: dict):
    missing = REQUIRED_FIELDS - set(meta.keys())
    if missing:
        raise ValueError(f"MemPalace schema violation: missing fields {missing}")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _idempotent_doc_id(text: str, intent_id: str) -> str:
    """
    Doc_id stable sur une fenêtre de 60 secondes.
    Deux appels identiques (même text, même intent_id) dans la même minute
    produisent le même ID → upsert idempotent → pas de doublon.
    """
    bucket = int(time.time()) // 60
    h = hashlib.sha256(f"{intent_id}|{text}|{bucket}".encode()).hexdigest()[:16]
    return f"interaction_{intent_id}_{h}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Écriture épisodique (texte) ───────────────────────────────────────────────

def write_interaction(
    text: str,
    intent_id: str,
    *,
    intent_name: str | None = None,
    source: str = "conversation",
    extra: dict | None = None,
) -> None:
    """
    Stocke un échange conversationnel dans aria_episodic.

    wing="aria_episodic" et room=intent_id sont structurels et non overridables.
    `extra` peut enrichir les métadonnées mais ne peut pas modifier wing/room/type.
    """
    col = get_collection(config.mempalace_path)
    doc_id = _idempotent_doc_id(text, intent_id)

    meta = {
        **(extra or {}),
        "wing": "aria_episodic",
        "room": intent_id,
        "type": "interaction",
        "timestamp": _now_iso(),
        "intent": intent_id,
        "source": source,
    }
    if intent_name is not None:
        meta["intent_name"] = intent_name

    _validate(meta)
    col.upsert(documents=[text], ids=[doc_id], metadatas=[meta])


# ── Écriture épisodique (image) ───────────────────────────────────────────────

def write_image_artifact(
    artifact: ImageArtifact,
    *,
    intent_id: str | None = None,
) -> None:
    """
    Stocke un artefact image dans aria_episodic.

    IMAGE_INPUT  : indexe la caption vision + caption utilisateur.
    IMAGE_GENERATED : indexe le prompt de génération.
    """
    col = get_collection(config.mempalace_path)

    if artifact.source == "generated":
        indexed_text = artifact.prompt or artifact.caption or ""
        doc_type = "image_generated"
    else:
        parts = [p for p in [artifact.caption, artifact.metadata.get("user_caption")] if p]
        indexed_text = " | ".join(parts) if parts else ""
        doc_type = "image_input"

    if not indexed_text:
        log.warning("write_image_artifact skipped — no indexable text for %s", artifact.path)
        return

    room = intent_id or "general"
    doc_id = f"{doc_type}_{uuid4().hex[:8]}"

    meta = {
        "wing": "aria_episodic",
        "room": room,
        "type": doc_type,
        "timestamp": artifact.timestamp.isoformat(),
        "path": artifact.path or "",
        "prompt": artifact.prompt or "",
        "intent": intent_id or "",
        "source": artifact.source,
    }
    _validate(meta)
    col.upsert(documents=[indexed_text], ids=[doc_id], metadatas=[meta])


# ── Écriture épisodique (fiche de partie d'échecs) ───────────────────────────

def write_chess_game(text: str, game_hash: str, *, extra: dict | None = None,
                     room: str = "chess", timestamp: str | None = None) -> None:
    """
    Stocke la fiche d'une partie d'échecs analysée dans aria_episodic.

    doc_id = chess_game_<game_hash> : renvoyer la même partie remplace sa
    fiche (upsert). game_hash est calculé par le caller à partir des coups
    joués. room = room de l'ouverture, passée par le caller. timestamp : date
    d'origine d'une fiche réanalysée (sprint 51), sinon maintenant ; garder la
    date laisse la partie à sa place dans la chronologie (#97).
    wing/room/type/timestamp sont structurels et non overridables par extra
    (invariant W4).
    """
    col = get_collection(config.mempalace_path)
    doc_id = f"chess_game_{game_hash}"

    meta = {
        **(extra or {}),
        "wing": "aria_episodic",
        "room": room,
        "type": "chess_game",
        "timestamp": timestamp or _now_iso(),
        "source": "chess_router",
    }
    _validate(meta)
    col.upsert(documents=[text], ids=[doc_id], metadatas=[meta])


def update_chess_game_opening(doc_id: str, room: str, opening: str, opening_group: str, eco: str) -> None:
    """
    Range une fiche existante dans la room de son ouverture (migration sprint 46).

    Seuls ces champs sont passés : ChromaDB fusionne les métadonnées, donc
    timestamp (chronologie, #97), plies_json et document restent intacts,
    sans ré-embedding.
    """
    col = get_collection(config.mempalace_path)
    col.update(ids=[doc_id], metadatas=[{
        "room": room,
        "opening": opening,
        "opening_group": opening_group,
        "eco": eco,
    }])


def update_chess_game_accuracy(doc_id: str, accuracy: float) -> None:
    """
    Pose la précision de Nico sur une fiche existante qui n'en a pas (rattrapage
    sprint 55). ChromaDB fusionne les métadonnées : le reste de la fiche est intact.
    """
    col = get_collection(config.mempalace_path)
    col.update(ids=[doc_id], metadatas=[{"accuracy": accuracy}])


# Clés recalculables d'une fiche `chess_game` (sprint 75) : liste fermée, une autre clé
# (wing, room, type…) est refusée (règle 1).
_CHESS_SCORE_KEYS = frozenset({
    "plies_json", "accuracy", "accuracy_opponent",
    "accuracy_opening", "accuracy_middlegame", "accuracy_endgame",
    "first_error_nico", "first_error_opponent",
    *(f"{side}_{q}" for side in ("nico", "opponent")
      for q in ("best", "correct", "inaccuracy", "mistake", "blunder")),
})


def update_chess_game_scores(doc_id: str, scores: dict) -> None:
    """
    Pose les métriques recalculées d'une fiche (scripts/recalc_chess_scores.py, sprint 75).
    ChromaDB fusionne les métadonnées : le reste de la fiche est intact, sans ré-embedding.
    Une valeur None retire la clé, ce qui équivaut à la lecture d'une fiche écrite avec None
    (ChromaDB ne stocke pas les None : la clé est absente).
    """
    unknown = set(scores) - _CHESS_SCORE_KEYS
    if unknown:
        raise ValueError(f"update_chess_game_scores: clés non autorisées {sorted(unknown)}")
    col = get_collection(config.mempalace_path)
    col.update(ids=[doc_id], metadatas=[scores])


def update_chess_game_minis(doc_id: str, minis_json: str, report_text: str) -> None:
    """
    Pose les miniatures rejouables (sprint 66) et le texte complet de l'analyse
    (sprint 71, lu par l'échiquier) sur la fiche d'une partie, après le LLM dont ils
    portent le Pourquoi et le Bilan. ChromaDB fusionne les métadonnées : le reste de
    la fiche est intact, sans ré-embedding.
    """
    col = get_collection(config.mempalace_path)
    col.update(ids=[doc_id], metadatas=[{"minis_json": minis_json, "report_text": report_text}])


def update_chess_game_result(doc_id: str, result: str, outcome: str) -> None:
    """
    Corrige l'issue d'une fiche existante (/issue, sprint 56). ChromaDB fusionne
    les métadonnées : le reste de la fiche est intact, sans ré-embedding.
    """
    col = get_collection(config.mempalace_path)
    col.update(ids=[doc_id], metadatas=[{"result": result, "outcome": outcome}])


def update_chess_game_cadence(doc_id: str, cadence: str) -> None:
    """
    Corrige la cadence d'une fiche existante (/issue <adversaire> longue, sprint 74).
    ChromaDB fusionne les métadonnées : seule la clé `cadence` est posée.
    """
    col = get_collection(config.mempalace_path)
    col.update(ids=[doc_id], metadatas=[{"cadence": cadence}])


def delete_chess_games(doc_ids: list[str]) -> None:
    """Supprime des fiches de parties (migration sprint 46 : analysées du mauvais camp)."""
    col = get_collection(config.mempalace_path)
    col.delete(ids=doc_ids)


def write_document(fiche: str, text: str, source: str, title: str) -> None:
    """
    Stocke un document lu (fichier Telegram ou page web) en un seul upsert :
      - la fiche (synthèse) dans aria_episodic, room documents → rappelée par le sens ;
      - le texte intégral extrait dans aria_documents, room <key> → relu par la
        source uniquement (jamais rappelé par le sens : le recall vise aria_episodic).

    key = sha256(source)[:16] : relire le même fichier ou la même URL remplace
    fiche et texte. wing/room/type structurels, non overridables (invariant W4).
    """
    col = get_collection(config.mempalace_path)
    key = hashlib.sha256(source.encode()).hexdigest()[:16]
    now = _now_iso()

    fiche_meta = {
        "source": source,
        "title": title,
        "timestamp": now,
        "doc_key": key,
        "wing": "aria_episodic",
        "room": "documents",
        "type": "document",
    }
    text_meta = {
        "source": source,
        "title": title,
        "timestamp": now,
        "wing": "aria_documents",
        "room": key,
        "type": "document_text",
    }
    _validate(fiche_meta)
    _validate(text_meta)
    col.upsert(
        documents=[fiche, text],
        ids=[f"document_{key}", f"document_text_{key}"],
        metadatas=[fiche_meta, text_meta],
    )


# ── Écriture sémantique (faits stables) ──────────────────────────────────────

def write_semantic_fact(
    fact: str,
    subject: str,
    *,
    source: str = "conversation",
    extra: dict | None = None,
) -> str:
    """
    Stocke un fait stable sur l'utilisateur dans aria_semantic.

    wing="aria_semantic" et room=subject sont structurels et non overridables.
    Retourne le doc_id (journalisé par le handler FACT_STORE, sprint 77).
    """
    col = get_collection(config.mempalace_path)
    doc_id = f"semantic_{subject}_{uuid4().hex[:8]}"

    meta = {
        **(extra or {}),
        "wing": "aria_semantic",
        "room": subject,
        "type": "semantic_fact",
        "timestamp": _now_iso(),
        "source": source,
    }
    _validate(meta)
    col.upsert(documents=[fact], ids=[doc_id], metadatas=[meta])
    return doc_id


def delete_fact(doc_id: str) -> None:
    """Supprime un fait retenu (/oublie N, sprint 77)."""
    col = get_collection(config.mempalace_path)
    col.delete(ids=[doc_id])


# ── Consignes durables (sprint 56, /consigne) ────────────────────────────────

def write_consigne(text: str) -> str:
    """
    Stocke une consigne de Nico dans aria_semantic, room consignes.

    wing / room / type structurels, non overridables (invariant W4).
    Retourne le doc_id (journalisé par le handler).
    """
    col = get_collection(config.mempalace_path)
    doc_id = f"consigne_{uuid4().hex[:8]}"

    meta = {
        "timestamp": _now_iso(),
        "source": "telegram",
        "wing": "aria_semantic",
        "room": "consignes",
        "type": "consigne",
    }
    _validate(meta)
    col.upsert(documents=[text], ids=[doc_id], metadatas=[meta])
    return doc_id


def delete_consigne(doc_id: str) -> None:
    """Supprime une consigne (/consigne retire N)."""
    col = get_collection(config.mempalace_path)
    col.delete(ids=[doc_id])


# ── Retours 👍 / 👎 sur les messages envoyés (sprint 67) ─────────────────────

def write_sent_message(chat_id: int, message_id: int, text: str, kind: str, request: str) -> None:
    """
    Note un message envoyé par ARIA sur Telegram dans aria_feedback, room
    <chat_id>, en attente d'une réaction de Nico (reaction = "").

    doc_id déterministe tg_<chat_id>_<message_id> : la réaction, qui ne porte
    que l'id du message, retrouve la fiche sans recherche. wing / room / type
    structurels, posés en dernier (invariant W4).
    """
    col = get_collection(config.mempalace_path)
    doc_id = f"tg_{chat_id}_{message_id}"

    meta = {
        "chat_id": chat_id,
        "message_id": message_id,
        "kind": kind,
        "request": request,
        "reaction": "",
        "comment": "",
        "timestamp": _now_iso(),
        "wing": "aria_feedback",
        "room": str(chat_id),
        "type": "sent_message",
    }
    _validate(meta)
    col.upsert(documents=[text or "(photo sans légende)"], ids=[doc_id], metadatas=[meta])


def update_message_feedback(chat_id: int, message_id: int, reaction: str, comment: str | None = None) -> None:
    """
    Pose la réaction (et le commentaire éventuel) de Nico sur un message noté.
    ChromaDB fusionne les métadonnées : texte et demande d'origine restent
    intacts. Un message envoyé avant le sprint 67 n'a pas de fiche : l'id
    absent est ignoré par ChromaDB.
    """
    col = get_collection(config.mempalace_path)
    meta = {"reaction": reaction, "reacted_at": _now_iso()}
    if comment is not None:
        meta["comment"] = comment
    col.update(ids=[f"tg_{chat_id}_{message_id}"], metadatas=[meta])


def write_board_feedback(game_id: str, ply: int, text: str, request: str, reaction: str, comment: str) -> None:
    """
    Retour 👍 / 👎 de Nico sur une fiche de l'échiquier (sprint 71), dans
    aria_feedback, room board. Même type que les messages Telegram : le rapport
    /amelioration le lit sans changement.

    doc_id déterministe board_<hash de la partie>_<ply> : un nouveau retour sur la
    même fiche remplace le précédent (upsert). Le retour est posé d'un coup :
    timestamp et reacted_at valent l'instant présent. wing / room / type
    structurels, posés en dernier (invariant W4).
    """
    col = get_collection(config.mempalace_path)
    doc_id = f"board_{game_id}_{ply}"
    now = _now_iso()

    meta = {
        "kind": "board",
        "request": request,
        "reaction": reaction,
        "comment": comment,
        "timestamp": now,
        "reacted_at": now,
        "wing": "aria_feedback",
        "room": "board",
        "type": "sent_message",
    }
    _validate(meta)
    col.upsert(documents=[text], ids=[doc_id], metadatas=[meta])


# ── Écriture conversationnelle (tours user/assistant) ────────────────────────

_ALLOWED_CONVERSATION_ROLES = {"user", "assistant"}


def write_conversation_turn(
    conversation_key: str,
    role: str,
    content: str,
    *,
    extra: dict | None = None,
) -> None:
    """
    Stocke un tour conversationnel dans aria_conversation.

    wing="aria_conversation" et room=conversation_key sont structurels
    et non overridables (invariant W4). role et timestamp sont en
    métadonnée pour permettre tri chronologique et filtrage par rôle
    côté lecture.

    role doit valoir "user" ou "assistant" — toute autre valeur déclenche
    ValueError (pas de "system" à ce stade ; cf. sprint 15 audit §arbitrage 2).
    """
    if role not in _ALLOWED_CONVERSATION_ROLES:
        raise ValueError(
            f"role must be one of {sorted(_ALLOWED_CONVERSATION_ROLES)} "
            f"(got {role!r})"
        )

    col = get_collection(config.mempalace_path)
    doc_id = uuid4().hex

    meta = {
        **(extra or {}),
        "wing": "aria_conversation",
        "room": conversation_key,
        "type": "conversation_turn",
        "timestamp": _now_iso(),
        "role": role,
    }
    _validate(meta)
    col.upsert(documents=[content], ids=[doc_id], metadatas=[meta])


def write_conversation_reset(conversation_key: str, *, extra: dict | None = None) -> None:
    """
    Pose un marqueur de coupure dans aria_conversation (/oublie, sprint 40).

    La lecture de l'historique (bridge.load_conversation_history) ignore
    tous les tours antérieurs au marqueur le plus récent. Rien n'est
    supprimé : effacer le document marqueur à la main rétablit l'historique.

    wing / room / type / timestamp sont structurels, posés après le spread
    de `extra` (invariant W4).
    """
    col = get_collection(config.mempalace_path)
    doc_id = uuid4().hex

    meta = {
        **(extra or {}),
        "wing": "aria_conversation",
        "room": conversation_key,
        "type": "conversation_reset",
        "timestamp": _now_iso(),
    }
    _validate(meta)
    col.upsert(documents=["conversation_reset"], ids=[doc_id], metadatas=[meta])


# ── Écriture cache classifier ─────────────────────────────────────────────────

def write_classifier_cache(
    message: str,
    operation: str,
    *,
    confirmed: bool = False,
) -> None:
    """
    Stocke un mapping message→operation dans le cache classifier.

    Schéma post-T2 sprint 5 (fix dette #20) :
      - document indexé : message brut. L'embedding est aligné avec celui
        que produit _search_cache() (qui query=message brut). Avant ce fix,
        le document était json.dumps({"message", "operation"}) → cosine
        similarity 0.47-0.60 sur des messages identiques, jamais de hit.
      - room : operation. Récupérable depuis hits[].room sans dépendre du
        wrapper search() pour propager metadata.operation (cf.
        docs/sprint5/audit_cache_classifier.md §4 et spot-check T2).

    operation doit être str (.value côté caller). wing/room/type sont
    structurels et non overridables.
    """
    if not isinstance(operation, str):
        raise TypeError(
            f"operation must be str (got {type(operation).__name__}). "
            f"Pass operation.value if you have a CognitiveOperation enum."
        )
    col = get_collection(config.mempalace_path)
    doc_id = _idempotent_doc_id(message, "classifier_cache")

    meta = {
        "wing": "aria_classifier",
        "room": operation,
        "type": "classifier_cache",
        "timestamp": _now_iso(),
        "confirmed": confirmed,
    }
    _validate(meta)
    col.upsert(documents=[message], ids=[doc_id], metadatas=[meta])
