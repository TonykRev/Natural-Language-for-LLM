"""Regex rules for AI-sounding Vietnamese, loaded from ``vnstyle/data/rules.json``."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from .genres import excluded_rules
from .lexicon import DATA_DIR
from .text import normalize

__all__ = ["Rule", "load_rules", "find_matches", "SEVERITY_WEIGHT", "rules_by_category"]

Severity = Literal["low", "medium", "high"]
SEVERITY_WEIGHT: dict[str, int] = {"low": 1, "medium": 2, "high": 3}
_FLAG_NAMES = {"IGNORECASE": re.IGNORECASE, "MULTILINE": re.MULTILINE, "DOTALL": re.DOTALL, "VERBOSE": re.VERBOSE}
_DEFAULT_PATH = DATA_DIR / "rules.json"


@dataclass
class Rule:
    """One detection rule. ``pattern`` is a Python regex, IGNORECASE unless ``case_sensitive``."""

    id: str
    category: str
    pattern: str
    severity: Severity
    why: str
    fix: str
    example_bad: str = ""
    example_good: str = ""
    genres: list[str] | None = None
    source: Literal["measured", "known"] = "known"
    flags: list[str] = field(default_factory=list)
    case_sensitive: bool = False
    evidence: dict[str, Any] | None = None
    strict_genre: bool = False

    def __post_init__(self) -> None:
        if self.severity not in SEVERITY_WEIGHT:
            raise ValueError(f"rule {self.id}: bad severity {self.severity!r}")
        if self.source not in ("measured", "known"):
            raise ValueError(f"rule {self.id}: bad source {self.source!r}")
        flags = 0 if self.case_sensitive else re.IGNORECASE
        for f in self.flags:
            flags |= _FLAG_NAMES[f.upper()]
        self._regex = re.compile(self.pattern, flags)

    @property
    def regex(self) -> re.Pattern[str]:
        return self._regex

    def applies_to(self, genre: str | None) -> bool:
        """A rule with ``genres=None`` applies everywhere; with no genre given, all rules apply.

        Exceptions: a ``strict_genre`` rule applies only when its genre is given, and a
        genre in :mod:`vnstyle.genres` may switch rules off (``excluded_rules``).
        """
        if self.strict_genre:
            return genre is not None and self.genres is not None and genre in self.genres
        if genre is not None and self.id in excluded_rules(genre):
            return False
        return genre is None or self.genres is None or genre in self.genres

    def to_dict(self) -> dict[str, Any]:
        """JSON-able dict of the rule (optional empty fields omitted)."""
        d = asdict(self)
        if not self.flags:
            d.pop("flags")
        if not self.case_sensitive:
            d.pop("case_sensitive")
        if self.evidence is None:
            d.pop("evidence")
        if not self.strict_genre:
            d.pop("strict_genre")
        return d


@lru_cache(maxsize=8)
def _load(path: str) -> tuple[Rule, ...]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    items = raw["rules"] if isinstance(raw, dict) else raw
    rules = tuple(Rule(**{k: v for k, v in r.items() if k in Rule.__dataclass_fields__}) for r in items)
    ids = [r.id for r in rules]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate rule ids in " + path)
    return rules


def load_rules(path: str | Path | None = None) -> list[Rule]:
    """Load (and cache) the rule list."""
    return list(_load(str(path or _DEFAULT_PATH)))


def rules_by_category(category: str | None = None, rules: list[Rule] | None = None) -> list[Rule]:
    """Rules filtered by category (all when ``category`` is None)."""
    rs = rules if rules is not None else load_rules()
    return [r for r in rs if category is None or r.category == category]


def _excerpt(text: str, start: int, end: int, width: int = 40) -> str:
    a = max(0, start - width)
    b = min(len(text), end + width)
    s = text[a:b].replace("\n", " ")
    return ("…" if a > 0 else "") + s.strip() + ("…" if b < len(text) else "")


def find_matches(text: str, rules: list[Rule] | None = None, genre: str | None = None) -> list[dict[str, Any]]:
    """Run all applicable rules on *text*.

    Returns hits sorted by position: ``{rule_id, category, severity, start, end,
    match, excerpt, why, fix}``. Positions are character offsets in the
    NFC-normalised text.
    """
    text = normalize(text)
    rs = rules if rules is not None else load_rules()
    hits: list[dict[str, Any]] = []
    for r in rs:
        if not r.applies_to(genre):
            continue
        for m in r.regex.finditer(text):
            if m.end() == m.start():
                continue
            s, e = m.start(), m.end()
            # Trim leading whitespace/punctuation eaten by anchors like (?:^|[.!?]\s*).
            matched = text[s:e]
            lead = len(matched) - len(matched.lstrip(" \t\n.!?"))
            s += lead
            hits.append(
                {
                    "rule_id": r.id,
                    "category": r.category,
                    "severity": r.severity,
                    "start": s,
                    "end": e,
                    "match": text[s:e],
                    "excerpt": _excerpt(text, s, e),
                    "why": r.why,
                    "fix": r.fix,
                }
            )
    hits.sort(key=lambda h: (h["start"], h["rule_id"]))
    return hits
