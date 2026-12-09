# tests/memory/test_writer.py
#
# Tests unitaires de aria/memory/writer.py.
# Aucun accès ChromaDB réel — FakeCollection capture les appels upsert.

import json
import pytest
from unittest.mock import patch

import memory.writer as w
from images.image_types import ImageArtifact


# ── FakeCollection ────────────────────────────────────────────────────────────

class FakeCollection:
    def __init__(self):
        self.calls = []

    def upsert(self, documents, ids, metadatas):
        self.calls.append({
            "documents": documents,
            "ids": ids,
            "metadatas": metadatas,
        })

    def update(self, ids, metadatas):
        self.calls.append({"ids": ids, "metadatas": metadatas})

    def delete(self, ids):
        self.calls.append({"ids": ids})

    @property
    def last_meta(self) -> dict:
        return self.calls[-1]["metadatas"][0]

    @property
    def last_doc(self) -> str:
        return self.calls[-1]["documents"][0]

    @property
    def last_id(self) -> str:
        return self.calls[-1]["ids"][0]


@pytest.fixture
def fake_col():
    col = FakeCollection()
    with patch("memory.writer.get_collection", return_value=col):
        yield col


# ── 1. write_interaction — wing toujours aria_episodic ───────────────────────

def test_write_interaction_wing_is_always_episodic(fake_col):
    w.write_interaction("msg", "intent-1")
    assert fake_col.last_meta["wing"] == "aria_episodic"


# ── 2. write_interaction — room = intent_id ──────────────────────────────────

def test_write_interaction_room_is_intent_id(fake_col):
    w.write_interaction("msg", "intent-42")
    assert fake_col.last_meta["room"] == "intent-42"


# ── 3. write_interaction — type = interaction ────────────────────────────────

def test_write_interaction_type_is_interaction(fake_col):
    w.write_interaction("msg", "intent-1")
    assert fake_col.last_meta["type"] == "interaction"


# ── 4. write_interaction — extra ne peut pas overrider wing (anti-régression W4)

def test_write_interaction_extra_cannot_override_wing(fake_col):
    """Régression directe du bug W4 (sprint 3.1 / dette #11).
    Passer wing='aria' dans extra ne doit pas corrompre la destination."""
    w.write_interaction(
        "msg",
        "intent-1",
        extra={"wing": "aria", "room": "wrong-room", "type": "wrong-type"},
    )
    assert fake_col.last_meta["wing"] == "aria_episodic"
    assert fake_col.last_meta["room"] == "intent-1"
    assert fake_col.last_meta["type"] == "interaction"


# ── 5. write_interaction — idempotence dans la même minute ───────────────────

def test_write_interaction_idempotence_same_minute(fake_col, monkeypatch):
    monkeypatch.setattr(w.time, "time", lambda: 1700000000.0)
    w.write_interaction("hello", "intent-1")
    id_a = fake_col.last_id
    w.write_interaction("hello", "intent-1")
    id_b = fake_col.last_id
    assert id_a == id_b, "même texte + même intent dans la même minute → même doc_id"


# ── 6. write_image_artifact — IMAGE_INPUT : wing et type ─────────────────────

def test_write_image_artifact_input_wing_and_type(fake_col):
    artifact = ImageArtifact(
        source="input",
        caption="une photo de jardin",
        path="/tmp/img.jpg",
    )
    w.write_image_artifact(artifact, intent_id="intent-x")
    assert fake_col.last_meta["wing"] == "aria_episodic"
    assert fake_col.last_meta["type"] == "image_input"


# ── 7. write_image_artifact — IMAGE_GENERATED : wing et type ─────────────────

def test_write_image_artifact_generated_wing_and_type(fake_col):
    artifact = ImageArtifact(
        source="generated",
        prompt="un jardin en aquarelle",
        path="/tmp/gen.png",
    )
    w.write_image_artifact(artifact, intent_id="intent-x")
    assert fake_col.last_meta["wing"] == "aria_episodic"
    assert fake_col.last_meta["type"] == "image_generated"


# ── 8. write_image_artifact — intent_id=None → room="general" ────────────────

def test_write_image_artifact_no_intent_room_is_general(fake_col):
    artifact = ImageArtifact(source="input", caption="photo sans contexte")
    w.write_image_artifact(artifact, intent_id=None)
    assert fake_col.last_meta["room"] == "general"


# ── 9. write_semantic_fact — wing aria_semantic et room = subject ─────────────

def test_write_semantic_fact_wing_and_room(fake_col):
    w.write_semantic_fact("Nico est allergique au gluten", subject="santé")
    assert fake_col.last_meta["wing"] == "aria_semantic"
    assert fake_col.last_meta["room"] == "santé"
    assert fake_col.last_meta["type"] == "semantic_fact"


