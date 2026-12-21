"""Văn người viết sau 2022 có bị chấm là giống máy nhiều hơn không?

Bộ chấm học trên văn người trước 30/11/2022. Báo cáo bản 0.2 thấy AUC với tin viết
lại giảm từ 0,93 xuống 0,83 khi đổi văn người sang tin năm 2024: một phần điểm cao
đến từ chênh lệch thời gian. Script này chấm văn người theo từng năm và in tỉ lệ bị
chấm nhầm, để theo dõi độ lệch đó.

Mỗi file cần trường ``date`` (YYYY hoặc YYYY-MM-DD) trong phần đầu; file không có
ngày bị bỏ qua. Chỉ dùng văn chắc chắn do người viết (ví dụ bài có tác giả, bản in).

    python scripts/eval_drift.py ../data/human_theo_nam
    python scripts/eval_drift.py ../data/human_theo_nam --genre news_report --json-out /tmp/drift.json
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.checker import check  # noqa: E402
from vnstyle.io import read_dir  # noqa: E402

_YEAR_RE = re.compile(r"^\s*((?:19|20)\d\d)")


def by_year(docs, genre: str | None = None) -> dict[int, list[int]]:
    out: dict[int, list[int]] = {}
    for d in docs:
        m = _YEAR_RE.match(d.meta.get("date", ""))
        if not m:
            continue
        g = d.meta.get("genre")
        if genre and g != genre:
            continue
        out.setdefault(int(m.group(1)), []).append(check(d.text, genre=g)["score"])
    return dict(sorted(out.items()))


def summarise(years: dict[int, list[int]]) -> dict:
    rows = {y: {"n": len(xs), "mean": round(st.mean(xs), 1), "median": st.median(xs),
                "share_ge_50": round(sum(x >= 50 for x in xs) / len(xs), 3),
                "share_ge_70": round(sum(x >= 70 for x in xs) / len(xs), 3)} for y, xs in years.items()}
    before = [x for y, xs in years.items() if y <= 2022 for x in xs]
    after = [x for y, xs in years.items() if y >= 2023 for x in xs]
    out = {"by_year": rows}
    if before and after:
        out["before_2023_share_ge_50"] = round(sum(x >= 50 for x in before) / len(before), 3)
        out["from_2023_share_ge_50"] = round(sum(x >= 50 for x in after) / len(after), 3)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--genre", default=None)
    ap.add_argument("--json-out", default=None)
    a = ap.parse_args(argv)
    res = summarise(by_year(read_dir(a.folder), a.genre))
    for y, r in res["by_year"].items():
        print(f"{y}  n={r['n']:4d}  điểm TB {r['mean']:5.1f}  >=50: {r['share_ge_50']:.0%}  >=70: {r['share_ge_70']:.0%}")
    if "from_2023_share_ge_50" in res:
        print(f"Bị chấm nhầm (>=50): trước 2023 {res['before_2023_share_ge_50']:.0%}, từ 2023 {res['from_2023_share_ge_50']:.0%}")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
