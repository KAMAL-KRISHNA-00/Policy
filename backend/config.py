"""Shared provider and document settings for PolicyClash."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(".env.local")

# Provider IDs, API endpoints, and model IDs live here so they are easy to change.
PROVIDERS = {
    "openai": {
        "key_env": "OPENAI_API_KEY",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4.1-mini",
    },
    "gemini": {
        "key_env": "GEMINI_API_KEY",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "model": "gemini-3.5-flash",
    },
    "groq": {
        "key_env": "GROQ_API_KEY",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "openai/gpt-oss-120b",
    },
    "ollama": {
        "key_env": None,
        "base_url": "http://localhost:11434/v1",
        "model": "gpt-oss:20b",
    },
}

EMBEDDING_MODEL = "text-embedding-3-small"
CHUNK_SIZE = 500
CHUNK_OVERLAP = 75
RETRIEVAL_K = 4
DISTANCE_THRESHOLD = 0.7
RUNTIME_DIR = Path(os.getenv("POLICYCLASH_DATA_DIR", "/tmp/policyclash" if os.getenv("VERCEL") else "."))
CHROMA_PATH = os.getenv("CHROMA_PATH", str(RUNTIME_DIR / "chroma_db"))
DEFAULT_TEMPERATURE = 0
MAX_PAIRS_PER_TOPIC = 20


def get_api_key(provider: str) -> str:
    """Return a provider's key or explain exactly which env var is missing."""
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown provider: {provider}")
    key_name = PROVIDERS[provider]["key_env"]
    if key_name is None:
        return "ollama-local"
    value = os.getenv(key_name)
    if not value:
        raise ValueError(f"Missing required API key: {key_name}")
    return value
