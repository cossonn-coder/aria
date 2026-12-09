# tests/execution/test_llm_execution_router.py
#
# Tests unitaires du LLMExecutionRouter.
#
# Stratégie :
#   Toutes les dépendances IO (MemPalace, LLM, IntentEngine) sont mockées.
#   On teste la logique de pipeline, pas les providers.
#
# Migration bridge :
#   retrieve_memories et retrieve_by_intent ne sont plus des fonctions
#   module-level — elles sont des méthodes de MempalaceBridge injecté
#   dans le constructeur. Le mock est donc injecté via make_router(),
#   pas via @patch("execution.routers.llm_router.retrieve_memories").
#
# Ce qu'on vérifie ici :
#   - retrieve_memories est appelé exactement UNE fois par cycle (pas de doublon)
#   - global_memories est transmis intact à AgentContext
#   - session_memories (retrieve_by_intent) est appelé après résolution d'intent
#   - write_interaction est appelé en fin de pipeline (write unique)
#   - le résultat de ctx.result est retourné tel quel
#   - un op_type inconnu ne crash pas (fallback UNKNOWN)

from unittest.mock import MagicMock, patch
import pytest

from cognition.cognitive_context import CognitiveOperation
from execution.routers.llm_router import LLMExecutionRouter, NO_INTENT_ROOM
from memory.mempalace_bridge import MempalaceBridge


# ── Fixtures ─────────────────────────────────────────────────────────────────

FAKE_GLOBAL_MEMORIES  = {"hits": [{"text": "souvenir global A"}],  "count": 1}
FAKE_SESSION_MEMORIES = {"hits": [{"text": "souvenir session B"}], "count": 1}


def make_router():
    """
    Construit un LLMExecutionRouter avec toutes les dépendances mockées.

    Le bridge est injecté directement — ses méthodes sont des MagicMock
    configurables test par test via .return_value / .side_effect.

    Retourne (router, llm_router_mock, intent_engine_mock, fake_intent, bridge_mock).
    """
    llm_router    = MagicMock(name="LLMRouter")
    intent_engine = MagicMock(name="IntentEngine")

    # Bridge mock — remplace l'injection MempalaceBridge(store=...)
    bridge = MagicMock(spec=MempalaceBridge)
    bridge.retrieve_memories.return_value   = FAKE_GLOBAL_MEMORIES
    bridge.retrieve_by_intent.return_value  = FAKE_SESSION_MEMORIES
    bridge.find_documents.return_value      = None

    # Intent factice retourné par intent_engine.apply()
    fake_intent = MagicMock()
    fake_intent.id   = "intent-test-001"
    fake_intent.name = "test_intent"
    fake_intent.last_state = None

    intent_engine.list_attention_active.return_value = []
    intent_engine.list_active.return_value           = []
    intent_engine.resolve.return_value = (
        MagicMock(action="attach"),   # recall_decision
        None,
    )
    intent_engine.apply.return_value = fake_intent

    router = LLMExecutionRouter(
        llm_router=llm_router,
        intent_engine=intent_engine,
        mempalace_bridge=bridge,
    )

    return router, llm_router, intent_engine, fake_intent, bridge


def _fake_ctx(fake_intent, result="réponse aria"):
    """Retourne un AgentContext mock avec result et trace configurés."""
    ctx = MagicMock()
    ctx.result = result
    ctx.intent = fake_intent
    ctx.trace.as_dict.return_value = []
    return ctx


# ── Tests : appels mémoire ────────────────────────────────────────────────────

@patch("execution.routers.llm_router.write_interaction")
def test_retrieve_memories_called_exactly_once(mock_store):
    """
    retrieve_memories NE DOIT être appelé qu'une seule fois par cycle.

    Régression directe du bug corrigé :
    l'ancien code appelait retrieve_memories deux fois (étapes 1 et 4).
    """
    router, _, _, fake_intent, bridge = make_router()
    router.controller.run = MagicMock(return_value=_fake_ctx(fake_intent))

    router._run_pipeline("test message", CognitiveOperation.FACT_RECALL, {})

    assert bridge.retrieve_memories.call_count == 1, (
        f"retrieve_memories appelé {bridge.retrieve_memories.call_count} fois "
        "— attendu 1. Doublon détecté dans le pipeline."
    )


