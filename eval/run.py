"""Puanlı değerlendirme.

python -m eval.run --bolum test --mod agent kod kural ...
Modlar: kod (adayların hepsi kabul), agent (bağlam + kararlar), baglamsiz (kural ve tablo bilgisi yok),
araclar (agent araç da çağırabilir), yalniz_model (kod taraması yok), kural (yazılan kuralı anlama), format.
"""
import argparse
import asyncio
import json
import statistics
import time
from pathlib import Path

from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_evals import Case, Dataset

from app import db, flow, rag
from app.agents import SETTINGS, model
from app.config import LLM_MODEL
from app.formatter import format_sql
from app.meaning import check
from app.settings import FormatSettings, changes
from app.static_checks import RULES as KURALLAR
from app.static_checks import check_sql

from .dataset import DATASET, RULES

OUT = Path(__file__).parent / "results"


class Kodlar(BaseModel):
    kodlar: list[str]


baseline = Agent(model(), output_type=Kodlar, model_settings=SETTINGS, retries=1, defer_model_check=True,
                 instructions="Oracle SQL inceleme uzmanısın. Bu SQL'de ihlal edilen kuralların kodlarını ver; ihlal yoksa boş liste ver.\n"
                 + "\n".join(f"{k}: {r['baslik']}. {r['neden']}" for k, r in KURALLAR.items()))


async def review_codes(sql: str, mod: str) -> set[str]:
    if mod == "yalniz_model":
        return set((await baseline.run(sql)).output.kodlar) & set(KURALLAR)
    found, tables = check_sql(sql)
    if mod != "kod":
        await flow.judge(sql, [f for f in found if f.durum == "aday"], tables, "eval", mod != "baglamsiz", mod == "araclar")
    return {f.kod for f in found if f.durum != "elendi"}


async def run_review(mod: str, bolum: str) -> dict:
    data = [d for d in DATASET if bolum in ("hepsi", d["bolum"])]
    sure = {}

    async def task(sql: str) -> dict:
        t = time.perf_counter()
        try:
            r = {"kodlar": sorted(await review_codes(sql, mod)), "hata": ""}
        except Exception as e:
            r = {"kodlar": [], "hata": f"{type(e).__name__}: {e}"[:200]}
        sure[sql] = time.perf_counter() - t
        return r
    ds = Dataset(name=mod, cases=[Case(name=d["id"], inputs=d["sql"], expected_output=d["beklenen"]) for d in data])
    rep = await ds.evaluate(task, max_concurrency=1, progress=False)
    got = {c.name: c.output for c in rep.cases}
    detay = [{"id": d["id"], "bolum": d["bolum"], "beklenen": d["beklenen"], "bulunan": got[d["id"]]["kodlar"], "hata": got[d["id"]]["hata"],
              "sure": round(sure[d["sql"]], 1), "sql": d["sql"]} for d in data]
    dogru = sum(len(set(x["beklenen"]) & set(x["bulunan"])) for x in detay)
    fazla = sum(len(set(x["bulunan"]) - set(x["beklenen"])) for x in detay)
    eksik = sum(len(set(x["beklenen"]) - set(x["bulunan"])) for x in detay)
    agentli = [x["sure"] for x in detay if x["sure"] > 0.5]
    return {"sorgu": len(detay), "dogru": dogru, "fazla": fazla, "eksik": eksik, "yakalama": round(dogru / max(dogru + eksik, 1), 3),
            "isabet": round(dogru / max(dogru + fazla, 1), 3), "tam_dogru_sorgu": sum(x["beklenen"] == x["bulunan"] for x in detay),
            "ortanca_sure": round(statistics.median(agentli), 1) if agentli else 0, "model_cagrilan": len(agentli),
            "hata": sum(bool(x["hata"]) for x in detay), "detay": detay}


async def run_rules(bolum: str) -> dict:
    base, detay = FormatSettings(), []
    for b, text, want in [r for r in RULES if bolum in ("hepsi", r[0])]:
        t = time.perf_counter()
        try:
            new, ok, why = await flow.interpret(text, "", base, "eval")
            got = {k: v[1] for k, v in changes(base, new).items()} if ok else None
        except Exception as e:
            got, why = "hata", f"{type(e).__name__}: {e}"[:200]
        detay.append({"bolum": b, "metin": text, "beklenen": want, "bulunan": got, "dogru": got == want or (want is None and got == {}),
                      "aciklama": why, "sure": round(time.perf_counter() - t, 1)})
    return {"kural": len(detay), "dogru": sum(d["dogru"] for d in detay), "oran": round(sum(d["dogru"] for d in detay) / len(detay), 3),
            "ortanca_sure": round(statistics.median(d["sure"] for d in detay), 1), "detay": detay}


def run_format() -> dict:
    """Anlam koruma, kararlılık ve satır sonu/harf uyumu; bütün sorgular x 4 ayar."""
    variants = [FormatSettings(), FormatSettings(comma_position="trailing", indent_type="tab"),
                FormatSettings(table_case="upper", column_case="upper", keyword_case="lower"), FormatSettings(where_1_1=False, andor_indent=2)]
    n = anlam = kararli = uyum = 0
    for d in DATASET:
        for s in variants:
            out = format_sql(d["sql"], s)
            n += 1
            anlam += check(d["sql"], out)[0]
            kararli += format_sql(out, s) == out
            lines = out.splitlines()
            comma = all(not l.endswith(",") for l in lines) if s.comma_position == "leading" else all(not l.strip().startswith(",") for l in lines)
            indent = all((len(l) - len(l.lstrip(" "))) % s.indent_size == 0 and "\t" not in l for l in lines) if s.indent_type == "space" \
                else all(not l.startswith(" ") for l in lines)
            uyum += comma and indent and all(len(l.expandtabs(4)) <= s.max_line for l in lines)
    return {"cikti": n, "anlam_koruma": round(anlam / n, 3), "kararlilik": round(kararli / n, 3), "format_uyumu": round(uyum / n, 3)}


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--bolum", default="hepsi", choices=["gel", "test1", "test", "hepsi"])
    p.add_argument("--mod", nargs="+", default=["kod", "agent", "kural", "format"])
    p.add_argument("--kaydet", action="store_true", help="Sonucu eval/results/ozet.json dosyasına ekler")
    a = p.parse_args()
    db.init()
    rag.build_index()
    OUT.mkdir(exist_ok=True)
    f = OUT / "ozet.json"
    for mod in a.mod:
        r = run_format() if mod == "format" else await run_rules(a.bolum) if mod == "kural" else await run_review(mod, a.bolum)
        print(mod, a.bolum, {k: v for k, v in r.items() if k != "detay"}, flush=True)
        for d in r.get("detay", []):
            if d.get("hata") or d.get("dogru") is False or ("sql" in d and d["beklenen"] != d["bulunan"]):
                print("   ", {k: v for k, v in d.items() if k not in ("sql", "bolum")}, flush=True)
        if a.kaydet:
            data = json.loads(f.read_text("utf-8")) if f.exists() else {}
            data.setdefault(LLM_MODEL, {}).setdefault(a.bolum, {})[mod] = {**r, "zaman": db.now()}
            f.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")


asyncio.run(main())
