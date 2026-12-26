"""Kural, tablo ve geri bildirim araması: anahtar kelime (FTS5) ve anlam (embedding) birlikte."""
import re

import httpx
import numpy as np

from . import db
from .config import EMBED_MODEL, OLLAMA_BASE_URL
from .secrets import mask
from .static_checks import RULES, SCHEMA

_client = httpx.Client(timeout=60)


def embed(texts: list[str]) -> list[np.ndarray] | None:
    """Ollama kapalıysa None döner; arama yalnızca anahtar kelimeyle sürer."""
    try:
        r = _client.post(OLLAMA_BASE_URL.removesuffix("/v1").rstrip("/") + "/api/embed", json={"model": EMBED_MODEL, "input": texts})
        r.raise_for_status()
        out = []
        for v in r.json()["embeddings"]:
            a = np.array(v, dtype=np.float32)
            out.append(a / (np.linalg.norm(a) or 1))
        return out
    except (httpx.HTTPError, KeyError, ValueError):
        return None


def documents() -> dict[str, tuple[str, str]]:
    docs = {k: ("kural", f"{k} {r['baslik']}. {r['neden']} Kötü: {r['kotu']} İyi: {r['iyi']}") for k, r in RULES.items()}
    for t, s in SCHEMA.items():
        cols = ", ".join(f"{c} {ty}" for c, ty in s["kolonlar"].items())
        docs[f"tablo:{t}"] = ("tablo", f"{t}: {s['aciklama']}. Kolonlar: {cols}")
    return docs


def build_index() -> None:
    docs = documents()
    with db.connect() as c:
        have = {r["id"]: (r["metin"], r["model"]) for r in c.execute("SELECT id, metin, model FROM belge")}
    want = {k: (v[1], EMBED_MODEL) for k, v in docs.items()}
    if have == want:
        return
    vecs = embed([t for _, t in docs.values()])
    with db.connect() as c:
        c.execute("DELETE FROM belge")
        c.execute("DELETE FROM belge_fts")
        for i, (k, (tur, text)) in enumerate(docs.items()):
            c.execute("INSERT INTO belge VALUES (?,?,?,?,?)",
                      (k, tur, text, vecs[i].tobytes() if vecs else None, EMBED_MODEL if vecs else ""))
            c.execute("INSERT INTO belge_fts VALUES (?,?)", (k, text))


def search(query: str, k: int = 5, tur: str = "kural") -> list[dict]:
    """İki sıralamayı reciprocal rank fusion ile birleştirir."""
    words = list(dict.fromkeys(re.findall(r"\w{2,}", query.lower())))[:40]
    with db.connect() as c:
        docs = {r["id"]: r for r in c.execute("SELECT * FROM belge WHERE tur=?", (tur,))}
        fts = []
        if words:
            q = " OR ".join(f'"{w}"' for w in words)
            fts = [r["id"] for r in c.execute("SELECT id FROM belge_fts WHERE belge_fts MATCH ? ORDER BY bm25(belge_fts) LIMIT 30", (q,))
                   if r["id"] in docs]
    sem = []
    if any(d["vektor"] for d in docs.values()) and (v := embed([query[:2000]])):
        ids = [i for i, d in docs.items() if d["vektor"]]
        m = np.stack([np.frombuffer(docs[i]["vektor"], dtype=np.float32) for i in ids])
        sem = [ids[j] for j in np.argsort(-(m @ v[0]))]
    score: dict[str, float] = {}
    for ranking in (fts, sem):
        for r, i in enumerate(ranking):
            score[i] = score.get(i, 0) + 1 / (60 + r)
    best = sorted(score, key=score.get, reverse=True)[:k]
    return [{"id": i, "metin": docs[i]["metin"]} for i in best]


def save_feedback(kod: str, alinti: str, karar: str, notu: str) -> None:
    v = embed([alinti])
    with db.connect() as c:
        c.execute("DELETE FROM geri_bildirim WHERE kod=? AND alinti=?", (kod, alinti))
        c.execute("INSERT INTO geri_bildirim(zaman, kod, alinti, karar, notu, vektor) VALUES (?,?,?,?,?,?)",
                  (db.now(), kod, mask(alinti)[0], karar, mask(notu)[0][:300], v[0].tobytes() if v else None))


def similar_feedback(kod: str, alinti: str, k: int = 2) -> list[dict]:
    """Ekibin aynı kural için benzer kodda verdiği önceki kararlar (hafıza)."""
    rows = db.rows("SELECT kod, alinti, karar, notu, vektor FROM geri_bildirim WHERE kod=? ORDER BY id DESC LIMIT 50", kod)
    if not rows:
        return []
    v = embed([alinti]) if any(r["vektor"] for r in rows) else None
    for r in rows:
        vec = r.pop("vektor")
        r["benzerlik"] = 1.0 if r["alinti"] == alinti else \
            float(np.frombuffer(vec, dtype=np.float32) @ v[0]) if vec and v else 0.0
    return sorted((r for r in rows if r["benzerlik"] >= 0.6), key=lambda r: -r["benzerlik"])[:k]
