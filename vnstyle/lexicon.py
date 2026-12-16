"""Load ``vnstyle/data/lexicon.json`` and match its word groups in text."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .text import normalize

__all__ = ["DATA_DIR", "load_lexicon", "group_regex", "count_group", "starts_with_group", "opening_item"]

DATA_DIR = Path(__file__).resolve().parent / "data"
_DEFAULT_PATH = DATA_DIR / "lexicon.json"


@lru_cache(maxsize=8)
def _load(path: str) -> dict[str, tuple[str, ...]]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    groups = raw.get("groups", raw)
    out: dict[str, tuple[str, ...]] = {}
    for name, val in groups.items():
        items = val.get("items", []) if isinstance(val, dict) else list(val)
        out[name] = tuple(normalize(str(i)).strip() for i in items if str(i).strip())
    return out


def load_lexicon(path: str | Path | None = None) -> dict[str, tuple[str, ...]]:
    """Return ``{group_name: (item, ...)}``. Cached per path."""
    return _load(str(path or _DEFAULT_PATH))


def _item_pattern(item: str) -> str:
    parts = [p.strip() for p in item.lower().split("...")]
    chunks = [r"\s+".join(re.escape(w) for w in p.split()) for p in parts if p]
    # '...' in an item is a gap of up to 80 chars inside one sentence.
    return r"[^.!?\n]{1,80}?".join(chunks)


@lru_cache(maxsize=64)
def _compiled(items: tuple[str, ...]) -> re.Pattern[str]:
    ordered = sorted(set(items), key=lambda s: (-len(s), s))
    alt = "|".join(_item_pattern(i) for i in ordered if i)
    return re.compile(r"(?<!\w)(?:" + alt + r")(?!\w)", re.IGNORECASE)


def group_regex(group: str, lexicon: dict[str, tuple[str, ...]] | None = None) -> re.Pattern[str]:
    """Compiled regex matching any item of *group* (longest first, whole syllables)."""
    lex = lexicon or load_lexicon()
    return _compiled(tuple(lex.get(group, ())))


def count_group(text: str, group: str, lexicon: dict[str, tuple[str, ...]] | None = None) -> int:
    """Number of non-overlapping matches of *group* items in *text*."""
    lex = lexicon or load_lexicon()
    if not lex.get(group):
        return 0
    return sum(1 for _ in group_regex(group, lex).finditer(text))


def opening_item(fragment: str, group: str, lexicon: dict[str, tuple[str, ...]] | None = None) -> str | None:
    """If *fragment* starts with an item of *group*, return that item as written (else None).

    Leading quotes, dashes and markdown bullets/bold are ignored.
    """
    lex = lexicon or load_lexicon()
    if not lex.get(group):
        return None
    s = re.sub(r"^[\s\"“‘«(\[\-–—*•#]+", "", fragment)
    m = group_regex(group, lex).match(s)
    return m.group(0) if m else None


def starts_with_group(fragment: str, group: str, lexicon: dict[str, tuple[str, ...]] | None = None) -> bool:
    """True if *fragment* opens with an item of *group*."""
    return opening_item(fragment, group, lexicon) is not None
