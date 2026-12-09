# aria/execution/routers/llm_router.py
#
# Router d'exécution pour toutes les opérations textuelles cognitives.
#
# C'est le router le plus complexe du système : il porte le pipeline
# cognitif complet d'ARIA (mémoire + intents + agents + persistence).
#
# Pourquoi ici et pas dans le kernel ?
#   Le kernel orchestre — il ne connaît pas le pipeline cognitif texte.
#   Ce router est l'effecteur de toutes les CognitiveOperation textuelles :
#   FACT_RECALL, MEMORY_QUERY, PLANNING, REASONING, META_MEMORY,
#   PROFILE_QUERY, CONFIRMATION, UNKNOWN.
#
# Pipeline interne :
#   1. Mémoire globale (retrieve_memories)
#   2. Intent recall (resolve)
#   3. Intent mutation (create si nécessaire)
#   4. Mémoire de session (retrieve_by_intent)
#   5. Construction AgentContext
#   6. Pipeline agents (AgentController)
#   7. Résolution du résultat
#   8. Persistence intent
#   9. Decay
#   10. Écriture MemPalace

import re
import time
import unicodedata

from execution.routers.execution_base import BaseRouter
from config import config
from logger import get_logger

from intent.intent_engine import IntentEngine
from intent.intent_recall_engine import RecallDecision
from llm.llm_router import LLMRouter
from memory.writer import write_interaction, write_conversation_turn, write_semantic_fact
from memory.mempalace_bridge import MempalaceBridge
from llm.intent_namer import extract_intent_name
from agents.base_agent import AgentContext
from agents.registry_agent import AgentRegistry
from agents.controller.controller_agent import AgentController
from cognition.cognitive_context import MEMORY_TOP_K, LLM_ROLE_MAP, CognitiveOperation
from cognition.memory_context import MemoryContext
from cognition.cognitive_trace import CognitiveTrace
from cognition.context_builder import build_context_block
from cognition.cognitive_classifier import extract_fact
from chess_coach.summary import games_context_section, games_stats_section

log = get_logger(__name__)

# Plafonds de l'historique conversationnel passé à l'analyst (sprint 33).
# Raison : les messages user enrichis (blocs de faits d'échecs, pages web)
# sont relus tels quels en historique et faisaient sauter Groq sur un simple
# « salut » (36 813 car. de payload). Même idiome que GROQ_MAX_PAYLOAD_CHARS.
HISTORY_MESSAGE_MAX_CHARS = 1_500
HISTORY_BUDGET_CHARS = 6_000

# Room épisodique des échanges sans intent résolu (sprint 77) : sans elle, un
# message court (« code X 8426, retiens le ») n'était jamais écrit en mémoire.
# Ne doit jamais valoir "general", room exclue par retrieve_memories.
NO_INTENT_ROOM = "sans_intent"

# Règles fixes injectées en tête de chaque contexte LLM (sprint 56, constats 3
# à 6 de l'audit) : le LLM prétendait avoir corrigé la base, promettait des
# fonctions, notait des consignes qu'il ne pouvait pas garder, et calculait des
# variantes sans moteur. Hors budget de tokens du context builder.
ARIA_RULES = """[Règles d'Aria — fixées par le code]
- Tu ne peux ni écrire, ni corriger, ni supprimer quoi que ce soit dans ta mémoire ou dans les fiches de parties. Ne dis jamais « c'est corrigé », « je corrige ma mémoire », « c'est enregistré ».
- Pour corriger le résultat d'une partie, Nico tape : /issue <adversaire> victoire|nulle|défaite.
- Pour qu'une consigne dure, Nico tape : /consigne <texte>. Ne réponds jamais « noté » ou « je le ferai désormais » sans le lui indiquer.
- Pour qu'un fait soit retenu, Nico écrit « retiens … » (liste : /faits, retrait : /oublie N). Ne réponds jamais que tu ne peux pas retenir une information : indique-lui cette formule.
- Les faits retenus ci-dessous sont sûrs : utilise-les pour répondre.
- Une nouvelle fonction (ligne de bilan, alerte, calcul) demande du code : dis-le, ne promets pas de la faire.
- Sans analyse moteur fournie dans le contexte, ne calcule pas de variante d'échecs et n'affirme pas qu'un coup gagne du matériel : dis que tu ne peux pas le vérifier et propose de renvoyer la partie.
- Si une donnée manque dans le contexte, dis-le au lieu de l'inventer."""


