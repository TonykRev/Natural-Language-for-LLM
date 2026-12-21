"""Lập danh sách văn bản để huấn luyện và đánh giá (manifest JSON).

Mỗi dòng: {path, label: human|ai, set, genre, split: train|test}. Văn bản được
chia train/test theo md5 của đường dẫn (cố định, không ngẫu nhiên). Văn người
bản v0 và văn Claude bản v0 luôn ở train, vì luật v0 đã được rút ra từ chúng.

Bố cục thư mục dữ liệu mặc định (xem data/README.md):
    human_v2/<thể loại>/*.txt         văn người (trước 30/11/2022)
    ai/<thể loại>/NN.txt, NN_b.txt     Claude v0 kiểu A / B
    ai_v2/claude/<thể loại>/{A,B,C}_NN.txt
    ai_ext/chatgpt_bactrian, gpt_vialpaca, unknown_news_rewrite, kngann_human_news_2024
    ai_ext/{gemini,deepseek,qwen}/<thể loại>/{A,B,C}_NN.txt   (scripts/gen_ai_samples.py)

    python scripts/make_manifest.py ../data > manifest.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.io import read_doc  # noqa: E402

#: Sinh bằng scripts/gen_ai_samples.py; mỗi kiểu lời nhắc là một nguồn riêng (gemini_A, ...).
GENERATED = ("gemini", "deepseek", "qwen")

EXT = {
    "chatgpt_bactrian": ("ai", "chatgpt35"),
    "gpt_vialpaca": ("ai", "gpt4_alpaca"),
    "unknown_news_rewrite": ("ai", "llm_news_rewrite"),
    "kngann_human_news_2024": ("human", "human_news_2024"),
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
    for p in sorted(root.glob("ai/*/*.txt")):
        add(p, "ai", "claude_v0_B" if p.stem.endswith("_b") else "claude_v0_A", p.parent.name, "train")
    for p in sorted(root.glob("ai_v2/claude/*/*.txt")):
        d = read_doc(p)
        add(p, "ai", f"claude_{d.meta.get('prompt_variant', p.stem[0])}", p.parent.name)
    for prov in GENERATED:
        for p in sorted(root.glob(f"ai_ext/{prov}/*/*.txt")):
            d = read_doc(p)
            add(p, "ai", f"{prov}_{d.meta.get('prompt_variant', p.stem[0])}", d.meta.get("genre") or p.parent.name)
    for folder, (label, set_) in EXT.items():
        for p in sorted(root.glob(f"ai_ext/{folder}/*.txt")):
            add(p, label, set_, read_doc(p).meta.get("genre", ""))
    return rows


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "../data").resolve()
    json.dump(build(root), sys.stdout, ensure_ascii=False, indent=0)