def test_write_semantic_fact_returns_id_and_delete_fact(fake_col):
    """Sprint 77 : doc_id rendu (numéro du fait), suppression par /oublie N."""
    doc_id = w.write_semantic_fact("code 8426", subject="faits", source="telegram")
    assert doc_id.startswith("semantic_faits_") and fake_col.last_id == doc_id
    w.delete_fact(doc_id)
    assert fake_col.calls[-1] == {"ids": [doc_id]}


# ── 10. write_classifier_cache — schéma post-T2 (dette #20) ───────────────────

def test_write_classifier_cache_wing_and_document_format(fake_col):
    """Post-T2 sprint 5 : document = message brut, operation portée par room.
    Cf. docs/sprint5/audit_cache_classifier.md §4 (Option A)."""
    w.write_classifier_cache("Tu te rappelles des carottes ?", "fact_recall")
    meta = fake_col.last_meta
    assert meta["wing"] == "aria_classifier"
    assert meta["room"] == "fact_recall"
    assert meta["type"] == "classifier_cache"
    # Document = message brut (plus de JSON sérialisé)
    assert fake_col.last_doc == "Tu te rappelles des carottes ?"


# ── 11. write_classifier_cache — enum non sérialisable → TypeError visible ────

def test_write_classifier_cache_rejects_non_string_operation(fake_col):
    """Garde-fou : passer un enum (ou autre objet non-str) à operation
    produit une TypeError visible, pas un trou silencieux.
    Documente le contrat : operation doit être str (.value côté caller)."""
    from enum import Enum
    class FakeEnum(Enum):
        FOO = "foo"
    with pytest.raises(TypeError):
        w.write_classifier_cache("msg", FakeEnum.FOO)


# ── 12. write_classifier_cache — garde-fou anti-régression dette #20 ──────────

def test_write_classifier_cache_indexes_message_brut(fake_col):
    """Garde-fou direct du fix dette #20 (sprint 5 / T2).

    Régression à éviter : retomber dans le format JSON sérialisé qui
    décalait l'embedding écrit vs l'embedding query (cosine 0.47-0.60
    sur des messages identiques, jamais de hit > 0.92).

    Vérifie :
      - document indexé == message brut (pas un JSON)
      - metadata.room == operation (Option A : pas de metadata.operation)
      - aucune clé "message" ou "operation" ne pollue metadata
    """
    msg = "tu te rappelles des carottes ?"
    w.write_classifier_cache(msg, "fact_recall")

    # Document = message brut
    assert fake_col.last_doc == msg, (
        f"Document doit être le message brut, pas un JSON. Got: {fake_col.last_doc!r}"
    )
    # Tentative de json.loads doit échouer (sauf coïncidence : un message
    # qui ressemble à du JSON valide). Pour ce message-test, échec garanti.
    with pytest.raises((json.JSONDecodeError, ValueError)):
        json.loads(fake_col.last_doc)

    # operation portée par room
    assert fake_col.last_meta["room"] == "fact_recall"
    # Pas de pollution metadata
    assert "message" not in fake_col.last_meta
    assert "operation" not in fake_col.last_meta


# ── 13. write_conversation_turn — wing toujours aria_conversation ────────────

def test_write_conversation_turn_wing_is_aria_conversation(fake_col):
    w.write_conversation_turn("conv-1", "user", "salut")
    assert fake_col.last_meta["wing"] == "aria_conversation"


# ── 14. write_conversation_turn — room = conversation_key ────────────────────

def test_write_conversation_turn_room_is_conversation_key(fake_col):
    w.write_conversation_turn("conv-42", "user", "salut")
    assert fake_col.last_meta["room"] == "conv-42"


# ── 15. write_conversation_turn — type = conversation_turn ───────────────────

def test_write_conversation_turn_type_is_conversation_turn(fake_col):
    w.write_conversation_turn("conv-1", "assistant", "réponse")
    assert fake_col.last_meta["type"] == "conversation_turn"


# ── 16. write_conversation_turn — role "user" accepté et porté en meta ───────

def test_write_conversation_turn_role_user_accepted(fake_col):
    w.write_conversation_turn("conv-1", "user", "question")
    assert fake_col.last_meta["role"] == "user"
    assert fake_col.last_doc == "question"


# ── 17. write_conversation_turn — role "assistant" accepté et porté en meta ──

