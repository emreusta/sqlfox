"""Web API'si ve arayüz."""
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, flow, rag
from .agents import SAMPLE
from .config import LLM_MODEL, MAX_SQL, OLLAMA_BASE_URL, ROOT
from .lexer import LexError
from .settings import FIXED_RULES, FormatSettings, changes, describe

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    await asyncio.to_thread(rag.build_index)
    yield


app = FastAPI(title="Oracle SQL İnceleme ve Format Agent'ları", lifespan=lifespan)


class SqlIn(BaseModel):
    sql: str = Field(min_length=1, max_length=MAX_SQL)


class SettingsIn(BaseModel):
    ayarlar: FormatSettings
    istek: str = Field("Ayar seçildi", max_length=500)


class RuleIn(BaseModel):
    metin: str = Field(min_length=3, max_length=300)
    kod: str = ""


class FeedbackIn(BaseModel):
    kod: str = Field(pattern=r"^[NDPS]\d\d$")
    alinti: str = Field(max_length=200)
    karar: str = Field(pattern="^(kabul|ret)$")
    notu: str = Field("", max_length=300)


def lex(fn, *a):
    try:
        return fn(*a)
    except LexError as e:
        raise HTTPException(422, f"SQL okunamadı: {e}")


@app.post("/api/format")
def format_(body: SqlIn):
    return lex(flow.format_checked, body.sql, db.get_settings())


@app.post("/api/incele")
async def review(body: SqlIn):
    """Satır satır JSON: önce kodun bulguları, sonra agent'ın kararları."""
    gen = flow.review(body.sql)
    try:
        first = await anext(gen)
    except LexError as e:
        raise HTTPException(422, f"SQL okunamadı: {e}")

    async def stream():
        yield json.dumps(first, ensure_ascii=False) + "\n"
        async for e in gen:
            yield json.dumps(e, ensure_ascii=False) + "\n"
    return StreamingResponse(stream(), media_type="application/x-ndjson")


def settings_view(s: FormatSettings) -> dict:
    return {"ayarlar": s.model_dump(), "kurallar": describe(s), "sabit": FIXED_RULES, "ornek": flow.format_checked(SAMPLE, s)["sql"]}


@app.get("/api/ayar")
def get_settings():
    return settings_view(db.get_settings())


@app.post("/api/ayar/onizle")
def preview(body: SettingsIn):
    return settings_view(body.ayarlar)


@app.put("/api/ayar")
def put_settings(body: SettingsIn):
    db.save_settings(body.ayarlar, body.istek)
    return settings_view(db.get_settings())


@app.get("/api/ayar/gecmis")
def settings_history():
    return db.rows("SELECT id, zaman, istek, degisen FROM ayar ORDER BY id DESC LIMIT 20")


@app.post("/api/kural/yorumla")
async def interpret(body: RuleIn):
    """Yazılan kuralı ayara çevirir ve önizler; kaydetmez."""
    now = db.get_settings()
    try:
        new, ok, why = await flow.interpret(body.metin, body.kod, now)
    except Exception as e:
        db.trace(flow.run_id(), "hata", type(e).__name__, detay=str(e))
        raise HTTPException(503, "Model yanıt vermedi. Ollama'nın açık olduğunu ya da .env ayarını kontrol edin.")
    return {**settings_view(new), "anlasildi": ok, "aciklama": why, "degisen": changes(now, new)}


@app.post("/api/geri-bildirim")
def feedback(body: FeedbackIn):
    rag.save_feedback(body.kod, body.alinti, body.karar, body.notu)
    return {"tamam": True}


@app.get("/api/durum")
def status():
    ok, note = True, ""
    if LLM_MODEL.startswith("ollama:"):
        try:
            tags = httpx.get(OLLAMA_BASE_URL.removesuffix("/v1").rstrip("/") + "/api/tags", timeout=2).json()["models"]
            ok = any(t["name"].startswith(LLM_MODEL.removeprefix("ollama:")) for t in tags)
            note = "" if ok else "Model Ollama'da yüklü değil"
        except (httpx.HTTPError, KeyError, ValueError):
            ok, note = False, "Ollama kapalı"
    return {"model": LLM_MODEL, "hazir": ok, "not": note, "yerel": LLM_MODEL.startswith("ollama:")}


@app.get("/api/izler")
def traces():
    runs = db.rows("""SELECT calisma, MIN(zaman) zaman, ROUND(SUM(sure),1) sure, SUM(giris) giris, SUM(cikis) cikis,
        SUM(tur='model') istek, SUM(tur='arac') arac, SUM(tur='hook') hook, SUM(tur='hata') hata FROM iz GROUP BY calisma ORDER BY MAX(id) DESC LIMIT 25""")
    for r in runs:
        r["adimlar"] = db.rows("SELECT tur, ad, sure, giris, cikis, detay FROM iz WHERE calisma=? ORDER BY id", r["calisma"])
    fb = db.rows("SELECT karar, COUNT(*) adet FROM geri_bildirim GROUP BY karar")
    return {"calismalar": runs, "geri_bildirim": {r["karar"]: r["adet"] for r in fb}}


@app.get("/api/olcum")
def eval_results():
    f = ROOT / "eval" / "results" / "ozet.json"
    return json.loads(f.read_text("utf-8")) if f.exists() else {}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