def _rules_block(consignes: list[dict], facts: list[dict]) -> str:
    """
    Règles fixes, puis les consignes de Nico numérotées, puis ses faits retenus
    numérotés et datés (sprint 77). Chaque section est omise si elle est vide.
    """
    block = ARIA_RULES
    if consignes:
        lines = [f"{i}. {c['text']}" for i, c in enumerate(consignes, start=1)]
        block += "\n\n[Consignes de Nico]\n" + "\n".join(lines)
    if facts:
        lines = [f"{i}. ({f['timestamp'][:10]}) {f['text']}" for i, f in enumerate(facts, start=1)]
        block += "\n\n[Faits retenus par Nico]\n" + "\n".join(lines)
    return block


# Parties fournies au LLM (sprint 56, tronçon 05) : 20 par défaut (décision Nico).
DEFAULT_CHESS_GAMES = 20
# Détection resserrée (sprint 58, #211) : « partie », « victoire »… ne comptent qu'après
# ma/mes/cette/ces (≤ 2 mots entre) ou un nombre (≤ 1 mot entre), pour écarter
# « une partie de foot » ou « les victoires de Napoléon ».
_CHESS_NOUN = r"(parties?|victoires?|defaites?|nulles?)"
_CHESS_WORDS = re.compile(
    r"\b(echecs|ouvertures?)\b"
    rf"|\b(ma|mes|cette|ces)\s+(\S+\s+){{0,2}}?{_CHESS_NOUN}\b"
    rf"|\b\d+\s+(\S+\s+)?{_CHESS_NOUN}\b"
)
_GAMES_COUNT = re.compile(r"\b(\d+)\s+(dernieres?|derniers|parties|games)\b")
_ALL_GAMES = re.compile(r"\b(toutes|totalite|all)\b|tout l['’]historique")


