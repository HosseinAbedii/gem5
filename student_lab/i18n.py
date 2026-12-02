"""Locale selection for reports, the HTTP service and offline student tools."""
import json
import re
from collections.abc import Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cached_property, lru_cache
from pathlib import Path

LANGUAGES = ("fa", "en")
CATALOG_PATH = Path(__file__).resolve().parent / "assets/i18n/en.json"
_locale = ContextVar("classroom_locale", default="fa")


def language():
    return _locale.get()


def set_language(code):
    if code not in LANGUAGES:
        raise ValueError("Expected language 'fa' or 'en'.")
    return _locale.set(code)


@contextmanager
def using_language(code):
    token = set_language(code)
    try:
        yield
    finally:
        _locale.reset(token)


@lru_cache(maxsize=1)
def english():
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def tr(message):
    return english().get(message, message) if language()=="en" else message


def translated_values(value):
    """Translate application-owned catalogue values while preserving all machine keys."""
    if isinstance(value, dict):
        return {key:translated_values(item) for key,item in value.items()}
    if isinstance(value, tuple):
        return tuple(translated_values(item) for item in value)
    if isinstance(value, list):
        return [translated_values(item) for item in value]
    return english().get(value, value) if isinstance(value, str) else value


class LocalizedCatalog(Mapping):
    def __init__(self, source):
        self.source = source

    @cached_property
    def english_data(self):
        return translated_values(self.source)

    def __getitem__(self, key):
        data = self.english_data if language()=="en" else self.source
        return data[key]

    def __iter__(self):
        return iter(self.source)

    def __len__(self):
        return len(self.source)


@lru_cache(maxsize=2)
def _archived_messages(source):
    table = english() if source=="fa" else {v:k for k,v in english().items()}
    patterns = []
    for key,value in table.items():
        fields = re.split(r"(\{\d+\})",key)
        if len(fields)>1:
            pattern = "".join(r"(?P<v"+s[1:-1]+r">.*?)" if s.startswith("{") and s.endswith("}") else re.escape(s) for s in fields)
            patterns.append((re.compile(pattern,re.DOTALL),value))
    return table,patterns


def saved_message(message, source="fa"):
    """Read status text from both current and pre-localization run histories."""
    if source==language() or not message:
        return message
    table,patterns = _archived_messages(source)
    if message in table:
        return table[message]
    for pattern,value in patterns:
        match=pattern.fullmatch(message)
        if match:
            return re.sub(r"\{(\d+)\}",lambda m:match["v"+m[1]],value)
    # A simulator exit may append the untouched original gem5 log on the next line.
    first,sep,tail = message.partition("\n")
    if sep and tail:
        return saved_message(first+"\n",source)+tail
    return message
