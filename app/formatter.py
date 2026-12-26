"""Ayarlara göre çalışan, model kullanmayan SQL formatlayıcı.

Aynı SQL ve aynı ayar her zaman aynı sonucu verir. Metni yeniden üretmek yerine
özgün parçaları yerleştirir; bu yüzden yorumlar, hint'ler ve metinler korunur.
"""
from dataclasses import dataclass, field

from .lexer import LexError, Tok, lower, tokenize, upper
from .settings import FormatSettings

KEYWORDS = set("""CREATE TABLE VIEW KEEP ALL AND ANY AS ASC BETWEEN BY CASE CONNECT CROSS DELETE DESC DISTINCT ELSE END ESCAPE EXCEPT EXISTS
FETCH FOR FROM FULL GROUP HAVING IN INNER INSERT INTERSECT INTO IS JOIN LEFT LIKE MATCHED MERGE MINUS NATURAL NOCYCLE NOT
NULL NULLS OFFSET ON OR ORDER OUTER OVER PARTITION PRIOR RETURNING RIGHT SELECT SET SIBLINGS START THEN UNION UNIQUE
UPDATE USING VALUES WHEN WHERE WITH WITHIN""".split())
# Yalnızca belirli bir yerde anahtar kelime olanlar; aynı adda kolon da olabilir.
CONTEXTUAL = {
    "ROWS": {"FETCH", "OFFSET", "BY", "NUM"}, "ROW": {"NUM", "CURRENT"}, "ONLY": {"ROWS", "ROW"},
    "FIRST": {"FETCH", "NULLS", "DENSE_RANK"}, "LAST": {"NULLS", "DENSE_RANK"}, "REPLACE": {"OR"}, "NEXT": {"FETCH"},
}
PSEUDO = {"SYSDATE", "SYSTIMESTAMP", "ROWNUM", "LEVEL", "ROWID", "USER", "DENSE_RANK"}
JOIN_WORDS = {"INNER", "LEFT", "RIGHT", "FULL", "CROSS", "NATURAL", "JOIN"}
SETOPS = {"UNION", "INTERSECT", "MINUS", "EXCEPT"}


@dataclass
class Node:
    """Parantez ya da CASE ... END grubu."""
    open: Tok
    items: list = field(default_factory=list)
    close: Tok | None = None

    @property
    def is_query(self) -> bool:
        first = next((i for i in self.items if not (isinstance(i, Tok) and i.is_comment)), None)
        return self.open.text == "(" and isinstance(first, Tok) and first.up in ("SELECT", "WITH")


def word(x) -> str:
    return x.up if isinstance(x, Tok) and x.role in ("keyword", "function") else ""


def build(toks: list[Tok]) -> list:
    root: list = []
    stack = [(None, root)]
    for t in toks:
        cur = stack[-1]
        if t.text == "(" or word(t) == "CASE":
            n = Node(t)
            cur[1].append(n)
            stack.append((n, n.items))
        elif t.text == ")" or (word(t) == "END" and cur[0] and word(cur[0].open) == "CASE"):
            if not cur[0] or (t.text == ")") != (cur[0].open.text == "("):
                raise LexError(f"{t.line}. satırda eşleşmeyen {t.text}")
            cur[0].close = t
            stack.pop()
        else:
            cur[1].append(t)
    if len(stack) > 1:
        t = stack[-1][0].open
        raise LexError(f"{t.line}. satırda açılan {t.text} kapanmamış")
    return root


