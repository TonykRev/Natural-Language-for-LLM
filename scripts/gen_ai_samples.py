"""Sinh văn mẫu từ Gemini, DeepSeek, Qwen theo bộ đề scripts/de_bai.json, để đo và huấn luyện lại.

Chỉ dùng thư viện chuẩn (urllib). Khóa API lấy từ biến môi trường:

    GEMINI_API_KEY      Gemini (Google AI Studio)
    DEEPSEEK_API_KEY    DeepSeek
    DASHSCOPE_API_KEY   Qwen (Alibaba Cloud Model Studio / DashScope)

Ví dụ:

    # xem trước lời nhắc, không gọi API
    python scripts/gen_ai_samples.py gen --provider gemini --dry-run --limit 3

    # sinh 3 kiểu lời nhắc x 8 chủ đề x 10 thể loại = 240 bài cho mỗi nguồn
    python scripts/gen_ai_samples.py gen --provider gemini --out ../data/ai_ext
    python scripts/gen_ai_samples.py gen --provider deepseek --out ../data/ai_ext --genre blog_essay
    python scripts/gen_ai_samples.py gen --provider qwen --model qwen-max --out ../data/ai_ext

    # lấy chủ đề và đoạn mẫu giọng từ văn người của bạn (như cách làm ở bản 0.2)
    python scripts/gen_ai_samples.py gen --provider gemini --topics-from ../data/human_v2 --per-genre 20

    # bộ chấm hiện tại cho điểm văn vừa sinh thế nào (không cần văn người)
    python scripts/gen_ai_samples.py score ../data/ai_ext/gemini

File ra: <out>/<nguồn>/<thể loại>/<kiểu>_<NN>.txt, có phần đầu genre, source, model,
prompt_variant, topic, created. File đã có thì bỏ qua, nên chạy lại được khi bị ngắt.
Sau đó: scripts/make_manifest.py nhận các thư mục này thành nguồn gemini_A, deepseek_B...
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vnstyle.io import read_dir  # noqa: E402
from vnstyle.text import split_paragraphs  # noqa: E402

DE_BAI = Path(__file__).with_name("de_bai.json")


@dataclass(frozen=True)
class Provider:
    name: str
    key_env: str
    default_model: str
    url: str
    kind: str  # "gemini" or "openai" (OpenAI-compatible chat completions)


PROVIDERS: dict[str, Provider] = {
    "gemini": Provider("gemini", "GEMINI_API_KEY", "gemini-2.5-flash",
                       "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", "gemini"),
    "deepseek": Provider("deepseek", "DEEPSEEK_API_KEY", "deepseek-chat",
                         "https://api.deepseek.com/chat/completions", "openai"),
    "qwen": Provider("qwen", "DASHSCOPE_API_KEY", "qwen-plus",
                     "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions", "openai"),
}


class Blocked(Exception):
    """The provider refused to write (safety filter); recorded, not retried."""


# --------------------------------------------------------------------------- prompts

def load_de_bai(path: str | Path = DE_BAI) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build_prompt(de: dict[str, Any], genre: str, variant: str, topic: str, mau_giong: str | None = None) -> str:
    g = de["genres"][genre]
    return de["variants"][variant].format(kieu_bai=g["kieu_bai"], do_dai=g["do_dai"], topic=topic,
                                          mau_giong=(mau_giong or g["mau_giong"]).strip())


def _topic_of(doc) -> str | None:
    for k in ("topic", "title", "tieu_de"):
        if doc.meta.get(k):
            return doc.meta[k].strip()
    first = next((ln.strip(" #*") for ln in doc.text.splitlines() if ln.strip()), "")
    first = re.split(r"(?<=[.!?])\s", first)[0]
    return first[:160] if len(first.split()) >= 4 else None


def topics_from_dir(folder: str | Path, per_genre: int, seed: int = 0) -> dict[str, list[tuple[str, str]]]:
    """``{genre: [(topic, voice_sample_paragraph), ...]}`` from a folder of human texts.

    Topic: ``topic``/``title`` metadata or the first sentence. Voice sample: a
    paragraph of 40–120 syllables from a *different* document of the same genre,
    so variant C never sees the text it is compared with.
    """
    rng = random.Random(seed)
    by: dict[str, list] = {}
    for d in read_dir(folder):
        by.setdefault(d.meta.get("genre", "unknown"), []).append(d)
    out: dict[str, list[tuple[str, str]]] = {}
    for g, docs in sorted(by.items()):
        docs = docs[:]
        rng.shuffle(docs)
        paras = [(i, p) for i, d in enumerate(docs) for p in split_paragraphs(d.text) if 40 <= len(p.split()) <= 120]
        items = []
        for i, d in enumerate(docs):
            t = _topic_of(d)
            if not t:
                continue
            others = [p for j, p in paras if j != i]
            items.append((t, rng.choice(others) if others else ""))
            if len(items) >= per_genre:
                break
        out[g] = items
    return out


# --------------------------------------------------------------------------- API calls

def _post(url: str, body: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


_THINK_RE = re.compile(r"<think>.*?</think>\s*", re.DOTALL)


def parse_response(kind: str, data: dict[str, Any]) -> str:
    """Text of a provider response. Raises :class:`Blocked` on a safety refusal."""
    if kind == "gemini":
        if data.get("promptFeedback", {}).get("blockReason"):
            raise Blocked(data["promptFeedback"]["blockReason"])
        cands = data.get("candidates") or []
        if not cands:
            raise Blocked("no candidates")
        c = cands[0]
        text = "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts", []) if not p.get("thought"))
        if c.get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "RECITATION") and not text.strip():
            raise Blocked(c["finishReason"])
    else:
        ch = (data.get("choices") or [{}])[0]
        if ch.get("finish_reason") == "content_filter":
            raise Blocked("content_filter")
        text = (ch.get("message") or {}).get("content") or ""
    text = _THINK_RE.sub("", text).strip()
    if not text:
        raise Blocked("empty response")
    return text


def make_caller(p: Provider, model: str, key: str, temperature: float | None, base_url: str | None,
                timeout: float = 120.0) -> Callable[[str], str]:
    url = (base_url or p.url).format(model=model)

    def call(prompt: str) -> str:
        if p.kind == "gemini":
            body: dict[str, Any] = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
            if temperature is not None:
                body["generationConfig"] = {"temperature": temperature}
            data = _post(url, body, {"x-goog-api-key": key}, timeout)
        else:
            body = {"model": model, "messages": [{"role": "user", "content": prompt}]}
            if temperature is not None:
                body["temperature"] = temperature
            data = _post(url, body, {"Authorization": f"Bearer {key}"}, timeout)
        return parse_response(p.kind, data)

    return call


def with_retries(call: Callable[[str], str], tries: int = 4, sleep: Callable[[float], None] = time.sleep):
    def run(prompt: str) -> str:
        for i in range(tries):
            try:
                return call(prompt)
            except Blocked:
                raise
            except urllib.error.HTTPError as e:
                if e.code not in (408, 429, 500, 502, 503, 504) or i == tries - 1:
                    raise
            except (urllib.error.URLError, TimeoutError):
                if i == tries - 1:
                    raise
            sleep(2 ** (i + 1))
        raise RuntimeError("unreachable")
    return run


# --------------------------------------------------------------------------- jobs

@dataclass
class Job:
    genre: str
    variant: str
    index: int
    topic: str
    mau_giong: str | None = None

    def path(self, root: Path, provider: str) -> Path:
        return root / provider / self.genre / f"{self.variant}_{self.index:02d}.txt"


def plan_jobs(de: dict[str, Any], genres: list[str] | None, variants: list[str],
              topics: dict[str, list[tuple[str, str]]] | None = None) -> list[Job]:
    jobs = []
    for g in genres or list(de["genres"]):
        if topics is not None:
            items = topics.get(g, [])
            if g not in de["genres"]:
                continue
        else:
            items = [(t, None) for t in de["genres"][g]["topics"]]
        for i, (t, mau) in enumerate(items, 1):
            for v in variants:
                jobs.append(Job(g, v, i, t, mau or None))
    return jobs


def write_sample(path: Path, text: str, meta: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    head = "\n".join(f"{k}: {str(v).replace(chr(10), ' ')}" for k, v in meta.items())
    path.write_text(f"{head}\n---\n{text.strip()}\n", encoding="utf-8")


def run_jobs(jobs: list[Job], de: dict[str, Any], call: Callable[[str], str] | None, out: Path,
             provider: str, model: str, delay: float = 1.0, dry_run: bool = False,
             log: Callable[[str], None] = print, sleep: Callable[[float], None] = time.sleep) -> dict[str, int]:
    stats = {"written": 0, "skipped": 0, "blocked": 0, "failed": 0}
    blocked_log = out / provider / "_blocked.jsonl"
    for n, j in enumerate(jobs, 1):
        prompt = build_prompt(de, j.genre, j.variant, j.topic, j.mau_giong)
        path = j.path(out, provider)
        if dry_run:
            log(f"--- {path}\n{prompt}\n")
            continue
        if path.exists():
            stats["skipped"] += 1
            continue
        try:
            text = call(prompt)  # type: ignore[misc]
        except Blocked as e:
            stats["blocked"] += 1
            blocked_log.parent.mkdir(parents=True, exist_ok=True)
            with blocked_log.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"genre": j.genre, "variant": j.variant, "index": j.index, "topic": j.topic,
                                    "reason": str(e)}, ensure_ascii=False) + "\n")
            log(f"[{n}/{len(jobs)}] bị chặn: {path.name} ({e})")
            continue
        except Exception as e:  # noqa: BLE001 - keep going, report at the end
            stats["failed"] += 1
            log(f"[{n}/{len(jobs)}] lỗi: {path} ({type(e).__name__}: {e})")
            continue
        write_sample(path, text, {
            "genre": j.genre, "source": provider, "model": model, "prompt_variant": j.variant,
            "topic": j.topic, "created": dt.date.today().isoformat(),
        })
        stats["written"] += 1
        log(f"[{n}/{len(jobs)}] {path}")
        if delay:
            sleep(delay)
    return stats


def score_dir(folder: str | Path) -> dict[str, Any]:
    """Score every sample with the packaged checker; mean score and share >= 50, by variant and genre."""
    from vnstyle.checker import check

    rows = []
    for d in read_dir(folder):
        r = check(d.text, genre=d.meta.get("genre"))
        rows.append((d.meta.get("prompt_variant", "?"), d.meta.get("genre", "?"), r["score"]))

    def summ(xs):
        return {"n": len(xs), "mean": round(sum(xs) / len(xs), 1), "share_ge_50": round(sum(x >= 50 for x in xs) / len(xs), 3)}

    out: dict[str, Any] = {"all": summ([s for *_, s in rows])} if rows else {"all": {"n": 0}}
    for key, idx in (("by_variant", 0), ("by_genre", 1)):
        groups: dict[str, list[int]] = {}
        for r in rows:
            groups.setdefault(r[idx], []).append(r[2])
        out[key] = {k: summ(v) for k, v in sorted(groups.items())}
    return out


# --------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen", help="Sinh văn mẫu")
    g.add_argument("--provider", required=True, choices=sorted(PROVIDERS))
    g.add_argument("--model", default=None, help="Mặc định: gemini-2.5-flash, deepseek-chat, qwen-plus")
    g.add_argument("--out", default="../data/ai_ext")
    g.add_argument("--genre", action="append", help="Chỉ thể loại này (lặp lại được)")
    g.add_argument("--variant", action="append", choices=["A", "B", "C"], help="Mặc định cả ba")
    g.add_argument("--de-bai", default=str(DE_BAI))
    g.add_argument("--topics-from", default=None, help="Lấy chủ đề và đoạn mẫu giọng từ thư mục văn người")
    g.add_argument("--per-genre", type=int, default=8, help="Số chủ đề mỗi thể loại khi dùng --topics-from")
    g.add_argument("--limit", type=int, default=None, help="Chỉ chạy N việc đầu")
    g.add_argument("--temperature", type=float, default=None)
    g.add_argument("--base-url", default=None, help="Đổi địa chỉ API (ví dụ DashScope khu vực Trung Quốc)")
    g.add_argument("--delay", type=float, default=1.0, help="Nghỉ giữa hai lần gọi (giây)")
    g.add_argument("--dry-run", action="store_true", help="In lời nhắc, không gọi API")
    s = sub.add_parser("score", help="Chấm văn đã sinh bằng bộ chấm hiện tại")
    s.add_argument("folder")
    a = ap.parse_args(argv)

    if a.cmd == "score":
        print(json.dumps(score_dir(a.folder), ensure_ascii=False, indent=2))
        return 0

    de = load_de_bai(a.de_bai)
    bad = [x for x in (a.genre or []) if x not in de["genres"]]
    if bad:
        print(f"Không có thể loại {bad} trong bộ đề. Có: {', '.join(de['genres'])}", file=sys.stderr)
        return 2
    topics = topics_from_dir(a.topics_from, a.per_genre) if a.topics_from else None
    jobs = plan_jobs(de, a.genre, a.variant or ["A", "B", "C"], topics)[: a.limit]
    p = PROVIDERS[a.provider]
    model = a.model or p.default_model
    call = None
    if not a.dry_run:
        key = os.environ.get(p.key_env)
        if not key:
            print(f"Thiếu biến môi trường {p.key_env}.", file=sys.stderr)
            return 2
        call = with_retries(make_caller(p, model, key, a.temperature, a.base_url))
    stats = run_jobs(jobs, de, call, Path(a.out), p.name, model, a.delay, a.dry_run)
    if not a.dry_run:
        print(f"Xong: {stats['written']} bài mới, {stats['skipped']} đã có, {stats['blocked']} bị chặn, {stats['failed']} lỗi.")
    return 0 if stats["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
