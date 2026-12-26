"""Oracle SQL'i parçalara (token) ayırır. Hiçbir karakter kaybolmaz."""
import re
from dataclasses import dataclass

_SPEC = [
    ("ws", r"\s+"),
    ("hint", r"/\*\+.*?\*/|--\+[^\n]*"),
    ("block", r"/\*.*?\*/"),
    ("line", r"--[^\n]*"),
    ("string", r"[nN]?[qQ]'(?:\[.*?\]|\{.*?\}|\(.*?\)|<.*?>|(?P<qd>[^\s\[\{\(<]).*?(?P=qd))'|[nN]?'(?:[^']|'')*'"),
    ("quoted", r'"[^"]*"'),
    ("number", r"(?:\d+(?:\.(?!\.)\d*)?|\.\d+)(?:[eE][+-]?\d+)?"),
    ("bind", r"[:&]{1,2}\w+"),
    ("word", r"[^\W\d][\w$#]*"),
    ("outer", r"\(\s*\+\s*\)"),
    ("op", r"<=|>=|<>|!=|\^=|\|\||:=|=>|\*\*|[-+*/=<>@%]"),
    ("punct", r"[(),;.]"),
]
_RX = re.compile("|".join(f"(?P<{n}>{p})" for n, p in _SPEC), re.S)
_UP = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
_LOW = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def upper(s: str) -> str:
    """Yalnızca ASCII: 'ı' -> 'I' gibi bir dönüşüm adı değiştirirdi."""
    return s.translate(_UP)


def lower(s: str) -> str:
    return s.translate(_LOW)


class LexError(ValueError):
    pass


@dataclass
class Tok:
    kind: str
    text: str
    pos: int = 0
    line: int = 1
    own_line: bool = False  # yorum kendi satırında mı başlıyor
    role: str = ""          # keyword, function, table, column

    @property
    def up(self) -> str:
        return upper(self.text) if self.kind == "word" else self.text

    @property
    def is_comment(self) -> bool:
        return self.kind in ("line", "block")


def tokenize(sql: str) -> list[Tok]:
    sql = sql.replace("\r\n", "\n")
    out, pos, line, fresh = [], 0, 1, True
    while pos < len(sql):
        m = _RX.match(sql, pos)
        if not m:
            raise LexError(f"{line}. satırda anlaşılamayan karakter: {sql[pos]!r}")
        kind = next(n for n, _ in _SPEC if m.group(n) is not None)
        text = m.group()
        if kind == "ws":
            fresh = fresh or "\n" in text
        else:
            out.append(Tok(kind, text, pos, line, fresh))
            fresh = False
        line += text.count("\n")
        pos = m.end()
    return out
