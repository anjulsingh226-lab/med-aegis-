"""Central configuration. Values can be overridden with environment variables (.env)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DOCS_DIR = BASE_DIR / "data" / "docs"
SOURCES_FILE = BASE_DIR / "data" / "sources.json"
FRONTEND_DIR = BASE_DIR / "static" if (BASE_DIR / "static").exists() else BASE_DIR.parent / "frontend" / "www"

# LLM settings. "none" = no API key needed (extractive mode, answers are copied from sources).
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none").strip().lower()  # none | openai | anthropic | gemini
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()

# Retrieval settings
TOP_K = int(os.getenv("TOP_K", "4"))
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.12"))        # minimum cosine similarity
COVERAGE_MIN = float(os.getenv("COVERAGE_MIN", "0.6"))   # share of question words found in sources

MAX_QUESTION_CHARS = 500
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "20"))  # per IP, protects your API key
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
