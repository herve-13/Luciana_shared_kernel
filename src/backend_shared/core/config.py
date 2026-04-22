"""
Configuration partagee de la ChatFriends Platform.
Toutes les valeurs sont pilotables via le fichier `.env`.
"""

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel

from backend_shared.core.branding import RUNTIME_API_HOST, RETRIEVAL_SERVICE_HOST


def _resolve_workspace_root() -> Path:
    current = Path(__file__).resolve()
    for candidate in [current, *current.parents]:
        if (candidate / "WORKFLOW.md").exists():
            return candidate
    return current.parents[6]


_workspace_root = _resolve_workspace_root()
_backend_root = _workspace_root / "chatfriends_runtime_api"
_office_root = _workspace_root / "chatfriends_backoffice_api"

# Charge d'abord le .env du backoffice si present, puis complete avec le runtime.
load_dotenv(dotenv_path=_office_root / ".env", override=True)
load_dotenv(dotenv_path=_backend_root / ".env", override=False)


def _parse_bool(value: str, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv(value: str, default: list[str]) -> list[str]:
    if not value:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseModel):
    """Configuration du backend."""

    # RÃ©seau API
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", 8010))

    # Serveur Uvicorn
    uvicorn_reload: bool = _parse_bool(os.getenv("UVICORN_RELOAD"), True)
    uvicorn_workers: int = int(os.getenv("UVICORN_WORKERS", 1))
    log_level: str = os.getenv("LOG_LEVEL", "info")

    # CORS
    cors_allow_origins: list[str] = _parse_csv(os.getenv("CORS_ALLOW_ORIGINS", ""), ["*"])
    cors_allow_credentials: bool = _parse_bool(os.getenv("CORS_ALLOW_CREDENTIALS"), True)
    cors_allow_methods: list[str] = _parse_csv(os.getenv("CORS_ALLOW_METHODS", ""), ["*"])
    cors_allow_headers: list[str] = _parse_csv(os.getenv("CORS_ALLOW_HEADERS", ""), ["*"])

    # LLM web-only
    default_model: str = os.getenv("DEFAULT_MODEL", "gpt-5-nano")
    llm_request_timeout: float = float(os.getenv("LLM_REQUEST_TIMEOUT", 120.0))
    llm_health_timeout: float = float(os.getenv("LLM_HEALTH_TIMEOUT", 5.0))

    # Embeddings (used for anti-persona filter and any future embedding ops)
    # Defaults match retrieval service defaults.
    rag_embed_host: str = os.getenv("RAG_EMBED_HOST", "")
    rag_embed_port: int = int(os.getenv("RAG_EMBED_PORT", "0") or 0)
    rag_embed_model: str = os.getenv("RAG_EMBED_MODEL", "nomic-embed-text")

    anti_persona_similarity_threshold: float = float(
        os.getenv("ANTI_PERSONA_SIM_THRESHOLD", "0.80")
    )
    anti_persona_enabled: bool = _parse_bool(
        os.getenv("ANTI_PERSONA_ENABLED"), True
    )
    anti_persona_strip_accents: bool = _parse_bool(
        os.getenv("ANTI_PERSONA_STRIP_ACCENTS"), False
    )
    anti_persona_calibration_enabled: bool = _parse_bool(
        os.getenv("ANTI_PERSONA_CALIBRATION_ENABLED"), False
    )
    anti_persona_calibration_turns: int = int(
        os.getenv("ANTI_PERSONA_CALIBRATION_TURNS", "100")
    )

    # Durable memory decision (deterministic gate before AntiPersonaFilter)
    durable_memory_audit_enabled: bool = _parse_bool(
        os.getenv("DURABLE_MEMORY_AUDIT_ENABLED"), False
    )
    durable_memory_audit_turns: int = int(os.getenv("DURABLE_MEMORY_AUDIT_TURNS", "200"))
    memory_ingestion_enabled: bool = _parse_bool(
        os.getenv("MEMORY_INGESTION_ENABLED"), True
    )
    memory_ingestion_audit_only: bool = _parse_bool(
        os.getenv("MEMORY_INGESTION_AUDIT_ONLY"), False
    )
    # Strict memory mode: conservative ingestion (backend-enforced).
    strict_memory_mode: bool = _parse_bool(os.getenv("STRICT_MEMORY_MODE"), True)
    # Durable memory SQL (MariaDB).
    memory_db_host: str = os.getenv("MEMORY_DB_HOST", "127.0.0.1")
    memory_db_port: int = int(os.getenv("MEMORY_DB_PORT", "3306"))
    memory_db_name: str = os.getenv("MEMORY_DB_NAME", "chatfriends_retrieval")
    memory_db_user: str = os.getenv("MEMORY_DB_USER", "rag")
    memory_db_password: str = os.getenv("MEMORY_DB_PASSWORD", "")
    memory_db_connect_timeout: int = int(os.getenv("MEMORY_DB_CONNECT_TIMEOUT", "5"))
    memory_db_ensure_schema_on_startup: bool = _parse_bool(
        os.getenv("MEMORY_DB_ENSURE_SCHEMA_ON_STARTUP"), False
    )
    gifts_db_ensure_schema_on_startup: bool = _parse_bool(
        os.getenv("GIFTS_DB_ENSURE_SCHEMA_ON_STARTUP"), True
    )
    gifts_initial_credit: int = int(os.getenv("GIFTS_INITIAL_CREDIT", "1000"))
    auth_token_secret: str = os.getenv("AUTH_TOKEN_SECRET", "change-me-in-prod")
    auth_token_ttl_seconds: int = int(os.getenv("AUTH_TOKEN_TTL_SECONDS", "2592000"))
    backoffice_auth_token_secret: str = os.getenv("BACKOFFICE_AUTH_TOKEN_SECRET", "change-me-in-prod-office")
    backoffice_token_issuer: str = os.getenv("BACKOFFICE_TOKEN_ISSUER", "chatfriends-backoffice")
    backoffice_token_audience: str = os.getenv("BACKOFFICE_TOKEN_AUDIENCE", "chatfriends-backoffice")
    backoffice_runtime_service_token: str = os.getenv("BACKOFFICE_RUNTIME_SERVICE_TOKEN", "change-me-runtime-service")
    admin_user_id: str = os.getenv("ADMIN_USER_ID", "herve")
    default_tenant_id: str = os.getenv("DEFAULT_TENANT_ID", "herve")
    default_tenant_label: str = os.getenv("DEFAULT_TENANT_LABEL", "Client Hervé")
    default_assistant_id: str = os.getenv(
        "DEFAULT_ASSISTANT_ID",
        os.getenv("DEFAULT_ASSISTANT_ID", "default"),
    )
    asset_signing_secret: str = os.getenv(
        "ASSET_SIGNING_SECRET",
        os.getenv("AUTH_TOKEN_SECRET", "change-me-in-prod"),
    )
    asset_signed_url_ttl_seconds: int = int(os.getenv("ASSET_SIGNED_URL_TTL_SECONDS", "600"))
    asset_signed_url_bucket_seconds: int = int(os.getenv("ASSET_SIGNED_URL_BUCKET_SECONDS", "300"))
    asset_response_cache_seconds: int = int(os.getenv("ASSET_RESPONSE_CACHE_SECONDS", "300"))

    # Retrieval service
    retrieval_service_host: str = os.getenv(
        "RETRIEVAL_SERVICE_HOST",
        os.getenv("RAG_LUCIANA_HOST", "127.0.0.1"),
    )
    retrieval_service_port: int = int(
        os.getenv("RETRIEVAL_SERVICE_PORT", os.getenv("RAG_LUCIANA_PORT", "8000"))
    )
    retrieval_service_admin_key: Optional[str] = os.getenv(
        "RETRIEVAL_SERVICE_ADMIN_KEY",
        os.getenv("RAG_LUCIANA_ADMIN_KEY"),
    )
    runtime_api_host_header: str = os.getenv("RUNTIME_API_HOST_HEADER", RUNTIME_API_HOST)
    retrieval_host_header: str = os.getenv("RETRIEVAL_HOST_HEADER", RETRIEVAL_SERVICE_HOST)

    # MCP Hub
    mcp_hub_host: str = os.getenv("MCP_HUB_HOST", "127.0.0.1")
    mcp_hub_port: int = int(os.getenv("MCP_HUB_PORT", 8004))
    mcp_list_tools_timeout: float = float(os.getenv("MCP_LIST_TOOLS_TIMEOUT", 10.0))
    mcp_call_tool_timeout: float = float(os.getenv("MCP_CALL_TOOL_TIMEOUT", 30.0))

    # OpenAI / Mistral
    openai_api_key: Optional[str] = os.getenv("OPENAI_API_KEY")
    openai_query_prep_model: str = os.getenv("OPENAI_QUERY_PREP_MODEL", "gpt-5-nano")
    openai_final_response_model: str = os.getenv("OPENAI_FINAL_RESPONSE_MODEL", "gpt-4o-mini")
    anthropic_api_key: Optional[str] = os.getenv("ANTHROPIC_API_KEY")
    mistral_api_key: Optional[str] = os.getenv("MISTRAL_API_KEY")
    mistral_tts_model: str = os.getenv(
        "MISTRAL_TTS_MODEL",
        os.getenv("BACKEND_TTS_MODEL", "voxtral-mini-tts-2603"),
    )
    mistral_tts_voice_id: str = os.getenv(
        "MISTRAL_TTS_VOICE_ID",
        os.getenv("BACKEND_TTS_VOICE_ID", "fr_marie_neutral"),
    )
    mistral_tts_output_format: str = (
        os.getenv("MISTRAL_TTS_OUTPUT_FORMAT", "mp3").strip().lower() or "mp3"
    )
    mistral_tts_timeout_ms: int = int(
        float(os.getenv("MISTRAL_TTS_TIMEOUT", os.getenv("BACKEND_TTS_TIMEOUT", "60.0"))) * 1000.0
    )

    # Backend TTS
    backend_tts_host: str = os.getenv("BACKEND_TTS_HOST", "127.0.0.1")
    backend_tts_port: int = int(os.getenv("BACKEND_TTS_PORT", "8003"))
    backend_tts_timeout: float = float(os.getenv("BACKEND_TTS_TIMEOUT", "60.0"))
    backend_tts_engine: str = os.getenv("BACKEND_TTS_ENGINE", "mistral")
    backend_tts_model: str = os.getenv("BACKEND_TTS_MODEL", "voxtral-mini-tts-2603")
    backend_tts_voice_id: str = os.getenv("BACKEND_TTS_VOICE_ID", "fr_marie_neutral")

    continuity_enabled: bool = _parse_bool(os.getenv("CONTINUITY_ENABLED"), True)
    continuity_min_confidence: float = float(os.getenv("CONTINUITY_MIN_CONFIDENCE", 0.70))
    simple_memory_enabled: bool = _parse_bool(os.getenv("SIMPLE_MEMORY_ENABLED"), True)
    simple_memory_selection_max: int = int(os.getenv("SIMPLE_MEMORY_SELECTION_MAX", "6"))
    simple_memory_top_k: int = int(os.getenv("SIMPLE_MEMORY_TOP_K", "8"))
    simple_memory_archive_ensure_schema_on_startup: bool = _parse_bool(
        os.getenv("SIMPLE_MEMORY_ARCHIVE_ENSURE_SCHEMA_ON_STARTUP"),
        True,
    )

    # Fallbacks DEV pour la route /chat/prompt
    default_user_id: str = os.getenv("DEFAULT_USER_ID", "herve")
    DEFAULT_ASSISTANT_ID: str = os.getenv("DEFAULT_ASSISTANT_ID", "default")
    default_session_id: str = os.getenv("DEFAULT_SESSION_ID", "chatfriends_default")

    # ParamÃ¨tres pipeline
    chat_recent_exchanges: int = int(os.getenv("CHAT_RECENT_EXCHANGES", 5))
    rag_similarity_top_k: int = int(os.getenv("RAG_SIMILARITY_TOP_K", 4))
    rag_min_score: float = float(os.getenv("RAG_MIN_SCORE", 0.7))
    # Optional strict private retrieval filtering by kind (empty means all kinds).
    rag_private_kinds: list[str] = _parse_csv(os.getenv("RAG_PRIVATE_KINDS", ""), [])
    rag_private_include_conversation_turn: bool = _parse_bool(
        os.getenv("RAG_PRIVATE_INCLUDE_CONVERSATION_TURN"),
        False,
    )
    rag_semantic_dedup_enabled: bool = _parse_bool(
        os.getenv("RAG_SEMANTIC_DEDUP_ENABLED"),
        True,
    )
    # Retrieval control
    rag_chat_min_strict: float = float(os.getenv("RAG_CHAT_MIN_STRICT", 0.60))
    rag_chat_delta: float = float(os.getenv("RAG_CHAT_DELTA", 0.08))
    # Recall questions (deterministic override; more permissive to prevent disabling RAG on recall).
    rag_recall_min_strict: float = float(os.getenv("RAG_RECALL_MIN_STRICT", 0.60))
    rag_recall_delta: float = float(os.getenv("RAG_RECALL_DELTA", 0.08))
    rag_chat_max_tokens: int = int(os.getenv("RAG_CHAT_MAX_TOKENS", 600))
    rag_recall_max_tokens: int = int(os.getenv("RAG_RECALL_MAX_TOKENS", 500))
    chat_history_window: int = int(os.getenv("CHAT_HISTORY_WINDOW", 20))
    context_user_history_max_chars: int = int(os.getenv("CONTEXT_USER_HISTORY_MAX_CHARS", 1200))
    emotional_history_max_turns: int = int(os.getenv("EMOTIONAL_HISTORY_MAX_TURNS", 10))
    emotional_history_max_chars: int = int(os.getenv("EMOTIONAL_HISTORY_MAX_CHARS", 3500))

    # Chemins donnÃ©es (configurables via .env)
    # - chemins absolus acceptÃ©s
    # - chemins relatifs rÃ©solus depuis la racine BACKEND_LUCIANA
    _project_root: Path = _backend_root
    _data_dir_env: str = os.getenv("DATA_DIR", "data")
    _ai_profiles_dir_env: str = os.getenv("AI_PROFILES_DIR", "")
    _users_dir_env: str = os.getenv("USERS_DIR", "")
    _platform_dir_env: str = os.getenv("PLATFORM_DIR", "")
    _tenants_dir_env: str = os.getenv("TENANTS_DIR", "")

    data_dir: Path = (
        Path(_data_dir_env)
        if Path(_data_dir_env).is_absolute()
        else (_project_root / _data_dir_env)
    )
    # Import root only. Active runtime profiles live under `tenants/...`.
    ai_profiles_dir: Path = (
        Path(_ai_profiles_dir_env)
        if _ai_profiles_dir_env and Path(_ai_profiles_dir_env).is_absolute()
        else (
            (_project_root / _ai_profiles_dir_env)
            if _ai_profiles_dir_env
            else (data_dir / "ai_profiles")
        )
    )
    # Import root only. Active runtime user profiles live under `clients/...`.
    users_dir: Path = (
        Path(_users_dir_env)
        if _users_dir_env and Path(_users_dir_env).is_absolute()
        else (
            (_project_root / _users_dir_env)
            if _users_dir_env
            else (data_dir / "users")
        )
    )
    platform_dir: Path = (
        Path(_platform_dir_env)
        if _platform_dir_env and Path(_platform_dir_env).is_absolute()
        else (
            (_project_root / _platform_dir_env)
            if _platform_dir_env
            else (data_dir / "platform")
        )
    )
    tenants_dir: Path = (
        Path(_tenants_dir_env)
        if _tenants_dir_env and Path(_tenants_dir_env).is_absolute()
        else (
            (_project_root / _tenants_dir_env)
            if _tenants_dir_env
            else (data_dir / "clients")
        )
    )

    @property
    def ollama_url(self) -> str:
        return f"http://{self.ollama_host}:{self.ollama_port}"

    @property
    def rag_embed_url(self) -> str:
        # If not explicitly configured, reuse the LLM Ollama endpoint.
        host = self.rag_embed_host or self.ollama_host
        port = self.rag_embed_port or self.ollama_port
        return f"http://{host}:{port}"

    @property
    def retrieval_service_url(self) -> str:
        return f"http://{self.retrieval_service_host}:{self.retrieval_service_port}"

    @property
    def backend_tts_url(self) -> str:
        return f"http://{self.backend_tts_host}:{self.backend_tts_port}"

    @property
    def mcp_hub_url(self) -> str:
        return f"http://{self.mcp_hub_host}:{self.mcp_hub_port}/sse"

settings = Settings()

