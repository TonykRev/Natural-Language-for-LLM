"""Score a long text block by block: which paragraphs push the score up most.

A *block* is one paragraph (non-empty line); consecutive list items form one
block, and a heading line is attached to the block that follows it.

For each block:

* ``push``: how much the model's logit (``w·x + b``, before the sigmoid) drops
  when the block is removed (leave-one-out). Positive means the block makes the
  text read more machine-like. The logit is used because the 0–100 score
  saturates: in a text scoring 100, removing one bad paragraph still leaves 100.
  ``share`` is the block's part of all positive pushes, in percent. This
  captures rhythm too (a block of equal-length sentences), not only rule hits.
  Without a model (fallback formula) ``push`` is in score points.
* ``own_score``: the block scored alone; ``None`` under 50 syllables, where
  metrics are not compared and only rules count.
* ``findings``: rule hits inside the block.

The whole-text score is the one from :func:`vnstyle.checker.check`, unchanged.
Cost: one extra check per block (about 2 ms each for a normal paragraph).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .checker import _resolve_profile, check
from .metrics import SHORT_DOC_WORDS, compute
from .model import feature_vector, load_model
from .rules import find_matches
from .text import is_bullet_line, is_heading_line, normalize, tokenize

__all__ = ["split_blocks", "paragraph_report", "render_paragraphs"]


def split_blocks(text: str) -> list[dict[str, Any]]:
    """Blocks of *text* as ``{line_start, line_end, text}`` (1-based, inclusive lines)."""
    lines = normalize(text).split("\n")
    blocks: list[dict[str, Any]] = []
    cur: list[int] = []
    pending_heading: list[int] = []

    def flush() -> None:
        if cur:
            idx = pending_heading + cur
            blocks.append({"line_start": idx[0] + 1, "line_end": idx[-1] + 1,
                           "text": "\n".join(lines[i] for i in idx)})
            pending_heading.clear()
        cur.clear()

    for i, ln in enumerate(lines):
        if not ln.strip():
            flush()
            continue
        if is_heading_line(ln):
            flush()
            pending_heading.append(i)
            continue
        if cur and is_bullet_line(ln) and is_bullet_line(lines[cur[-1]]):
            cur.append(i)
            continue
        flush()
        cur.append(i)
    flush()
    if pending_heading:  # trailing heading with nothing after it
        blocks.append({"line_start": pending_heading[0] + 1, "line_end": pending_heading[-1] + 1,
                       "text": "\n".join(lines[i] for i in pending_heading)})
    return blocks


def _logit_fn(prof: dict[str, Any] | None, genre: str | None, method: str):
    model = load_model() if method == "model" else None
    if model is None:
        return lambda t: float(check(t, genre=genre, profile=prof)["score"])
    rule_ids = [f.split(":", 1)[1] for f in model["features"] if f.startswith("rule:")]
    w = model["weights"]

    def logit(t: str) -> float:
        feats = feature_vector(compute(t), find_matches(t, genre=genre), prof, genre, rule_ids)
        return model.get("bias", 0.0) + sum(w[k] * feats.get(k, 0.0) for k in model["features"])
    return logit


def paragraph_report(
    text: str,
    genre: str | None = None,
    profile: dict[str, Any] | str | Path | None = None,
) -> dict[str, Any]:
    """``{score, blocks: [...], top: [indices]}``; see the module docstring."""
    prof = _resolve_profile(profile)
    text = normalize(text)
    full = check(text, genre=genre, profile=prof)
    raw = _logit_fn(prof, genre, full["score_method"])
    base = raw(text)
    lines = text.split("\n")
    blocks = split_blocks(text)
    out = []
    for k, b in enumerate(blocks):
        rest = "\n".join(ln for i, ln in enumerate(lines, 1) if not (b["line_start"] <= i <= b["line_end"]))
        push = round(base - raw(rest), 3) if rest.strip() else None
        own = check(b["text"], genre=genre, profile=prof)
        n = len(tokenize(b["text"]))
        first = next((ln for ln in b["text"].split("\n") if not is_heading_line(ln)), b["text"].split("\n")[0])
        out.append({
            "index": k,
            "line_start": b["line_start"],
            "line_end": b["line_end"],
            "preview": (first[:90] + "…") if len(first) > 90 else first,
            "n_words": n,
            "push": push,
            "own_score": own["score"] if n >= SHORT_DOC_WORDS else None,
            "findings": [h["rule_id"] for h in own["findings"]],
        })
    total = sum(b["push"] for b in out if b["push"] and b["push"] > 0)
    for b in out:
        b["share"] = round(100 * b["push"] / total, 1) if total and b["push"] and b["push"] > 0 else 0.0
    ranked = sorted((b for b in out if b["push"] is not None), key=lambda b: -b["push"])
    return {
        "score": full["score"],
        "score_method": full["score_method"],
        "push_unit": "logit" if full["score_method"] == "model" else "điểm",
        "n_blocks": len(out),
        "blocks": out,
        "top": [b["index"] for b in ranked if b["push"] > 0][:5],
    }


def render_paragraphs(rep: dict[str, Any], max_items: int = 5) -> str:
    """Vietnamese text: the blocks that push the score most."""
    lines = [f"Điểm cả bài: {rep['score']}/100. {rep['n_blocks']} đoạn."]
    if not rep["top"]:
        lines.append("Không đoạn nào đẩy điểm lên đáng kể.")
        return "\n".join(lines)
    lines.append("Đoạn đẩy điểm lên nhiều nhất (phần trăm trong tổng mức đẩy của các đoạn):")
    for i in rep["top"][:max_items]:
        b = rep["blocks"][i]
        where = f"dòng {b['line_start']}" + (f"–{b['line_end']}" if b["line_end"] != b["line_start"] else "")
        own = f", điểm riêng {b['own_score']}" if b["own_score"] is not None else ""
        rules = f", luật: {', '.join(dict.fromkeys(b['findings']))}" if b["findings"] else ""
        lines.append(f"  {b['share']:4.0f}%  {where}{own}{rules}")
        lines.append(f"        «{b['preview']}»")
    return "\n".join(lines)