def test_write_conversation_turn_role_assistant_accepted(fake_col):
    w.write_conversation_turn("conv-1", "assistant", "réponse")
    assert fake_col.last_meta["role"] == "assistant"
    assert fake_col.last_doc == "réponse"


# ── 18. write_conversation_turn — role invalide → ValueError ─────────────────

@pytest.mark.parametrize("bad_role", ["system", "foo", "", "User", "ASSISTANT", "tool"])
def test_write_conversation_turn_role_invalid_raises_value_error(fake_col, bad_role):
    """Garde-fou : seuls "user" et "assistant" sont acceptés à ce stade.
    Cf. audit sprint 15 §arbitrage 2 (pas de "system" délibérément)."""
    with pytest.raises(ValueError):
        w.write_conversation_turn("conv-1", bad_role, "content")


# ── 19. write_conversation_turn — extra ne peut pas overrider wing (W4) ──────

def test_write_conversation_turn_extra_cannot_override_wing(fake_col):
    """Régression directe du bug W4 (sprint 3.1 / dette #11).
    Passer wing/room/type/role dans extra ne doit pas corrompre la
    destination ni le rôle métier — wing/room/type/role sont posés
    APRÈS le spread."""
    w.write_conversation_turn(
        "conv-1",
        "user",
        "salut",
        extra={
            "wing": "aria",
            "room": "wrong-room",
            "type": "wrong-type",
            "role": "assistant",
        },
    )
    assert fake_col.last_meta["wing"] == "aria_conversation"
    assert fake_col.last_meta["room"] == "conv-1"
    assert fake_col.last_meta["type"] == "conversation_turn"
    assert fake_col.last_meta["role"] == "user"


# ── write_chess_game — fiche de partie (sprint 26, tronçon 03) ───────────────

def test_write_chess_game_structural_fields_and_dedup(fake_col):
    extra = {"wing": "aria", "room": "wrong", "type": "wrong", "nico_color": "black"}
    w.write_chess_game("fiche", "abc123", extra=extra)
    w.write_chess_game("fiche bis", "abc123", extra=extra)

    assert fake_col.calls[0]["ids"] == fake_col.calls[1]["ids"] == ["chess_game_abc123"]
    meta = fake_col.last_meta
    assert (meta["wing"], meta["room"], meta["type"]) == ("aria_episodic", "chess", "chess_game")
    assert meta["nico_color"] == "black"


def test_write_chess_game_room_from_caller_not_overridable(fake_col):
    w.write_chess_game("fiche", "abc123", extra={"room": "wrong"}, room="chess_goring-gambit")
    assert fake_col.last_meta["room"] == "chess_goring-gambit"


def test_write_chess_game_timestamp_kept_and_not_overridable(fake_col):
    # Sprint 51 : la réanalyse garde la date d'origine ; extra ne la pose jamais.
    w.write_chess_game("fiche", "abc123", timestamp="2026-10-31T08:00:00+00:00")
    assert fake_col.last_meta["timestamp"] == "2026-10-31T08:00:00+00:00"
    w.write_chess_game("fiche", "abc123", extra={"timestamp": "x"})
    assert fake_col.last_meta["timestamp"] not in ("x", "2026-10-31T08:00:00+00:00")


# ── write_conversation_reset — marqueur /oublie (sprint 40, tronçon 03) ─────

def test_write_conversation_reset_structural_fields_not_overridable(fake_col):
    w.write_conversation_reset(
        "42",
        extra={"wing": "aria", "room": "wrong", "type": "conversation_turn"},
    )
    meta = fake_col.last_meta
    assert meta["wing"] == "aria_conversation"
    assert meta["room"] == "42"
    assert meta["type"] == "conversation_reset"
    assert meta["timestamp"]


# ── write_document — fiche + texte intégral (sprint 43, tronçon 01) ──────────

def test_write_document_two_docs_structural_fields_and_stable_ids(fake_col):
    w.write_document("fiche", "texte intégral", "/tmp/a.pdf", "a.pdf")
    w.write_document("fiche bis", "texte bis", "/tmp/a.pdf", "a.pdf")

    first, second = fake_col.calls
    assert first["ids"] == second["ids"]
    fiche_id, text_id = first["ids"]
    key = fiche_id.removeprefix("document_")
    assert text_id == f"document_text_{key}"
    fiche_meta, text_meta = first["metadatas"]
    assert (fiche_meta["wing"], fiche_meta["room"], fiche_meta["type"]) == (
        "aria_episodic", "documents", "document")
    assert fiche_meta["doc_key"] == key and fiche_meta["source"] == "/tmp/a.pdf"
    assert (text_meta["wing"], text_meta["room"], text_meta["type"]) == (
        "aria_documents", key, "document_text")
    assert first["documents"] == ["fiche", "texte intégral"]


