"""Central configuration. Every value can be overridden with an environment variable or .env."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = "1.0.0"


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


PRODUCT_NAME = os.environ.get("PRODUCT_NAME", "PersonaTrace")
PRODUCT_TAGLINE = "Real kinds of people test your product before your users do."

PORT = _int("PORT", 8765)
HOST = os.environ.get("HOST", "127.0.0.1")
# Base URL the browser workers use to reach the bundled demo apps.
SELF_URL = os.environ.get("SELF_URL", f"http://127.0.0.1:{PORT}")

DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
RUNS_DIR = DATA_DIR / "runs"
DB_PATH = DATA_DIR / "app.db"
RUNS_DIR.mkdir(parents=True, exist_ok=True)

# ---- agents and workers
PERSONA_WORKERS = _int("PERSONA_WORKERS", _int("PARALLEL_SESSIONS", 3))  # concurrent persona browsers
AUDIT_WORKERS = _int("AUDIT_WORKERS", 1)                                 # concurrent auditor browsers
MAX_STEPS = _int("MAX_STEPS", 28)                                        # step budget per persona session
SESSION_TIMEOUT = _int("SESSION_TIMEOUT", 240)                           # seconds per persona session
JOB_MAX_ATTEMPTS = _int("JOB_MAX_ATTEMPTS", 2)                           # retries for crashed jobs
MAX_PERSONAS_PER_RUN = _int("MAX_PERSONAS_PER_RUN", 12)

# ---- LLM
DEFAULT_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
# Both providers are called through the OpenAI-compatible Chat Completions API (JSON output + vision).
PROVIDERS = {
    "openai": {"name": "OpenAI", "base_url": None, "default_model": DEFAULT_MODEL, "secret": "openai_api_key",
               "env": "OPENAI_API_KEY", "placeholder": "sk-…", "examples": "gpt-4o-mini or gpt-4.1-mini",
               "console": "platform.openai.com", "rpm": _int("OPENAI_RPM", _int("LLM_RPM", 120))},
    "gemini": {"name": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
               "default_model": os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"), "secret": "gemini_api_key",
               "env": "GEMINI_API_KEY", "placeholder": "Paste your Gemini API key", "examples": "gemini-3.5-flash-lite (fast) or gemini-3.5-flash (slower, more thorough)",
               "console": "aistudio.google.com", "rpm": _int("GEMINI_RPM", 15)},
}
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "")  # openai | gemini; empty = whichever has a key
LLM_RPM = _int("LLM_RPM", 120)              # client-side rate limit, requests per minute
LLM_TIMEOUT = _int("LLM_TIMEOUT", 60)       # seconds per request
LLM_MAX_ATTEMPTS = _int("LLM_MAX_ATTEMPTS", 4)
ANALYST_MAX_FINDINGS = _int("ANALYST_MAX_FINDINGS", 12)

# ---- security
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")          # set to require HTTP basic auth
APP_SECRET_KEY = os.environ.get("APP_SECRET_KEY", "")      # Fernet key for secrets at rest (auto-generated if empty)
BLOCK_PRIVATE_URLS = os.environ.get("BLOCK_PRIVATE_URLS", "0") == "1"  # block localhost/LAN targets for custom URLs
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
