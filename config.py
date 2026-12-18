import os

API_KEY = os.getenv("LLM_API_KEY")
BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
MODEL = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
DB_PATH = os.getenv("AGENT_DB", "transcripts.db")
MEMORY_DIR = os.getenv("AGENT_MEMORY", "memory_db")
