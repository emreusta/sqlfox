"""SQLite: ayarlar, geçmiş, geri bildirim, arama dizini ve trace kayıtları."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from .config import DB_FILE
from .settings import FormatSettings, changes

DDL = """
CREATE TABLE IF NOT EXISTS ayar(id INTEGER PRIMARY KEY, zaman TEXT, deger TEXT, istek TEXT, degisen TEXT);
CREATE TABLE IF NOT EXISTS inceleme(id INTEGER PRIMARY KEY, zaman TEXT, sql TEXT, bulgular TEXT, model TEXT, sure REAL, agent TEXT);
CREATE TABLE IF NOT EXISTS geri_bildirim(id INTEGER PRIMARY KEY, zaman TEXT, kod TEXT, alinti TEXT, karar TEXT, notu TEXT, vektor BLOB);
CREATE TABLE IF NOT EXISTS belge(id TEXT PRIMARY KEY, tur TEXT, metin TEXT, vektor BLOB, model TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS belge_fts USING fts5(id UNINDEXED, metin, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS iz(id INTEGER PRIMARY KEY, calisma TEXT, zaman TEXT, tur TEXT, ad TEXT, sure REAL, giris INTEGER, cikis INTEGER, detay TEXT);
CREATE INDEX IF NOT EXISTS iz_calisma ON iz(calisma);
"""


@contextmanager
def connect():
    c = sqlite3.connect(DB_FILE, timeout=20)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init() -> None:
    with connect() as c:
        c.executescript(DDL)


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def get_settings() -> FormatSettings:
    with connect() as c:
        r = c.execute("SELECT deger FROM ayar ORDER BY id DESC LIMIT 1").fetchone()
    return FormatSettings.model_validate_json(r["deger"]) if r else FormatSettings()


def save_settings(new: FormatSettings, istek: str) -> None:
    diff = changes(get_settings(), new)
    if diff:
        with connect() as c:
            c.execute("INSERT INTO ayar(zaman, deger, istek, degisen) VALUES (?,?,?,?)",
                      (now(), new.model_dump_json(), istek[:500], json.dumps(diff)))


def trace(run: str, tur: str, ad: str, sure: float = 0, giris: int = 0, cikis: int = 0, detay: str = "") -> None:
    with connect() as c:
        c.execute("INSERT INTO iz(calisma, zaman, tur, ad, sure, giris, cikis, detay) VALUES (?,?,?,?,?,?,?,?)",
                  (run, now(), tur, ad, round(sure, 3), giris, cikis, detay[:600]))


def rows(sql: str, *args) -> list[dict]:
    with connect() as c:
        return [dict(r) for r in c.execute(sql, args)]