def _plain(text: str) -> str:
    """Texte sans accents ni casse (même règle que _plain de interfaces/meta_commands)."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def mentions_chess_games(message: str, opponents: list[str]) -> bool:
    """Vrai si le message parle de parties d'échecs : mot-clé, pseudo d'un adversaire connu ou de Nico."""
    plain = _plain(message)
    if _CHESS_WORDS.search(plain):
        return True
    return any(
        re.search(rf"(?<!\w){re.escape(_plain(name))}(?!\w)", plain)
        for name in (*opponents, *config.chess_usernames) if name
    )


def requested_games_count(message: str) -> int | None:
    """Nombre de parties demandé : « 3 dernières » → 3, « toutes » → None (toutes), sinon 20."""
    plain = _plain(message)
    match = _GAMES_COUNT.search(plain)
    if match:
        return int(match.group(1))
    if _ALL_GAMES.search(plain):
        return None
    return DEFAULT_CHESS_GAMES


def _trim_history(history: list[dict]) -> list[dict]:
    """
    Plafonne l'historique : chaque message coupé à HISTORY_MESSAGE_MAX_CHARS
    (suffixe « […] »), total borné à HISTORY_BUDGET_CHARS.

    Rempli du plus récent au plus ancien ; arrêt au premier message qui
    ferait dépasser le budget (fenêtre contiguë, pas de trou).
    Rendu en ordre chronologique, comme le bridge.
    """
    kept: list[dict] = []
    total = 0
    for turn in reversed(history):
        content = turn.get("content", "")
        if len(content) > HISTORY_MESSAGE_MAX_CHARS:
            content = content[:HISTORY_MESSAGE_MAX_CHARS] + " […]"
        if total + len(content) > HISTORY_BUDGET_CHARS:
            break
        kept.append({**turn, "content": content})
        total += len(content)
    kept.reverse()
    return kept


class LLMExecutionRouter(BaseRouter):
    """
    Effecteur du pipeline cognitif texte.

    Reçoit un payload normalisé depuis AriaKernel et exécute
    le pipeline complet : mémoire → intents → agents → persistence.

    Args:
        llm_router       : LLMRouter (multi-provider avec fallback)
        intent_engine    : IntentEngine (gestion cycle de vie des intents)
        mempalace_bridge : MempalaceBridge (lecture mémoire épisodique)
    """

    def __init__(
        self,
        llm_router: LLMRouter,
        intent_engine: IntentEngine,
        mempalace_bridge: MempalaceBridge,
    ):
        self.llm_router = llm_router
        self.intent_engine = intent_engine
        self.mempalace_bridge = mempalace_bridge

        # Registre et contrôleur agents — construits une seule fois au démarrage.
        # Ils sont stateless entre les appels : pas de risque de contamination
        # d'état entre deux cycles cognitifs.
        self.registry = AgentRegistry()
        self.controller = AgentController(self.registry)

    def execute(self, payload: dict) -> dict:
        """
        Exécute le pipeline cognitif complet pour un message texte.

        Contrat de sortie :
            {"text": str}   — texte de réponse destiné à _normalize() du kernel

        payload attendu :
            op_type  : str (valeur de CognitiveOperation)
            content  : str (message utilisateur)
            metadata : dict
        """
        message = payload.get("content", "")
        metadata = payload.get("metadata", {})
        op_type = payload.get("op_type", CognitiveOperation.UNKNOWN.value)

        try:
            operation = CognitiveOperation(op_type)
        except ValueError:
            operation = CognitiveOperation.UNKNOWN

        if operation == CognitiveOperation.FACT_STORE:
            return {"text": self._store_fact(message, metadata)}

        result = self._run_pipeline(message, operation, metadata)
        return {"text": result}

    def _store_fact(self, message: str, metadata: dict) -> str:
        """
        « retiens X » (sprint 77) : écrit le fait tel quel dans aria_semantic et
        confirme avec son numéro. Pas d'intent, pas d'agent, pas de LLM.
        L'échange est gardé dans l'historique conversationnel, comme au pipeline.
        """
        fact = extract_fact(message)
        if not fact:
            reply = "Rien à retenir : écris le fait avec « retiens », par exemple « retiens que le code est 8426 »."
        else:
            doc_id = write_semantic_fact(fact, subject="faits", source="telegram")
            log.info("fact_store id=%s", doc_id)
            n = len(self.mempalace_bridge.load_facts())
            reply = f"Retenu : « {fact} » (fait n° {n}). Liste : /faits"

        conversation_key = str(metadata.get("chat_id", "default"))
        write_conversation_turn(conversation_key, "user", message)
        write_conversation_turn(conversation_key, "assistant", reply)
        return reply

    def _run_pipeline(self, message: str, operation: CognitiveOperation, metadata: dict) -> str:
        """
        Pipeline cognitif complet.

        Chaque étape est numérotée pour faciliter le debug
        et correspondre aux logs [COGNITIVE TRACE].
        """

        # ── 1. Mémoire globale (contexte pré-intent) ────────────────────────
        # Résolution unique — global_memories est réutilisé à l'étape 4.
        # top_k est fixé ici : toutes les étapes suivantes travaillent
        # avec le même budget mémoire pour ce cycle.
        start = time.monotonic()
        # Drapeau skip_memory (bilan d'une partie, sprint 68) : aucune recherche
        # mémoire (étapes 1, 4, 4b) ; le prompt porte déjà toutes ses données.
        skip_memory = metadata.get("skip_memory")
        if skip_memory:
            global_memories = {"hits": [], "count": 0}
            document_hit = None
            log.info("memory_recall SKIPPED reason=skip_memory")
        else:
            top_k = MEMORY_TOP_K.get(operation, 4)
            global_memories = self.mempalace_bridge.retrieve_memories(message, n=top_k)

            # Fiche document portant un mot de la question (sprint 44, #146) :
            # la distance vectorielle ne la remonte pas, le filtre lexical si.
            # Injectée en tête de la section épisodique à l'étape 4b.
            document_hits = self.mempalace_bridge.find_documents(message)
            document_hit = document_hits[0] if document_hits else None
        if document_hit:
            source = re.search(r"^Source : (\S+)$", document_hit.get("text", ""), re.MULTILINE)
            log.info("document_recall source=%s", source.group(1) if source else "?")

        memory_context = MemoryContext(
            global_memories=global_memories,
            session_memories={},
        )

        # ── 1b. Historique conversationnel (wing aria_conversation) ─────────
        # Chargé avant l'intent : le namer (étape 3) lit le tour précédent.
        # Clé = chat_id Telegram (passé en metadata), "default" sinon.
        # Convention : max_history_turns compte des tours (user + assistant),
        # load_conversation_history compte des messages → n = tours × 2.
        # C'est le router qui lit, jamais l'agent (règle inviolable 3).
        conversation_key = str(metadata.get("chat_id", "default"))
        # Drapeau skip_history (analyse de partie, sprint 29) : les réponses
        # passées servaient de moule au LLM. L'échange reste écrit en fin de
        # pipeline pour les questions de suivi.
        if metadata.get("skip_history"):
            conversation_history = []
            log.info("conversation_history SKIPPED reason=skip_history")
        else:
            conversation_history = _trim_history(
                self.mempalace_bridge.load_conversation_history(
                    conversation_key, n=config.max_history_turns * 2,
                )
            )
            log.info(
                "conversation_history loaded key=%s messages=%d chars=%d",
                conversation_key, len(conversation_history),
                sum(len(t.get("content", "")) for t in conversation_history),
            )

        # ── 2-3. Drapeau skip_intent (photo interrogative, #51) ─────────────
        # Le message enrichi d'une photo ne doit ni résoudre, ni créer, ni
        # modifier un intent : sinon la description vision devient un
        # « projet » présenté à l'agent. Le reste du pipeline est inchangé.
        if metadata.get("skip_intent"):
            log.info("intent SKIPPED reason=skip_intent")
            recall_decision = None
            intent = None
        elif metadata.get("forced_intent_name"):
            # ── 2-3 bis. Nom d'intent imposé (analyse de partie, audit 05) ──
            # Le namer répondait « aucun » sur un PGN enrichi → échange non
            # écrit en épisodique (bug 1). Le router appelant impose le nom :
            # ni resolve (pour ne pas rattacher la partie à un autre projet),
            # ni namer. apply en CREATE retrouve l'intent du même nom, sinon le crée.
            forced_name = metadata["forced_intent_name"]
            log.info("intent FORCED name=%s", forced_name)
            recall_decision = RecallDecision(action="create")
            intent = self.intent_engine.apply(
                decision=recall_decision,
                message=message,
                intent_name=forced_name,
            )
        else:
            # ── 2. Intent recall ────────────────────────────────────────────
            active_intents = self.intent_engine.list_attention_active()

            recall_decision, _ = self.intent_engine.resolve(
                message,
                active_intents,
                memory_context=memory_context.global_memories,
            )

            # ── 3. Intent mutation ──────────────────────────────────────────
            # Le namer (appel LLM coûteux) n'est sollicité qu'en create/split.
            # Il reçoit le contexte (tour user précédent + intents actifs) et
            # peut répondre un nom existant (→ rattachement dans apply), un
            # nouveau nom, ou « aucun » → pas d'intent pour ce message (#59).
            intent_name = None
            skip_apply = False
            if recall_decision.action in ("create", "split"):
                user_turns = [t["content"] for t in conversation_history if t.get("role") == "user"]
                previous_message = user_turns[-1] if user_turns else None
                intent_name = extract_intent_name(
                    message,
                    self.llm_router,
                    previous_message=previous_message,
                    active_intent_names=[i.name for i in active_intents],
                )
                skip_apply = intent_name is None

            if skip_apply:
                log.info("intent SKIPPED reason=namer_aucun")
                intent = None
            else:
                intent = self.intent_engine.apply(
                    decision=recall_decision,
                    message=message,
                    intent_name=intent_name,
                )

        # ── 4. Mémoire de session (contexte post-intent) ────────────────────
        # retrieve_by_intent cible les souvenirs liés à l'intent résolu —
        # plus précis que la mémoire globale pour ancrer la réponse.
        # global_memories est réutilisé depuis l'étape 1 : inutile de
        # rappeler retrieve_memories avec les mêmes paramètres.
        session_memories = (
            self.mempalace_bridge.retrieve_by_intent(query=message, intent_id=intent.id)
            if intent and not skip_memory
            else {"hits": [], "count": 0}
        )

        memory_context = MemoryContext(
            global_memories=global_memories,   # déjà résolu à l'étape 1
            session_memories=session_memories,
        )

        # ── 4b. Context builder (sémantique + intents + budget tokens) ─────────
        # skip_memory : bloc réduit aux règles et consignes ci-dessous.
        context_block = "" if skip_memory else build_context_block(
            query=message,
            bridge=self.mempalace_bridge,
            active_intents=self.intent_engine.list_attention_active(),
            session_memories=session_memories,
            global_memories=global_memories,
            document_hit=document_hit,
        )
        # Règles d'honnêteté + consignes durables (sprint 56) + faits retenus
        # (sprint 77), en tête du contexte.
        consignes = self.mempalace_bridge.load_consignes()
        head = _rules_block(consignes, self.mempalace_bridge.load_facts())
        # Vraies fiches de parties sur une question d'échecs (sprint 56, constat 3) :
        # la recherche vectorielle n'en remontait que quelques-unes. Pas sur le
        # bilan d'une partie analysée (skip_history) : il a déjà ses données.
        if not metadata.get("skip_history"):
            games = self.mempalace_bridge.load_chess_games()
            if games and mentions_chess_games(message, [g.get("opponent") for g in games]):
                n = requested_games_count(message)
                head += "\n\n" + games_context_section(games, n)
                # Statistiques sur toutes les fiches (sprint 57, #209).
                head += "\n\n" + games_stats_section(games)
                log.info("chess_games_context n=%d total=%d",
                         len(games) if n is None else min(n, len(games)), len(games))
        context_block = head + "\n\n" + context_block

        # ── 5. Construction du contexte agent ───────────────────────────────
        trace = CognitiveTrace()

        ctx = AgentContext(
            message=message,
            intent=intent,
            memories=memory_context.global_memories,
            session_memory=memory_context.session_memories,
            trace=trace,
            extra={
                "context_block": context_block,
                "conversation_history": conversation_history,
                "memory_context": memory_context,
                "recall": recall_decision,
                "active_intents": self.intent_engine.list_active(),
                "cognitive_operation": operation,
                **metadata,
            },
        )

        # ── 6. Pipeline agents ───────────────────────────────────────────────
        prepared = time.monotonic()
        ctx = self.controller.run(ctx, self.llm_router)
        log.info("pipeline_timing preparation=%.1fs controller=%.1fs",
                 prepared - start, time.monotonic() - prepared)

        # ── 7. Résolution du résultat ────────────────────────────────────────
        # Priorité : résultat direct du pipeline agents, puis dernier état
        # de l'intent, puis fallback de debug explicite (jamais silencieux).
        if ctx.result:
            result = ctx.result
        elif ctx.intent and hasattr(ctx.intent, "last_state"):
            result = ctx.intent.last_state
        else:
            result = f"[NO RESULT] intent={ctx.intent.id if ctx.intent else None}"

        # ── 8. Persistence intent ────────────────────────────────────────────
        if intent:
            intent.activate()
            self.intent_engine.save(intent)

        # ── 9. Decay ────────────────────────────────────────────────────────
        self.intent_engine.decay_if_needed()

        # ── 10. Écriture MemPalace ───────────────────────────────────────────
        # Écriture après résolution complète — jamais sur un état intermédiaire.
        # Non bloquant : une erreur mémoire ne doit pas tuer la réponse.
        # Sans intent résolu, l'échange va quand même en épisodique, dans une
        # room dédiée, pour rester retrouvable par le sens (sprint 77).
        room = intent.id if intent else NO_INTENT_ROOM
        intent_name = intent.name if intent else None
        try:
            write_interaction(
                text=f"USER:\n{message}\n\nARIA:\n{result}",
                intent_id=room,
                intent_name=intent_name,
                source="llm_execution_router",
            )
            log.info(
                "memory_write OK wing=aria_episodic room=%s intent_name=%s",
                room, intent_name,
            )
        except Exception:
            log.exception(
                "memory_write ERROR room=%s intent_name=%s",
                room, intent_name,
            )

        # Historique conversationnel : écrit même sans intent résolu
        # (amendement Nico 2026-10-15). Même politique non bloquante.
        try:
            write_conversation_turn(conversation_key, "user", message)
            write_conversation_turn(conversation_key, "assistant", result)
            log.info("conversation_write OK key=%s", conversation_key)
        except Exception:
            log.exception("conversation_write ERROR key=%s", conversation_key)

        log.info("pipeline done → %d chars", len(result))
        for step in ctx.trace.as_dict():
            log.debug("trace: %s", step)

        return result