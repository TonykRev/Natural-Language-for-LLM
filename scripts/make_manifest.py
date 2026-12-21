"""Lập danh sách văn bản để huấn luyện và đánh giá (manifest JSON).

Mỗi dòng: {path, label: human|ai, set, genre, split: train|test}. Văn bản được
chia train/test theo md5 của đường dẫn (cố định, không ngẫu nhiên). Văn người
bản v0 và văn Claude bản v0 luôn ở train, vì luật v0 đã được rút ra từ chúng.

Bố cục thư mục dữ liệu mặc định (xem data/README.md):
    human_v2/<thể loại>/*.txt         văn người (trước 30/11/2022)
    ai/<thể loại>/NN.txt, NN_b.txt     Claude v0 kiểu A / B
    ai_v2/claude/<thể loại>/{A,B,C}_NN.txt
    ai_ext/chatgpt_bactrian, gpt_vialpaca, unknown_news_rewrite, kngann_human_news_2024
    human_v3/<thể loại>/*.txt         văn người bổ sung bản 0.3
    ai_v3/claude/<thể loại>/*.txt      Claude bổ sung; ai_v3/<mô hình>/... văn sinh bằng _build_v3/gen_api.py
    ai_ext/gemini_aiforge, qwen_seamagpie, mix_news_rewrite_iccies, sailor2_news_continuation

    python scripts/make_manifest.py ../data > manifest.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.io import read_doc  # noqa: E402

EXT = {
    "chatgpt_bactrian": ("ai", "chatgpt35"),
    "gpt_vialpaca": ("ai", "gpt4_alpaca"),
    "unknown_news_rewrite": ("ai", "llm_news_rewrite"),
    "kngann_human_news_2024": ("human", "human_news_2024"),
    # bản dữ liệu 0.3
    "gemini_aiforge": ("ai", "gemini"),
    "qwen_seamagpie": ("ai", "qwen"),
    "mix_news_rewrite_iccies": ("ai", "gpt4omini_gemini_rewrite"),
    "sailor2_news_continuation": ("ai", "sailor2_continuation"),
}


def split_of(path: Path, root: Path) -> str:
    key = str(path.relative_to(root)).replace("\\", "/")
    return "test" if int(hashlib.md5(key.encode()).hexdigest(), 16) % 2 else "train"


def build(root: Path) -> list[dict]:
    rows = []

    def add(p: Path, label: str, set_: str, genre: str, split: str | None = None):
        rows.append({"path": str(p), "label": label, "set": set_, "genre": genre or "",
                     "split": split or split_of(p, root)})

    for p in sorted(root.glob("human_v2/*/*.txt")):
        d = read_doc(p)
        add(p, "human", "human", d.meta.get("genre") or p.parent.name, "train" if d.meta.get("set") == "v0" else None)
    for p in sorted(root.glob("human_v3/*/*.txt")):
        add(p, "human", "human", read_doc(p).meta.get("genre") or p.parent.name)
    for p in sorted(root.glob("ai/*/*.txt")):
        add(p, "ai", "claude_v0_B" if p.stem.endswith("_b") else "claude_v0_A", p.parent.name, "train")
    for p in sorted(root.glob("ai_v2/claude/*/*.txt")):
        d = read_doc(p)
        add(p, "ai", f"claude_{d.meta.get('prompt_variant', p.stem[0])}", p.parent.name)
    for p in sorted(root.glob("ai_v3/*/*/*.txt")):
        d = read_doc(p)
        model = p.parts[-3]
        add(p, "ai", f"claude_{d.meta.get('prompt_variant', p.stem[0])}" if model == "claude" else model, p.parent.name)
    for folder, (label, set_) in EXT.items():
        for p in sorted(root.glob(f"ai_ext/{folder}/*.txt")):
            add(p, label, set_, read_doc(p).meta.get("genre", ""))
    return rows


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "../data").resolve()
    json.dump(build(root), sys.stdout, ensure_ascii=False, indent=0)
