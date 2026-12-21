"""Learned score: a small logistic model over rule densities and metric z-scores.

The model is plain JSON (``vnstyle/data/model.json``): feature names, weights and
a bias, trained by ``scripts/train_model.py`` (pure Python, no numpy). Scoring is
a dot product, so every point of the score can be traced back to a rule or a
metric (see :func:`contributions`).

Features (all computed against the human profile of the text's genre):

* ``rule:<id>``: ``log(1 + weighted hits per 1000 syllables)`` for each rule,
  with the length floored at 100 syllables (same density as the checker).
* ``z:<metric>``: ``(value - human p50) / (human p90 - human p10)``, clipped to
  ±4; 0 for texts under 50 syllables, when the metric is not in the profile,
  or when the genre ignores it (see :mod:`vnstyle.genres`; none of the 7
  measured genres ignores any metric).

Size counts (characters, syllables, sentences, paragraphs) are left out on
purpose: AI and human sets differ in length for reasons that are not style.
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path
from typing import Any

from .genres import ignored_metrics
from .lexicon import DATA_DIR
from .metrics import METRIC_KEYS, SHORT_DOC_WORDS
from .rules import SEVERITY_WEIGHT

__all__ = [
    "SIZE_KEYS", "Z_CLIP", "feature_vector", "load_model", "default_model_path",
    "predict", "contributions", "sigmoid",
]

SIZE_KEYS = frozenset({"n_chars", "n_words", "n_sentences", "n_paragraphs"})
Z_CLIP = 4.0
_SPREAD_FLOOR = 1e-6


def sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


def default_model_path() -> Path:
    """``$VNSTYLE_MODEL`` if set, else ``vnstyle/data/model.json``."""
    env = os.environ.get("VNSTYLE_MODEL")
    return Path(env) if env else DATA_DIR / "model.json"


@lru_cache(maxsize=4)
def _load(path: str, mtime: float) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_model(path: str | Path | None = None) -> dict[str, Any] | None:
    """The scoring model, or None if the file does not exist."""
    p = Path(path) if path else default_model_path()
    if not p.is_file():
        return None
    return _load(str(p), p.stat().st_mtime)


def _block(profile: dict[str, Any] | None, genre: str | None, min_docs: int = 5) -> dict[str, Any]:
    if not profile:
        return {}
    g = (profile.get("groups") or {}).get(genre or "")
    if g and g.get("n_docs", 0) - g.get("n_short", 0) >= min_docs:
        return g.get("metrics", {})
    return (profile.get("overall") or {}).get("metrics", {})


def feature_vector(
    metrics: dict[str, Any],
    findings: Iterable[dict[str, Any]],
    profile: dict[str, Any] | None,
    genre: str | None,
    rule_ids: Iterable[str],
) -> dict[str, float]:
    """Named features for one text (see the module docstring)."""
    feats: dict[str, float] = {}
    n = max(int(metrics.get("n_words", 0)), 100)
    weights: dict[str, float] = {}
    for h in findings:
        weights[h["rule_id"]] = weights.get(h["rule_id"], 0.0) + SEVERITY_WEIGHT[h["severity"]]
    for rid in rule_ids:
        feats[f"rule:{rid}"] = math.log1p(weights.get(rid, 0.0) * 1000.0 / n)
    stats = _block(profile, genre)
    short = int(metrics.get("n_words", 0)) < SHORT_DOC_WORDS
    ignore = ignored_metrics(genre)
    for k in METRIC_KEYS:
        if k in SIZE_KEYS:
            continue
        z = 0.0
        s = stats.get(k)
        if s and not short and k not in ignore and isinstance(metrics.get(k), (int, float)):
            spread = max(float(s["p90"]) - float(s["p10"]), abs(float(s.get("sd", 0.0))), _SPREAD_FLOOR)
            z = (float(metrics[k]) - float(s["p50"])) / spread
            z = max(-Z_CLIP, min(Z_CLIP, z))
        feats[f"z:{k}"] = z
    return feats


def contributions(model: dict[str, Any], feats: dict[str, float]) -> list[tuple[str, float]]:
    """``(feature, weight * value)`` for non-zero terms, largest push toward AI first."""
    w = model["weights"]
    out = [(k, w[k] * feats.get(k, 0.0)) for k in model["features"]]
    out = [(k, v) for k, v in out if abs(v) > 1e-9]
    out.sort(key=lambda kv: -kv[1])
    return out


def predict(model: dict[str, Any], feats: dict[str, float]) -> float:
    """Probability-like score in [0, 1] that the text reads as AI-written."""
    w = model["weights"]
    x = model.get("bias", 0.0) + sum(w[k] * feats.get(k, 0.0) for k in model["features"])
    return sigmoid(x)