def assign_roles(toks: list[Tok]) -> None:
    """Her kelimenin anahtar kelime, fonksiyon, tablo ya da kolon olduğunu bulur."""
    code = [t for t in toks if not t.is_comment and t.kind != "hint"]
    for i, t in enumerate(code):
        if t.kind != "word":
            continue
        prev = code[i - 1] if i else None
        nxt = code[i + 1] if i + 1 < len(code) else None
        dotted = bool(prev and prev.text == ".")
        ptag = "NUM" if prev and prev.kind in ("number", "bind") else (prev.up if prev else "")
        if not dotted and t.up in KEYWORDS:
            t.role = "keyword"
        elif not dotted and t.up in CONTEXTUAL and ptag in CONTEXTUAL[t.up]:
            t.role = "keyword"
        elif not dotted and t.up in ("DATE", "TIMESTAMP", "INTERVAL") and nxt and nxt.kind == "string":
            t.role = "keyword"
        elif t.up in ("DAY", "MONTH", "YEAR", "HOUR", "MINUTE", "SECOND") and prev and prev.kind == "string" \
                and i > 1 and code[i - 2].up == "INTERVAL":
            t.role = "keyword"
        elif not dotted and t.up in PSEUDO:
            t.role = "function"
        elif nxt and nxt.text == "(":
            t.role = "function"
        else:
            t.role = "column"

    def mark(seq: list, in_from: bool = False) -> None:
        """FROM, JOIN, INTO, UPDATE, USING ve WITH sonrasındaki adlar tablodur."""
        expect = in_from
        table_done = False
        with_mode = False
        for k, x in enumerate(seq):
            if isinstance(x, Node):
                mark(x.items)
                if expect:
                    table_done = True
                continue
            if x.is_comment or x.kind == "hint":
                continue
            w = word(x)
            before = word(seq[k - 1]) if k else ""
            if w == "WITH" and before != "START":
                with_mode = True
            elif w == "SELECT":
                with_mode = expect = False
            elif w in ("FROM", "JOIN", "INTO", "UPDATE", "USING") and before != "FOR":
                expect, table_done = True, False
            elif w == "DELETE":
                expect, table_done = True, False
            elif x.role == "keyword" and w != "AS":
                expect = False
            elif x.text == "," and expect:
                table_done = False
            elif x.kind == "word" and (expect or (with_mode and k + 1 < len(seq))) and x.role in ("column", "function"):
                nxt = seq[k + 1] if k + 1 < len(seq) else None
                call = x.role == "function" and expect and before != "INTO"
                if not call or (with_mode and not expect) or not isinstance(nxt, Node):
                    x.role = "table"
    mark(build(code))
    for i, t in enumerate(code[:-1]):
        if t.role == "column" and code[i + 1].text == ".":
            t.role = "table"


def split(items: list, *seps: str) -> list[tuple[Tok | None, list]]:
    """Üst seviyedeki virgül ya da AND/OR'a göre böler. BETWEEN ... AND bölünmez."""
    parts: list = [(None, [])]
    between = 0
    for x in items:
        w = word(x)
        if w == "BETWEEN":
            between += 1
        if isinstance(x, Tok) and (x.text in seps or w in seps):
            if w == "AND" and between:
                between -= 1
            else:
                parts.append((x, []))
                continue
        parts[-1][1].append(x)
    return parts


def is_one_eq_one(items: list) -> bool:
    return [x.text for x in items if isinstance(x, Tok) and not x.is_comment] == ["1", "=", "1"] and \
        not any(isinstance(x, Node) for x in items)