@patch("execution.routers.llm_router.write_interaction")
def test_retrieve_memories_called_with_correct_top_k(mock_store):
    """
    retrieve_memories doit utiliser le top_k correspondant à l'opération.

    FACT_RECALL → top_k=3, REASONING → top_k=8.
    """
    router, _, _, fake_intent, bridge = make_router()
    router.controller.run = MagicMock(return_value=_fake_ctx(fake_intent))

    router._run_pipeline("requête", CognitiveOperation.FACT_RECALL, {})
    bridge.retrieve_memories.assert_called_once_with("requête", n=3)

    bridge.retrieve_memories.reset_mock()

    router._run_pipeline("analyse complexe", CognitiveOperation.REASONING, {})
    bridge.retrieve_memories.assert_called_once_with("analyse complexe", n=8)


# ── Tests : transmission du contexte aux agents ───────────────────────────────

@patch("execution.routers.llm_router.write_interaction")
def test_agent_context_receives_preloaded_memories(mock_store):
    """
    AgentContext doit contenir global_memories et session_memories
    tels qu'ils ont été récupérés — pas recompilés ni recalculés.

    Les agents reçoivent le contexte pré-assemblé : ils ne font aucune requête.
    """
    router, _, _, fake_intent, bridge = make_router()
    captured = {}

    def capture_ctx(ctx, lr):
        captured["memories"]       = ctx.memories
        captured["session_memory"] = ctx.session_memory
        return _fake_ctx(fake_intent, result="réponse")

    router.controller.run = capture_ctx

    router._run_pipeline("test", CognitiveOperation.MEMORY_QUERY, {})

    assert captured["memories"] == FAKE_GLOBAL_MEMORIES, (
        "ctx.memories ne correspond pas à global_memories récupéré à l'étape 1."
    )
    assert captured["session_memory"] == FAKE_SESSION_MEMORIES, (
        "ctx.session_memory ne correspond pas à retrieve_by_intent."
    )


# ── Tests : persistence mémoire ───────────────────────────────────────────────

@patch("execution.routers.llm_router.write_interaction")
def test_write_interaction_called_once_after_resolution(mock_store):
    """
    write_interaction doit être appelé exactement une fois,
    après résolution complète du pipeline — jamais sur un état intermédiaire.
    """
    router, _, _, fake_intent, _ = make_router()
    router.controller.run = MagicMock(
        return_value=_fake_ctx(fake_intent, result="résultat final")
    )

    router._run_pipeline("message", CognitiveOperation.PLANNING, {})

    assert mock_store.call_count == 1
    call_kwargs  = mock_store.call_args
    stored_text  = call_kwargs[1].get("text") or call_kwargs[0][0]
    assert "message"        in stored_text
    assert "résultat final" in stored_text


@patch("execution.routers.llm_router.write_interaction")
def test_write_interaction_without_intent_uses_dedicated_room(mock_store):
    """
    Si intent_engine.apply() retourne None (aucun intent résolu),
    write_interaction est appelé une fois, dans la room dédiée (sprint 77),
    sans intent_name.
    """
    router, _, intent_engine, _, bridge = make_router()
    intent_engine.apply.return_value = None   # pas d'intent

    no_intent_ctx = MagicMock()
    no_intent_ctx.result = "réponse sans intent"
    no_intent_ctx.intent = None
    no_intent_ctx.trace.as_dict.return_value = []
    router.controller.run = MagicMock(return_value=no_intent_ctx)

    router._run_pipeline("message", CognitiveOperation.UNKNOWN, {})

    mock_store.assert_called_once()
    kwargs = mock_store.call_args.kwargs
    assert kwargs["intent_id"] == NO_INTENT_ROOM != "general"
    assert kwargs["intent_name"] is None


# ── Tests : robustesse ────────────────────────────────────────────────────────

@patch("execution.routers.llm_router.write_interaction")
def test_unknown_op_type_does_not_crash(mock_store):
    """
    execute() avec un op_type inconnu doit fallback sur UNKNOWN
    sans lever d'exception.
    """
    router, _, _, fake_intent, _ = make_router()
    router.controller.run = MagicMock(return_value=_fake_ctx(fake_intent, result="ok"))

    result = router.execute({
        "op_type"  : "operation_inexistante",
        "content"  : "test",
        "metadata" : {},
    })

    assert isinstance(result, dict)
    assert "text" in result


@patch("execution.routers.llm_router.write_interaction", side_effect=Exception("ChromaDB down"))
def test_write_interaction_failure_does_not_propagate(mock_store):
    """
    Une erreur dans write_interaction (ex: ChromaDB indisponible)
    NE doit PAS faire crasher le pipeline.

    Le résultat doit quand même être retourné à l'utilisateur.
    """
    router, _, _, fake_intent, _ = make_router()
    router.controller.run = MagicMock(
        return_value=_fake_ctx(fake_intent, result="réponse malgré erreur mémoire")
    )

    result = router._run_pipeline("test", CognitiveOperation.FACT_RECALL, {})

    assert result == "réponse malgré erreur mémoire"

