"""Đo từng luật trên các tập văn: số lần khớp / 1000 âm tiết và tỉ lệ văn bản có khớp.

Ví dụ (từ thư mục repo):
    python scripts/eval_rules.py \
        --set nguoi=../data/human_v2 \
        --set claude_A="../data/ai_v2/claude:A_*.txt" \
        --set claude_C="../data/ai_v2/claude:C_*.txt"

Mỗi --set là NHÃN=THƯ_MỤC hoặc NHÃN=THƯ_MỤC:MẪU_TÊN_FILE. Tập đầu tiên được coi
là văn người. Cột "tỉ số" = tần suất trên tập AI cao nhất / tần suất trên văn
người (cộng 0.01 để tránh chia 0). Luật bị đánh dấu "yếu" khi tập AI cao nhất
không vượt 1,5 lần văn người, hoặc có dưới 3 lần khớp trên tập AI đó.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.io import read_dir  # noqa: E402
from vnstyle.rules import load_rules  # noqa: E402
from vnstyle.text import tokenize  # noqa: E402


def load_set(spec: str):
    label, _, rest = spec.partition("=")
    folder, _, pattern = rest.partition(":")
    return label, read_dir(folder, pattern=pattern or "*.txt")


def evaluate(sets, rules):
    out = {}
    for label, docs in sets:
        n_syl = sum(len(tokenize(d.text)) for d in docs)
        row = {}
        for r in rules:
            hits, docs_hit = 0, 0
            for d in docs:
                if not r.applies_to(d.meta.get("genre")):
                    continue
                k = len(r.regex.findall(d.text))
                hits += k
                docs_hit += k > 0
            row[r.id] = {"per_1k": round(hits * 1000 / max(n_syl, 1), 3), "doc_share": round(docs_hit / max(len(docs), 1), 3), "hits": hits}
        out[label] = {"n_docs": len(docs), "n_syllables": n_syl, "rules": row}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append", required=True, help="NHÃN=THƯ_MỤC[:MẪU]")
    ap.add_argument("--rules", default=None, help="file rules.json khác (mặc định: luật đóng gói)")
    ap.add_argument("--json", default=None, help="ghi kết quả ra file JSON")
    a = ap.parse_args(argv)
    sets = [load_set(s) for s in a.set]
    rules = load_rules(a.rules)
    res = evaluate(sets, rules)
    labels = [s[0] for s in sets]
    head = f"{'luật':28}" + "".join(f"{lab[:14]:>16}" for lab in labels) + "   tỉ số"
    print(head)
    for r in rules:
        vals = [res[lab]["rules"][r.id]["per_1k"] for lab in labels]
        top = max(labels[1:], key=lambda lab: res[lab]["rules"][r.id]["per_1k"]) if len(labels) > 1 else labels[0]
        ratio = res[top]["rules"][r.id]["per_1k"] / (vals[0] + 0.01)
        weak = res[top]["rules"][r.id]["per_1k"] <= 1.5 * vals[0] or res[top]["rules"][r.id]["hits"] < 3
        flag = "  yếu" if weak else ""
        print(f"{r.id:28}" + "".join(f"{v:16.3f}" for v in vals) + f"{ratio:8.1f}{flag}")
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