# ── Migration des fiches de parties (sprint 46) ──────────────────────────────

def test_update_chess_game_opening_passes_only_these_fields(fake_col):
    w.update_chess_game_opening("chess_game_x", "chess_goring-gambit", "Scotch Game: Göring Gambit",
                                "Göring Gambit", "C44")
    assert fake_col.calls == [{"ids": ["chess_game_x"], "metadatas": [{
        "room": "chess_goring-gambit",
        "opening": "Scotch Game: Göring Gambit",
        "opening_group": "Göring Gambit",
        "eco": "C44",
    }]}]


def test_delete_chess_games_deletes_ids(fake_col):
    w.delete_chess_games(["chess_game_a", "chess_game_b"])
    assert fake_col.calls == [{"ids": ["chess_game_a", "chess_game_b"]}]


def test_update_chess_game_accuracy_passes_only_accuracy(fake_col):
    w.update_chess_game_accuracy("chess_game_x", 92.7)
    assert fake_col.calls == [{"ids": ["chess_game_x"], "metadatas": [{"accuracy": 92.7}]}]


def test_update_chess_game_minis_passes_only_minis_json_and_report(fake_col):
    w.update_chess_game_minis("chess_game_x", '[{"ply": 3}]', "texte complet")
    assert fake_col.calls == [{"ids": ["chess_game_x"],
                               "metadatas": [{"minis_json": '[{"ply": 3}]', "report_text": "texte complet"}]}]


def test_update_chess_game_result_passes_only_result_and_outcome(fake_col):
    w.update_chess_game_result("chess_game_x", "0-1", "win")
    assert fake_col.calls == [{"ids": ["chess_game_x"], "metadatas": [{"result": "0-1", "outcome": "win"}]}]


def test_update_chess_game_cadence_passes_only_cadence(fake_col):
    w.update_chess_game_cadence("chess_game_x", "longue")
    assert fake_col.calls == [{"ids": ["chess_game_x"], "metadatas": [{"cadence": "longue"}]}]


# ── Consignes durables (sprint 56, tronçon 04) ───────────────────────────────

def test_write_consigne_structural_fields_and_delete(fake_col):
    doc_id = w.write_consigne("réponds court")
    assert doc_id.startswith("consigne_") and fake_col.last_id == doc_id
    assert fake_col.last_doc == "réponds court"
    meta = fake_col.last_meta
    assert (meta["wing"], meta["room"], meta["type"], meta["source"]) == (
        "aria_semantic", "consignes", "consigne", "telegram")
    w.delete_consigne(doc_id)
    assert fake_col.calls[-1] == {"ids": [doc_id]}


# ── Sprint 67 : messages envoyés et retours 👍 / 👎 ──────────────────────────

def test_write_sent_message_in_feedback_wing(fake_col):
    w.write_sent_message(42, 7, "ok", "text", "salut")
    assert fake_col.last_id == "tg_42_7"
    meta = fake_col.last_meta
    assert (meta["wing"], meta["room"], meta["type"]) == ("aria_feedback", "42", "sent_message")
    assert meta["reaction"] == "" and meta["request"] == "salut"


def test_update_message_feedback_sets_reaction_and_comment(fake_col):
    w.update_message_feedback(42, 7, "👎", comment="trop long")
    assert fake_col.last_id == "tg_42_7"
    assert fake_col.last_meta["reaction"] == "👎"
    assert fake_col.last_meta["comment"] == "trop long"


# ── Sprint 71 : retours 👍 / 👎 depuis l'échiquier ───────────────────────────

def test_write_board_feedback_structural_fields(fake_col):
    w.write_board_feedback("abc123", 14, "Légende", "Partie contre Bob, Position 1", "👎", "faux")
    assert fake_col.last_id == "board_abc123_14"
    meta = fake_col.last_meta
    assert (meta["wing"], meta["room"], meta["type"]) == ("aria_feedback", "board", "sent_message")
    assert meta["reaction"] == "👎" and meta["comment"] == "faux" and meta["reacted_at"]


def test_update_chess_game_scores_passes_allowed_keys_and_refuses_room(fake_col):
    w.update_chess_game_scores("chess_game_x", {"accuracy": 64.0, "nico_inaccuracy": 3})
    assert fake_col.calls == [{"ids": ["chess_game_x"],
                               "metadatas": [{"accuracy": 64.0, "nico_inaccuracy": 3}]}]
    with pytest.raises(ValueError):
        w.update_chess_game_scores("chess_game_x", {"room": "chess_autre"})
