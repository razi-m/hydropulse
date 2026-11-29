"""Remove local paths, phone numbers and secrets-looking text from report strings."""

import re
from pathlib import Path

MAX_TEXT = 300
_PATHS = re.compile(r"(?:(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\|(?<![\w/])/(?:home|Users|mnt|tmp|var)/)"
                    r"[^\"'\r\n,;)]*")
_URL_AUTH = re.compile(r"([a-z][a-z0-9+.-]*://)[^/\s\"']+@", re.IGNORECASE)
_URL_QUERY = re.compile(r"(https?://[^\s\"'?]+)\?[^\s\"']*", re.IGNORECASE)
_PHONE = re.compile(r"(?<![\w.-])\+?(?:91[ -]?)?[6-9]\d{4}[ -]?\d{5}(?![\w.-])")
_SECRET = re.compile(r"\b(?:sb_secret_[\w-]+|eyJ[\w-]{10,}\.[\w-]+\.[\w-]+|AC[0-9a-f]{32}|"
                     r"(?:password|token|secret|apikey)=\S+)", re.IGNORECASE)


def text(value: str, roots=()) -> str:
    for root in sorted((str(r) for r in (*roots, Path.home())), key=len, reverse=True):
        for form in (root.replace("\\", "\\\\"), root, root.replace("\\", "/")):
            value = value.replace(form, "<dir>")
    value = _URL_AUTH.sub(r"\1<redacted>@", value)
    value = _URL_QUERY.sub(r"\1?<redacted>", value)
    value = _SECRET.sub("<secret>", value)
    value = _PATHS.sub("<path>", value)
    value = _PHONE.sub("<phone>", value)
    return value[:MAX_TEXT]


def tree(value, roots=()):
    if isinstance(value, str):
        return text(value, roots)
    if isinstance(value, dict):
        return {text(str(k), roots): tree(v, roots) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [tree(v, roots) for v in value]
    return value
