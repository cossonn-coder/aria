# aria/core/kernel.py
#
# Orchestrateur central d'ARIA. Responsabilité unique : séquencer le pipeline.
#
# Le kernel ne décide rien, n'exécute rien, ne stocke rien.
# Il reçoit un Event, obtient une décision du CognitiveEngine,
# et délègue l'exécution à l'ExecutionDispatcher.
#
# Pattern constructeur :
#   AriaKernel()                              → auto-wire complet (production)
#   AriaKernel(cognitive_engine=FakeEngine()) → injection partielle (tests)
#
# Flux :
#   Event → CognitiveEngine.classify() → CognitiveResult
#         → ExecutionDispatcher.dispatch() → ExecutionResult
#         → normalisation → str (réponse Telegram)

import asyncio

from config import config
from logger import get_logger

from core.event import Event
from cognition.cognitive_engine import CognitiveEngine, CognitiveResult
from cognition.cognitive_context import CognitiveOperation

from memory.mempalace_bridge import MempalaceBridge
from memory.mempalace_store import search as mempalace_search
from memory.mempalace_store import get_by_metadata as mempalace_get_by_metadata

from embedding.embedder import Embedder
from intent.intent_engine import IntentEngine
from llm.llm_router import LLMRouter
from llm.image_router import ImageRouter as InternalImageRouter

from execution.operation import ExecutionOperation
from execution.execution_dispatcher import ExecutionDispatcher
from execution.routing_table import RoutingTable
from execution.router_registry import RouterRegistry
from execution.routers.image_router import ImageExecutionRouter
from execution.routers.llm_router import LLMExecutionRouter
from execution.routers.web_router import WebExecutionRouter
from execution.routers.chess_router import ChessExecutionRouter

log = get_logger(__name__)


# ── Table de routing opération → nom de router ──────────────────────────────
#
# Ajouter une capacité = ajouter 1 ligne + 1 router. Le kernel ne change pas.
# Note : INGESTION est intentionnellement absent — voir sprint 3.0.
# Le classifier ne l'émet plus automatiquement (branche len>150 supprimée).

_ROUTING_TABLE = RoutingTable({
    CognitiveOperation.IMAGE_GENERATION.value : "image_router",
    CognitiveOperation.IMAGE_INPUT.value       : "image_router",
    CognitiveOperation.FACT_RECALL.value       : "llm_router",
    CognitiveOperation.MEMORY_QUERY.value      : "llm_router",
    CognitiveOperation.PLANNING.value          : "llm_router",
    CognitiveOperation.REASONING.value         : "llm_router",
    CognitiveOperation.META_MEMORY.value       : "llm_router",
    CognitiveOperation.PROFILE_QUERY.value     : "llm_router",
    CognitiveOperation.CONFIRMATION.value      : "llm_router",
    CognitiveOperation.UNKNOWN.value           : "llm_router",
    CognitiveOperation.WEB_SEARCH.value        : "web_router",
    CognitiveOperation.URL_READ.value          : "web_router",
    CognitiveOperation.FILE_READ.value         : "web_router",
    CognitiveOperation.DOC_REREAD.value        : "web_router",
    CognitiveOperation.WEB_RESEARCH.value      : "web_router",
    CognitiveOperation.CHESS_ANALYSIS.value    : "chess_router",
    CognitiveOperation.CHESS_BOARD_MOVE.value  : "image_router",
    CognitiveOperation.CHESS_FOLLOWUP.value    : "chess_router",
    CognitiveOperation.FACT_STORE.value        : "llm_router",
})


def _build_dispatcher(llm_router: LLMRouter, intent_engine: IntentEngine, mempalace_bridge: MempalaceBridge) -> ExecutionDispatcher:
    """
    Construit et câble le registre de routers d'exécution.

    Séparé en fonction pour rester testable :
    un test peut appeler _build_dispatcher avec des fakes.
    """
    registry = RouterRegistry()

     # Router LLM construit EN PREMIER — injecté dans image_router
    llm_execution_router = LLMExecutionRouter(
        llm_router=llm_router,
        intent_engine=intent_engine,
        mempalace_bridge=mempalace_bridge,
    )

    # Router image : analyse (IMAGE_INPUT) et génération (IMAGE_GENERATION)
    # llm_execution_router injecté pour le mode vision enrichi (caption interrogative)
    registry.register("image_router", ImageExecutionRouter(
        internal_router=InternalImageRouter(),
        intent_engine=intent_engine,
        mempalace_bridge=mempalace_bridge,
        llm_execution_router=llm_execution_router,
    ))

    # Router LLM : pipeline cognitif complet (mémoire + intents + agents)
    registry.register("llm_router", llm_execution_router)

    # Router web : recherche (WEB_SEARCH), réponse déléguée au pipeline texte
    registry.register("web_router", WebExecutionRouter(
        llm_router=llm_router,
        mempalace_bridge=mempalace_bridge,
        llm_execution_router=llm_execution_router,
    ))

    # Router échecs : analyse Stockfish d'un PGN, explication déléguée au pipeline texte
    registry.register("chess_router", ChessExecutionRouter(
        llm_execution_router=llm_execution_router,
        mempalace_bridge=mempalace_bridge,
    ))

    return ExecutionDispatcher(
        registry=registry._routers,
        routing_table=_ROUTING_TABLE,
    )


