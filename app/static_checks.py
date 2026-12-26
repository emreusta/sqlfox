"""Kodla bulunabilen kurallar.

'kesin' bulgular doğrudan gösterilir. 'aday' bulgular bağlama bağlıdır;
inceleme agent'ı bunları kabul eder ya da eler.
"""
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .config import SCHEMA_FILE
from .formatter import (JOIN_WORDS, SETOPS, Node, assign_roles, build, is_one_eq_one, split, split_clauses,
                        word)
from .lexer import LexError, Tok, lower, tokenize

RULES: dict = json.loads((Path(__file__).parent.parent / "rules" / "details.json").read_text("utf-8"))
SCHEMA: dict = json.loads(Path(SCHEMA_FILE).read_text("utf-8"))
CANDIDATES = {"D03", "D04", "D11", "P04"}
_DATE = re.compile(r"'\d{1,4}[-./]\d{1,2}[-./]\d{1,4}")
_CMP = {"=", "<>", "!=", "^=", "<", ">", "<=", ">="}


@dataclass
class Finding:
    kod: str
    satir: int
    alinti: str
    kaynak: str = "kod"      # kod ya da agent
    durum: str = "kesin"     # kesin ya da aday
    gerekce: str = ""
    oneri: str = ""
    oneri_ornek: bool = True  # öneri bu SQL için değil, kuralın genel örneği

    def dict(self) -> dict:
        r = RULES[self.kod]
        d = asdict(self)
        d.update(baslik=r["baslik"], onem=r["onem"], gerekce=self.gerekce or r["neden"], oneri=self.oneri or r["iyi"])
        return d


def flat(items: list) -> list[Tok]:
    out = []
    for x in items:
        if isinstance(x, Node):
            out += [x.open, *flat(x.items), x.close]
        else:
            out.append(x)
    return out


def own(items: list) -> list[Tok]:
    """Alt sorgulara girmeden bu seviyedeki parçalar."""
    out = []
    for x in items:
        if isinstance(x, Node):
            if not x.is_query:
                out += [x.open, *own(x.items), x.close]
        else:
            out.append(x)
    return out


def code(items: list) -> list:
    return [x for x in items if not (isinstance(x, Tok) and (x.is_comment or x.kind == "hint"))]


