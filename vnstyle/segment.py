"""Optional word segmentation (tách từ ghép) with underthesea or pyvi.

By default every metric in vnstyle counts **syllables** (whitespace tokens),
and the scoring model, the rules and the packaged human profile all assume
that. Segmentation never changes the score. When a tokenizer is chosen it adds
a separate block of word-level numbers (:func:`word_metrics`), and lets
:mod:`vnstyle.contrast` count n-grams of words instead of syllables.

Backends:

* ``syllable`` (default): :func:`vnstyle.text.tokenize`, no extra package.
* ``underthesea``: ``underthesea.word_tokenize`` (``pip install "vnstyle[underthesea]"``).
* ``pyvi``: ``pyvi.ViTokenizer.tokenize`` (``pip install "vnstyle[pyvi]"``).

A word of several syllables is returned joined by ``_`` and lower-cased
(``xe_buýt``); punctuation tokens are dropped.
"""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable
from functools import lru_cache
from statistics import mean
from typing import Any

from .metrics import _mattr, sd
from .text import is_heading_line, normalize, split_lines, split_sentences, strip_markdown, tokenize

__all__ = [
    "TOKENIZERS",
    "DEFAULT_TOKENIZER",
    "WORD_METRIC_KEYS",
    "TokenizerUnavailable",
    "available",
    "get_tokenizer",
    "register_tokenizer",
    "word_tokenize",
    "word_metrics",
]

DEFAULT_TOKENIZER = "syllable"
TOKENIZERS: tuple[str, ...] = ("syllable", "underthesea", "pyvi")

WORD_METRIC_KEYS: tuple[str, ...] = (
    "n_lex_words", "syll_per_word", "compound_share", "mattr_100_words",
    "sent_len_words_mean", "sent_len_words_sd",
)

_EDGE_RE = re.compile(r"^[^\w]+|[^\w]+$")
_INSTALL = {"underthesea": 'pip install "vnstyle[underthesea]"', "pyvi": 'pip install "vnstyle[pyvi]"'}


class TokenizerUnavailable(RuntimeError):
    """The chosen backend is not installed."""


def _syllable(text: str) -> list[str]:
    return tokenize(text)


def _underthesea(text: str) -> list[str]:
    try:
        from underthesea import word_tokenize as wt
    except ImportError as e:  # pragma: no cover - depends on the environment
        raise TokenizerUnavailable(f"chưa cài underthesea: {_INSTALL['underthesea']}") from e
    return [w.replace(" ", "_") for w in wt(text)]


def _pyvi(text: str) -> list[str]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)  # old regex literals inside pyvi
            from pyvi import ViTokenizer
    except ImportError as e:  # pragma: no cover - depends on the environment
        raise TokenizerUnavailable(f"chưa cài pyvi: {_INSTALL['pyvi']}") from e
    return ViTokenizer.tokenize(text).split()


_BACKENDS: dict[str, Callable[[str], list[str]]] = {
    "syllable": _syllable, "underthesea": _underthesea, "pyvi": _pyvi,
}


def register_tokenizer(name: str, fn: Callable[[str], list[str]]) -> None:
    """Add a backend: ``fn(text) -> raw tokens`` (multi-syllable words joined by ``_`` or spaces)."""
    _BACKENDS[name] = fn
    _cached.cache_clear()


def get_tokenizer(name: str | None) -> Callable[[str], list[str]]:
    name = name or DEFAULT_TOKENIZER
    if name not in _BACKENDS:
        raise ValueError(f"không có bộ tách từ '{name}' (có: {', '.join(_BACKENDS)})")
    return _BACKENDS[name]


def available(name: str) -> bool:
    """True if the backend can run here (package installed)."""
    try:
        get_tokenizer(name)("thử")
        return True
    except (TokenizerUnavailable, ValueError):
        return False


@lru_cache(maxsize=4096)
def _cached(name: str, text: str) -> tuple[str, ...]:
    out = []
    for raw in get_tokenizer(name)(text):
        t = _EDGE_RE.sub("", raw.strip().replace(" ", "_")).strip("_")
        if t:
            out.append(t.lower())
    return tuple(out)


def word_tokenize(text: str, tokenizer: str | None = None) -> list[str]:
    """Word tokens of *text*: lower-case, compounds joined by ``_``, no punctuation."""
    return list(_cached(tokenizer or DEFAULT_TOKENIZER, normalize(text)))


def word_metrics(text: str, tokenizer: str | None = None) -> dict[str, Any]:
    """Word-level numbers for one text (headings and markdown removed, as in :func:`vnstyle.metrics.compute`).

    * ``n_lex_words``: number of words; ``syll_per_word``: syllables per word;
    * ``compound_share``: share of words with two or more syllables;
    * ``mattr_100_words``: MATTR over words (window 100);
    * ``sent_len_words_mean`` / ``_sd``: sentence length in words.
    """
    name = tokenizer or DEFAULT_TOKENIZER
    body = "\n".join(strip_markdown(ln) for ln in split_lines(normalize(text)) if not is_heading_line(ln))
    sent_toks = [word_tokenize(s, name) for s in split_sentences(body)]
    sent_toks = [t for t in sent_toks if t]
    words = [w for t in sent_toks for w in t]
    n = len(words)
    sylls = sum(w.count("_") + 1 for w in words)
    lens = [float(len(t)) for t in sent_toks]
    return {
        "tokenizer": name,
        "n_lex_words": n,
        "syll_per_word": sylls / n if n else 0.0,
        "compound_share": sum(1 for w in words if "_" in w) / n if n else 0.0,
        "mattr_100_words": _mattr(words),
        "sent_len_words_mean": mean(lens) if lens else 0.0,
        "sent_len_words_sd": sd(lens),
    }
