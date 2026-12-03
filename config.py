# aria/config.py
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass
class Config:
    # ── Telegram ──────────────────────────────────────────────────────────────
    telegram_bot_token: str = ""
    allowed_user_id: int = 0
    # Nom du bot, posé au démarrage par TelegramInterface._post_init (sprint 71) :
    # lu par le router d'échecs pour le lien vers l'échiquier.
    bot_username: str = ""

    # ── Clés API ──────────────────────────────────────────────────────────────
    gemini_api_key: str = ""
    groq_api_key: str = ""
    groq_api_key_2: str = ""
    groq_api_key_3: str = ""
    mistral_api_key: str = ""
    cerebras_api_key: str = ""
    sambanova_api_key: str = ""
    openrouter_api_key: str = ""
    anthropic_api_key: str = ""
    deepseek_api_key: str = ""
    hf_token: str = ""
    tavily_api_key: str = ""
    pollination_api_key: str = ""

    # ── Modèles texte ─────────────────────────────────────────────────────────
    groq_model: str = "qwen/qwen3.8-27b"
    deepseek_model: str = "deepseek-flash"
    deepseek_reasoning_model: str = "deepseek-v4-pro"
    cerebras_model: str = "qwen-3-235b-a22b-instruct-2507"
    gemini_model: str = "gemini-2.0-flash"
    mistral_model: str = "mistral-small-latest"
    sambanova_model: str = "Meta-Llama-3.3-70B-Instruct"
    EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

    # ── Modèles vision ────────────────────────────────────────────────────────
    groq_vision_model: str = "qwen/qwen3.8-27b"
    openrouter_vision_models: tuple = (
        "nvidia/nemotron-nano-12b-v2-vl:free",
        "baidu/qianfan-ocr-fast:free",
    )

    # ── Modèles génération image ──────────────────────────────────────────────
    hf_image_model: str = "black-forest-labs/FLUX.1-schnell"
    image_output_dir: str = ""

    # ── Mémoire MemPalace ─────────────────────────────────────────────────────
    max_memories_injected: int = 10
    memory_relevance_threshold: float = 0.55
    extract_every_n_turns: int = 5
    mempalace_path: str = ""

    # ── Agents ────────────────────────────────────────────────────────────────
    max_dialogue_questions: int = 3
    dialogue_timeout_minutes: int = 30

    # ── Fichiers d'identité ───────────────────────────────────────────────────
    soul_path: str = ""
    user_path: str = ""
    pending_path: str = ""

    # ── OpenRouter ────────────────────────────────────────────────────────────
    openrouter_models_refresh_hours: int = 24

    # ── Conversation ──────────────────────────────────────────────────────────
    max_history_turns: int = 10

    # ── Cache négatif providers LLM (sprint 5 / dette #8) ────────────────────
    # TTL après lequel un provider rate-limited (429) est ré-essayé.
    # Cf. docs/sprint5/audit_negative_cache.md.
    negative_cache_ttl_seconds: int = 300

    # ── Coach d'échecs (sprint 26) ────────────────────────────────────────────
    # Chemin absolu : /usr/games n'est pas dans le PATH du service systemd.
    stockfish_path: str = "/usr/games/stockfish"
    # Poids Maia-2 (rapid_model.pt + config.yaml), hors Nextcloud : 280 Mo (sprint 28).
    maia_models_dir: str = "/home/nico/.cache/aria-maia"
    # Port du serveur de l'échiquier ARIA (sprint 35), vérifié libre sur la VM.
    board_port: int = 5002
    # URL de l'échiquier renvoyée par /board (sprint 40).
    board_url: str = "http://192.168.1.124:5002"
    # Pseudos de Nico dans les en-têtes des PGN collés, reconnus en plus de « Nico » (sprint 46).
    chess_usernames: tuple = ("La_Bagouze", "TardoScoped", "staroflexeur", "BaguetteChaussette", "BaguetteCopter")

    def __post_init__(self):
        self.telegram_bot_token = os.getenv("ARIA_BOT_TOKEN", "")
        self.allowed_user_id = int(os.getenv("ALLOWED_USER_ID", "0"))
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        self.groq_api_key = os.getenv("GROQ_API_KEY", "")
        self.groq_api_key_2 = os.getenv("GROQ_API_KEY_2", "")
        self.groq_api_key_3 = os.getenv("GROQ_API_KEY_3", "")
        self.mistral_api_key = os.getenv("MISTRAL_API_KEY", "")
        self.cerebras_api_key = os.getenv("CEREBRAS_API_KEY", "")
        self.sambanova_api_key = os.getenv("SAMBANOVA_API_KEY", "")
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY", "")
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "")
        self.deepseek_api_key = os.getenv("DEEPSEEK_API_KEY", "")
        self.tavily_api_key = os.getenv("TAVILY_API_KEY", "")
        # Nom sans S : c'est celui du .env de Nico.
        self.pollination_api_key = os.getenv("POLLINATION_API_KEY", "")
        self.board_url = os.getenv("BOARD_URL", self.board_url)
        self.mempalace_path = "/home/nico/.mempalace/palace"
        self.soul_path = str(BASE_DIR / "soul.md")
        self.user_path = str(BASE_DIR / "user.md")
        self.pending_path = str(BASE_DIR / "pending_memories.json")
        self.image_output_dir = str(BASE_DIR / "generated_images")
        self.image_receive_dir = str(BASE_DIR / "received_images")
        # Documents reçus sur Telegram (sprint 42).
        self.file_receive_dir = str(BASE_DIR / "received_files")
        self.hf_token = os.getenv("HF_TOKEN", "")
        if self.hf_token:
            os.environ["HF_TOKEN"] = self.hf_token
            os.environ["HUGGINGFACE_HUB_TOKEN"] = self.hf_token


config = Config()