"""Configuration and environment helpers for NEXUS."""

from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent

# Load .env from repo root or backend directory if present
load_dotenv(ROOT_DIR / ".env")
load_dotenv(BACKEND_DIR / ".env")

DEFAULT_OPENROUTER_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def detect_ollama_model(
    base_url: str,
    preferred_model: str | None = None,
    timeout: float = 1.5,
) -> str | None:
    """Query Ollama /api/tags and return an available model name, or None if unreachable."""
    clean_url = (base_url or "").strip().rstrip("/")
    if not clean_url or clean_url.lower() == "disabled":
        return None
    try:
        resp = httpx.get(f"{clean_url}/api/tags", timeout=timeout)
        resp.raise_for_status()
        models = resp.json().get("models") or []
        names = [
            str(m.get("name") or m.get("model") or "")
            for m in models
            if m.get("name") or m.get("model")
        ]
        if not names:
            return None
        if preferred_model:
            if preferred_model in names:
                return preferred_model
            for name in names:
                if name.startswith(preferred_model):
                    return name
        if "qwen3:4b-instruct" in names:
            return "qwen3:4b-instruct"
        return names[0]
    except Exception:
        return None


@dataclass(frozen=True)
class Settings:
    """Application settings derived from environment variables."""

    db_path: str
    database_url: str | None
    openrouter_api_key: str | None
    openrouter_base_url: str
    openrouter_model: str
    openai_api_key: str | None
    gemini_api_key: str | None
    anthropic_api_key: str | None
    ollama_base_url: str
    ollama_model: str | None
    ollama_available: bool
    llm_provider: str | None
    llm_model: str | None
    cors_origins: list[str]
    request_timeout: float
    auth_secret: str
    github_token: str | None = None
    gnews_api_key: str | None = None

    @property
    def gnews_configured(self) -> bool:
        return bool(self.gnews_api_key)

    @property
    def active_provider(self) -> str | None:
        if self.llm_provider:
            p = self.llm_provider.strip().lower()
            if p == "openrouter":
                if self.openrouter_api_key:
                    return "openrouter"
                if self.ollama_available:
                    return "ollama"
            if p == "openai" and self.openai_api_key:
                return "openai"
            if p in ("gemini", "google") and self.gemini_api_key:
                return "gemini"
            if p == "anthropic" and self.anthropic_api_key:
                return "anthropic"
            if p == "ollama" and (self.ollama_available or self.ollama_model):
                return "ollama"
        if self.openrouter_api_key:
            return "openrouter"
        if self.openai_api_key:
            return "openai"
        if self.gemini_api_key:
            return "gemini"
        if self.anthropic_api_key:
            return "anthropic"
        if self.ollama_available:
            return "ollama"
        return None

    @property
    def active_model(self) -> str | None:
        provider = self.active_provider
        if not provider:
            return None
        if self.llm_model:
            return self.llm_model
        if provider == "openrouter":
            return self.openrouter_model
        if provider == "ollama":
            return self.ollama_model or "qwen3:4b-instruct"
        if provider == "openai":
            return "gpt-4o-mini"
        if provider == "gemini":
            return "gemini-2.5-flash"
        if provider == "anthropic":
            return "claude-3-5-haiku-latest"
        return None

    @property
    def storage_backend(self) -> str:
        return "supabase-postgres" if self.database_url else "sqlite"

    @property
    def llm_configured(self) -> bool:
        return self.active_provider is not None


def get_settings() -> Settings:
    """Read current settings from environment."""
    is_vercel = bool(os.getenv("VERCEL"))
    is_encore_runtime = bool(os.getenv("ENCORE_LISTEN_ADDR") or os.getenv("ENCORE_RUNTIME_ADDR"))
    is_readonly_dir = not os.access(BACKEND_DIR, os.W_OK)
    default_db = "/tmp/pagent.db" if (is_vercel or is_encore_runtime or is_readonly_dir) else str(BACKEND_DIR / "pagent.db")
    db_path = os.getenv("PAGENT_DB_PATH") or os.getenv("NEXUS_DB_PATH") or os.getenv("DB_PATH") or default_db
    database_url = os.getenv("DATABASE_URL") or os.getenv("SUPABASE_DB_URL") or None
    cors_env = os.getenv("CORS_ORIGINS", "")
    origins = [o.strip() for o in cors_env.split(",") if o.strip()] if cors_env else [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    openrouter_key = os.getenv("OPENROUTER_API_KEY") or None
    openrouter_base_url = os.getenv("OPENROUTER_BASE_URL") or DEFAULT_OPENROUTER_BASE_URL
    openrouter_model = os.getenv("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL

    openai_key = os.getenv("OPENAI_API_KEY") or None
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None
    anthropic_key = os.getenv("ANTHROPIC_API_KEY") or None
    llm_provider = os.getenv("LLM_PROVIDER") or None
    llm_model = os.getenv("LLM_MODEL") or None

    ollama_base_url = os.getenv("OLLAMA_BASE_URL") or "http://127.0.0.1:11434"
    env_ollama_model = os.getenv("OLLAMA_MODEL") or None

    has_other_cloud_key = bool(openai_key or gemini_key or anthropic_key)
    should_probe_ollama = (
        not is_vercel
        and not is_encore_runtime
        and (llm_provider or "").strip().lower() in ("ollama", "openrouter", "")
        and (not has_other_cloud_key or bool(openrouter_key))
    )
    detected_model = (
        detect_ollama_model(ollama_base_url, preferred_model=env_ollama_model)
        if should_probe_ollama
        else None
    )
    ollama_available = detected_model is not None
    effective_ollama_model = env_ollama_model or detected_model

    return Settings(
        db_path=db_path,
        database_url=database_url,
        openrouter_api_key=openrouter_key,
        openrouter_base_url=openrouter_base_url,
        openrouter_model=openrouter_model,
        openai_api_key=openai_key,
        gemini_api_key=gemini_key,
        anthropic_api_key=anthropic_key,
        ollama_base_url=ollama_base_url,
        ollama_model=effective_ollama_model,
        ollama_available=ollama_available,
        llm_provider=llm_provider,
        llm_model=llm_model,
        cors_origins=origins,
        request_timeout=float(os.getenv("NEXUS_HTTP_TIMEOUT", "30.0")),
        auth_secret=os.getenv("PAGENT_AUTH_SECRET") or "",
        github_token=os.getenv("GITHUB_TOKEN") or None,
        gnews_api_key=os.getenv("GNEWS_API_KEY") or None,
    )


def resolve_user_settings(conn: Any, user_id: int) -> Settings:
    """Merge server settings with a user's decrypted BYOK keys and preferences."""
    from app import db

    base = get_settings()
    ukeys = db.get_decrypted_user_keys(conn, user_id)
    pref_provider = ukeys["preferred_provider"]
    llm_provider = base.llm_provider if pref_provider == "auto" else pref_provider
    llm_model = ukeys["preferred_model"] or base.llm_model
    return replace(
        base,
        openrouter_api_key=ukeys["openrouter_api_key"] or base.openrouter_api_key,
        gemini_api_key=ukeys["gemini_api_key"] or base.gemini_api_key,
        openai_api_key=ukeys["openai_api_key"] or base.openai_api_key,
        anthropic_api_key=ukeys["anthropic_api_key"] or base.anthropic_api_key,
        gnews_api_key=ukeys["gnews_api_key"] or base.gnews_api_key,
        llm_provider=llm_provider,
        llm_model=llm_model,
    )
