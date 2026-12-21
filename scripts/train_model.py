"""Huấn luyện mô hình chấm điểm (hồi quy logistic, Python thuần) và đo trên tập giữ lại.

    python scripts/make_manifest.py ../data > /tmp/manifest.json
    python scripts/train_model.py /tmp/manifest.json --report        # train -> đo test
    python scripts/train_model.py /tmp/manifest.json --all \
        --out vnstyle/data/model.json --profile-out vnstyle/data/profiles/human_profile.json

Trọng số mẫu: lớp người và lớp AI mỗi lớp tổng bằng 1; trong lớp AI, mỗi nguồn
(Claude mặc định, Claude kiểu B, kiểu C, ChatGPT, GPT-4, tin do LLM viết lại)
có phần bằng nhau. Tin người viết năm 2024 (đối chứng cho tin LLM viết lại)
chiếm 15% khối lượng lớp người, chỉ dùng khi huấn luyện mô hình, không vào
profile văn người (profile chỉ lấy văn trước 30/11/2022).

--report: dựng profile + mô hình từ phần train, chấm phần test, in AUC theo từng
nguồn AI, từng kiểu lời nhắc và từng thể loại.
--all: dựng từ toàn bộ (train + test) để đóng gói.
--group-generated: văn Gemini, DeepSeek, Qwen (scripts/gen_ai_samples.py) mỗi mô hình
tính là một nguồn, thay vì mỗi kiểu lời nhắc một nguồn như Claude. Nên bật khi
thêm cả ba mô hình, để 9 nguồn mới không lấn 6 nguồn cũ.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.io import read_doc  # noqa: E402
from vnstyle.metrics import compute  # noqa: E402
from vnstyle.model import feature_vector, sigmoid  # noqa: E402
from vnstyle.profile import build_profile, save_profile  # noqa: E402
from vnstyle.rules import find_matches, load_rules  # noqa: E402

GROUP = {"claude_v0_A": "claude_A", "claude_v0_B": "claude_B"}
GENERATED = ("gemini", "deepseek", "qwen")


def group_generated() -> None:
    """Weight Gemini / DeepSeek / Qwen per model instead of per prompt variant."""
    for prov in GENERATED:
        for v in "ABC":
            GROUP[f"{prov}_{v}"] = prov
HUMAN_EXTRA_SHARE = 0.15


def auc(pos, neg):
    import bisect
    neg = sorted(neg)
    w = 0.0
    for x in pos:
        lo, hi = bisect.bisect_left(neg, x), bisect.bisect_right(neg, x)
        w += lo + 0.5 * (hi - lo)
    return w / (len(pos) * len(neg)) if pos and neg else float("nan")


def load(rows):
    docs = []
    for r in rows:
        d = read_doc(r["path"])
        d.meta.setdefault("genre", r["genre"])
        if r["genre"]:
            d.meta["genre"] = r["genre"]
        docs.append((r, d, compute(d.text), find_matches(d.text, genre=r["genre"] or None)))
    return docs


def weights_for(rows):
    ai_groups = defaultdict(int)
    n_h = n_hx = 0
    for r in rows:
        if r["label"] == "ai":
            ai_groups[GROUP.get(r["set"], r["set"])] += 1
        elif r["set"] == "human":
            n_h += 1
        else:
            n_hx += 1
    out = []
    for r in rows:
        if r["label"] == "ai":
            out.append(1.0 / (len(ai_groups) * ai_groups[GROUP.get(r["set"], r["set"])]))
        elif r["set"] == "human":
            out.append((1 - (HUMAN_EXTRA_SHARE if n_hx else 0)) / n_h)
        else:
            out.append(HUMAN_EXTRA_SHARE / n_hx)
    return out


def fit(X, y, w, names, l2=0.01, iters=400, lr=0.05, seed=0):
    """Full-batch Adam on weighted logistic loss + L2 (bias not penalised)."""
    k = len(names)
    beta = [0.0] * k
    b = 0.0
    m = [0.0] * (k + 1)
    v = [0.0] * (k + 1)
    sw = sum(w)
    rows = [[(j, x) for j, x in enumerate(xs) if x != 0.0] for xs in X]
    for t in range(1, iters + 1):
        g = [0.0] * (k + 1)
        for xs, yi, wi in zip(rows, y, w):
            z = b + sum(beta[j] * x for j, x in xs)
            e = (sigmoid(z) - yi) * wi / sw
            for j, x in xs:
                g[j] += e * x
            g[k] += e
        for j in range(k):
            g[j] += l2 * beta[j]
        for j in range(k + 1):
            m[j] = 0.9 * m[j] + 0.1 * g[j]
            v[j] = 0.999 * v[j] + 0.001 * g[j] * g[j]
            step = lr * (m[j] / (1 - 0.9 ** t)) / (math.sqrt(v[j] / (1 - 0.999 ** t)) + 1e-8)
            if j < k:
                beta[j] -= step
            else:
                b -= step
    return beta, b


def featurise(docs, profile, rule_ids):
    names = None
    X = []
    for r, d, m, f in docs:
        fv = feature_vector(m, f, profile, r["genre"] or None, rule_ids)
        if names is None:
            names = list(fv)
        X.append([fv[n] for n in names])
    return names, X


def train(docs, rule_ids, l2):
    human = [d for r, d, m, f in docs if r["set"] == "human"]
    profile = build_profile(human, keep_docs=False)
    names, X = featurise(docs, profile, rule_ids)
    rows = [r for r, *_ in docs]
    y = [1.0 if r["label"] == "ai" else 0.0 for r in rows]
    beta, b = fit(X, y, weights_for(rows), names, l2=l2)
    model = {"features": names, "weights": dict(zip(names, [round(x, 5) for x in beta])), "bias": round(b, 5)}
    return profile, model


def score(model, names, X):
    return [sigmoid(model["bias"] + sum(model["weights"][n] * x for n, x in zip(names, xs))) for xs in X]


def report(train_docs, test_docs, rule_ids, l2):
    profile, model = train(train_docs, rule_ids, l2)
    names, X = featurise(test_docs, profile, rule_ids)
    s = score(model, names, X)
    by = defaultdict(list)
    for (r, *_), p in zip(test_docs, s):
        by[r["set"]].append((r["genre"], p))
    H = [p for g, p in by.pop("human")]
    HX = [p for g, p in by.pop("human_news_2024", [])]
    res = {"n_human_test": len(H), "sets": {}}
    print(f"văn người (test): {len(H)} bài, điểm TB {100 * sum(H) / len(H):.1f}")
    for k in sorted(by):
        P = [p for g, p in by[k]]
        a = auc(P, H)
        row = {"n": len(P), "auc": round(a, 3), "mean": round(100 * sum(P) / len(P), 1)}
        line = f"{k:18s} n={len(P):3d} TB={row['mean']:5.1f} AUC={a:.3f}"
        if k == "llm_news_rewrite" and HX:
            row["auc_vs_human_news_2024"] = round(auc(P, HX), 3)
            line += f" | so với tin người 2024: {row['auc_vs_human_news_2024']:.3f}"
        gen = {}
        for g in sorted({g for g, _ in by[k]}):
            Pg = [p for gg, p in by[k] if gg == g]
            Hg = [p for gg, p in zip([r["genre"] for r, *_ in test_docs if r["set"] == "human"], H) if gg == g]
            if Pg and Hg:
                gen[g] = {"n": len(Pg), "auc": round(auc(Pg, Hg), 3)}
        if gen:
            row["by_genre"] = gen
        res["sets"][k] = row
        print(line)
    return res, model


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest")
    ap.add_argument("--l2", type=float, default=0.01)
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--profile-out")
    ap.add_argument("--json-out")
    ap.add_argument("--group-generated", action="store_true")
    a = ap.parse_args(argv)
    if a.group_generated:
        group_generated()
    rows = json.load(open(a.manifest, encoding="utf-8"))
    # strict_genre rules only fire for genres with no training data (vnstyle/genres.py); leave them out.
    rule_ids = [r.id for r in load_rules() if not r.strict_genre]
    docs = load(rows)
    if a.report:
        tr = [d for d in docs if d[0]["split"] == "train"]
        te = [d for d in docs if d[0]["split"] == "test"]
        res, _ = report(tr, te, rule_ids, a.l2)
        if a.json_out:
            Path(a.json_out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.all:
        profile, model = train(docs, rule_ids, a.l2)
        model.update({
            "version": 1,
            "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "l2": a.l2,
            "trained_on": {k: sum(1 for r in rows if r["set"] == k) for k in sorted({r["set"] for r in rows})},
            "note": "Hồi quy logistic trên mật độ luật và z-score chỉ số so với văn người cùng thể loại. Xem scripts/train_model.py.",
        })
        if a.out:
            Path(a.out).write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")
        if a.profile_out:
            profile["source_note"] = "Văn người tiếng Việt trước 30/11/2022, chủ yếu FineWeb-2 (vie_Latn). Xem data/README.md."
            save_profile(profile, a.profile_out)
        print("đã ghi mô hình:", a.out, "profile:", a.profile_out)


if __name__ == "__main__":
    main()