class AriaKernel:
    """
    Orchestrateur pur.

    Ne contient aucune logique métier.
    Toute décision vit dans CognitiveEngine.
    Toute exécution vit dans les routers.
    """

    def __init__(
        self,
        cognitive_engine: CognitiveEngine | None = None,
        execution_dispatcher: ExecutionDispatcher | None = None,
    ):
        llm_router = LLMRouter()
        embedder = Embedder(config.EMBEDDING_MODEL)
        intent_engine = IntentEngine(embedder)
        # get_by_metadata est requis par load_conversation_history
        # (historique conversationnel lu par LLMExecutionRouter).
        mempalace_bridge = MempalaceBridge(
            store=mempalace_search,
            get_by_metadata=mempalace_get_by_metadata,
        )

        self.cognitive_engine = cognitive_engine or CognitiveEngine(
            llm_router=llm_router,
            bridge=mempalace_bridge,
        )
        self.execution_dispatcher = execution_dispatcher or _build_dispatcher(
            llm_router=llm_router,
            intent_engine=intent_engine,
            mempalace_bridge=mempalace_bridge,
        )

    async def handle_event(self, event: Event) -> str:
        """
        Point d'entrée unique pour tous les events entrants.

        1. classify  → décision cognitive
        2. short_circuit check → réponse directe si applicable
        3. build ExecutionOperation → contrat vers la couche exécution
        4. dispatch → router spécialisé
        5. normalize → str pour la couche interface (Telegram)
        """

        # classify et dispatch sont synchrones (LLM, Stockfish, chromadb…) :
        # ils tournent dans un thread pour ne pas bloquer la boucle asyncio
        # de l'interface pendant un traitement long (#103, sprint 30).

        # ── 1. Classification cognitive ──────────────────────────────────────
        cognitive_result: CognitiveResult = await asyncio.to_thread(
            self.cognitive_engine.classify, event
        )

        # ── 2. Short-circuit ────────────────────────────────────────────────
        # Utilisé quand le CognitiveEngine peut répondre sans exécution
        # (ex: réponse en cache, opération non supportée connue, etc.)
        if cognitive_result.short_circuit:
            return cognitive_result.result

        # ── 3. Construction de l'ExecutionOperation ──────────────────────────
        # On passe op_type dans le payload pour que le router puisse distinguer
        # les sous-cas (ex: IMAGE_INPUT vs IMAGE_GENERATION dans ImageExecutionRouter)
        exec_op = ExecutionOperation(
            type=cognitive_result.type,
            payload={
                "op_type": cognitive_result.type,
                "content": event.content,
                "metadata": {**event.metadata,
                             "interrogative": cognitive_result.interrogative,
                },
            },
            metadata=event.metadata,
        )

        # ── 4. Dispatch vers le router d'exécution ───────────────────────────
        exec_result = await asyncio.to_thread(self.execution_dispatcher.dispatch, exec_op)

        # ── 5. Normalisation vers str ────────────────────────────────────────
        # ExecutionDispatcher retourne toujours un dict {"status", "data"/"error"}
        return self._normalize(exec_result)

    def _normalize(self, exec_result: dict):
        """
        Traduit un ExecutionResult dict en réponse pour la couche interface.

        Retourne :
        - str               → réponse texte standard
        - dict {"type": "image", "path": ..., "caption": ...}
                            → signal à TelegramInterface d'envoyer send_photo()
        - dict {"type": "images_text", "images": [...], "text": ...}
                            → photos d'abord, puis le texte (sprint 26)

        On ne lève jamais d'exception ici.
        """
        if not isinstance(exec_result, dict):
            return str(exec_result)

        if exec_result.get("status") == "success":
            data = exec_result.get("data")

            if isinstance(data, dict):
                # Résultat texte + images (coach d'échecs) : avant le test "path"
                if data.get("images"):
                    return {
                        "type": "images_text",
                        "images": data["images"],
                        "text": data.get("text", ""),
                    }
                # Résultat image : le router retourne "path" + "caption"
                # On détecte par la présence de "path" avec extension image
                path = data.get("path", "")
                if isinstance(path, str) and path.endswith((".png", ".jpg", ".jpeg", ".webp")):
                    return {
                        "type": "image",
                        "path": path,
                        "caption": data.get("caption", ""),
                    }
                return data.get("text") or str(data)

            if isinstance(data, str):
                return data

            return str(data)

        # Erreur d'exécution — message neutre, pas de crash Telegram
        error = exec_result.get("error", "Erreur interne")
        log.error("kernel execution error: %s", error)
        return "Une erreur s'est produite, réessaie."