class Printer:
    def __init__(self, s: FormatSettings, flat: bool = False):
        self.s, self.flat = s, flat
        self.unit = "\t" if s.indent_type == "tab" else " " * s.indent_size
        self.lines: list[str] = []
        self.cur = ""
        self.level = 0
        self.prev: Tok | None = None
        self.break_next = False
        self.glue = False

    # --- satır yönetimi
    def nl(self, level: int, on: bool = True) -> None:
        if self.flat or not (on or self.break_next):
            return
        if self.cur.strip():
            self.lines.append(self.cur.rstrip())
        self.cur, self.level, self.break_next = "", level, False

    def space_before(self, t: Tok) -> bool:
        p = self.prev
        if p is None or self.glue:
            return False
        if t.text in (",", ";", ".", ")") or t.kind == "outer" or p.text in (".", "("):
            return False
        if t.text == "(":
            return p.role != "function"
        if p.text == "@" or t.text == "@":
            return False
        return True

    def cased(self, t: Tok) -> str:
        if t.kind != "word":
            return t.text
        mode = {"table": self.s.table_case, "column": self.s.column_case}.get(t.role, self.s.keyword_case)
        return upper(t.text) if mode == "upper" else lower(t.text)

    def put(self, t: Tok) -> None:
        if t.is_comment and t.own_line and self.cur.strip():
            self.nl(self.level)
        if self.break_next:
            self.nl(self.level)
        text = self.cased(t)
        if not self.cur and not self.flat:
            self.cur = self.unit * self.level + text
        else:
            self.cur += (" " if self.space_before(t) else "") + text
        # Tekli eksi/artı: önünde değer yoksa sonraki parçaya bitişik yazılır.
        p = self.prev
        self.glue = t.text in ("-", "+") and (
            p is None or p.kind == "op" or p.text in ("(", ",") or (p.role == "keyword" and p.up not in ("NULL", "END")))
        if t.kind == "line" or t.text.startswith("--+") or (t.kind == "block" and t.own_line):
            self.break_next = True
        self.prev = t

    def width_of(self, items: list) -> int | None:
        if has_line_comment(items):
            return None
        p = Printer(self.s, flat=True)
        p.inline(items)
        return len(p.cur)

    def column(self) -> int:
        cur = self.cur if self.cur else self.unit * self.level
        return len(cur.expandtabs(self.s.indent_size))

    def fits(self, items: list) -> bool:
        w = self.width_of(items)
        return w is not None and self.column() + w + 1 <= self.s.max_line

    # --- ifade
    def inline(self, items: list) -> None:
        for x in items:
            self.node(x) if isinstance(x, Node) else self.put(x)

    def node(self, n: Node) -> None:
        base = self.level
        if n.is_query and not self.flat:
            self.put(n.open)
            self.nl(base + 1)
            self.block(n.items, base + 1)
            self.nl(base)
            self.put(n.close)
            return
        if self.flat or self.fits([n.open, *n.items, n.close]):
            self.put(n.open)
            self.inline(n.items)
            self.put(n.close)
            return
        self.put(n.open)
        if word(n.open) == "CASE":
            for x in n.items:
                if word(x) in ("WHEN", "ELSE"):
                    self.nl(base + 1)
                self.node(x) if isinstance(x, Node) else self.put(x)
        else:
            has_comma = len(split(n.items, ",")) > 1
            self.nl(base + 1)
            if has_comma:
                self.comma_list(n.items, base + 1)
            else:
                self.conditions(split(n.items, "AND", "OR"), base + 1)
        self.nl(base)
        self.put(n.close)

    def comma_list(self, items: list, level: int, clean=None) -> None:
        lead = self.s.comma_position == "leading"
        for i, (sep, part) in enumerate(split(swap_comments(items, lead), ",")):
            if sep is not None:
                if lead:
                    self.nl(level)
                    self.put(sep)
                else:
                    self.put(sep)
                    if not (part and isinstance(part[0], Tok) and part[0].is_comment and not part[0].own_line):
                        self.nl(level)
                    else:
                        self.put(part.pop(0))
                        self.nl(level)
            self.inline(clean(part) if clean else part)

    def conditions(self, parts: list, level: int) -> None:
        lead = self.s.andor_position == "leading"
        for sep, part in parts:
            if sep is not None:
                if lead:
                    self.nl(level)
                    self.put(sep)
                else:
                    self.put(sep)
                    self.nl(level)
            self.inline(part)

    # --- sorgu
    def block(self, items: list, level: int) -> None:
        clauses = split_clauses(items)
        merge_body = 0
        s = self.s
        for head, body in clauses:
            h = " ".join(word(t) for t in head if not t.is_comment and t.kind != "hint")
            lv = level + merge_body
            if h == "WHEN":
                merge_body, lv = 1, level
            if head and head[0].text == ";":
                self.put(head[0])
                self.nl(level)
                self.lines.append("")
                self.prev, merge_body = None, 0
                continue
            is_join = head and h.split(" ")[-1] == "JOIN"
            if h in ("ON", "USING_JOIN"):
                self.nl(lv + 1, s.on_newline)
                lv = lv + 1 if s.on_newline else lv
            elif head:
                self.nl(lv, s.join_newline if is_join else s.clause_newline)
            for t in head:
                self.put(t)
            if h.startswith("SELECT"):
                self.listed(body, lv, s.column_per_line, lambda p: alias_as(p, s.column_as))
            elif h == "SET":
                self.listed(body, lv, s.column_per_line)
            elif h == "FROM":
                self.listed(body, lv, False, table_alias)
            elif is_join or h in ("USING", "INTO", "MERGE INTO", "INSERT INTO", "UPDATE", "DELETE FROM", "DELETE"):
                self.table_body(table_alias(body))
            elif h == "WITH":
                self.comma_list(body, lv)
            elif h == "WHERE":
                self.where(body, lv)
            elif h in ("ON", "HAVING", "START WITH", "CONNECT BY", "CONNECT BY NOCYCLE"):
                self.conditions(split(body, "AND", "OR"), lv + s.andor_indent)
            elif h in ("GROUP BY", "ORDER BY", "ORDER SIBLINGS BY"):
                self.listed(body, lv, False)
            else:
                self.inline(body)

    def table_body(self, items: list) -> None:
        for x in items:
            if isinstance(x, Node) and not x.is_query and self.prev and self.prev.role in ("table", ""):
                self.cur += " "  # INSERT INTO tablo (kolonlar)
                self.glue = True
            self.node(x) if isinstance(x, Node) else self.put(x)

    def listed(self, items: list, level: int, per_line: bool, clean=None) -> None:
        parts = split(items, ",")
        single = len(parts) == 1
        cleaned = [y for i, (sep, p) in enumerate(parts) for y in ([sep] if sep else []) + (clean(p) if clean else p)]
        # Tek kolon kısaysa SELECT ile aynı satırda kalır.
        long_single = single and per_line and (not self.fits(cleaned) or any(isinstance(x, Node) and has_query([x]) for x in cleaned))
        if not long_single and (single or not per_line and self.fits(cleaned)):
            self.inline(cleaned)
            return
        self.nl(level + 1)
        self.comma_list(items, level + 1, clean)

    def where(self, body: list, level: int) -> None:
        parts = split(body, "AND", "OR")
        ind = level + self.s.andor_indent
        tag = lambda t: Tok("word", t, role="keyword")
        if is_one_eq_one(parts[0][1]):
            self.put(Tok("number", "1=1"))
            parts = [(None, [])] + parts[1:]
        elif self.s.where_1_1 and len(parts) > 1:
            self.put(Tok("number", "1=1"))
            if any(word(sep) == "OR" for sep, _ in parts if sep):
                group = Node(Tok("punct", "("), body, Tok("punct", ")"))
                parts = [(None, []), (tag("AND"), [group])]
            else:
                parts = [(None, []), (tag("AND"), parts[0][1])] + parts[1:]
        self.conditions(parts, ind)

    def result(self) -> str:
        if self.cur.strip():
            self.lines.append(self.cur.rstrip())
        while self.lines and not self.lines[-1]:
            self.lines.pop()
        return "\n".join(self.lines) + "\n"