# ── Tests : historique conversationnel (sprint 17) ────────────────────────────

@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_interaction")
def test_conversation_history_loaded_and_written(mock_store, mock_conv):
    """
    L'historique est lu avec la clé chat_id (10 tours = 20 messages),
    posé dans ctx.extra, puis l'échange est écrit (user puis assistant).
    """
    router, _, _, fake_intent, bridge = make_router()
    bridge.load_conversation_history.return_value = [{"role": "user", "content": "avant"}]
    captured = {}

    def capture_ctx(ctx, lr):
        captured["history"] = ctx.extra["conversation_history"]
        return _fake_ctx(fake_intent, result="réponse")

    router.controller.run = capture_ctx

    router._run_pipeline("question", CognitiveOperation.REASONING, {"chat_id": 42})

    bridge.load_conversation_history.assert_called_once_with("42", n=20)
    assert captured["history"] == [{"role": "user", "content": "avant"}]
    assert [c.args for c in mock_conv.call_args_list] == [
        ("42", "user", "question"),
        ("42", "assistant", "réponse"),
    ]


@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_interaction")
def test_conversation_history_trimmed_to_budget(mock_store, mock_conv):
    """
    Sprint 33 : messages user enrichis de 9 000 car. → chaque message plafonné
    à 1 500 car. (+ « […] »), total ≤ 6 000, ordre chronologique conservé.
    """
    router, _, _, fake_intent, bridge = make_router()
    history = []
    for i in range(3):
        history.append({"role": "user", "content": f"u{i}" + "x" * 9_000})
        history.append({"role": "assistant", "content": f"réponse {i}"})
    bridge.load_conversation_history.return_value = history
    captured = {}

    def capture_ctx(ctx, lr):
        captured["history"] = ctx.extra["conversation_history"]
        return _fake_ctx(fake_intent, result="réponse")

    router.controller.run = capture_ctx

    router._run_pipeline("salut", CognitiveOperation.UNKNOWN, {"chat_id": 42})

    trimmed = captured["history"]
    contents = [t["content"] for t in trimmed]
    assert sum(len(c) for c in contents) <= 6_000
    assert all(len(c) <= 1_500 + len(" […]") for c in contents)
    assert trimmed[-1] == history[-1]
    # Ordre chronologique : sous-suite contiguë de la fin du bridge.
    assert [t["role"] for t in trimmed] == [t["role"] for t in history[-len(trimmed):]]
    assert contents[-2].startswith("u2") and contents[-2].endswith(" […]")


@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_interaction")
def test_conversation_written_without_intent(mock_store, mock_conv):
    """Amendement Nico : l'échange est écrit même sans intent résolu."""
    router, _, intent_engine, _, bridge = make_router()
    bridge.load_conversation_history.return_value = []
    intent_engine.apply.return_value = None

    no_intent_ctx = MagicMock()
    no_intent_ctx.result = "réponse sans intent"
    no_intent_ctx.intent = None
    no_intent_ctx.trace.as_dict.return_value = []
    router.controller.run = MagicMock(return_value=no_intent_ctx)

    router._run_pipeline("message", CognitiveOperation.UNKNOWN, {"chat_id": 42})

    mock_store.assert_called_once()
    assert mock_conv.call_count == 2


@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_interaction")
def test_skip_intent_bypasses_resolve_and_apply(mock_store, mock_conv):
    """#51 : skip_intent → ni resolve ni apply, réponse texte renvoyée."""
    router, _, intent_engine, _, bridge = make_router()
    bridge.load_conversation_history.return_value = []
    router.controller.run = MagicMock(return_value=_fake_ctx(None, "réponse photo"))

    result = router.execute({
        "op_type": CognitiveOperation.REASONING.value,
        "content": "[Analyse visuelle : un chalet]\n\nc'est quoi ?",
        "metadata": {"skip_intent": True},
    })

    intent_engine.resolve.assert_not_called()
    intent_engine.apply.assert_not_called()
    assert router.controller.run.call_args[0][0].intent is None
    assert result == {"text": "réponse photo"}


