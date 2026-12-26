"""Akış: kod tabanlı tarama, agent değerlendirmesi, format ve anlam kontrolü."""
import json
import time
import uuid

from . import db, rag
from .agents import apply_changes, format_agent, review_agent
from .config import LLM_MODEL
from .formatter import format_sql
from .hooks import RunState, mask
from .meaning import check
from .settings import FormatSettings, describe
from .static_checks import RULES, SCHEMA, Finding, check_sql, suggestion_ok


def run_id() -> str:
    return uuid.uuid4().hex[:12]


def state(run: str, tools: bool | None = None) -> RunState:
    return RunState(run) if tools is None else RunState(run, use_tools=tools)


def format_checked(sql: str, s: FormatSettings) -> dict:
    out = format_sql(sql, s)
    ok, why = check(sql, out)
    return {"sql": out if ok else "", "gecti": ok, "aciklama": why}


def review_prompt(sql: str, cands: list[Finding], tables: set[str], use_rag: bool = True) -> str:
    numbered = "\n".join(f"{i} {l}" for i, l in enumerate(sql.replace("\r\n", "\n").splitlines(), 1))
    parts = [f"<sql>\n{numbered}\n</sql>"]
    if use_rag:
        info = [f"{t}: " + ", ".join(f"{c} {ty}" for c, ty in SCHEMA[t]["kolonlar"].items()) for t in sorted(tables) if t in SCHEMA]
        parts.append("Tablolar:\n" + ("\n".join(info) or "Şemada kayıtlı tablo yok."))
    lines = []
    for i, f in enumerate(cands, 1):
        r = RULES[f.kod]
        line = f"{i}. {r['baslik']} (satır {f.satir}): {f.alinti}"
        if use_rag:
            line += f"\n   Kural: {r['neden']}\n   sorun_var: {r['ihlal']}\n   sorun_yok: {r['istisna']}\n   Örnek düzeltme: {r['iyi']}"
            for g in rag.similar_feedback(f.kod, f.alinti):
                line += f"\n   Ekibin önceki kararı: {'kabul' if g['karar'] == 'kabul' else 'ret'} | {g['alinti']}" + (f" | not: {g['notu']}" if g["notu"] else "")
        lines.append(line)
    parts.append("Adaylar:\n" + "\n".join(lines))
    return "\n\n".join(parts)


async def judge(sql: str, cands: list[Finding], tables: set[str], run: str, use_rag: bool = True, tools: bool | None = None) -> list[Finding]:
    """Adayları agent'a değerlendirtir. Yanıtlanmayan aday, elenmeden 'aday' olarak kalır."""
    if not cands:
        return []
    r = await review_agent.run(review_prompt(sql, cands, tables, use_rag), deps=state(run, tools))
    for k in r.output.kararlar:
        if 1 <= k.no <= len(cands):
            f = cands[k.no - 1]
            f.kaynak, f.durum = "agent", "onay" if k.karar == "sorun_var" else "elendi"
            f.gerekce = k.gerekce.strip()
            if f.durum == "onay" and k.oneri.strip():
                if suggestion_ok(f.kod, sql, k.oneri):
                    f.oneri, f.oneri_ornek = k.oneri.strip(), False
                else:
                    db.trace(run, "kod", "oneri_reddedildi", detay=f"{f.kod}: {mask(k.oneri)[0]}")
    return cands


async def review(sql: str):
    """Önce kodun kesin bulgularını, sonra agent'ın kararlarını verir."""
    run, t0 = run_id(), time.perf_counter()
    found, tables = check_sql(sql)
    db.trace(run, "kod", "statik_tarama", time.perf_counter() - t0, detay=f"{len(found)} bulgu")
    yield {"tur": "kod", "calisma": run, "bulgular": [f.dict() for f in found]}
    cands = [f for f in found if f.durum == "aday"]
    durum = "gerekmedi"
    if cands:
        try:
            await judge(sql, cands, tables, run)
            durum = "tamam"
        except Exception as e:
            durum = "hata"
            db.trace(run, "hata", type(e).__name__, detay=str(e))
    dt = time.perf_counter() - t0
    with db.connect() as c:
        cur = c.execute("INSERT INTO inceleme(zaman, sql, bulgular, model, sure, agent) VALUES (?,?,?,?,?,?)",
                        (db.now(), mask(sql)[0], json.dumps([f.dict() for f in found], ensure_ascii=False), LLM_MODEL, round(dt, 2), durum))
        rid = cur.lastrowid
    yield {"tur": "son", "calisma": run, "id": rid, "agent": durum, "sure": round(dt, 1), "bulgular": [f.dict() for f in found]}


async def interpret(text: str, kod: str, current: FormatSettings, run: str | None = None, tools: bool | None = None) -> tuple[FormatSettings, bool, str]:
    """Yazılan kuralı ayara çevirir; kaydetmez."""
    now = describe(current).get(kod, "")
    prompt = (f"Kuralın şu anki metni: {now}\n" if now else "") + f"Kullanıcının yazdığı kural: {text}"
    r = await format_agent.run(prompt, deps=state(run or run_id(), tools))
    return apply_changes(current, r.output.degisiklikler), r.output.anlasildi, r.output.aciklama
