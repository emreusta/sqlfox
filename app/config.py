"""Ortam değişkenleri. Anahtarlar yalnızca .env dosyasından okunur."""
import os
from pathlib import Path

ROOT = Path(__file__).parent.parent


def _load_env() -> None:
    f = ROOT / ".env"
    if not f.exists():
        return
    for line in f.read_text("utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


_load_env()
LLM_MODEL = os.getenv("LLM_MODEL") or "ollama:qwen3.5:4b"
EMBED_MODEL = os.getenv("EMBED_MODEL") or "embeddinggemma"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434/v1"
SCHEMA_FILE = os.getenv("SCHEMA_FILE") or str(ROOT / "data" / "ornek_sema.json")
DB_FILE = os.getenv("DB_FILE") or str(ROOT / "data" / "uygulama.db")
# Küçük yerel model, gereken bilgi istekte olsa bile araç çağırıp süreyi ikiye katlıyor (ölçüm: eval/results).
# auto: yerelde kapalı, bulutta açık.
AGENT_TOOLS = os.getenv("AGENT_TOOLS") or "auto"
TOOLS_ON = AGENT_TOOLS == "on" or (AGENT_TOOLS == "auto" and not LLM_MODEL.startswith("ollama:"))
MAX_SQL = 20_000