@patch("execution.routers.llm_router.extract_intent_name")
@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_interaction")
def test_forced_intent_name_bypasses_resolve_and_namer(mock_store, mock_conv, mock_namer):
    """Audit 05 bug 1 : forced_intent_name → ni resolve ni namer, apply create imposé, écrit."""
    router, _, intent_engine, fake_intent, bridge = make_router()
    bridge.load_conversation_history.return_value = []
    router.controller.run = MagicMock(return_value=_fake_ctx(fake_intent, "analyse"))

    router.execute({
        "op_type": CognitiveOperation.REASONING.value,
        "content": "Partie contre Ami\n[Analyse Stockfish …]",
        "metadata": {"forced_intent_name": "jeux echecs"},
    })

    intent_engine.resolve.assert_not_called()
    mock_namer.assert_not_called()
    kwargs = intent_engine.apply.call_args.kwargs
    assert kwargs["decision"].action == "create"
    assert kwargs["intent_name"] == "jeux echecs"
    mock_store.assert_called_once()


@patch("execution.routers.llm_router.extract_intent_name", return_value=None)
@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_interaction")
def test_namer_aucun_skips_intent(mock_store, mock_conv, mock_namer):
    """#59 : recall create + namer « aucun » → pas d'apply, épisodique en room dédiée (sprint 77)."""
    router, _, intent_engine, _, bridge = make_router()
    intent_engine.resolve.return_value = (MagicMock(action="create"), None)
    bridge.load_conversation_history.return_value = [
        {"role": "user", "content": "photo d'échiquier", "timestamp": "t1"},
        {"role": "assistant", "content": "un échiquier", "timestamp": "t2"},
    ]
    router.controller.run = MagicMock(return_value=_fake_ctx(None, "réponse"))

    router.execute({
        "op_type": CognitiveOperation.REASONING.value,
        "content": "évalue la position",
        "metadata": {},
    })

    assert mock_namer.call_args.kwargs["previous_message"] == "photo d'échiquier"
    intent_engine.apply.assert_not_called()
    # Sprint 77 : sans intent, l'échange va quand même en room dédiée.
    assert mock_store.call_args.kwargs["intent_id"] == NO_INTENT_ROOM
    mock_conv.assert_called()


@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_interaction")
def test_skip_history_skips_load_but_writes_turn(mock_store, mock_conv):
    """Sprint 29 : skip_history → historique non lu, vide pour l'agent, échange écrit."""
    router, _, _, fake_intent, bridge = make_router()
    captured = {}

    def capture_ctx(ctx, lr):
        captured["history"] = ctx.extra["conversation_history"]
        return _fake_ctx(fake_intent, result="analyse")

    router.controller.run = capture_ctx

    router._run_pipeline("partie", CognitiveOperation.REASONING,
                         {"chat_id": 42, "skip_history": True})

    bridge.load_conversation_history.assert_not_called()
    assert captured["history"] == []
    assert mock_conv.call_count == 2


# ── Règles d'honnêteté et consignes (sprint 56, tronçon 04) ──────────────────

@patch("execution.routers.llm_router.write_interaction")
def test_context_block_starts_with_rules_and_contains_consigne(mock_store):
    router, _, _, fake_intent, bridge = make_router()
    bridge.load_consignes.return_value = [{"id": "consigne_a", "text": "réponds court", "timestamp": "t"}]
    captured = {}

    def capture_ctx(ctx, lr):
        captured["block"] = ctx.extra["context_block"]
        return _fake_ctx(fake_intent)

    router.controller.run = capture_ctx
    router._run_pipeline("test", CognitiveOperation.MEMORY_QUERY, {})

    assert captured["block"].startswith("[Règles d'Aria — fixées par le code]")
    assert "[Consignes de Nico]\n1. réponds court" in captured["block"]


# ── « retiens X » et faits retenus (sprint 77, tronçon 02) ──────────────────

@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_semantic_fact", return_value="semantic_faits_x")
def test_fact_store_writes_fact_and_confirms(mock_fact, mock_conv):
    router, _, _, _, bridge = make_router()
    bridge.load_facts.return_value = [{"id": "semantic_faits_x", "text": "code 8426", "timestamp": "t"}]
    router.controller.run = MagicMock()

    out = router.execute({"op_type": "fact_store", "content": "code 8426, retiens le.",
                          "metadata": {"chat_id": 42}})

    mock_fact.assert_called_once_with("code 8426", subject="faits", source="telegram")
    assert out == {"text": "Retenu : « code 8426 » (fait n° 1). Liste : /faits"}
    router.controller.run.assert_not_called()
    assert mock_conv.call_count == 2


