import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "")

CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "coffee_knowledge")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
WEB_HOST = os.getenv("WEB_HOST", "127.0.0.1")
WEB_PORT = int(os.getenv("WEB_PORT", "8000"))
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "e5").strip().lower()
E5_MODEL_NAME = os.getenv("E5_MODEL_NAME", "intfloat/multilingual-e5-base")
CHROMA_E5_COLLECTION = os.getenv("CHROMA_E5_COLLECTION", f"{CHROMA_COLLECTION}_e5_base")
RETRIEVAL_EVAL_REPORT = os.getenv("RETRIEVAL_EVAL_REPORT", "./data/retrieval_eval_report.json")
