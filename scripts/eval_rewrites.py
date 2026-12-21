"""Đo chất lượng gợi ý viết lại (vnstyle.rewrite).

Ba lệnh:

* ``export``: lấy ngẫu nhiên N gợi ý (mức auto và draft) từ một thư mục văn bản,
  ghi ra CSV để người đọc chấm hai cột ``giu_nghia`` và ``doc_tot_hon``
  (1 = có, 0 = không, để trống = bỏ qua).
* ``summary``: đọc CSV đã chấm, in tỉ lệ giữ nghĩa và đọc tốt hơn theo mức tin
  cậy và theo luật; đánh dấu luật dưới ngưỡng (auto < 90%, draft < 70% giữ nghĩa)
  để hạ mức hoặc bỏ cách sửa.
* ``score-drop``: điểm checker trước và sau khi áp gợi ý (chỉ auto, rồi cả draft),
  không cần người chấm.

    python scripts/eval_rewrites.py export ../data/ai_v2/claude --n 200 --out /tmp/goi_y.csv
    python scripts/eval_rewrites.py summary /tmp/goi_y.csv
    python scripts/eval_rewrites.py score-drop ../data/ai_v2/claude
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.checker import check  # noqa: E402
from vnstyle.io import read_dir  # noqa: E402
from vnstyle.rewrite import apply_rewrites, rewrite_hints  # noqa: E402

FIELDS = ["id", "file", "genre", "rule_id", "confidence", "sentence", "suggestion", "giu_nghia", "doc_tot_hon", "ghi_chu"]
MIN_KEEP = {"auto": 0.9, "draft": 0.7}


def export(folder: str | Path, n: int, seed: int = 0) -> list[dict]:
    rows = []
    for d in read_dir(folder):
        g = d.meta.get("genre")
        for h in rewrite_hints(d.text, genre=g):
            if h["confidence"] in ("auto", "draft"):
                rows.append({"file": d.path or d.id, "genre": g or "", "rule_id": h["rule_id"],
                             "confidence": h["confidence"], "sentence": h["sentence"],
                             "suggestion": h["suggestion"] or "(bỏ câu)", "giu_nghia": "", "doc_tot_hon": "", "ghi_chu": ""})
    rng = random.Random(seed)
    rng.shuffle(rows)
    rows = rows[:n]
    for i, r in enumerate(rows, 1):
        r["id"] = i
    return rows


def write_csv(rows: list[dict], path: str | Path) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: opens cleanly in Excel
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def _rate(vals: list[str]) -> tuple[int, float | None]:
    v = [int(x) for x in vals if x.strip() in ("0", "1")]
    return len(v), (sum(v) / len(v) if v else None)


def summary(path: str | Path) -> dict:
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    def block(rs: list[dict]) -> dict:
        n_k, keep = _rate([r["giu_nghia"] for r in rs])
        n_b, better = _rate([r["doc_tot_hon"] for r in rs])
        return {"n": len(rs), "n_rated": n_k, "giu_nghia": None if keep is None else round(keep, 3),
                "doc_tot_hon": None if better is None else round(better, 3)}

    out: dict = {"all": block(rows), "by_confidence": {}, "by_rule": {}, "flagged": []}
    for c in ("auto", "draft"):
        out["by_confidence"][c] = block([r for r in rows if r["confidence"] == c])
    for rid in sorted({r["rule_id"] for r in rows}):
        rs = [r for r in rows if r["rule_id"] == rid]
        b = block(rs)
        b["confidence"] = rs[0]["confidence"]
        out["by_rule"][rid] = b
        lim = MIN_KEEP.get(b["confidence"])
        if lim is not None and b["giu_nghia"] is not None and b["n_rated"] >= 5 and b["giu_nghia"] < lim:
            out["flagged"].append(rid)
    return out


def score_drop(folder: str | Path) -> dict:
    before, auto, draft = [], [], []
    for d in read_dir(folder):
        g = d.meta.get("genre")
        before.append(check(d.text, genre=g)["score"])
        auto.append(check(apply_rewrites(d.text, genre=g, include_draft=False)[0], genre=g)["score"])
        draft.append(check(apply_rewrites(d.text, genre=g)[0], genre=g)["score"])
    if not before:
        return {"n": 0}

    def m(x):
        return round(st.mean(x), 1)

    return {"n": len(before), "mean_before": m(before), "mean_after_auto": m(auto), "mean_after_draft": m(draft),
            "share_ge_50_before": round(sum(s >= 50 for s in before) / len(before), 3),
            "share_ge_50_after_draft": round(sum(s >= 50 for s in draft) / len(draft), 3)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("folder")
    e.add_argument("--n", type=int, default=200)
    e.add_argument("--seed", type=int, default=0)
    e.add_argument("--out", required=True)
    s = sub.add_parser("summary")
    s.add_argument("csv")
    d = sub.add_parser("score-drop")
    d.add_argument("folder")
    a = ap.parse_args(argv)
    if a.cmd == "export":
        rows = export(a.folder, a.n, a.seed)
        write_csv(rows, a.out)
        print(f"Đã ghi {len(rows)} gợi ý vào {a.out}. Chấm cột giu_nghia và doc_tot_hon (1/0), rồi chạy summary.")
    elif a.cmd == "summary":
        print(json.dumps(summary(a.csv), ensure_ascii=False, indent=1))
    else:
        print(json.dumps(score_drop(a.folder), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