def has_query(items: list) -> bool:
    return any(isinstance(x, Node) and (x.is_query or has_query(x.items)) for x in items)


def has_line_comment(items: list) -> bool:
    for x in items:
        if isinstance(x, Node):
            if has_line_comment(x.items):
                return True
        elif x.kind == "line" or (x.kind == "block" and "\n" in x.text):
            return True
    return False


def swap_comments(items: list, lead: bool) -> list:
    """'a, -- not' ile 'a -- not ,' arasında: satır sonu yorumu ait olduğu kolonda kalır."""
    out = list(items)
    for i in range(len(out) - 1):
        a, b = out[i], out[i + 1]
        if isinstance(a, Tok) and isinstance(b, Tok):
            if lead and a.text == "," and b.is_comment and not b.own_line:
                out[i], out[i + 1] = b, a
            elif not lead and a.is_comment and not a.own_line and b.text == ",":
                out[i], out[i + 1] = b, a
    return out


def alias_as(part: list, add: bool) -> list:
    code = [i for i, x in enumerate(part) if not (isinstance(x, Tok) and x.is_comment)]
    if not add or len(code) < 2:
        return part
    last, before = part[code[-1]], part[code[-2]]
    if isinstance(last, Node) or not (last.kind == "quoted" or last.role in ("column", "function") and last.kind == "word"):
        return part
    ends_value = isinstance(before, Node) or before.kind in ("number", "string", "quoted", "bind") or \
        (before.kind == "word" and (before.role in ("column", "function") or before.up in ("NULL", "END"))) or \
        (before.role == "keyword" and before.up in ("DAY", "MONTH", "YEAR", "HOUR", "MINUTE", "SECOND"))
    if ends_value:
        return part[:code[-1]] + [Tok("word", "AS", role="keyword")] + part[code[-1]:]
    return part


