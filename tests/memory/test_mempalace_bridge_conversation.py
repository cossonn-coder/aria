# tests/memory/test_mempalace_bridge.py
#
# Tests unitaires de MempalaceBridge.load_conversation_history.
#
# Stratégie :
#   Le bridge est instancié avec un get_by_metadata fake (callable)
#   qui retourne un dict natif ChromaDB préfabriqué
#   {documents, metadatas}. Pas d'accès palace réel, pas de ChromaDB.
#
# Note : un second fichier tests/mempalace/test_mempalace_bridge.py
# couvre déjà retrieve_memories / retrieve_by_intent / retrieve_semantic.
# Ce fichier-ci est strictement dédié à load_conversation_history
# (sprint 15).

import pytest

from memory.mempalace_bridge import MempalaceBridge


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_get(payload: dict):
    """Construit un get_by_metadata fake qui retourne payload tel quel."""
    captured = []

    def fake_get(palace_path, where, include=None):
        captured.append({"palace_path": palace_path, "where": where, "include": include})
        return payload

    return fake_get, captured


def _payload(turns: list[tuple[str, str, str]]) -> dict:
    """Construit un dict natif ChromaDB à partir d'une liste
    [(role, content, timestamp_iso), ...]."""
    return {
        "documents": [content for _, content, _ in turns],
        "metadatas": [{"role": role, "timestamp": ts} for role, _, ts in turns],
    }


# ── 1. load_history empty conversation → liste vide ──────────────────────────

def test_load_history_empty_returns_empty_list():
    fake_get, _ = _make_get({"documents": [], "metadatas": []})
    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    out = bridge.load_conversation_history("conv-unknown", n=10)

    assert out == []


# ── 2. load_history → ordre chronologique croissant ──────────────────────────

def test_load_history_returns_chronological_order():
    """Insertion en désordre, lecture doit trier par timestamp croissant."""
    payload = _payload([
        ("assistant", "réponse 2", "2026-05-23T12:00:02+00:00"),
        ("user", "msg 1", "2026-05-23T12:00:00+00:00"),
        ("user", "msg 2", "2026-05-23T12:00:01+00:00"),
    ])
    fake_get, _ = _make_get(payload)
    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    out = bridge.load_conversation_history("conv-1", n=10)

    contents = [t["content"] for t in out]
    assert contents == ["msg 1", "msg 2", "réponse 2"]


# ── 3. load_history caps at n — retourne les n plus RÉCENTS ──────────────────

def test_load_history_caps_at_n():
    """5 turns, n=3 → on garde les 3 plus récents (par timestamp)."""
    payload = _payload([
        ("user", "t1", "2026-05-23T12:00:00+00:00"),
        ("assistant", "t2", "2026-05-23T12:00:01+00:00"),
        ("user", "t3", "2026-05-23T12:00:02+00:00"),
        ("assistant", "t4", "2026-05-23T12:00:03+00:00"),
        ("user", "t5", "2026-05-23T12:00:04+00:00"),
    ])
    fake_get, _ = _make_get(payload)
    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    out = bridge.load_conversation_history("conv-1", n=3)

    contents = [t["content"] for t in out]
    assert contents == ["t3", "t4", "t5"]


# ── 4. load_history n > available → retourne tout ────────────────────────────

def test_load_history_n_greater_than_available_returns_all():
    payload = _payload([
        ("user", "a", "2026-05-23T12:00:00+00:00"),
        ("assistant", "b", "2026-05-23T12:00:01+00:00"),
    ])
    fake_get, _ = _make_get(payload)
    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    out = bridge.load_conversation_history("conv-1", n=100)

    contents = [t["content"] for t in out]
    assert contents == ["a", "b"]


# ── 5. load_history isole les conversations distinctes ───────────────────────

def test_load_history_isolates_distinct_conversations():
    """L'isolation est portée par le filtre where transmis à
    get_by_metadata. Le fake n'a qu'à vérifier que conv "B" reçoit
    bien un where pointant sur "B" — et que ce qu'on lui retourne
    pour "B" n'est PAS ce qu'on a stocké pour "A"."""
    payload_a = _payload([("user", "msg A", "2026-05-23T12:00:00+00:00")])
    payload_b = _payload([("user", "msg B", "2026-05-23T12:00:00+00:00")])

    def fake_get(palace_path, where, include=None):
        # On extrait la valeur de room depuis le where {$and: [{wing:...}, {room:...}]}
        clauses = where.get("$and", [])
        room = next((c["room"] for c in clauses if "room" in c), None)
        return payload_a if room == "A" else payload_b

    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    out_a = bridge.load_conversation_history("A", n=10)
    out_b = bridge.load_conversation_history("B", n=10)

    assert [t["content"] for t in out_a] == ["msg A"]
    assert [t["content"] for t in out_b] == ["msg B"]


