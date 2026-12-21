import os

from dotenv import load_dotenv

load_dotenv()

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_API_KEY = os.getenv("GROQ_API_KEY") or os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
DB_PATH = os.getenv("DB_PATH", "sunnest.db")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if os.getenv("RENDER") and not (DATABASE_URL and LLM_API_KEY):
    raise RuntimeError("Render requires DATABASE_URL and GROQ_API_KEY")

SERVICE_AREA = ["ahmedabad", "gandhinagar", "vadodara", "surat", "rajkot"]
MIN_BILL = 1500
MAX_HISTORY = 12