def test_rules_block_lists_facts():
    from execution.routers.llm_router import _rules_block
    block = _rules_block([], [{"id": "f", "text": "code 8426", "timestamp": "2026-12-09T10:00:00+00:00"}])
    assert "[Faits retenus par Nico]\n1. (2026-12-09) code 8426" in block
    assert "[Faits retenus par Nico]" not in _rules_block([], [])


# ── Parties fournies au LLM (sprint 56, tronçon 05) ──────────────────────────

from execution.routers.llm_router import mentions_chess_games, requested_games_count


@pytest.mark.parametrize("message, expected", [
    ("mes 3 dernières parties", 3),
    ("analyse les 47 dernières parties", 47),
    ("toutes mes parties", None),
    ("ma journée aux échecs", 20),
])
def test_requested_games_count(message, expected):
    assert requested_games_count(message) == expected


def test_mentions_chess_games():
    assert mentions_chess_games("j'ai fait 3 défaites d'affilée", [])
    assert mentions_chess_games("et contre amateurspoeler ?", ["Amateurspoeler"])
    assert not mentions_chess_games("quel temps fait-il", ["Amateurspoeler"])
    # Sprint 57 (#209) : la question sur les ouvertures injecte la liste et les stats.
    assert mentions_chess_games("quelle est ma meilleure ouverture avec les blancs ?", [])


# Sprint 58 (#211) : détection resserrée, faux positifs hors échecs écartés.
@pytest.mark.parametrize("message, expected", [
    ("analyse mes 3 dernières parties", True),
    ("donne-moi un conseil pour ma prochaine partie", True),
    ("quelle est ma meilleure ouverture avec les blancs ?", True),
    ("j'ai fait 3 défaites d'affilée", True),
    ("gain de BaguetteChaussette sur abandon de l'adversaire", True),
    ("une partie de foot ce soir", False),
    ("les victoires de Napoléon", False),
    ("mon adversaire politique", False),
])
def test_mentions_chess_games_narrowed(message, expected):
    assert mentions_chess_games(message, []) is expected


def _games(n):
    return [{"opponent": f"adv{i}", "nico_color": "white", "outcome": "win",
             "date": f"2026.11.{i + 1:02d}", "timestamp": f"t{i:02d}"} for i in range(n)]


@patch("execution.routers.llm_router.write_interaction")
def test_context_block_contains_recent_games(mock_store):
    router, _, _, fake_intent, bridge = make_router()
    bridge.load_consignes.return_value = []
    bridge.load_chess_games.return_value = _games(5)
    captured = {}

    def capture_ctx(ctx, lr):
        captured["block"] = ctx.extra["context_block"]
        return _fake_ctx(fake_intent)

    router.controller.run = capture_ctx
    router._run_pipeline("mes 3 dernières parties", CognitiveOperation.MEMORY_QUERY, {})

    section = captured["block"].split("[Parties de Nico — 3 plus récentes sur 5, fiches du palace]\n")[1]
    lines = section.split("\n\n")[0].split("\n")
    assert len(lines) == 3
    assert lines[0].startswith("2026-11-05 · blancs · contre adv4 · victoire")


@patch("execution.routers.llm_router.write_interaction")
def test_skip_history_skips_games(mock_store):
    router, _, _, fake_intent, bridge = make_router()
    bridge.load_consignes.return_value = []
    bridge.load_chess_games.return_value = _games(5)
    router.controller.run = lambda ctx, lr: _fake_ctx(fake_intent)

    router._run_pipeline("mes parties", CognitiveOperation.MEMORY_QUERY, {"skip_history": True})

    bridge.load_chess_games.assert_not_called()


@patch("execution.routers.llm_router.write_conversation_turn")
@patch("execution.routers.llm_router.write_interaction")
def test_skip_memory_skips_all_recalls(mock_store, mock_conv):
    """Sprint 68 : skip_memory → aucune recherche mémoire, LLM appelé, règles gardées."""
    router, _, _, fake_intent, bridge = make_router()
    bridge.load_consignes.return_value = []
    router.controller.run = MagicMock(return_value=_fake_ctx(fake_intent, result="bilan"))
    router._run_pipeline("partie", CognitiveOperation.REASONING,
                         {"skip_history": True, "skip_memory": True,
                          "forced_intent_name": "analyse_echecs"})

    bridge.retrieve_memories.assert_not_called()
    bridge.retrieve_by_intent.assert_not_called()
    bridge.retrieve_semantic.assert_not_called()
    bridge.find_documents.assert_not_called()
    router.controller.run.assert_called_once()
    bridge.load_consignes.assert_called_once()
    mock_store.assert_called_once()
