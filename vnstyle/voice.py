"""Personal voice profiles built from a user's own writing.

Stored as JSON under ``$VNSTYLE_HOME/profiles/<name>.json`` (default
``~/.vnstyle``). Same shape as a corpus profile (see :mod:`vnstyle.profile`)
plus ``name``, ``kind="voice"``, ``n_samples``, ``warnings`` and
``rule_rates`` (hits per 1000 syllables of each rule in the samples). Sample
texts themselves are never stored, only numbers.

Voice distance (:func:`voice_distance`), used by ``check(..., voice=...)``:

* For each style metric, ``z = (value - p50) / spread`` against the voice
  profile, where ``spread = max(p90 - p10, floor)`` and ``floor`` is a fixed
  minimum per unit (:func:`spread_floor`), so a profile built from few samples
  does not blow up small differences.
* ``score = round(100 * mean(min(|z|, 2)) / 2)``: 0 means the text sits on your
  median everywhere, 100 means every metric is far outside your usual range.
  A text inside your p10–p90 band on every metric scores about 10–20.
* Metrics with ``|z| > 0.5`` (roughly outside your p10–p90 band) are listed as
  ``flags``, largest first, with a plain-language comparison.

The AI score of :func:`vnstyle.checker.check` is not changed by a voice; the
voice block is added next to it.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .io import Doc, read_doc
from .metrics import METRIC_KEYS, SHORT_DOC_WORDS
from .profile import METRIC_LABELS_VI, build_profile, load_profile, save_profile
from .rules import find_matches

__all__ = [
    "vnstyle_home",
    "profiles_dir",
    "build_voice_profile",
    "build_voice_profile_from_dir",
    "read_samples_dir",
    "load_voice_profile",
    "resolve_voice",
    "list_voice_profiles",
    "delete_voice_profile",
    "voice_distance",
    "mark_in_voice",
    "spread_floor",
    "VOICE_METRICS",
    "MIN_SAMPLES",
    "MIN_WORDS",
]

_NAME_RE = re.compile(r"^[\w\-]{1,64}$")

#: Below these a profile is still built, with a warning that it is unstable.
MIN_SAMPLES = 5
MIN_WORDS = 3000

_SIZE_KEYS = {"n_chars", "n_words", "n_sentences", "n_paragraphs"}
VOICE_METRICS: tuple[str, ...] = tuple(k for k in METRIC_KEYS if k not in _SIZE_KEYS)
_PARA_METRICS = {"para_sent_mean", "para_sent_cv", "para_words_cv", "para_open_connector_share"}
_SENT_DISPERSION = {"sent_len_sd", "sent_len_cv", "sent_len_p10", "sent_len_p90", "short_sent_share",
                    "long_sent_share", "repeated_opener_share"}
Z_CAP = 2.0
FLAG_Z = 0.5


def vnstyle_home() -> Path:
    """``$VNSTYLE_HOME`` or ``~/.vnstyle``."""
    return Path(os.environ.get("VNSTYLE_HOME") or Path.home() / ".vnstyle")


def profiles_dir() -> Path:
    """Directory holding voice profiles."""
    return vnstyle_home() / "profiles"


def _path(name: str) -> Path:
    if not _NAME_RE.match(name or ""):
        raise ValueError("tên profile chỉ gồm 1–64 chữ, số, '_' hoặc '-'")
    return profiles_dir() / f"{name}.json"


def _rule_rates(samples: list[str]) -> dict[str, float]:
    from .text import tokenize

    counts: dict[str, int] = {}
    n_words = 0
    for s in samples:
        n_words += len(tokenize(s))
        for h in find_matches(s):
            counts[h["rule_id"]] = counts.get(h["rule_id"], 0) + 1
    n = max(n_words, 1)
    return {k: round(v * 1000.0 / n, 4) for k, v in sorted(counts.items())}


def build_voice_profile(samples: list[str], name: str, save: bool = True, tokenizer: str | None = None) -> dict[str, Any]:
    """Build a voice profile from writing samples and (by default) save it.

    Short samples (<50 syllables) are left out of the statistics unless every
    sample is short. Returns the profile dict, with ``path`` set when saved and
    ``warnings`` listing reasons the profile may be unstable.
    """
    samples = [s for s in samples if s and s.strip()]
    if not samples:
        raise ValueError("cần ít nhất một bài mẫu không rỗng")
    path = _path(name)
    docs = [Doc(meta={"genre": "voice"}, text=s, id=f"{name}-{i}") for i, s in enumerate(samples)]
    prof = build_profile(docs, group_by=None, kind="voice", tokenizer=tokenizer)
    prof["name"] = name
    prof["n_samples"] = len(samples)
    prof["rule_rates"] = _rule_rates(samples)
    ov = prof["overall"]
    warnings: list[str] = []
    usable = ov["n_docs"] - ov["n_short"]
    if usable < MIN_SAMPLES:
        warnings.append(f"Chỉ có {usable} bài dài từ {SHORT_DOC_WORDS} âm tiết trở lên; nên có ít nhất {MIN_SAMPLES}.")
    if ov["n_words"] < MIN_WORDS:
        warnings.append(f"Tổng cộng {ov['n_words']} âm tiết; nên có ít nhất {MIN_WORDS} để số liệu ổn định.")
    prof["warnings"] = warnings
    if save:
        save_profile(prof, path)
        prof["path"] = str(path)
    return prof


def read_samples_dir(folder: str | os.PathLike[str], patterns: Iterable[str] = ("*.txt", "*.md")) -> list[Doc]:
    """Read every ``.txt``/``.md`` file under *folder* (recursive, sorted).

    Files whose name starts with ``_`` or ``.`` are skipped. A ``key: value``
    header ending in ``---`` is allowed and dropped (see :mod:`vnstyle.io`).
    """
    root = Path(folder).expanduser()
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    seen: set[Path] = set()
    docs: list[Doc] = []
    for pat in patterns:
        for p in sorted(root.rglob(pat)):
            if p in seen or not p.is_file() or p.name.startswith(("_", ".")):
                continue
            if any(part.startswith(".") for part in p.relative_to(root).parts[:-1]):
                continue
            seen.add(p)
            d = read_doc(p)
            if d.text.strip():
                docs.append(d)
    return docs


def build_voice_profile_from_dir(
    folder: str | os.PathLike[str], name: str, save: bool = True, tokenizer: str | None = None
) -> dict[str, Any]:
    """Build a voice profile from a folder of your own writing (``.txt``/``.md``)."""
    docs = read_samples_dir(folder)
    if not docs:
        raise ValueError(f"không thấy file .txt hoặc .md nào trong {folder}")
    prof = build_voice_profile([d.text for d in docs], name, save=False, tokenizer=tokenizer)
    prof["source_files"] = len(docs)
    if save:
        save_profile(prof, _path(name))
        prof["path"] = str(_path(name))
    return prof


def load_voice_profile(name: str) -> dict[str, Any]:
    """Load a saved voice profile (FileNotFoundError if missing)."""
    return load_profile(_path(name))


def resolve_voice(voice: str | Path | dict[str, Any]) -> dict[str, Any]:
    """A voice profile from a dict, a saved name, or a path to a JSON file."""
    if isinstance(voice, dict):
        return voice
    s = str(voice)
    if s.endswith(".json") or os.sep in s or "/" in s:
        prof = load_profile(Path(s).expanduser())
        prof.setdefault("name", Path(s).stem)
        return prof
    return load_voice_profile(s)


def list_voice_profiles() -> list[str]:
    """Names of saved voice profiles, sorted."""
    d = profiles_dir()
    if not d.is_dir():
        return []
    return sorted(p.stem for p in d.glob("*.json"))


def delete_voice_profile(name: str) -> bool:
    """Delete a saved voice profile; True if a file was removed."""
    p = _path(name)
    if p.is_file():
        p.unlink()
        return True
    return False


def spread_floor(metric: str) -> float:
    """Smallest spread used for *metric*, by unit (keeps z sane for small profiles)."""
    if metric.endswith("_per_1k"):
        return 1.0
    if metric.endswith("_share"):
        return 0.05
    if metric.endswith("_per_sent"):
        return 0.1
    if metric.endswith("_cv"):
        return 0.1
    if metric.startswith("sent_len"):
        return 3.0
    if metric == "para_sent_mean":
        return 1.0
    if metric == "mattr_100":
        return 0.02
    if metric == "heading_lines":
        return 1.0
    if metric == "syll_per_word":
        return 0.05
    if metric.startswith("sent_len_words"):
        return 2.0
    return 0.05


def _fmt(v: float) -> str:
    if abs(v) >= 100:
        return f"{v:.0f}"
    return f"{v:.2f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))


_WORD_KEYS = ("syll_per_word", "compound_share", "mattr_100_words", "sent_len_words_mean", "sent_len_words_sd")


def voice_distance(
    metrics: dict[str, Any], voice: dict[str, Any], word_metrics: dict[str, Any] | None = None
) -> dict[str, Any]:
    """How far a text's metrics sit from a voice profile (see the module docstring).

    When the voice was built with a tokenizer and ``word_metrics`` (same
    tokenizer) are given, the word-level metrics count too.
    """
    stats = dict((voice.get("overall") or {}).get("metrics", {}))
    keys = list(VOICE_METRICS)
    wstats = (voice.get("overall") or {}).get("word_metrics")
    if wstats and word_metrics and word_metrics.get("tokenizer") == voice.get("tokenizer"):
        stats.update(wstats)
        metrics = {**metrics, **word_metrics}
        keys += [k for k in _WORD_KEYS if k in wstats]
    name = voice.get("name", "")
    flags: list[dict[str, Any]] = []
    zs: list[float] = []
    short = int(metrics.get("n_words", 0)) < SHORT_DOC_WORDS
    if not short:
        for k in keys:
            s = stats.get(k)
            v = metrics.get(k)
            if not s or not s.get("n") or not isinstance(v, (int, float)):
                continue
            if k in _PARA_METRICS and metrics.get("n_paragraphs", 0) < 3:
                continue
            if (k in _SENT_DISPERSION or k == "sent_len_words_sd") and metrics.get("n_sentences", 0) < 5:
                continue
            p10, p50, p90 = float(s["p10"]), float(s["p50"]), float(s["p90"])
            spread = max(p90 - p10, spread_floor(k))
            z = (float(v) - p50) / spread
            zs.append(min(abs(z), Z_CAP))
            if abs(z) > FLAG_Z:
                label = METRIC_LABELS_VI.get(k, k)
                word = "cao hơn" if z > 0 else "thấp hơn"
                flags.append({
                    "metric": k, "label_vi": label, "value": round(float(v), 4),
                    "p10": round(p10, 4), "p50": round(p50, 4), "p90": round(p90, 4),
                    "z": round(z, 3), "direction": "high" if z > 0 else "low",
                    "advice_vi": f"{label.capitalize()}: bài này {_fmt(float(v))}, {word} giọng bạn "
                                 f"(thường {_fmt(p50)}, khoảng {_fmt(p10)}–{_fmt(p90)}).",
                })
    flags.sort(key=lambda f: -abs(f["z"]))
    checked = len(zs)
    score = round(100 * (sum(zs) / checked) / Z_CAP) if checked else None
    if score is None:
        summary = f"Văn bản quá ngắn (dưới {SHORT_DOC_WORDS} âm tiết) để so với giọng '{name}'."
    else:
        summary = f"Lệch giọng '{name}': {score}/100 (càng cao càng khác giọng bạn); {len(flags)}/{checked} chỉ số lệch."
        if flags:
            summary += " Lệch nhiều nhất: " + ", ".join(f["label_vi"] for f in flags[:3]) + "."
    out: dict[str, Any] = {
        "name": name,
        "score": score,
        "metrics_checked": checked,
        "flags": flags,
        "n_samples": voice.get("n_samples", (voice.get("overall") or {}).get("n_docs", 0)),
        "tokenizer": voice.get("tokenizer", "syllable"),
        "summary_vi": summary,
    }
    if voice.get("warnings"):
        out["warnings"] = list(voice["warnings"])
    return out


def mark_in_voice(findings: list[dict[str, Any]], n_words: int, voice: dict[str, Any]) -> list[dict[str, Any]]:
    """Copy of *findings* with ``in_voice`` set for rules the user also uses in their samples.

    A rule counts as part of the voice when the samples use it (rate ``r`` per
    1000 syllables > 0) and its density in this text, minus one hit of grace,
    is at most ``2 * r``. Old profiles without ``rule_rates`` mark nothing.
    """
    rates = voice.get("rule_rates") or {}
    n = max(int(n_words), 100)
    counts: dict[str, int] = {}
    for h in findings:
        counts[h["rule_id"]] = counts.get(h["rule_id"], 0) + 1
    out = []
    for h in findings:
        r = float(rates.get(h["rule_id"], 0.0))
        dens = counts[h["rule_id"]] * 1000.0 / n
        out.append({**h, "in_voice": bool(r > 0 and dens - 1000.0 / n <= 2 * r)})
    return out
