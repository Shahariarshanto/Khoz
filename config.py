"""
config.py — central config. Loads secrets from a .env file (never commit this file).
"""
import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# Provider fallback chain, tried in this order for every LLM call.
# All three are OpenAI-compatible endpoints, so the same client code works for all.
PROVIDERS = [
    {
        "name": "gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "api_key": os.getenv("GEMINI_API_KEY", ""),
        "model": "gemini-2.5-flash",
    },
    {
        "name": "groq",
        "base_url": "https://api.groq.com/openai/v1",
        "api_key": os.getenv("GROQ_API_KEY", ""),
        "model": "llama-3.3-70b-versatile",
    },
    {
        "name": "openrouter",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key": os.getenv("OPENROUTER_API_KEY", ""),
        "model": "meta-llama/llama-3.3-70b-instruct:free",
    },
]

# How many distinct-domain sources to gather per question
TARGET_SOURCE_COUNT = 5

# Max search rounds in the agentic loop (search -> evaluate -> search again if needed)
MAX_SEARCH_ROUNDS = 3

# How many recent turns (user+assistant pairs) to keep per chat for context
HISTORY_TURNS = 6

# Where per-chat conversation history is persisted (survives bot restarts)
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

# Max characters of scraped text kept per source (keeps prompt size sane on free-tier limits)
MAX_CHARS_PER_SOURCE = 1200

# Search result cache TTL in seconds (avoids re-searching the same question repeatedly)
CACHE_TTL_SECONDS = 3600
