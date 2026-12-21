"""Per-document style metrics and their aggregation.

``compute(text)`` returns a flat dict of numbers (keys in English snake_case).
Units: ``*_per_1k`` = per 1000 syllables of body text; ``*_per_sent`` = per
sentence; ``*_share`` = fraction in [0, 1]. Headings are excluded from the body
(counted only in ``heading_lines``). Documents under 50 syllables are still
measured but get ``short=True``.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable
from statistics import mean
from typing import Any

from .lexicon import count_group, load_lexicon, opening_item
from .text import (
    find_bold,
    is_bullet_line,
    is_heading_line,
    normalize,
    split_line,
    split_lines,
    strip_markdown,
    tokenize,
)

__all__ = ["METRIC_KEYS", "SHORT_DOC_WORDS", "compute", "aggregate", "percentile", "sd"]

SHORT_DOC_WORDS = 50

METRIC_KEYS: tuple[str, ...] = (
    "n_chars", "n_words", "n_sentences", "n_paragraphs",
    "sent_len_mean", "sent_len_sd", "sent_len_cv", "sent_len_p10", "sent_len_p90",
    "short_sent_share", "long_sent_share",
    "para_sent_mean", "para_sent_cv", "para_words_cv",
    "connector_per_1k", "para_open_connector_share", "sent_open_connector_share",
    "stock_phrase_per_1k", "hedge_per_1k", "intensifier_per_1k",
    "duoc_per_1k", "bi_per_1k",
    "first_person_per_1k", "second_person_per_1k", "colloquial_per_1k",
    "bullet_line_share", "heading_lines", "bold_per_1k",
    "comma_per_sent", "colon_per_1k", "semicolon_per_1k", "exclam_per_sent", "question_per_sent",
    "ellipsis_per_1k", "dash_per_1k", "quote_per_1k", "paren_per_1k", "digit_token_share",
    "mattr_100", "repeated_opener_share", "triad_per_1k",
)

_TRIAD_EL = r"[^\W\d_][\w\-]*(?:[ \t]+[\w\-]+){0,3}"
_TRIAD_RE = re.compile(
    r"(?<![\w,])" + _TRIAD_EL + r",[ \t]+" + _TRIAD_EL + r",?[ \t]+(?:và|hoặc|cùng|lẫn)[ \t]+[\w\-]+",
    re.IGNORECASE,
)
_CLAUSE_SPLIT_RE = re.compile(r"[,;:]")


def percentile(values: list[float], q: float) -> float:
    """Linear-interpolated percentile, ``q`` in [0, 100]. Empty -> 0.0."""
    if not values:
        return 0.0
    v = sorted(values)
    if len(v) == 1:
        return float(v[0])
    k = (len(v) - 1) * q / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    return float(v[lo] + (v[hi] - v[lo]) * (k - lo))


def sd(values: list[float]) -> float:
    """Sample standard deviation (n-1); 0.0 for fewer than two values."""
    n = len(values)
    if n < 2:
        return 0.0
    m = sum(values) / n
    return math.sqrt(sum((x - m) ** 2 for x in values) / (n - 1))


def _cv(values: list[float]) -> float:
    if not values:
        return 0.0
    m = sum(values) / len(values)
    return sd(values) / m if m else 0.0


def _mattr(tokens: list[str], window: int = 100) -> float:
    if not tokens:
        return 0.0
    if len(tokens) <= window:
        return len(set(tokens)) / len(tokens)
    counts = Counter(tokens[:window])
    ttrs = [len(counts) / window]
    for i in range(window, len(tokens)):
        out = tokens[i - window]
        counts[out] -= 1
        if counts[out] == 0:
            del counts[out]
        counts[tokens[i]] += 1
        ttrs.append(len(counts) / window)
    return sum(ttrs) / len(ttrs)


def _rate(count: float, n_words: int) -> float:
    return count * 1000.0 / n_words if n_words else 0.0


def compute(text: str, lexicon: dict[str, tuple[str, ...]] | None = None) -> dict[str, Any]:
    """Compute all style metrics for one document. See module docstring for units."""
    lex = lexicon or load_lexicon()
    text = normalize(text)
    lines = split_lines(text)
    heading_lines = sum(1 for ln in lines if is_heading_line(ln))
    body_lines = [ln for ln in lines if not is_heading_line(ln)]
    bullet_lines = sum(1 for ln in body_lines if is_bullet_line(ln))
    clean_lines = [strip_markdown(ln) for ln in body_lines]
    body = "\n".join(clean_lines)
    body_lower = body.lower()

    tokens = tokenize(body)
    n_words = len(tokens)

    # Sentences, kept per paragraph.
    para_sents: list[list[str]] = [[s for s in split_line(ln) if tokenize(s)] for ln in clean_lines]
    para_sents = [ps for ps in para_sents if ps]
    sentences = [s for ps in para_sents for s in ps]
    sent_tokens = [tokenize(s) for s in sentences]
    sent_lens = [float(len(t)) for t in sent_tokens]
    n_sent = len(sentences)
    n_para = len(para_sents)

    # Paragraph shape.
    para_n_sent = [float(len(ps)) for ps in para_sents]
    para_n_words = [float(sum(len(tokenize(s)) for s in ps)) for ps in para_sents]

    # Connectors.
    clause_open = 0
    for s in sentences:
        for clause in _CLAUSE_SPLIT_RE.split(s):
            if clause.strip() and opening_item(clause, "connectors", lex):
                clause_open += 1
    sent_open = sum(1 for s in sentences if opening_item(s, "connectors", lex))
    para_open = sum(1 for ps in para_sents if opening_item(ps[0], "connectors", lex))

    # Punctuation (computed on body without markdown markers).
    no_num = re.sub(r"(?<=\d)[,.:](?=\d)", "", body)  # 3,5 / 1.000 / 10:30
    commas = no_num.count(",")
    colons = no_num.count(":")
    semis = body.count(";")
    exclam = body.count("!")
    quest = body.count("?")
    ellipsis = len(re.findall(r"\.{3,}|…", body))
    dashes = 0
    for ln in body_lines:
        core = re.sub(r"^\s*(?:[-*•+–]|\d{1,3}[.)])\s+", "", ln)
        dashes += core.count("–") + core.count("—") + len(re.findall(r"(?<=\S) - (?=\S)", core))
    quotes = body.count("“") + body.count("«") + body.count('"') / 2.0
    parens = body.count("(")
    digit_toks = sum(1 for t in tokens if any(c.isdigit() for c in t))
    bold = sum(len(find_bold(ln)) for ln in body_lines)

    # Repeated two-syllable openers.
    openers = [tuple(t[:2]) for t in sent_tokens if len(t) >= 2]
    oc = Counter(openers)
    repeated = sum(1 for o in openers if oc[o] > 1)

    triads = len(_TRIAD_RE.findall(body))

    m: dict[str, Any] = {
        "n_chars": len(text),
        "n_words": n_words,
        "n_sentences": n_sent,
        "n_paragraphs": n_para,
        "sent_len_mean": mean(sent_lens) if sent_lens else 0.0,
        "sent_len_sd": sd(sent_lens),
        "sent_len_cv": _cv(sent_lens),
        "sent_len_p10": percentile(sent_lens, 10),
        "sent_len_p90": percentile(sent_lens, 90),
        "short_sent_share": (sum(1 for x in sent_lens if x < 8) / n_sent) if n_sent else 0.0,
        "long_sent_share": (sum(1 for x in sent_lens if x > 35) / n_sent) if n_sent else 0.0,
        "para_sent_mean": mean(para_n_sent) if para_n_sent else 0.0,
        "para_sent_cv": _cv(para_n_sent),
        "para_words_cv": _cv(para_n_words),
        "connector_per_1k": _rate(clause_open, n_words),
        "para_open_connector_share": para_open / n_para if n_para else 0.0,
        "sent_open_connector_share": sent_open / n_sent if n_sent else 0.0,
        "stock_phrase_per_1k": _rate(count_group(body_lower, "stock_phrases", lex), n_words),
        "hedge_per_1k": _rate(count_group(body_lower, "hedges", lex), n_words),
        "intensifier_per_1k": _rate(count_group(body_lower, "intensifiers", lex), n_words),
        "duoc_per_1k": _rate(tokens.count("được"), n_words),
        "bi_per_1k": _rate(tokens.count("bị"), n_words),
        "first_person_per_1k": _rate(count_group(body_lower, "first_person", lex), n_words),
        "second_person_per_1k": _rate(count_group(body_lower, "second_person", lex), n_words),
        "colloquial_per_1k": _rate(count_group(body_lower, "colloquial", lex), n_words),
        "bullet_line_share": bullet_lines / len(body_lines) if body_lines else 0.0,
        "heading_lines": heading_lines,
        "bold_per_1k": _rate(bold, n_words),
        "comma_per_sent": commas / n_sent if n_sent else 0.0,
        "colon_per_1k": _rate(colons, n_words),
        "semicolon_per_1k": _rate(semis, n_words),
        "exclam_per_sent": exclam / n_sent if n_sent else 0.0,
        "question_per_sent": quest / n_sent if n_sent else 0.0,
        "ellipsis_per_1k": _rate(ellipsis, n_words),
        "dash_per_1k": _rate(dashes, n_words),
        "quote_per_1k": _rate(quotes, n_words),
        "paren_per_1k": _rate(parens, n_words),
        "digit_token_share": digit_toks / n_words if n_words else 0.0,
        "mattr_100": _mattr(tokens, 100),
        "repeated_opener_share": repeated / n_sent if n_sent else 0.0,
        "triad_per_1k": _rate(triads, n_words),
        "short": n_words < SHORT_DOC_WORDS,
    }
    return m


def paragraph_openers(text: str, lexicon: dict[str, tuple[str, ...]] | None = None) -> list[str]:
    """Connector (lower-cased) opening each paragraph, for paragraphs that open with one."""
    lex = lexicon or load_lexicon()
    out: list[str] = []
    for ln in split_lines(text):
        if is_heading_line(ln):
            continue
        item = opening_item(strip_markdown(ln), "connectors", lex)
        if item:
            out.append(item.lower())
    return out


def aggregate(rows: Iterable[dict[str, Any]], keys: Iterable[str] | None = None) -> dict[str, dict[str, float]]:
    """Summarise per-document metric dicts: ``{metric: {n, mean, sd, p10, p50, p90}}``.

    Booleans (``short``) and non-numeric values are skipped.
    """
    rows = list(rows)
    if keys is None:
        keys = [k for k in METRIC_KEYS] + sorted(
            {k for r in rows for k, v in r.items() if k not in METRIC_KEYS and isinstance(v, (int, float)) and not isinstance(v, bool)}
        )
    out: dict[str, dict[str, float]] = {}
    for k in keys:
        vals = [float(r[k]) for r in rows if isinstance(r.get(k), (int, float)) and not isinstance(r.get(k), bool)]
        out[k] = {
            "n": len(vals),
            "mean": (sum(vals) / len(vals)) if vals else 0.0,
            "sd": sd(vals),
            "p10": percentile(vals, 10),
            "p50": percentile(vals, 50),
            "p90": percentile(vals, 90),
        }
    return out
