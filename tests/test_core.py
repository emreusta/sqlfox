import pytest

from app.formatter import format_sql
from app.hooks import mask
from app.meaning import check
from app.settings import FormatSettings as F
from app.static_checks import check_sql, suggestion_ok
from eval.dataset import DATASET

HEDEF = """SELECT
    sip.siparis_no
    , mus.musteri_adi
FROM siparis sip
JOIN musteri mus
    ON sip.musteri_no = mus.musteri_no
WHERE 1=1
    AND sip.durum = 'ACIK'
    AND sip.tutar > 100
"""
VARIANTS = [F(), F(comma_position="trailing", andor_position="trailing", indent_type="tab"), F(where_1_1=False, column_as=False, andor_indent=0),
            F(keyword_case="lower", table_case="upper", column_case="upper", max_line=60), F(clause_newline=False, join_newline=False, on_newline=False, column_per_line=False)]
ZOR = [
    "select a, -- ilk\n b /* iki */, c -- son\nfrom t -- tablo\nwhere a=-1 or b=2 and c between 1 and 3",
    "select /*+ index(s ix) */ \"Ad\", q'[it's]' x, 'A''b' from t s where s.id = 1 and s.\"Kod\" = 'aB'",
    "select ad, level from birim start with ust is null connect by nocycle prior no = ust order siblings by ad",
    "select case when a=1 and b=2 then 'x' when a=3 then 'y' else 'z' end durum, row_number() over (partition by a order by b desc) rn from t",
    "merge into h using (select id from k where a=1 and b=2) k on (h.id=k.id) when matched then update set h.ad=k.ad where h.x=1 when not matched then insert (id) values (k.id)",
    "delete from t where a=1; update t set a=1, b=2 where c=3 or d=4;",
    "select * from t as of timestamp systimestamp where x in (select y from z where p = 1 or q = 2) for update",
    "select extract(year from d) yil, cast(a as number) n, date '2026-01-01' t, interval '1' day g from dual",
    "create or replace view v_x as select a, b from t where a=1 and b=2",
    "select max(sal) keep (dense_rank first order by d desc) m, listagg(distinct x, ', ') within group (order by x) l from emp partition (p1) e",
    "select * from (select a, b from t) pivot (sum(a) for b in ('x' as x, 'y' as y))",
    "with a as (select 1 n from dual), b (k, l) as (select 2, 3 from dual) select a.n from a join b using (n) left outer join c on c.x = a.n and c.y is not null where exists (select 1 from d where d.i = a.n)",
    "select coalesce(sip.kargo_kodu, sip.durum, 'cok uzun bir varsayilan metin degeri', to_char(sip.siparis_tarihi, 'YYYY-MM-DD HH24:MI:SS'), 'baska bir deger') kod from siparis sip where sip.durum in ('A','B','C') and (sip.tutar > 5 or sip.tutar is null) and not (sip.siparis_no = 3)",
    "select a.*, count(*) over () c from a cross join b natural join c where a.x like '%z' escape '\\' and a.y = :p1 and a.z = &deger",
    "/* blok\n   yorum */\nselect a -- x\n  /* y */ , b from t where a = 1 -- son\n and b = 2\n-- bitti",
    "select t.level_no, t.type, t.date_x, t.\"Select\" from schema1.tablo@dblink t order by nvl(t.a,0) desc nulls last, 2",
    "update t set (a,b) = (select x,y from z where z.i=t.i), c = c + 1 where t.i in (select i from q) returning a into :x",
    "insert all into a (x) values (1) into b (y) values (2) select * from dual",
    "select case when a in (1,2) then (select max(b) from c) else -1 end x from t where a between :b1 and :b2 and c = 2 group by rollup(a, b) having sum(x) > 1 and count(*) > 2",
    "select first, last, rows from t offset 5 rows fetch next 10 rows only",
    "insert into t (a,b) select x, y from z where 1=1 and x is null union all select 1, 2 from dual",
]


def test_kullanicinin_ornegi():
    assert format_sql("select sip.siparis_no, mus.musteri_adi from siparis sip join musteri mus on sip.musteri_no=mus.musteri_no where sip.durum='ACIK' and sip.tutar>100") == HEDEF


@pytest.mark.parametrize("s", VARIANTS)
@pytest.mark.parametrize("sql", ZOR + [d["sql"] for d in DATASET])
def test_anlam_korunur_ve_kararli(sql, s):
    out = format_sql(sql, s)
    assert check(sql, out) == (True, "Sorgunun anlamı aynı"), out
    assert format_sql(out, s) == out


@pytest.mark.parametrize("a,b", [
    ("select a from t where x=1 or y=2", "select a from t where 1=1 and x=1 and y=2"),
    ("select a from t where x=1", "select a from t where x=2"),
    ("select 'Ab' from t", "select 'ab' from t"),
    ('select "Ab" from t', 'select "AB" from t'),
    ("select a -- not\nfrom t", "select a from t"),
    ("select a from t where (x=1 or y=2) and z=3", "select a from t where x=1 or y=2 and z=3"),
    ("select a, b from t", "select b, a from t"),
])
def test_anlam_degisirse_yakalanir(a, b):
    assert not check(a, b)[0]


def test_harf_ayarlari_ayri():
    out = format_sql("select sip.tutar from siparis sip", F(table_case="upper", keyword_case="lower"))
    assert out == "select SIP.tutar\nfrom SIPARIS SIP\n"


def test_turkce_harf_bozulmaz():
    assert "ışık" in format_sql("select ışık from t")


def test_tek_kosulda_1_1_yok():
    assert "1=1" not in format_sql("select a from t where b = 1")


def test_gizli_bilgi_maskelenir():
    t, n = mask("create user x identified by Gizli1; -- api_key = 'abc'\n connect scott/tiger@db:1521")
    assert n == 3 and not any(s in t for s in ("Gizli1", "abc", "tiger"))


def test_kesin_kurallar():
    kodlar = {f.kod for f in check_sql("update t set a = null")[0]}
    assert kodlar == {"D05"}


@pytest.mark.parametrize("kod,oneri,beklenen", [
    ("D04", "select distinct mus.ad from musteri mus where sip.durum = 'A'", False),
    ("D04", "select distinct mus.ad from musteri mus left join siparis sip on sip.no = mus.no where sip.durum = 'A'", False),
    ("D04", "select distinct mus.ad from musteri mus left join siparis sip on sip.no = mus.no and sip.durum = 'A'", True),
    ("D04", "AND sip.durum = 'A'", True),
    ("D04", "AND xyz.durum = 'A'", False),
    ("D11", "select mus.no from musteri mus where exists (select 1 from siparis sip where sip.no = mus.no)", False),
    ("D11", "select mus.ad from musteri mus where exists (select 1 from siparis sip where sip.no = mus.no)", True),
    ("D11", "select mus.ad from (", False),
])
def test_agent_onerisi_denetlenir(kod, oneri, beklenen):
    sql = "select distinct mus.ad from musteri mus left join siparis sip on sip.no = mus.no where sip.durum = 'A'"
    assert suggestion_ok(kod, sql, oneri) is beklenen
