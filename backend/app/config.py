from __future__ import annotations

import os
import secrets
import warnings
from pathlib import Path
from typing import List

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"
EVIDENCE_DIR = STORAGE_DIR / "evidence"
REPORTS_DIR = STORAGE_DIR / "reports"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


_load_dotenv(BASE_DIR / ".env")


_raw_secret = os.getenv("SENTINEL_SECRET_KEY", "")
_env_name = os.getenv("SENTINEL_ENV", "development").lower()
if not _raw_secret:
    if _env_name == "production":
        warnings.warn(
            "SENTINEL_SECRET_KEY is unset in production; generating ephemeral CSPRNG secret.",
            RuntimeWarning,
        )
        _raw_secret = secrets.token_urlsafe(48)
    else:
        _raw_secret = "sentinel-ai-dev-secret-key-replace-in-production-9f4c2a1b"


class Settings:
    ENV: str = _env_name
    SECRET_KEY: str = _raw_secret
    ACCESS_TOKEN_MINUTES: int = int(os.getenv("SENTINEL_ACCESS_TOKEN_MINUTES", "480"))

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'sentinel_ai.db').as_posix()}",
    )

    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "local").lower()
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
    ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest")

    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_WEBHOOK_SECRET: str = os.getenv("TELEGRAM_WEBHOOK_SECRET", "sentinel-tg-webhook-secret")

    WHATSAPP_ACCESS_TOKEN: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
    WHATSAPP_PHONE_NUMBER_ID: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    WHATSAPP_VERIFY_TOKEN: str = os.getenv("WHATSAPP_VERIFY_TOKEN", "sentinel-wa-verify-token")
    WHATSAPP_APP_SECRET: str = os.getenv("WHATSAPP_APP_SECRET", "")

    META_PAGE_ACCESS_TOKEN: str = os.getenv("META_PAGE_ACCESS_TOKEN", "")
    META_INSTAGRAM_ACCOUNT_ID: str = os.getenv("META_INSTAGRAM_ACCOUNT_ID", "")
    META_VERIFY_TOKEN: str = os.getenv("META_VERIFY_TOKEN", "sentinel-meta-verify-token")

    X_BEARER_TOKEN: str = os.getenv("X_BEARER_TOKEN", "")
    X_ACCESS_TOKEN: str = os.getenv("X_ACCESS_TOKEN", "")

    BASE_URL: str = os.getenv("SENTINEL_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    SANDBOX_WEBHOOK_SECRET: str = os.getenv(
        "SANDBOX_WEBHOOK_SECRET", "sentinel-authorized-sandbox-hmac-key"
    )

    @property
    def CORS_ORIGINS(self) -> List[str]:
        raw = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://127.0.0.1:8000,http://localhost:8000,"
            "https://localhost,http://localhost,capacitor://localhost",
        )
        return [o.strip() for o in raw.split(",") if o.strip()]

    @property
    def active_llm_mode(self) -> str:
        if self.LLM_PROVIDER == "openai" and self.OPENAI_API_KEY:
            return f"openai:{self.OPENAI_MODEL}"
        if self.LLM_PROVIDER == "gemini" and self.GEMINI_API_KEY:
            return f"gemini:{self.GEMINI_MODEL}"
        if self.LLM_PROVIDER == "anthropic" and self.ANTHROPIC_API_KEY:
            return f"anthropic:{self.ANTHROPIC_MODEL}"
        return "local:sentinel-adaptive-nlp-v1"


settings = Settings()