class Checker:
    def __init__(self, sql: str):
        self.sql = sql.replace("\r\n", "\n")
        toks = tokenize(self.sql)
        assign_roles(toks)
        self.tree = build(toks)
        self.found: list[Finding] = []
        self.tables: set[str] = set()

    def text(self, items: list) -> str:
        t = flat(items)
        s = self.sql[t[0].pos:t[-1].pos + len(t[-1].text)] if t else ""
        return " ".join(s.split())[:160]

    def add(self, kod: str, items: list, oneri: str = "") -> None:
        t = flat(items)
        f = Finding(kod, t[0].line, self.text(items), durum="aday" if kod in CANDIDATES else "kesin", oneri=oneri)
        if not any(g.kod == f.kod and g.satir == f.satir and g.alinti == f.alinti for g in self.found):
            self.found.append(f)

    def run(self) -> list[Finding]:
        stmt: list = []
        for x in [*self.tree, Tok("punct", ";")]:
            if isinstance(x, Tok) and x.text == ";":
                if code(stmt):
                    self.query(stmt, 1, True)
                stmt = []
            else:
                stmt.append(x)
        order = {"Yüksek": 0, "Orta": 1, "Düşük": 2}
        self.found.sort(key=lambda f: (order[RULES[f.kod]["onem"]], f.satir))
        return self.found

    # --- bir sorgu ve alt sorguları
    def query(self, items: list, depth: int, root: bool, exists: bool = False) -> None:
        if depth == 5:
            self.add("S03", code(items)[:6])
        block: list = []
        for head, body in split_clauses(items) + [([Tok("word", "MINUS", role="keyword")], [])]:
            w = word(head[0]) if head else ""
            if w in SETOPS:
                if block:
                    self.block(block, root, exists)
                if w == "UNION" and len(head) == 1:
                    self.add("P04", head)
                block = []
            else:
                block.append((head, body))
        self.descend(items, depth)

    def descend(self, items: list, depth: int) -> None:
        for i, x in enumerate(items):
            if isinstance(x, Node):
                if x.is_query:
                    self.query(x.items, depth + 1, False, i > 0 and word(items[i - 1]) == "EXISTS")
                else:
                    self.descend(x.items, depth)

    def block(self, clauses: list, root: bool, exists: bool) -> None:
        names = [" ".join(word(t) for t in h if word(t)) for h, _ in clauses]
        by = {}
        for n, (h, b) in zip(names, clauses):
            by.setdefault(n.split(" ")[0] if n.split(" ")[-1] != "JOIN" else "JOIN", []).append((n, h, b))
        merge = "MERGE" in by
        aliases: dict[str, str] = {}
        left: set[str] = set()

        # --- tablolar
        links: list[set[str]] = []
        tables: list = []
        for n, h, b in by.get("FROM", []) + by.get("JOIN", []) + by.get("UPDATE", []) + by.get("DELETE", []):
            parts = split(b, ",")
            if len(parts) > 1 and n == "FROM":
                self.add("S01", [*h, *b])
            for _, p in parts:
                p = code(p)
                if not p:
                    continue
                idents = [t for t in p if isinstance(t, Tok) and t.role == "table"]
                alias = lower(idents[-1].text) if idents else f"?{len(tables)}"
                base = lower(idents[0].text) if idents and not isinstance(p[0], Node) else ""
                if len(idents) > 1 and any(isinstance(t, Tok) and t.text == "." for t in p):
                    dots = [i for i, t in enumerate(p) if isinstance(t, Tok) and t.text == "."]
                    base = lower(p[dots[-1] + 1].text)
                aliases[alias] = base
                self.tables.add(base)
                tables.append(alias)
                if n.startswith("LEFT"):
                    left.add(alias)
                if n.startswith(("CROSS", "NATURAL")) or any(word(t) == "USING" for t in p):
                    links.append(set(tables))
                if len(idents) > 1 and re.fullmatch(r"[a-z]|[a-z]\d+", alias):
                    self.add("N01", p)

        # --- koşullar
        conds: list[tuple[str, list]] = []
        for n, h, b in by.get("WHERE", []) + by.get("ON", []) + by.get("HAVING", []) + by.get("CONNECT", []):
            conds.append((n, b))
            self.mixed(b)
        for n, b in conds:
            self.compare(b, aliases)
            for sep_part in self.leaves(b):
                used = {lower(t.text) for t in flat(sep_part) if t.role == "table"} & set(aliases)
                if len(used) > 1:
                    links.append(used)
        for n, h, b in by.get("SET", []):
            for _, p in split(b, ","):
                self.compare(p[3:] if len(p) > 3 else [], aliases)

        # --- D01: tablolar koşullarla birbirine bağlı mı
        if len(tables) > 1 and not merge:
            unqualified = any(t.role == "column" and not self.dotted(t) for _, b in conds for t in own(b))
            has_dual = any(aliases[a] == "dual" for a in tables)
            if not has_dual and not (unqualified and conds):
                group = {tables[0]}
                grew = True
                while grew:
                    grew = False
                    for l in links:
                        if l & group and not l <= group:
                            group |= l
                            grew = True
                missing = [a for a in tables if a not in group]
                if missing:
                    _, h, b = next(x for x in by["FROM"] + by.get("JOIN", [])
                                   if missing[0] in {lower(t.text) for t in own(x[2])})
                    self.add("D01", [*h, *b])

        if "UPDATE" in by or "DELETE" in by:
            if not merge and all(is_one_eq_one(b) for _, _, b in by.get("WHERE", [])):
                _, h, b = (by.get("UPDATE") or by.get("DELETE"))[0]
                self.add("D05", [*h, *b])

        where = by["WHERE"][0][2] if "WHERE" in by else []
        rn = next((t for t in own(where) if t.up == "ROWNUM"), None)
        if rn and "ORDER" in by:
            leaf = next(p for p in self.leaves(where) if rn in flat(p))
            self.add("D07", leaf)

        # --- D04
        if left and where:
            for part in self.leaves(where, ors=False):
                toks = own(part)
                hit = {lower(t.text) for t in toks if t.role == "table"} & left
                safe = any(t.up in ("NVL", "COALESCE", "DECODE") or t.kind == "outer" for t in toks) or \
                    re.search(r"\bIS NULL\b", " ".join(t.up for t in toks))
                if hit and not safe:
                    self.add("D04", part)

        for n, h, b in by.get("INSERT", []):
            if n == "INSERT INTO" and not any(isinstance(x, Node) and not x.is_query for x in b):
                self.add("D10", [*h, *b])

        for n, h, b in by.get("ORDER", []) + by.get("GROUP", []):
            if n == "ORDER BY":
                for _, p in split(b, ","):
                    c = code(p)
                    if c and isinstance(c[0], Tok) and c[0].kind == "number" and all(isinstance(x, Tok) and x.kind in ("number", "word") for x in c):
                        self.add("S02", [*h, *b])
                        break
        if "SELECT" in by:
            self.select(by["SELECT"][0], tables, root, exists, by)
        if len(tables) > 1 and not merge:
            self.unqualified(clauses, tables)

    def dotted(self, t: Tok) -> bool:
        return self.sql[:t.pos].rstrip().endswith(".")

    def select(self, clause, tables, root, exists, by) -> None:
        n, h, b = clause
        if "DISTINCT" in n and len(tables) > 1:
            self.add("D11", [*h, *b])
        for _, p in split(b, ","):
            c = code(p)
            if not c:
                continue
            if isinstance(c[-1], Tok) and c[-1].text == "*" and not exists and (len(c) == 1 or c[-2].text == "."):
                self.add("P02", [*h, *p])
            for x in c:
                if isinstance(x, Node) and x.is_query and self.correlated(x):
                    self.add("P05", [x])
            if root and "INTO" not in by and "INSERT" not in by:
                last = c[-1]
                named = isinstance(last, Tok) and (last.role in ("column", "table") or last.kind == "quoted" or last.text == "*")
                simple = len(c) == 1 and isinstance(last, Tok)
                if not named and not simple:
                    self.add("N03", p)

    def correlated(self, sub: Node) -> bool:
        """Alt sorgu, kendi içinde tanımlanmayan bir tablo takma adı kullanıyor mu?"""
        toks = flat(sub.items)
        used = {lower(t.text) for t, n in zip(toks, toks[1:]) if n.text == "." and t.role == "table"}
        defined = {lower(t.text) for t, n in zip(toks, toks[1:] + [None]) if t.role == "table" and (n is None or n.text != ".")}
        return bool(used - defined)

    def unqualified(self, clauses, tables) -> None:
        out_names = set()
        for h, b in clauses:
            if h and word(h[0]) == "SELECT":
                for _, p in split(b, ","):
                    c = code(p)
                    if len(c) > 1 and isinstance(c[-1], Tok):
                        out_names.add(c[-1].pos)
                        out_names.add(lower(c[-1].text))
        for h, b in clauses:
            w = word(h[0]) if h else ""
            if w not in ("SELECT", "WHERE", "ON", "GROUP", "HAVING", "ORDER"):
                continue
            for t in own(b):
                if t.role == "column" and t.kind == "word" and not self.dotted(t) and t.pos not in out_names \
                        and not (w == "ORDER" and lower(t.text) in out_names):
                    self.add("N02", [t])
                    return

    def leaves(self, items: list, ors: bool = True) -> list[list]:
        seps = ("AND", "OR") if ors else ("AND",)
        out = []
        for _, p in split(items, *seps):
            c = code(p)
            if len(c) == 1 and isinstance(c[0], Node) and c[0].open.text == "(" and not c[0].is_query:
                out += self.leaves(c[0].items, ors)
            elif c:
                out.append(c)
        return out

    def mixed(self, items: list) -> None:
        seps = {word(s) for s, _ in split(items, "AND", "OR") if s}
        real = [p for _, p in split(items, "AND", "OR") if not is_one_eq_one(p)]
        if seps == {"AND", "OR"} and len(real) > 2:
            self.add("D06", items)
        for x in items:
            if isinstance(x, Node) and not x.is_query and x.open.text == "(":
                self.mixed(x.items)

    def column_type(self, tok: Tok, prev: Tok | None, aliases: dict) -> str:
        name = lower(tok.text)
        if prev is not None:
            t = SCHEMA.get(aliases.get(lower(prev.text), ""), {})
            return t.get("kolonlar", {}).get(name, "")
        hits = [SCHEMA[b]["kolonlar"][name] for b in aliases.values() if b in SCHEMA and name in SCHEMA[b]["kolonlar"]]
        return hits[0] if len(hits) == 1 else ""

    def compare(self, items: list, aliases: dict) -> None:
        for part in self.leaves(items):
            toks = [t for t in own(part) if not t.is_comment]
            for i, t in enumerate(toks):
                nxt = toks[i + 1] if i + 1 < len(toks) else None
                prev = toks[i - 1] if i else None
                if t.text in _CMP and nxt:
                    if nxt.up == "NULL":
                        self.add("D02", part)
                    if nxt.text == "''" or (prev and prev.text == "''"):
                        self.add("D09", part)
                    self.types(part, toks, i, aliases)
                if t.up == "LIKE" and nxt and nxt.text.startswith("'%"):
                    self.add("P03", part)
                if t.up == "TO_DATE" and i + 2 < len(toks) and toks[i + 2].kind == "string" and toks[i + 3].text == ")":
                    self.add("D08", part)
                if t.up == "BETWEEN" and nxt and _DATE.match(nxt.text):
                    self.add("D08", part)
            for i, x in enumerate(part):
                if word(x) == "NOT" and i + 2 < len(part) and word(part[i + 1]) == "IN" and isinstance(part[i + 2], Node) \
                        and part[i + 2].is_query:
                    self.not_in(part, part[i + 2])
                # P01: karşılaştırmanın bir tarafı fonksiyon(kolon)
                if isinstance(x, Tok) and x.role == "function" and i + 1 < len(part) and isinstance(part[i + 1], Node):
                    cols = [t for t in own(part[i + 1].items) if t.role == "column"]
                    side = part[i + 2] if i + 2 < len(part) else (part[i - 1] if i else None)
                    op = isinstance(side, Tok) and (side.text in _CMP or word(side) in ("BETWEEN", "LIKE", "IN"))
                    agg = x.up in ("SUM", "COUNT", "AVG", "MIN", "MAX", "LISTAGG")
                    if cols and op and not agg:
                        self.add("P01", part)

    def types(self, part, toks, i, aliases) -> None:
        def side(j: int, step: int):
            if not 0 <= j < len(toks):
                return "", ""
            t = toks[j]
            if step > 0 and j + 2 < len(toks) and toks[j + 1].text == ".":
                t = toks[j + 2]
            if t.role == "column":
                k = toks.index(t)
                q = toks[k - 2] if k > 1 and toks[k - 1].text == "." else None
                return "col", self.column_type(t, q, aliases)
            return t.kind, t.text
        a, b = side(i - 1, -1), side(i + 1, 1)
        for x, y in ((a, b), (b, a)):
            if y[0] == "string" and _DATE.match(y[1]) and (x[0] != "col" or not x[1].startswith("VARCHAR")):
                self.add("D08", part)
            elif x[0] == "col" and x[1].startswith("DATE") and y[0] == "string":
                self.add("D08", part)
            elif x[0] == "col" and x[1].startswith("VARCHAR") and (y[0] == "number" or (y[0] == "col" and y[1].startswith("NUMBER"))):
                self.add("P06", part)

    def not_in(self, part: list, sub: Node) -> None:
        text = " ".join(t.up for t in own(sub.items))
        if "IS NOT NULL" in text:
            return
        cl = split_clauses(sub.items)
        sel = next((code(b) for h, b in cl if h and word(h[0]) == "SELECT"), [])
        frm = next((code(b) for h, b in cl if h and word(h[0]) == "FROM"), [])
        if sel and frm and isinstance(frm[0], Tok) and isinstance(sel[-1], Tok):
            t = SCHEMA.get(lower(frm[0].text), {}).get("kolonlar", {}).get(lower(sel[-1].text), "")
            if "NOT NULL" in t:
                return
        self.add("D03", part)


