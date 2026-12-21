"""Build style profiles from corpora and compare human vs AI profiles.

A profile is a JSON-able dict::

    {
      "version": 1, "kind": "corpus", "created": "...", "group_by": "genre",
      "overall": {"n_docs", "n_words", "n_short", "metrics": {m: {n, mean, sd, p10, p50, p90}},
                  "top_para_openers": [{"connector", "count", "share"}]},
      "groups": {"blog_essay": {...same shape...}, ...},
      "docs": [{"id", "group", "metrics": {...}}]      # per-document numbers, no text
    }

``docs`` keeps per-document metrics so :func:`compare` can compute Cohen's d.
"""

from __future__ import annotations

import datetime as _dt
import json
import math
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .io import Doc
from .metrics import METRIC_KEYS, aggregate, compute, paragraph_openers, percentile

__all__ = ["build_profile", "compare", "cohens_d", "write_report_md", "save_profile", "load_profile",
           "merge_profiles", "METRIC_LABELS_VI"]

PROFILE_VERSION = 1

#: Short Vietnamese labels for report/guidance text.
METRIC_LABELS_VI: dict[str, str] = {
    "n_chars": "số ký tự", "n_words": "số âm tiết", "n_sentences": "số câu", "n_paragraphs": "số đoạn",
    "sent_len_mean": "độ dài câu trung bình (âm tiết)", "sent_len_sd": "độ lệch chuẩn độ dài câu",
    "sent_len_cv": "độ biến thiên độ dài câu (CV)", "sent_len_p10": "câu ngắn (p10 độ dài)",
    "sent_len_p90": "câu dài (p90 độ dài)", "short_sent_share": "tỉ lệ câu ngắn (<8 âm tiết)",
    "long_sent_share": "tỉ lệ câu dài (>35 âm tiết)", "para_sent_mean": "số câu mỗi đoạn",
    "para_sent_cv": "độ biến thiên số câu mỗi đoạn", "para_words_cv": "độ biến thiên độ dài đoạn",
    "connector_per_1k": "từ nối mở vế /1000 từ", "para_open_connector_share": "tỉ lệ đoạn mở bằng từ nối",
    "sent_open_connector_share": "tỉ lệ câu mở bằng từ nối", "stock_phrase_per_1k": "cụm sáo rỗng /1000 từ",
    "hedge_per_1k": "từ rào đón /1000 từ", "intensifier_per_1k": "từ nhấn mạnh /1000 từ",
    "duoc_per_1k": "'được' /1000 từ", "bi_per_1k": "'bị' /1000 từ",
    "first_person_per_1k": "ngôi thứ nhất /1000 từ", "second_person_per_1k": "ngôi thứ hai /1000 từ",
    "colloquial_per_1k": "tiểu từ khẩu ngữ /1000 từ", "bullet_line_share": "tỉ lệ dòng gạch đầu dòng",
    "heading_lines": "số dòng tiêu đề", "bold_per_1k": "chữ đậm /1000 từ", "comma_per_sent": "dấu phẩy mỗi câu",
    "colon_per_1k": "dấu hai chấm /1000 từ", "semicolon_per_1k": "dấu chấm phẩy /1000 từ",
    "exclam_per_sent": "dấu chấm than mỗi câu", "question_per_sent": "dấu hỏi mỗi câu",
    "ellipsis_per_1k": "dấu ba chấm /1000 từ", "dash_per_1k": "gạch ngang giữa câu /1000 từ",
    "quote_per_1k": "trích dẫn trong ngoặc kép /1000 từ", "paren_per_1k": "ngoặc đơn /1000 từ",
    "digit_token_share": "tỉ lệ từ có chữ số", "mattr_100": "độ đa dạng từ (MATTR-100)",
    "repeated_opener_share": "tỉ lệ câu lặp 2 âm tiết mở đầu", "triad_per_1k": "liệt kê ba vế /1000 từ",
    # word-level (only with a tokenizer, see vnstyle.segment)
    "n_lex_words": "số từ (đã tách từ ghép)", "syll_per_word": "số âm tiết mỗi từ",
    "compound_share": "tỉ lệ từ ghép (≥2 âm tiết)", "mattr_100_words": "độ đa dạng từ, tính theo từ ghép",
    "sent_len_words_mean": "độ dài câu trung bình (từ)", "sent_len_words_sd": "độ lệch chuẩn độ dài câu (từ)",
}

