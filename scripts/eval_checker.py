"""Đo xem điểm của checker tách văn người và văn AI tốt đến đâu (AUC, kiểm định chéo 2 phần).

Văn người được chia đôi theo thứ tự file trong từng thể loại: dựng profile từ một
nửa, chấm nửa còn lại, rồi đổi vai. Văn AI được chấm bằng profile dựng từ cả hai
nửa lần lượt (lấy trung bình). AUC = xác suất một văn AI ngẫu nhiên có điểm cao
hơn một văn người ngẫu nhiên (0,5 = đoán mò, 1 = tách hoàn toàn).

    python scripts/eval_checker.py --human ../data/human_v2 \
        --set claude_A="../data/ai_v2/claude:A_*.txt" --set claude_C="../data/ai_v2/claude:C_*.txt"
"""
from __future__ import annotations

import argparse
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.checker import check  # noqa: E402
from vnstyle.io import read_dir  # noqa: E402
from vnstyle.profile import build_profile  # noqa: E402


def auc(pos: list[float], neg: list[float]) -> float:
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--human", required=True)
    ap.add_argument("--set", action="append", required=True, help="NHÃN=THƯ_MỤC[:MẪU]")
    a = ap.parse_args(argv)
    human = read_dir(a.human)
    folds = [[d for i, d in enumerate(human) if i % 2 == k] for k in (0, 1)]
    profs = [build_profile(f, keep_docs=False) for f in folds]

    def score(d, prof, key="score"):
        r = check(d.text, genre=d.meta.get("genre"), profile=prof)
        return r[key] if key == "score" else r["score_parts"][key]

    parts = {"score": "điểm tổng", "rule_part": "phần luật", "metric_part": "phần chỉ số"}
    h = {k: [score(d, profs[1 - j], k) for j in (0, 1) for d in folds[j]] for k in parts}
    print(f"văn người: {len(human)} bài, điểm trung bình {st.mean(h['score']):.1f}, trung vị {st.median(h['score']):.0f}")
    for spec in a.set:
        label, _, rest = spec.partition("=")
        folder, _, pat = rest.partition(":")
        docs = read_dir(folder, pattern=pat or "*.txt")
        for k, name in parts.items():
            s = [st.mean(score(d, p, k) for p in profs) for d in docs]
            line = f"{label}: {len(docs)} bài, {name}: TB {st.mean(s):.2f} (người {st.mean(h[k]):.2f}), AUC {auc(s, h[k]):.3f}"
            print(line)


if __name__ == "__main__":
    main()
