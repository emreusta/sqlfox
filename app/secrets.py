"""SQL içindeki parola ve anahtarları maskeler."""
import re

_SECRETS = [
    (re.compile(r"(identified\s+by\s+)(\"[^\"]*\"|\S+)", re.I), r"\1***"),
    (re.compile(r"((?:password|passwd|parola|sifre|şifre|api_?key|token|secret)\w*\s*(?:=|:=|=>)\s*)('[^']*'|\"[^\"]*\")", re.I), r"\1'***'"),
    (re.compile(r"\b(AIza[\w-]{30,}|sk-[\w-]{20,}|gh[pousr]_\w{30,})"), "***"),
    (re.compile(r"(\w+)/([^\s/@']+)@(//)?([\w.-]+[:/])"), r"\1/***@\3\4"),
]


def mask(text: str) -> tuple[str, int]:
    n = 0
    for rx, rep in _SECRETS:
        text, k = rx.subn(rep, text)
        n += k
    return text, n
