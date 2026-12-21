"""Đo xem điểm lệch giọng (vnstyle.voice) có tách được "cùng người viết" với "người khác" không.

Dữ liệu: một thư mục, mỗi tác giả một thư mục con chứa bài (.txt hoặc .md):

    tac_gia/
      an/bai1.txt  an/bai2.txt ...
      binh/...

Với mỗi tác giả có ít nhất --min-docs bài: chia bài làm hai nửa theo thứ tự tên
file (xen kẽ). Dựng profile giọng từ nửa đầu, chấm nửa sau của chính tác giả đó
(cặp "cùng người") và nửa sau của mọi tác giả khác (cặp "khác người"), rồi đổi
vai hai nửa. AUC = xác suất một cặp "khác người" có điểm lệch cao hơn một cặp
"cùng người" (0,5 là đoán mò, 1 là tách hoàn toàn).

In AUC chung, trung vị điểm của hai nhóm, và ngưỡng cho tỉ lệ "cùng người" bị
báo lệch là 10% (điểm vượt ngưỡng này nên đọc là "khác giọng").

    python scripts/eval_voice.py tac_gia/ --min-docs 6
    python scripts/eval_voice.py tac_gia/ --tokenizer pyvi --json-out /tmp/voice.json
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.metrics import compute, percentile  # noqa: E402
from vnstyle.voice import build_voice_profile, read_samples_dir, voice_distance  # noqa: E402


def auc(pos: list[float], neg: list[float]) -> float:
    """P(pos > neg), ties count half."""
    if not pos or not neg:
        return float("nan")
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def load_authors(root: str | Path, min_docs: int) -> dict[str, list[str]]:
    out = {}
    for d in sorted(Path(root).iterdir()):
        if d.is_dir() and not d.name.startswith((".", "_")):
            texts = [x.text for x in read_samples_dir(d)]
            if len(texts) >= min_docs:
                out[d.name] = texts
    return out


def evaluate(authors: dict[str, list[str]], tokenizer: str | None = None) -> dict:
    if len(authors) < 2:
        raise ValueError("cần ít nhất 2 tác giả đủ số bài")
    halves = {a: (t[0::2], t[1::2]) for a, t in authors.items()}
    wm_fn = None
    if tokenizer and tokenizer != "syllable":
        from vnstyle.segment import word_metrics

        def wm_fn(text):
            return word_metrics(text, tokenizer)

    feats = {a: [[(compute(x), wm_fn(x) if wm_fn else None) for x in h] for h in hs] for a, hs in halves.items()}
    same: list[float] = []
    other: list[float] = []
    per_author = {}
    for a, hs in halves.items():
        s_a, o_a = [], []
        for k in (0, 1):
            prof = build_voice_profile(hs[k], f"eval-{k}", save=False, tokenizer=tokenizer)
            for b in halves:
                for m, w in feats[b][1 - k]:
                    sc = voice_distance(m, prof, word_metrics=w)["score"]
                    if sc is None:
                        continue
                    (s_a if b == a else o_a).append(sc)
        same += s_a
        other += o_a
        per_author[a] = {"n_docs": len(authors[a]), "auc": round(auc(o_a, s_a), 3),
                         "same_median": st.median(s_a) if s_a else None}
    thr = percentile(sorted(same), 90) if same else None
    return {
        "n_authors": len(authors),
        "n_same_pairs": len(same),
        "n_other_pairs": len(other),
        "auc": round(auc(other, same), 3),
        "same_median": st.median(same) if same else None,
        "other_median": st.median(other) if other else None,
        "threshold_10pct_same": round(thr, 1) if thr is not None else None,
        "other_above_threshold": round(sum(o > thr for o in other) / len(other), 3) if other and thr is not None else None,
        "per_author": per_author,
        "tokenizer": tokenizer or "syllable",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--min-docs", type=int, default=6)
    ap.add_argument("--tokenizer", default=None)
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args(argv)
    res = evaluate(load_authors(a.root, a.min_docs), a.tokenizer)
    print(f"{res['n_authors']} tác giả, {res['n_same_pairs']} cặp cùng người, {res['n_other_pairs']} cặp khác người")
    print(f"AUC = {res['auc']}  trung vị điểm: cùng người {res['same_median']}, khác người {res['other_median']}")
    print(f"Ngưỡng (10% bài cùng người vượt): {res['threshold_10pct_same']}; "
          f"bài khác người vượt ngưỡng: {res['other_above_threshold']:.0%}" if res["other_above_threshold"] is not None else "")
    for au, r in res["per_author"].items():
        print(f"  {au:<20} {r['n_docs']:3d} bài  AUC {r['auc']}")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