def _shape(sql: str) -> tuple[list[str], set[str], set[str]]:
    """En dıştaki SELECT listesi, tanımlanan tablolar ve tanımsız kullanılan takma adlar."""
    c = Checker(sql)
    toks = flat(c.tree)
    defined = {lower(t.text) for t, n in zip(toks, toks[1:] + [None]) if t.role == "table" and (n is None or n.text != ".")}
    used = {lower(t.text) for t, n in zip(toks, toks[1:]) if t.role == "table" and n.text == "."}
    sel = next((b for h, b in split_clauses(c.tree) if h and word(h[0]) == "SELECT"), [])
    return [lower("".join(t.text for t in flat(p))) for _, p in split(sel, ",")], defined, used - defined


def suggestion_ok(kod: str, sql: str, oneri: str) -> bool:
    """Agent'ın önerisi güvenle gösterilebilir mi: okunuyor, kolonları koruyor, tanımsız tablo ve aynı hata yok."""
    try:
        cols, _, missing = _shape(oneri)
        old_cols, tables, _ = _shape(sql)
        if not oneri.lstrip().upper().startswith(("SELECT", "WITH")):
            # Sorgu parçası: yalnızca özgün sorgudaki tabloları kullanabilir.
            return missing <= tables and "..." not in oneri
        same = any(f.kod == kod for f in Checker(oneri).run())
        return not missing and not same and cols == old_cols and "..." not in oneri
    except (LexError, IndexError, ValueError):
        return False


def check_sql(sql: str) -> tuple[list[Finding], set[str]]:
    c = Checker(sql)
    return c.run(), {t for t in c.tables if t}