# Raw size counts are not style; they are reported but excluded from comparisons.
_SIZE_KEYS = {"n_chars", "n_words", "n_sentences", "n_paragraphs"}


def _summarise(
    rows: list[dict[str, Any]], docs: list[Doc], exclude_short: bool, wrows: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    keep = [i for i, r in enumerate(rows) if not (exclude_short and r.get("short"))] or list(range(len(rows)))
    use = [rows[i] for i in keep]
    openers: Counter[str] = Counter()
    n_paras = 0
    for d, r in zip(docs, rows):
        openers.update(paragraph_openers(d.text))
        n_paras += int(r.get("n_paragraphs", 0))
    out = {
        "n_docs": len(rows),
        "n_short": sum(1 for r in rows if r.get("short")),
        "n_words": int(sum(r.get("n_words", 0) for r in rows)),
        "metrics": aggregate(use, METRIC_KEYS),
        "top_para_openers": [
            {"connector": c, "count": n, "share": round(n / n_paras, 4) if n_paras else 0.0}
            for c, n in openers.most_common(15)
        ],
    }
    if wrows is not None:
        from .segment import WORD_METRIC_KEYS

        out["word_metrics"] = aggregate([wrows[i] for i in keep], WORD_METRIC_KEYS)
    return out


def build_profile(
    docs: Iterable[Doc],
    group_by: str | None = "genre",
    exclude_short: bool = True,
    keep_docs: bool = True,
    kind: str = "corpus",
    tokenizer: str | None = None,
) -> dict[str, Any]:
    """Build a profile from documents.

    ``group_by`` names a metadata key (default ``genre``); documents without it go
    to group ``"unknown"``. ``exclude_short`` leaves documents under 50 syllables
    out of the statistics (they are still counted, unless all are short).
    ``tokenizer`` (``underthesea``, ``pyvi``; see :mod:`vnstyle.segment`) adds a
    ``word_metrics`` block to every group and ``tokenizer`` to the profile; the
    syllable metrics are unchanged.
    """
    docs = [d for d in docs if d.text.strip()]
    rows = [compute(d.text) for d in docs]
    wrows = None
    if tokenizer and tokenizer != "syllable":
        from .segment import word_metrics

        wrows = [word_metrics(d.text, tokenizer) for d in docs]
    groups: dict[str, list[int]] = {}
    for i, d in enumerate(docs):
        g = (d.meta.get(group_by) if group_by else None) or "unknown"
        groups.setdefault(g, []).append(i)
    prof: dict[str, Any] = {
        "version": PROFILE_VERSION,
        "kind": kind,
        "created": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "group_by": group_by,
        "overall": _summarise(rows, docs, exclude_short, wrows),
        "groups": {
            g: _summarise([rows[i] for i in idx], [docs[i] for i in idx], exclude_short,
                          [wrows[i] for i in idx] if wrows is not None else None)
            for g, idx in sorted(groups.items())
        },
    }
    if wrows is not None:
        prof["tokenizer"] = tokenizer
    if keep_docs:
        prof["docs"] = [
            {
                "id": d.id,
                "group": (d.meta.get(group_by) if group_by else None) or "unknown",
                "metrics": {k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()},
                **({"word_metrics": {k: (round(v, 5) if isinstance(v, float) else v)
                                     for k, v in wrows[i].items() if k != "tokenizer"}} if wrows is not None else {}),
            }
            for i, (d, r) in enumerate(zip(docs, rows))
        ]
    return prof


def save_profile(profile: dict[str, Any], path: str | Path) -> Path:
    """Write a profile as UTF-8 JSON (non-ASCII kept readable)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def load_profile(path: str | Path) -> dict[str, Any]:
    """Read a profile JSON file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def merge_profiles(base: dict[str, Any], extra: dict[str, Any], replace: bool = False) -> dict[str, Any]:
    """Add the genre groups of *extra* to *base* and return a new profile.

    ``overall`` stays the one of *base*, so scores for genres already in *base*
    do not move. A group present in both is kept from *base* unless ``replace``.
    Per-document rows of *extra* are dropped (the packaged profile has none).
    """
    out = json.loads(json.dumps(base))
    groups = out.setdefault("groups", {})
    added = []
    for g, block in (extra.get("groups") or {}).items():
        if g in groups and not replace:
            continue
        groups[g] = block
        added.append(g)
    out["groups"] = dict(sorted(groups.items()))
    notes = out.get("merged", [])
    out["merged"] = notes + [{"groups": added, "created": extra.get("created", "")}]
    return out


def cohens_d(a: list[float], b: list[float]) -> float:
    """Cohen's d of *b* relative to *a*: (mean_b - mean_a) / pooled sd. 0 if undefined."""
    na, nb = len(a), len(b)
    if na == 0 or nb == 0:
        return 0.0
    ma, mb = sum(a) / na, sum(b) / nb
    va = sum((x - ma) ** 2 for x in a) / (na - 1) if na > 1 else 0.0
    vb = sum((x - mb) ** 2 for x in b) / (nb - 1) if nb > 1 else 0.0
    dof = na + nb - 2
    pooled = math.sqrt(((na - 1) * va + (nb - 1) * vb) / dof) if dof > 0 else 0.0
    if pooled == 0:
        return 0.0
    return (mb - ma) / pooled


def _doc_values(profile: dict[str, Any], key: str, group: str | None, exclude_short: bool) -> list[float]:
    out: list[float] = []
    for d in profile.get("docs", []):
        if group and d.get("group") != group:
            continue
        m = d.get("metrics", {})
        if exclude_short and m.get("short"):
            continue
        v = m.get(key, (d.get("word_metrics") or {}).get(key))
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append(float(v))
    return out


def compare(
    human_profile: dict[str, Any],
    ai_profile: dict[str, Any],
    group: str | None = None,
    exclude_short: bool = True,
) -> list[dict[str, Any]]:
    """Rank metrics by |Cohen's d| between AI and human documents.

    Uses per-document metrics stored in the profiles' ``docs``. ``d > 0`` means
    the AI texts score higher. Each item: ``{metric, label_vi, human_mean,
    ai_mean, ratio_ai_human, cohens_d, human_p10, human_p90, n_human, n_ai}``.
    ``group`` restricts both sides to one genre.
    """
    out: list[dict[str, Any]] = []
    keys = list(METRIC_KEYS)
    if human_profile.get("tokenizer") and human_profile.get("tokenizer") == ai_profile.get("tokenizer"):
        from .segment import WORD_METRIC_KEYS

        keys += [k for k in WORD_METRIC_KEYS if k != "n_lex_words"]
    for k in keys:
        if k in _SIZE_KEYS:
            continue
        h = _doc_values(human_profile, k, group, exclude_short)
        a = _doc_values(ai_profile, k, group, exclude_short)
        if not h or not a:
            continue
        hm, am = sum(h) / len(h), sum(a) / len(a)
        d = cohens_d(h, a)
        hs = sorted(h)
        out.append(
            {
                "metric": k,
                "label_vi": METRIC_LABELS_VI.get(k, k),
                "human_mean": round(hm, 4),
                "ai_mean": round(am, 4),
                "ratio_ai_human": round(am / hm, 3) if hm else None,
                "cohens_d": round(d, 3),
                "human_p10": round(percentile(hs, 10), 4),
                "human_p90": round(percentile(hs, 90), 4),
                "n_human": len(h),
                "n_ai": len(a),
            }
        )
    out.sort(key=lambda r: abs(r["cohens_d"]), reverse=True)
    return out


def _fmt(x: Any) -> str:
    if x is None:
        return "–"
    if isinstance(x, float):
        return f"{x:.3g}" if abs(x) < 1000 else f"{x:.0f}"
    return str(x)


def write_report_md(
    comparison: list[dict[str, Any]],
    path: str | Path | None = None,
    human_profile: dict[str, Any] | None = None,
    ai_profile: dict[str, Any] | None = None,
    ngrams: dict[str, Any] | None = None,
    top_metrics: int = 20,
    top_ngrams: int = 25,
) -> str:
    """Render a Vietnamese markdown report; write it to *path* if given and return the text."""
    L: list[str] = ["# Báo cáo so sánh văn người và văn AI", ""]
    if human_profile and ai_profile:
        ho, ao = human_profile.get("overall", {}), ai_profile.get("overall", {})
        L += [
            "## Dữ liệu",
            "",
            f"- Văn người: {ho.get('n_docs', 0)} tài liệu, {ho.get('n_words', 0)} âm tiết "
            f"({ho.get('n_short', 0)} tài liệu ngắn dưới 50 âm tiết, không tính vào thống kê).",
            f"- Văn AI: {ao.get('n_docs', 0)} tài liệu, {ao.get('n_words', 0)} âm tiết "
            f"({ao.get('n_short', 0)} tài liệu ngắn).",
            f"- Thể loại (người): {', '.join(sorted(human_profile.get('groups', {}))) or '–'}",
            "",
        ]
    L += [
        "## Chỉ số khác biệt nhất",
        "",
        "Xếp theo |Cohen's d| (d > 0: văn AI cao hơn). |d| ≈ 0,2 nhỏ, 0,5 vừa, 0,8 lớn.",
        "",
        "| Chỉ số | Người (TB) | AI (TB) | AI/Người | d | Khoảng p10–p90 của người |",
        "|---|---|---|---|---|---|",
    ]
    for r in comparison[:top_metrics]:
        L.append(
            f"| {r['label_vi']} (`{r['metric']}`) | {_fmt(r['human_mean'])} | {_fmt(r['ai_mean'])} | "
            f"{_fmt(r['ratio_ai_human'])} | {_fmt(r['cohens_d'])} | {_fmt(r['human_p10'])}–{_fmt(r['human_p90'])} |"
        )
    L.append("")
    for side, title in (("human", "người"), ("ai", "AI")):
        if human_profile and ai_profile:
            prof = human_profile if side == "human" else ai_profile
            ops = prof.get("overall", {}).get("top_para_openers", [])
            if ops:
                L += [f"## Từ nối mở đoạn hay gặp ở văn {title}", ""]
                L += [f"- {o['connector']}: {o['count']} lần ({o['share']:.1%} số đoạn)" for o in ops[:10]]
                L.append("")
    if ngrams:
        for side, title in (("ai", "nghiêng về văn AI"), ("human", "nghiêng về văn người")):
            items = ngrams.get(side, [])[:top_ngrams]
            if not items:
                continue
            L += [f"## N-gram {title}", "", "| n-gram | z | /1000 từ (người) | /1000 từ (AI) |", "|---|---|---|---|"]
            for it in items:
                L.append(f"| {it['ngram']} | {it['z']:.2f} | {it['per_1k_a']:.2f} | {it['per_1k_b']:.2f} |")
            L.append("")
    L += [
        "## Ghi chú",
        "",
        "- \"Từ\" ở đây là âm tiết (tách theo khoảng trắng); chưa tách từ ghép.",
        "- Mẫu nhỏ thì d và z dao động mạnh; đọc kết quả như gợi ý, không phải kết luận.",
        "",
    ]
    text = "\n".join(L)
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text, encoding="utf-8")
    return text
