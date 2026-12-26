"""Tek komutla kurar ve başlatır: python start.py

Sanal ortamı ve kütüphaneleri kurar, yerel model kullanılacaksa Ollama modellerini indirir, uygulamayı açar.
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import venv
import webbrowser
from pathlib import Path
from threading import Timer

ROOT = Path(__file__).parent
VENV = ROOT / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
PORT = os.getenv("PORT", "8000")


def env_value(name: str, default: str) -> str:
    f = ROOT / ".env"
    for line in f.read_text("utf-8-sig").splitlines() if f.exists() else []:
        if line.strip().startswith(name + "=") and line.split("=", 1)[1].strip():
            return line.split("=", 1)[1].strip().strip("\"'")
    return os.getenv(name) or default


def install() -> None:
    req, stamp = ROOT / "requirements.txt", VENV / "kurulu.txt"
    if PY.exists() and stamp.exists() and stamp.read_text("utf-8") == req.read_text("utf-8"):
        return
    print("Kütüphaneler kuruluyor...")
    if not PY.exists():
        venv.create(VENV, with_pip=True)
    subprocess.check_call([str(PY), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(req)])
    stamp.write_text(req.read_text("utf-8"), "utf-8")


def models() -> None:
    llm = env_value("LLM_MODEL", "ollama:qwen3.5:4b")
    base = env_value("OLLAMA_BASE_URL", "http://localhost:11434/v1").removesuffix("/v1").rstrip("/")
    need = [env_value("EMBED_MODEL", "embeddinggemma")]
    if llm.startswith("ollama:"):
        need.append(llm.removeprefix("ollama:"))
    try:
        with urllib.request.urlopen(base + "/api/tags", timeout=5) as r:
            have = [m["name"] for m in json.load(r)["models"]]
    except OSError:
        print("UYARI: Ollama'ya ulaşılamadı. Formatlama ve kod taraması çalışır.")
        print("Yerel agent için https://ollama.com/download adresinden Ollama'yı kurup yeniden başlatın.")
        return
    for m in need:
        if any(h == m or h == m + ":latest" for h in have):
            continue
        if not shutil.which("ollama"):
            print(f"UYARI: '{m}' modeli yok ve ollama komutu bulunamadı.")
            continue
        print(f"Model indiriliyor: {m} (ilk seferde birkaç dakika sürebilir)")
        subprocess.call(["ollama", "pull", m])


def main() -> None:
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11 ya da üstü gerekli.")
    install()
    models()
    url = f"http://localhost:{PORT}"
    print(f"Uygulama: {url}  (durdurmak için Ctrl+C)")
    if "--tarayici-acma" not in sys.argv:
        Timer(4, webbrowser.open, [url]).start()
    try:
        subprocess.call([str(PY), "-m", "uvicorn", "app.main:app", "--port", PORT], cwd=ROOT,
                        env={**os.environ, "PYDANTIC_AI_NO_BANNER": "1", "PYDANTIC_AI_NO_VERSION_CHECK": "1"})
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
