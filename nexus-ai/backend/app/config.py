"""Environment-based configuration. Values are read lazily so tests can override them."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Settings:
    @property
    def anthropic_api_key(self): return os.getenv("ANTHROPIC_API_KEY", "").strip()
    @property
    def claude_model(self): return os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
    @property
    def mongo_uri(self): return os.getenv("MONGO_URI", "mongodb://localhost:27017")
    @property
    def mongo_db(self): return os.getenv("MONGO_DB", "nexus_ai")
    @property
    def jwt_secret(self): return os.getenv("JWT_SECRET", "")
    @property
    def jwt_expire_min(self): return int(os.getenv("JWT_EXPIRE_MIN", "480"))
    @property
    def demo_password(self): return os.getenv("DEMO_PASSWORD", "Nexus@2026")
    @property
    def max_upload_mb(self): return int(os.getenv("MAX_UPLOAD_MB", "5"))
    @property
    def step_delay(self): return float(os.getenv("AGENT_STEP_DELAY", "0"))
    @property
    def force_memory_db(self): return _bool("NEXUS_FORCE_MEMORY_DB", False)
    @property
    def max_retries(self): return int(os.getenv("AGENT_MAX_RETRIES", "2"))
    @property
    def allow_fault_injection(self): return _bool("ALLOW_FAULT_INJECTION", False)
    @property
    def use_sentence_transformers(self): return _bool("USE_SENTENCE_TRANSFORMERS", False)
    @property
    def embedding_model(self): return os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    @property
    def cors_origins(self): return [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5174,http://localhost:5174").split(",")]
    @property
    def report_dir(self):
        p = Path(os.getenv("REPORT_DIR", str(BASE_DIR / "data" / "reports")))
        p.mkdir(parents=True, exist_ok=True)
        return p
    @property
    def knowledge_dir(self): return BASE_DIR / "app" / "data" / "knowledge"
    @property
    def data_dir(self): return BASE_DIR / "app" / "data"


settings = Settings()