# ── 6. load_history sans get_by_metadata injecté → RuntimeError ──────────────

def test_load_history_raises_if_get_by_metadata_not_injected():
    """Le bridge construit sans get_by_metadata reste valide pour les
    autres méthodes (retrieve_*), mais load_conversation_history doit
    lever RuntimeError explicite plutôt qu'AttributeError silencieux."""
    bridge = MempalaceBridge(store=lambda **kw: {})

    with pytest.raises(RuntimeError, match="get_by_metadata"):
        bridge.load_conversation_history("conv-1", n=10)


# ── load_chess_games (sprint 28) ─────────────────────────────────────────────

def test_load_chess_games_filters_and_sorts():
    fake_get, captured = _make_get({
        "ids": ["chess_game_b", "chess_game_a"],
        "documents": ["b", "a"],
        "metadatas": [
            {"type": "chess_game", "timestamp": "2026-10-19T12:00:00+00:00"},
            {"type": "chess_game", "timestamp": "2026-10-18T12:00:00+00:00"},
        ],
    })
    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    games = bridge.load_chess_games()

    assert captured[0]["where"] == {"$and": [{"wing": "aria_episodic"}, {"type": "chess_game"}]}
    assert [g["id"] for g in games] == ["chess_game_a", "chess_game_b"]


# ── Marqueur /oublie (sprint 40, tronçon 03) ─────────────────────────────────

def test_load_history_cuts_at_latest_reset_then_applies_n():
    """Tours avant le dernier marqueur exclus, marqueurs exclus, n après coupure."""
    payload = _payload([
        ("user", "avant 1", "2026-10-29T10:00:00+00:00"),
        ("", "conversation_reset", "2026-10-29T10:00:01+00:00"),
        ("user", "avant 2", "2026-10-29T10:00:02+00:00"),
        ("", "conversation_reset", "2026-10-29T10:00:03+00:00"),
        ("user", "après 1", "2026-10-29T10:00:04+00:00"),
        ("assistant", "après 2", "2026-10-29T10:00:05+00:00"),
        ("user", "après 3", "2026-10-29T10:00:06+00:00"),
    ])
    for meta, doc in zip(payload["metadatas"], payload["documents"]):
        if doc == "conversation_reset":
            meta["type"] = "conversation_reset"
    fake_get, _ = _make_get(payload)
    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    assert [t["content"] for t in bridge.load_conversation_history("42", n=10)] == [
        "après 1", "après 2", "après 3",
    ]
    assert [t["content"] for t in bridge.load_conversation_history("42", n=2)] == [
        "après 2", "après 3",
    ]


# ── load_consignes (sprint 56, tronçon 04) ───────────────────────────────────

def test_load_consignes_filters_and_sorts():
    fake_get, captured = _make_get({
        "ids": ["consigne_b", "consigne_a"],
        "documents": ["deuxième", "première"],
        "metadatas": [
            {"type": "consigne", "timestamp": "2026-11-11T12:00:00+00:00"},
            {"type": "consigne", "timestamp": "2026-11-10T12:00:00+00:00"},
        ],
    })
    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    consignes = bridge.load_consignes()

    assert captured[0]["where"] == {"$and": [{"wing": "aria_semantic"}, {"type": "consigne"}]}
    assert [(c["id"], c["text"]) for c in consignes] == [("consigne_a", "première"), ("consigne_b", "deuxième")]


# ── load_facts (sprint 77, tronçon 02) ───────────────────────────────────────

def test_load_facts_filters_and_sorts():
    fake_get, captured = _make_get({
        "ids": ["semantic_faits_b", "semantic_faits_a"],
        "documents": ["deuxième", "première"],
        "metadatas": [
            {"type": "semantic_fact", "timestamp": "2026-12-09T12:00:00+00:00"},
            {"type": "semantic_fact", "timestamp": "2026-12-08T12:00:00+00:00"},
        ],
    })
    bridge = MempalaceBridge(store=lambda **kw: {}, get_by_metadata=fake_get)

    facts = bridge.load_facts()

    assert captured[0]["where"] == {"$and": [{"wing": "aria_semantic"}, {"type": "semantic_fact"}]}
    assert [(f["id"], f["text"]) for f in facts] == [
        ("semantic_faits_a", "première"), ("semantic_faits_b", "deuxième")]
