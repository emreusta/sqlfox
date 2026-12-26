import json

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from app import db, rag
from app.agents import format_agent, review_agent
from app.main import app

SQL = "select mus.musteri_adi from musteri mus where mus.musteri_no not in (select sip.musteri_no from siparis sip)"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def sahte(yanit, gorulen=None):
    """Modelin yerine geçer; kendisine gelen mesajları ve araçları kaydeder."""
    def fn(messages, info):
        if gorulen is not None:
            gorulen.append((str(messages), [t.name for t in info.function_tools]))
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, yanit)])
    return FunctionModel(fn)


def incele(client, sql):
    r = client.post("/api/incele", json={"sql": sql})
    assert r.status_code == 200
    return [json.loads(x) for x in r.text.splitlines()]


def test_agent_karari_uygulanir(client):
    with review_agent.override(model=sahte({"kararlar": [{"no": 1, "gerekce": "Süzülmüş", "karar": "sorun_yok", "oneri": ""}]})):
        ilk, son = incele(client, SQL)
    assert ilk["bulgular"][0]["durum"] == "aday"
    assert (son["agent"], son["bulgular"][0]["durum"]) == ("tamam", "elendi")


def test_agent_cokerse_aday_kaybolmaz(client):
    def bozuk(messages, info):
        raise RuntimeError("bağlantı yok")
    with review_agent.override(model=FunctionModel(bozuk)):
        _, son = incele(client, SQL)
    assert (son["agent"], son["bulgular"][0]["durum"]) == ("hata", "aday")


def test_gizli_bilgi_modele_gitmez(client):
    gorulen = []
    with review_agent.override(model=sahte({"kararlar": []}, gorulen)):
        incele(client, SQL + " and mus.sehir = 'X' -- password = 'cokgizli'")
    assert "cokgizli" not in gorulen[0][0] and "***" in gorulen[0][0]
    assert "cokgizli" not in str(db.rows("SELECT * FROM inceleme")) + str(db.rows("SELECT * FROM iz"))
    assert db.rows("SELECT 1 FROM iz WHERE ad='gizli_bilgi_maskelendi'")


def test_yerelde_arac_sunulmaz(client):
    gorulen = []
    with review_agent.override(model=sahte({"kararlar": []}, gorulen)):
        incele(client, SQL)
    assert gorulen[0][1] == []


def test_hafiza_isteme_eklenir(client):
    rag.save_feedback("D03", "mus.musteri_no not in (select sip.musteri_no from siparis sip)", "ret", "kolon dolu")
    gorulen = []
    with review_agent.override(model=sahte({"kararlar": []}, gorulen)):
        incele(client, SQL)
    assert "Ekibin önceki kararı: ret" in gorulen[0][0]


def test_yazilan_kural_onizlenir_ama_kaydedilmez(client):
    yanit = {"anlasildi": True, "degisiklikler": [{"ayar": "comma_position", "deger": "trailing"}], "aciklama": "Virgül sonda"}
    with format_agent.override(model=sahte(yanit)):
        r = client.post("/api/kural/yorumla", json={"metin": "virgül sonda", "kod": "F04"}).json()
    assert r["degisen"] == {"comma_position": ["leading", "trailing"]}
    assert client.get("/api/ayar").json()["ayarlar"]["comma_position"] == "leading"


def test_ayar_kaydedilir_ve_formata_yansir(client):
    client.put("/api/ayar", json={"ayarlar": {"keyword_case": "lower"}, "istek": "küçük"})
    assert client.post("/api/format", json={"sql": "SELECT A FROM T"}).json()["sql"] == "select a\nfrom t\n"
    client.put("/api/ayar", json={"ayarlar": {}})
    assert len(client.get("/api/ayar/gecmis").json()) == 2


@pytest.mark.parametrize("sql", ["select (a from t", "select 'a from t", "select a from t)"])
def test_bozuk_sql_aciklanir(client, sql):
    for yol in ("/api/format", "/api/incele"):
        r = client.post(yol, json={"sql": sql})
        assert r.status_code == 422 and "SQL okunamadı" in r.json()["detail"]
