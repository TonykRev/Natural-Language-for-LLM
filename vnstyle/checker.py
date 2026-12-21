"""Check a text for AI-sounding Vietnamese and turn the result into fix instructions.

Score (0–100, higher = more AI-like). Two methods:

* ``model`` (default when ``vnstyle/data/model.json`` and a human profile are
  available): ``score = round(100 * p)`` where ``p`` is a logistic model over rule
  densities and metric z-scores against the human profile of the genre (see
  :mod:`vnstyle.model`). ``top_signals`` lists the features that pushed the
  score up most.
* ``rules+metrics`` (fallback when there is no model or no profile), unchanged
  from v0.1:

* Rule part ``R``: sum of severity weights of rule hits (low=1, medium=2,
  high=3), per 1000 syllables, with the length floored at 100 syllables so very
  short texts are not over-penalised: ``density = weight_sum * 1000 / max(n_words, 100)``;
  ``R = min(1, density / 20)`` (20 weighted hits per 1000 syllables saturates).
* Metric part ``M``: share of checked metrics whose value lies outside the human
  p10–p90 range (from the human profile for the genre, else the overall profile,
  else a small built-in heuristic table).
* ``score = round(100 * (0.6 * R + 0.4 * M))``; if no metric could be checked
  (e.g. text under 50 syllables) ``score = round(100 * R)``.

``overuse`` lists "humanising" features used far more than human writers do:
metrics the model reads as human when high (ellipses, parentheses, colloquial
particles, exclamation and question marks, digits, quotes) whose value is above
``p90 + (p90 - p10)`` of the human profile for the genre. These can be sprinkled
in just to lower the score; the warning does not change the score. Needs a
human profile; empty without one.

With ``voice=`` (a saved voice name, a profile path or dict, see
:mod:`vnstyle.voice`) the result also gets a ``voice`` block: distance 0–100
from the user's own writing and the metrics that differ most. Findings then
carry ``in_voice`` (the user also uses that pattern in their samples). The AI
score above does not change.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .genres import get_genre, ignored_metrics
from .lexicon import DATA_DIR
from .metrics import SHORT_DOC_WORDS, compute
from .model import contributions, feature_vector, load_model, predict
from .profile import METRIC_LABELS_VI, load_profile
from .rules import SEVERITY_WEIGHT, find_matches, load_rules

__all__ = [
    "check",
    "suggest",
    "default_human_profile_path",
    "load_default_human_profile",
    "metric_ranges",
    "CHECKED_METRICS",
    "HEURISTIC_RANGES",
]

RULE_SATURATION = 20.0
W_RULES, W_METRICS = 0.6, 0.4

#: Metrics compared against the human range, with the direction that reads as
#: AI-written. Chosen from the human vs AI comparisons in docs/bao-cao-so-sanh.md
#: (v0.1: 150 human / 200 Claude docs; v0.2 added paren, digit and ellipsis
#: from 1,520 human / 1,610 AI docs): metrics with |d| >= ~0.4 in at least one
#: AI set. A value is flagged only
#: when it leaves the human p10-p90 range in that direction, so a human text
#: that is unusual in the other direction is not penalised.
CHECKED_METRICS: dict[str, str] = {
    "heading_lines": "high", "bold_per_1k": "high", "bullet_line_share": "high",
    "colon_per_1k": "high", "triad_per_1k": "high", "stock_phrase_per_1k": "high",
    "connector_per_1k": "high", "mattr_100": "high",
    "sent_len_sd": "low", "sent_len_cv": "low", "sent_len_p90": "low",
    "para_words_cv": "low", "para_sent_cv": "low",
    "colloquial_per_1k": "low",
    "paren_per_1k": "low", "digit_token_share": "low", "ellipsis_per_1k": "low",
}
_PARA_METRICS = {"para_sent_mean", "para_sent_cv", "para_words_cv", "para_open_connector_share"}
_SENT_DISPERSION = {"sent_len_cv", "sent_len_sd", "sent_len_p90", "short_sent_share", "long_sent_share", "repeated_opener_share"}

#: Placeholder ranges used only when no human profile exists. Rough guesses, NOT
#: measured; replace by building ``data/profiles/human_profile.json``.
HEURISTIC_RANGES: dict[str, tuple[float, float]] = {
    "sent_len_cv": (0.35, 1.5),
    "para_open_connector_share": (0.0, 0.25),
    "sent_open_connector_share": (0.0, 0.2),
    "stock_phrase_per_1k": (0.0, 8.0),
    "bullet_line_share": (0.0, 0.3),
    "bold_per_1k": (0.0, 3.0),
    "triad_per_1k": (0.0, 6.0),
    "repeated_opener_share": (0.0, 0.3),
    "dash_per_1k": (0.0, 3.0),
}
HEURISTIC_RANGES = {k: v for k, v in HEURISTIC_RANGES.items() if k in CHECKED_METRICS}

METRIC_ADVICE: dict[tuple[str, str], str] = {
    ("sent_len_cv", "low"): "Câu dài đều nhau quá. Xen vài câu rất ngắn (3–6 âm tiết) với câu dài hơn.",
    ("sent_len_mean", "high"): "Câu trung bình dài hơn văn người. Cắt câu dài làm hai, bỏ vế phụ.",
    ("sent_len_mean", "low"): "Câu trung bình ngắn hơn văn người. Gộp vài câu vụn lại bằng 'nên', 'vì', 'mà'.",
    ("short_sent_share", "low"): "Gần như không có câu ngắn. Thêm vài câu ngắn để nhấn ý.",
    ("long_sent_share", "high"): "Nhiều câu quá dài (>35 âm tiết). Tách bớt.",
    ("para_sent_cv", "low"): "Các đoạn dài đều nhau. Cho đoạn dài ngắn khác nhau, có đoạn chỉ một câu.",
    ("para_words_cv", "low"): "Các đoạn có độ dài gần như bằng nhau. Đổi nhịp: đoạn ngắn xen đoạn dài.",
    ("para_open_connector_share", "high"): "Quá nhiều đoạn mở bằng từ nối (Ngoài ra, Bên cạnh đó...). Mở đoạn bằng ý chính.",
    ("sent_open_connector_share", "high"): "Nhiều câu mở bằng từ nối. Bỏ bớt; để thứ tự ý tự nối.",
    ("connector_per_1k", "high"): "Dùng nhiều từ nối. Bỏ những từ nối không cần.",
    ("stock_phrase_per_1k", "high"): "Nhiều cụm sáo rỗng. Thay bằng chi tiết, số liệu, ví dụ thật.",
    ("hedge_per_1k", "high"): "Rào đón nhiều (có lẽ, có thể...). Nói chắc khi đã chắc.",
    ("intensifier_per_1k", "high"): "Nhiều từ nhấn (rất, vô cùng...). Bỏ bớt, để sự việc tự nói.",
    ("duoc_per_1k", "high"): "Nhiều câu bị động với 'được'. Chuyển sang câu chủ động, nêu ai làm.",
    ("first_person_per_1k", "low"): "Gần như không có 'tôi/mình'. Thể loại này người viết hay xưng hô; thêm góc nhìn cá nhân nếu hợp.",
    ("second_person_per_1k", "high"): "Gọi 'bạn' nhiều quá, nghe như quảng cáo. Bớt lời nói trực tiếp với người đọc.",
    ("colloquial_per_1k", "low"): "Văn quá trơn so với thể loại. Có thể thêm chút khẩu ngữ (nhé, đấy, thế) nếu hợp giọng.",
    ("bullet_line_share", "high"): "Dùng gạch đầu dòng nhiều. Viết thành đoạn văn liền mạch.",
    ("bold_per_1k", "high"): "In đậm nhiều. Bỏ gần hết chữ đậm.",
    ("colon_per_1k", "high"): "Nhiều dấu hai chấm (thường là nhãn kiểu 'Lợi ích:'). Viết lại thành câu.",
    ("semicolon_per_1k", "high"): "Nhiều dấu chấm phẩy. Tách thành câu riêng.",
    ("dash_per_1k", "high"): "Nhiều gạch ngang giữa câu. Thay bằng dấu phẩy hoặc tách câu.",
    ("exclam_per_sent", "high"): "Nhiều dấu chấm than. Bớt cảm thán.",
    ("mattr_100", "low"): "Lặp từ nhiều. Đổi cách diễn đạt hoặc bỏ bớt từ lặp.",
    ("repeated_opener_share", "high"): "Nhiều câu mở đầu giống nhau. Đổi cách mở câu.",
    ("heading_lines", "high"): "Bài có tiêu đề mục kiểu ##. Văn người ở các thể loại này gần như không chia mục; bỏ tiêu đề, nối thành văn liền.",
    ("sent_len_sd", "low"): "Độ dài câu quá đều. Văn người có câu 5 âm tiết đứng cạnh câu 50 âm tiết.",
    ("sent_len_p90", "low"): "Thiếu câu dài. Người viết thường có vài câu dài, nhiều vế, nối bằng 'mà', 'thì', 'nên'.",
    ("mattr_100", "high"): "Từ vựng đa dạng bất thường, như cố tránh lặp. Người viết hay lặp lại từ khóa và đại từ ('này', 'cái', 'đó'); đừng thay từ đồng nghĩa liên tục.",
    ("triad_per_1k", "high"): "Liệt kê ba vế 'A, B và C' dày đặc. Giữ một hai cái thật sự cần.",
    ("paren_per_1k", "low"): "Gần như không có ngoặc đơn. Người viết hay chêm chú thích, tên viết tắt, con số vào ngoặc.",
    ("digit_token_share", "low"): "Ít chữ số. Văn người gõ số, ngày, giá, số đo bằng chữ số (20 năm, 3 tuần, 150.000 đồng).",
    ("ellipsis_per_1k", "low"): "Không có dấu ba chấm nào. Ở thể loại này người viết hay bỏ lửng câu (...); dùng nếu hợp giọng.",
}



#: Metrics with a negative model weight (more reads as human), so they can be
#: overdone to dodge the score. See docs/bao-cao-so-sanh.md ("Hạn chế").
OVERUSE_METRICS: tuple[str, ...] = (
    "ellipsis_per_1k", "paren_per_1k", "colloquial_per_1k", "exclam_per_sent",
    "question_per_sent", "digit_token_share", "quote_per_1k",
)
OVERUSE_ADVICE: dict[str, str] = {
    "ellipsis_per_1k": "Dấu ba chấm dày hơn hẳn văn người. Bỏ bớt; chỉ giữ chỗ thật sự bỏ lửng.",
    "paren_per_1k": "Ngoặc đơn dày hơn hẳn văn người. Đưa phần chú thích vào câu hoặc bỏ.",
    "colloquial_per_1k": "Tiểu từ khẩu ngữ (nhé, đấy, thế, mà) dày hơn hẳn văn người cùng thể loại; nghe như cố tỏ ra tự nhiên.",
    "exclam_per_sent": "Nhiều dấu chấm than hơn hẳn văn người. Bớt cảm thán.",
    "question_per_sent": "Nhiều câu hỏi hơn hẳn văn người. Giữ câu hỏi thật, bỏ câu hỏi tu từ cho có.",
    "digit_token_share": "Chữ số dày hơn hẳn văn người. Kiểm tra lại số liệu có thật và cần thiết không.",
    "quote_per_1k": "Trích dẫn trong ngoặc kép dày hơn hẳn văn người. Bỏ ngoặc kép không cần.",
}


def _overuse(m: dict[str, Any], prof: dict[str, Any] | None, genre: str | None, source: str) -> list[dict[str, Any]]:
    if not prof or source == "heuristic" or m["n_words"] < SHORT_DOC_WORDS:
        return []
    from .model import _block

    stats = _block(prof, genre)
    out = []
    for k in OVERUSE_METRICS:
        st = stats.get(k)
        if not st or not st.get("n"):
            continue
        if k in ("exclam_per_sent", "question_per_sent") and m["n_sentences"] < 5:
            continue
        p10, p90 = float(st["p10"]), float(st["p90"])
        limit = p90 + (p90 - p10)
        v = float(m[k])
        if limit > 0 and v > limit:
            out.append({"metric": k, "label_vi": METRIC_LABELS_VI.get(k, k), "value": round(v, 4),
                        "limit": round(limit, 4), "p90": round(p90, 4), "advice_vi": OVERUSE_ADVICE[k]})
    return out


def default_thresholds_path() -> Path:
    """``$VNSTYLE_THRESHOLDS`` if set, else ``vnstyle/data/thresholds.json`` (not shipped yet)."""
    env = os.environ.get("VNSTYLE_THRESHOLDS")
    return Path(env) if env else DATA_DIR / "thresholds.json"


def _thresholds(genre: str | None) -> dict[str, Any] | None:
    """Per-genre score thresholds from ``scripts/calibrate.py``, or None."""
    import json

    p = default_thresholds_path()
    if not genre or not p.is_file():
        return None
    t = (json.loads(p.read_text(encoding="utf-8")).get("genres") or {}).get(genre)
    return {"genre": genre, **t} if t else None


def _signal_label(feature: str, rule_cats: dict[str, str]) -> str:
    """Vietnamese label for a model feature in ``top_signals``."""
    kind, _, key = feature.partition(":")
    if kind == "rule":
        return f"luật '{key}'" + (f" ({rule_cats[key]})" if rule_cats.get(key) else "")
    return f"chỉ số {METRIC_LABELS_VI.get(key, key)}"


def default_human_profile_path() -> Path:
    """``$VNSTYLE_HUMAN_PROFILE`` if set, else ``vnstyle/data/profiles/human_profile.json``."""
    env = os.environ.get("VNSTYLE_HUMAN_PROFILE")
    return Path(env) if env else DATA_DIR / "profiles" / "human_profile.json"


def load_default_human_profile() -> dict[str, Any] | None:
    """The default human profile, or None if it has not been built yet."""
    p = default_human_profile_path()
    return load_profile(p) if p.is_file() else None


def _resolve_profile(profile: dict[str, Any] | str | Path | None) -> dict[str, Any] | None:
    if profile is None:
        return load_default_human_profile()
    if isinstance(profile, (str, Path)):
        return load_profile(profile)
    return profile


def metric_ranges(
    profile: dict[str, Any] | None, genre: str | None = None, min_docs: int = 5
) -> tuple[dict[str, tuple[float, float]], str]:
    """Human p10–p90 per metric and a label for where they came from.

    Uses the genre group when it has at least ``min_docs`` documents, else the
    overall profile, else :data:`HEURISTIC_RANGES` (label ``"heuristic"``).
    """
    if profile:
        block, label = profile.get("overall", {}), "profile:overall"
        g = (profile.get("groups") or {}).get(genre or "")
        if g and g.get("n_docs", 0) - g.get("n_short", 0) >= min_docs:
            block, label = g, f"profile:{genre}"
        mets = block.get("metrics", {})
        rng = {k: (float(v["p10"]), float(v["p90"])) for k, v in mets.items() if v.get("n", 0) > 0}
        if rng:
            return rng, label
    return dict(HEURISTIC_RANGES), "heuristic"


def _metric_flags(
    m: dict[str, Any], ranges: dict[str, tuple[float, float]], source: str, ignore: frozenset[str] = frozenset()
) -> tuple[list[dict[str, Any]], int]:
    flags: list[dict[str, Any]] = []
    checked = 0
    if m["n_words"] < SHORT_DOC_WORDS:
        return flags, 0
    for k, ai_dir in CHECKED_METRICS.items():
        if k not in ranges or k in ignore:
            continue
        if k in _PARA_METRICS and m["n_paragraphs"] < 3:
            continue
        if k in _SENT_DISPERSION and m["n_sentences"] < 5:
            continue
        lo, hi = ranges[k]
        v = float(m[k])
        checked += 1
        eps = 1e-9
        off = v > hi + eps if ai_dir == "high" else v < lo - eps
        if off:
            flags.append(
                {
                    "metric": k,
                    "label_vi": METRIC_LABELS_VI.get(k, k),
                    "value": round(v, 4),
                    "p10": round(lo, 4),
                    "p90": round(hi, 4),
                    "direction": "high" if v > hi else "low",
                    "range_source": source,
                }
            )
    return flags, checked


def check(
    text: str,
    genre: str | None = None,
    profile: dict[str, Any] | str | Path | None = None,
    voice: dict[str, Any] | str | Path | None = None,
    tokenizer: str | None = None,
) -> dict[str, Any]:
    """Check *text*; return ``{score, findings, metric_flags, summary_vi, ...}``.

    ``profile`` may be a profile dict, a path, or None (use the default human
    profile when it exists). ``voice`` adds a ``voice`` block (see the module
    docstring). ``tokenizer`` (``underthesea``/``pyvi``) adds ``word_metrics``
    without changing the score; a voice built with a tokenizer uses its own.
    See the module docstring for the score formula.
    """
    prof = _resolve_profile(profile)
    m = compute(text)
    findings = find_matches(text, genre=genre)
    weight = sum(SEVERITY_WEIGHT[h["severity"]] for h in findings)
    density = weight * 1000.0 / max(m["n_words"], 100)
    r_part = min(1.0, density / RULE_SATURATION)
    ranges, source = metric_ranges(prof, genre)
    flags, checked = _metric_flags(m, ranges, source, ignored_metrics(genre))
    m_part = (len(flags) / checked) if checked else None
    legacy = round(100 * (W_RULES * r_part + W_METRICS * m_part)) if m_part is not None else round(100 * r_part)
    model = load_model() if source != "heuristic" else None
    model_prob = None
    top_signals: list[dict[str, Any]] = []
    if model:
        rule_ids = [f.split(":", 1)[1] for f in model["features"] if f.startswith("rule:")]
        feats = feature_vector(m, findings, prof, genre, rule_ids)
        model_prob = predict(model, feats)
        score, method = round(100 * model_prob), "model"
        cats = {r.id: r.category for r in load_rules()}
        for k, v in contributions(model, feats)[:5]:
            if v <= 0:
                break
            top_signals.append({"feature": k, "label_vi": _signal_label(k, cats), "push": round(v, 3)})
    else:
        score, method = legacy, "rules+metrics"

    n_high = sum(1 for h in findings if h["severity"] == "high")
    parts = [f"Điểm {score}/100 (càng cao càng giống văn máy)."]
    if top_signals:
        parts.append("Đẩy điểm lên nhiều nhất: " + ", ".join(t["label_vi"] for t in top_signals[:3]) + ".")
    if findings:
        parts.append(f"{len(findings)} chỗ khớp luật ({n_high} mức nặng), mật độ {density:.1f} điểm/1000 âm tiết.")
    else:
        parts.append("Không khớp luật nào.")
    if checked:
        if flags:
            names = ", ".join(f["label_vi"] for f in flags[:5])
            parts.append(f"{len(flags)}/{checked} chỉ số lệch khỏi khoảng p10–p90 của văn người: {names}.")
        else:
            parts.append(f"Cả {checked} chỉ số đều nằm trong khoảng thường gặp của văn người.")
        if source == "heuristic":
            parts.append("Chưa có profile văn người, đang dùng ngưỡng tạm.")
        elif genre and source == "profile:overall":
            g = get_genre(genre)
            name = f"'{genre}' ({g.label_vi})" if g else f"'{genre}'"
            parts.append(f"Thể loại {name} chưa có profile văn người; đang so với số liệu chung của 7 thể loại.")
    else:
        parts.append("Văn bản quá ngắn (dưới 50 âm tiết) nên không so chỉ số.")
    thr = _thresholds(genre) if method == "model" else None
    if thr:
        parts.append(f"Ở thể loại này, 10% bài người viết được từ {thr['fpr10']:g} điểm trở lên, "
                     f"3% từ {thr['fpr3']:g} điểm.")
    overuse = _overuse(m, prof, genre, source)
    if overuse:
        parts.append("Có dấu hiệu sửa quá tay: " + ", ".join(o["label_vi"] for o in overuse)
                     + " cao hơn hẳn văn người.")

    res: dict[str, Any] = {
        "score": score,
        "genre": genre,
        "n_words": m["n_words"],
        "short": m["short"],
        "findings": findings,
        "metric_flags": flags,
        "metrics_checked": checked,
        "range_source": source,
        "score_method": method,
        "score_parts": {"rule_density": round(density, 3), "rule_part": round(r_part, 3),
                        "metric_part": None if m_part is None else round(m_part, 3),
                        "model_prob": None if model_prob is None else round(model_prob, 4),
                        "legacy_score": legacy},
        "top_signals": top_signals,
        "overuse": overuse,
        **({"thresholds": thr} if thr else {}),
        "metrics": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()},
        "summary_vi": " ".join(parts),
    }
    wm = None
    if tokenizer and tokenizer != "syllable":
        from .segment import word_metrics

        wm = word_metrics(text, tokenizer)
        res["word_metrics"] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in wm.items()}
    if voice is not None:
        from .voice import mark_in_voice, resolve_voice, voice_distance

        vprof = resolve_voice(voice)
        vtok = vprof.get("tokenizer")
        if vtok and (wm is None or wm.get("tokenizer") != vtok):
            from .segment import TokenizerUnavailable, word_metrics

            try:
                wm = word_metrics(text, vtok)
            except TokenizerUnavailable:
                wm = None
        vblock = voice_distance(m, vprof, word_metrics=wm)
        res["findings"] = mark_in_voice(findings, m["n_words"], vprof)
        vblock["findings_in_voice"] = sum(1 for h in res["findings"] if h["in_voice"])
        res["voice"] = vblock
        res["summary_vi"] += " " + vblock["summary_vi"]
    return res


def suggest(
    text: str,
    genre: str | None = None,
    profile: dict[str, Any] | str | Path | None = None,
    result: dict[str, Any] | None = None,
    voice: dict[str, Any] | str | Path | None = None,
) -> list[dict[str, Any]]:
    """Concrete fix instructions, grouped by rule / metric and ordered by severity.

    Each item: ``{kind: "rule"|"metric"|"voice", id, category, severity, count,
    instruction, why, examples}``. Pass ``result`` to reuse an earlier
    :func:`check` result. With a voice, rule items the user also writes get
    ``in_voice: True`` and the metrics furthest from the voice come as
    ``kind="voice"`` items (severity low).
    """
    res = result or check(text, genre=genre, profile=profile, voice=voice)
    rules = {r.id: r for r in load_rules()}
    grouped: dict[str, dict[str, Any]] = {}
    for h in res["findings"]:
        g = grouped.get(h["rule_id"])
        if g is None:
            r = rules.get(h["rule_id"])
            g = grouped[h["rule_id"]] = {
                "kind": "rule",
                "id": h["rule_id"],
                "category": h["category"],
                "severity": h["severity"],
                "count": 0,
                "instruction": h["fix"],
                "why": h["why"],
                "examples": [],
                "example_good": r.example_good if r else "",
            }
        g["count"] += 1
        if "in_voice" in h:
            g["in_voice"] = g.get("in_voice", True) and bool(h["in_voice"])
        if len(g["examples"]) < 3:
            g["examples"].append(h["match"])
    items = list(grouped.values())
    for f in res["metric_flags"]:
        advice = METRIC_ADVICE.get((f["metric"], f["direction"]))
        if not advice:
            word = "cao" if f["direction"] == "high" else "thấp"
            advice = f"Chỉ số '{f['label_vi']}' {word} hơn khoảng thường gặp ở văn người; xem lại."
        items.append(
            {
                "kind": "metric",
                "id": f["metric"],
                "category": "metric",
                "severity": "medium",
                "count": 1,
                "instruction": advice,
                "why": f"Giá trị {f['value']} nằm ngoài khoảng {f['p10']}–{f['p90']} ({f['range_source']}).",
                "examples": [],
            }
        )
    for o in res.get("overuse", []):
        items.append(
            {
                "kind": "overuse",
                "id": o["metric"],
                "category": "overuse",
                "severity": "medium",
                "count": 1,
                "instruction": o["advice_vi"],
                "why": f"Giá trị {o['value']} vượt mức {o['limit']} (p90 văn người {o['p90']} cộng thêm một khoảng p10–p90).",
                "examples": [],
            }
        )
    for f in (res.get("voice") or {}).get("flags", [])[:5]:
        items.append(
            {
                "kind": "voice",
                "id": f["metric"],
                "category": "voice",
                "severity": "low",
                "count": 1,
                "instruction": f["advice_vi"],
                "why": f"Lệch khỏi giọng '{res['voice']['name']}' (z = {f['z']}).",
                "examples": [],
            }
        )
    items.sort(key=lambda it: (-SEVERITY_WEIGHT[it["severity"]], it["kind"] != "rule", it["category"], -it["count"]))
    return items
