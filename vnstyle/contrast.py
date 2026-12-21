"""Contrast n-gram usage between two corpora.

Method: weighted log-odds ratio with an informative Dirichlet prior
(Monroe, Colaresi & Quinn 2008, "Fightin' Words"). The prior for each n-gram is
its count in the pooled corpus (A+B) scaled by ``prior_scale``. For n-gram *w*::

    delta_w = log((yA+a)/(nA+a0-yA-a)) - log((yB+a)/(nB+a0-yB-a))
    var_w   = 1/(yA+a) + 1/(yB+a)
    z_w     = delta_w / sqrt(var_w)

Positive z leans to corpus A, negative to B. n-grams (1–3 syllables, never
crossing a sentence boundary) are computed per order n, because totals differ by
order. N-grams with fewer than ``min_count`` pooled occurrences or present in
fewer than ``min_docs`` documents are dropped.

With ``tokenizer="underthesea"`` or ``"pyvi"`` (see :mod:`vnstyle.segment`) the
units are words instead of syllables (``xe_buýt`` is one unit) and ``per_1k_*``
is per 1000 words.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterable
from typing import Any

from .text import split_sentences, tokenize

__all__ = ["doc_ngrams", "count_corpus", "contrast", "contrast_texts"]


def doc_ngrams(text: str, n_max: int = 3, tokenizer: str | None = None) -> Counter[tuple[str, ...]]:
    """Counter of 1..n_max-unit n-grams in one text (within sentences); units are syllables by default."""
    c: Counter[tuple[str, ...]] = Counter()
    tok: Callable[[str], list[str]] = tokenize
    if tokenizer and tokenizer != "syllable":
        from functools import partial

        from .segment import word_tokenize

        tok = partial(word_tokenize, tokenizer=tokenizer)
    for sent in split_sentences(text):
        toks = tok(sent)
        for n in range(1, n_max + 1):
            for i in range(len(toks) - n + 1):
                c[tuple(toks[i:i + n])] += 1
    return c


def count_corpus(
    texts: Iterable[str], n_max: int = 3, tokenizer: str | None = None
) -> tuple[Counter[tuple[str, ...]], Counter[tuple[str, ...]], int]:
    """Return (total counts, document frequency, number of units) for a corpus."""
    total: Counter[tuple[str, ...]] = Counter()
    df: Counter[tuple[str, ...]] = Counter()
    n_words = 0
    for t in texts:
        c = doc_ngrams(t, n_max, tokenizer)
        total.update(c)
        df.update(c.keys())
        n_words += sum(v for k, v in c.items() if len(k) == 1)
    return total, df, n_words


def contrast(
    texts_a: Iterable[str],
    texts_b: Iterable[str],
    top: int = 50,
    n_max: int = 3,
    min_count: int = 5,
    min_docs: int = 3,
    prior_scale: float = 1.0,
    label_a: str = "a",
    label_b: str = "b",
    tokenizer: str | None = None,
) -> dict[str, Any]:
    """Compare two corpora; return the ``top`` n-grams leaning to each side.

    Result: ``{"method", "params", label_a: [...], label_b: [...]}``; each item is
    ``{"ngram", "n", "z", "count_a", "count_b", "per_1k_a", "per_1k_b"}`` where
    ``per_1k_*`` is occurrences per 1000 syllables of that corpus.
    """
    ca, dfa, wa = count_corpus(texts_a, n_max, tokenizer)
    cb, dfb, wb = count_corpus(texts_b, n_max, tokenizer)
    results: list[dict[str, Any]] = []
    for n in range(1, n_max + 1):
        keys = {k for k in ca if len(k) == n} | {k for k in cb if len(k) == n}
        na = sum(ca[k] for k in keys)
        nb = sum(cb[k] for k in keys)
        n_pool = na + nb
        if not na or not nb:
            continue
        a0 = prior_scale * n_pool
        for k in keys:
            ya, yb = ca[k], cb[k]
            if ya + yb < min_count or dfa[k] + dfb[k] < min_docs:
                continue
            a = prior_scale * (ya + yb)
            delta = math.log((ya + a) / (na + a0 - ya - a)) - math.log((yb + a) / (nb + a0 - yb - a))
            var = 1.0 / (ya + a) + 1.0 / (yb + a)
            z = delta / math.sqrt(var)
            results.append(
                {
                    "ngram": " ".join(k),
                    "n": n,
                    "z": round(z, 3),
                    "count_a": ya,
                    "count_b": yb,
                    "per_1k_a": round(ya * 1000.0 / wa, 3) if wa else 0.0,
                    "per_1k_b": round(yb * 1000.0 / wb, 3) if wb else 0.0,
                }
            )
    results.sort(key=lambda r: r["z"], reverse=True)
    lean_a = [r for r in results if r["z"] > 0][:top]
    lean_b = sorted((r for r in results if r["z"] < 0), key=lambda r: r["z"])[:top]
    return {
        "method": "weighted log-odds, informative Dirichlet prior (Monroe et al. 2008)",
        "params": {"n_max": n_max, "min_count": min_count, "min_docs": min_docs, "prior_scale": prior_scale},
        "labels": {"a": label_a, "b": label_b},
        "n_words": {label_a: wa, label_b: wb},
        "unit": "syllable" if not tokenizer or tokenizer == "syllable" else f"word:{tokenizer}",
        label_a: lean_a,
        label_b: lean_b,
    }


def contrast_texts(human: list[str], ai: list[str], top: int = 50, **kw: Any) -> dict[str, Any]:
    """Convenience wrapper: human corpus vs AI corpus, labelled ``human`` / ``ai``."""
    return contrast(human, ai, top=top, label_a="human", label_b="ai", **kw)
