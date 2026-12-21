"""Tính ngưỡng điểm theo từng thể loại từ văn người, ghi ra vnstyle/data/thresholds.json.

Cùng ngưỡng 50 điểm nhưng mỗi thể loại có tỉ lệ văn người bị chấm nhầm khác nhau
(văn khoa học, tin tức trơn hơn blog, diễn đàn). Script chấm văn người bằng bộ chấm
hiện tại rồi lấy, cho từng thể loại, điểm mà 10% và 3% bài người vượt qua.

Dùng văn người KHÔNG nằm trong dữ liệu huấn luyện (phần test của manifest, hoặc
một thư mục mới), nếu không ngưỡng sẽ thấp hơn thực tế.

    python scripts/calibrate.py --manifest /tmp/manifest.json          # văn người phần test
    python scripts/calibrate.py --human ../data/human_2021_moi --out vnstyle/data/thresholds.json

Có file thresholds.json thì check() thêm trường ``thresholds`` và một câu vào
summary_vi; điểm không đổi. Không có file thì không có gì thay đổi.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.checker import check  # noqa: E402
from vnstyle.io import read_dir, read_doc  # noqa: E402
from vnstyle.lexicon import DATA_DIR  # noqa: E402
from vnstyle.metrics import percentile  # noqa: E402

MIN_DOCS = 20


def scores_by_genre(docs) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for d in docs:
        g = d.meta.get("genre") or "unknown"
        out.setdefault(g, []).append(check(d.text, genre=g)["score"])
    return out


def thresholds(by: dict[str, list[int]], min_docs: int = MIN_DOCS) -> dict:
    out = {}
    for g, xs in sorted(by.items()):
        if len(xs) < min_docs:
            continue
        s = sorted(xs)
        out[g] = {"n": len(xs), "fpr10": round(percentile(s, 90), 1), "fpr3": round(percentile(s, 97), 1),
                  "share_ge_50": round(sum(x >= 50 for x in xs) / len(xs), 3)}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--manifest", help="manifest của make_manifest.py; dùng văn người phần test")
    src.add_argument("--human", help="thư mục văn người chưa dùng để huấn luyện")
    ap.add_argument("--out", default=None, help=f"ghi file ngưỡng (để dùng trong gói: {DATA_DIR / 'thresholds.json'})")
    ap.add_argument("--min-docs", type=int, default=MIN_DOCS)
    a = ap.parse_args(argv)
    if a.manifest:
        rows = json.load(open(a.manifest, encoding="utf-8"))
        docs = []
        for r in rows:
            if r["label"] == "human" and r["set"] == "human" and r["split"] == "test":
                d = read_doc(r["path"])
                d.meta["genre"] = r["genre"] or d.meta.get("genre", "")
                docs.append(d)
    else:
        docs = read_dir(a.human)
    th = thresholds(scores_by_genre(docs), a.min_docs)
    for g, t in th.items():
        print(f"{g:<16} n={t['n']:4d}  10% người >= {t['fpr10']:5.1f}  3% người >= {t['fpr3']:5.1f}  "
              f"tỉ lệ >= 50: {t['share_ge_50']:.0%}")
    if a.out:
        Path(a.out).write_text(json.dumps({
            "version": 1, "created": dt.date.today().isoformat(),
            "note": "Điểm mà 10% (fpr10) và 3% (fpr3) văn người cùng thể loại vượt qua. Xem scripts/calibrate.py.",
            "genres": th}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Đã ghi {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
