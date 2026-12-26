"""Anlam kontrolü: formatlanmış SQL, özgün SQL ile aynı parçalardan mı oluşuyor?

Yok sayılan farklar: boşluk, tırnaksız adlarda harf, AS sözcüğü ve
'WHERE 1=1 AND' ile onun gerektirdiği parantez. Başka her fark reddedilir.
"""
from collections import Counter

from .lexer import LexError, tokenize

_END = {"GROUP", "ORDER", "HAVING", "CONNECT", "START", "UNION", "MINUS", "INTERSECT", "EXCEPT", "FETCH", "OFFSET",
        "FOR", "RETURNING", "WHEN", ";", ")"}


def _where_end(c: list[str], i: int) -> int:
    depth = 0
    while i < len(c):
        if depth == 0 and c[i] in _END and not (c[i] == "WHEN" and "CASE" in c[:i] and c[:i].count("CASE") > c[:i].count("END")):
            return i
        depth += (c[i] == "(") - (c[i] == ")")
        i += 1
    return i


def _closing(c: list[str], i: int) -> int:
    depth = 0
    for k in range(i, len(c)):
        depth += (c[k] == "(") - (c[k] == ")")
        if depth == 0:
            return k
    return -1


def canonical(sql: str) -> tuple[list[str], Counter]:
    toks = tokenize(sql)
    code = [t.up if t.kind != "outer" else "(+)" for t in toks if not t.is_comment]
    comments = Counter(" ".join(t.text.split()) for t in toks if t.is_comment)
    code = [c for c in code if c != "AS"]
    i = 0
    while i < len(code):
        if code[i] == "WHERE":
            if code[i + 1:i + 5] == ["1", "=", "1", "AND"]:
                del code[i + 1:i + 5]
            # Bütün koşulu saran tek parantez anlamı değiştirmez.
            if code[i + 1:i + 2] == ["("] and code[i + 2:i + 3] != ["SELECT"]:
                close = _closing(code, i + 1)
                if close > 0 and close + 1 == _where_end(code, i + 1):
                    del code[close]
                    del code[i + 1]
        i += 1
    while code and code[-1] == ";":
        code.pop()
    return code, comments


def check(before: str, after: str) -> tuple[bool, str]:
    try:
        a, ca = canonical(before)
        b, cb = canonical(after)
    except LexError as e:
        return False, f"Kontrol yapılamadı: {e}"
    if a != b:
        i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        return False, f"Fark bulundu: {' '.join(a[max(0, i - 2):i + 3])!r} yerine {' '.join(b[max(0, i - 2):i + 3])!r}"
    if ca != cb:
        return False, "Yorumlardan biri kayboldu ya da değişti"
    return True, "Sorgunun anlamı aynı"