def table_alias(part: list) -> list:
    out = []
    for i, x in enumerate(part):
        nxt = part[i + 1] if i + 1 < len(part) else None
        if word(x) == "AS" and isinstance(nxt, Tok) and nxt.up not in ("OF",):
            continue
        out.append(x)
    return out


def split_clauses(items: list) -> list[tuple[list, list]]:
    """Bir sorguyu SELECT, FROM, WHERE gibi bölümlere ayırır."""
    clauses: list = []
    i, in_merge, pending = 0, False, []

    def kw(k: int) -> str:
        return word(items[k]) if k < len(items) else ""

    while i < len(items):
        x = items[i]
        w, n = word(x), 0
        if isinstance(x, Tok) and x.text == ";":
            n, in_merge = 1, False
        elif w == "MERGE":
            n, in_merge = (2 if kw(i + 1) == "INTO" else 1), True
        elif w == "SELECT":
            n = 1
            while i + n < len(items) and isinstance(items[i + n], Tok) and \
                    (items[i + n].kind == "hint" or kw(i + n) in ("DISTINCT", "UNIQUE", "ALL")):
                n += 1
        elif w in ("GROUP", "ORDER", "START", "CONNECT"):
            n = 2
            if kw(i + 1) == "SIBLINGS" or kw(i + 2) == "NOCYCLE":
                n = 3
            if kw(i + 1) not in ("BY", "WITH", "SIBLINGS"):
                n = 0
        elif w in JOIN_WORDS:
            while kw(i + n) in JOIN_WORDS | {"OUTER"}:
                n += 1
                if kw(i + n - 1) == "JOIN":
                    break
            if kw(i + n - 1) != "JOIN":
                n = 0
        elif w in SETOPS:
            n = 2 if kw(i + 1) == "ALL" else 1
        elif w in ("INSERT", "DELETE"):
            n = 1
            while i + n < len(items) and isinstance(items[i + n], Tok) and items[i + n].kind == "hint":
                n += 1
            n += kw(i + n) in ("INTO", "FROM")
        elif w == "UPDATE":
            n = 1
            while i + n < len(items) and isinstance(items[i + n], Tok) and items[i + n].kind == "hint":
                n += 1
        elif w == "FOR" and kw(i + 1) == "UPDATE":
            n = 2
        elif w == "WHEN" and in_merge:
            n = 1
        elif w == "USING":
            n = 1 if in_merge else 0
        elif w in ("WITH", "FROM", "WHERE", "HAVING", "SET", "VALUES", "ON", "FETCH", "OFFSET", "RETURNING", "INTO"):
            n = 1
        if n:
            head = items[i:i + n]
            # Kendi satırındaki yorum, altındaki bölüme aittir.
            if clauses and pending:
                body = clauses[-1][1]
                while pending and body and body[-1] is pending[-1]:
                    body.pop()
                    pending.pop()
            clauses.append((head, []))
        else:
            if not clauses:
                clauses.append(([], []))
            clauses[-1][1].append(x)
            n = 1
        pending = []
        i += n
    return clauses


def format_sql(sql: str, s: FormatSettings | None = None) -> str:
    s = s or FormatSettings()
    toks = tokenize(sql)
    if not any(not t.is_comment for t in toks):
        return sql
    assign_roles(toks)
    p = Printer(s)
    p.block(build(toks), 0)
    return p.result()
