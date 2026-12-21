"""scripts/gen_ai_samples.py: không gọi mạng, API được thay bằng hàm giả."""

import importlib.util
import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

from vnstyle.genres import GENRES
from vnstyle.io import read_doc

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


G = _load("gen_ai_samples")


def test_de_bai_covers_all_genres():
    de = G.load_de_bai()
    assert set(de["genres"]) == set(GENRES)
    assert set(de["variants"]) == {"A", "B", "C"}
    for g, spec in de["genres"].items():
        assert len(spec["topics"]) == 8 and len(set(spec["topics"])) == 8
        assert spec["kieu_bai"] and spec["do_dai"] and len(spec["mau_giong"].split()) >= 40
        for v in "ABC":
            p = G.build_prompt(de, g, v, spec["topics"][0])
            assert spec["topics"][0] in p and "{" not in p
    c = G.build_prompt(de, "blog_essay", "C", "x", mau_giong="Đoạn mẫu riêng.")
    assert "Đoạn mẫu riêng." in c and "gạch đầu dòng" in c
    assert "gạch đầu dòng" not in G.build_prompt(de, "blog_essay", "A", "x")


def test_plan_jobs():
    de = G.load_de_bai()
    assert len(G.plan_jobs(de, None, ["A", "B", "C"])) == 10 * 8 * 3
    jobs = G.plan_jobs(de, ["forum_qa"], ["B"])
    assert len(jobs) == 8 and jobs[0].path(Path("/o"), "qwen") == Path("/o/qwen/forum_qa/B_01.txt")
    topics = {"forum_qa": [("Hỏi về xe", "mẫu")], "la": [("x", "y")]}
    jobs = G.plan_jobs(de, None, ["A", "C"], topics)
    assert [(j.genre, j.variant, j.mau_giong) for j in jobs] == [("forum_qa", "A", "mẫu"), ("forum_qa", "C", "mẫu")]


def test_parse_responses():
    gem = {"candidates": [{"content": {"parts": [{"text": "nghĩ", "thought": True}, {"text": "Bài viết."}]},
                           "finishReason": "STOP"}]}
    assert G.parse_response("gemini", gem) == "Bài viết."
    oai = {"choices": [{"message": {"content": "<think>suy nghĩ</think>\nBài viết."}, "finish_reason": "stop"}]}
    assert G.parse_response("openai", oai) == "Bài viết."
    for kind, data in [
        ("gemini", {"promptFeedback": {"blockReason": "SAFETY"}}),
        ("gemini", {"candidates": [{"content": {"parts": []}, "finishReason": "SAFETY"}]}),
        ("gemini", {"candidates": []}),
        ("openai", {"choices": [{"message": {"content": ""}, "finish_reason": "content_filter"}]}),
        ("openai", {"choices": [{"message": {"content": "  "}}]}),
    ]:
        with pytest.raises(G.Blocked):
            G.parse_response(kind, data)


def test_make_caller_requests(monkeypatch):
    seen = []

    def fake_post(url, body, headers, timeout):
        seen.append((url, body, headers))
        if "googleapis" in url:
            return {"candidates": [{"content": {"parts": [{"text": "ok"}]}, "finishReason": "STOP"}]}
        return {"choices": [{"message": {"content": "ok"}}]}

    monkeypatch.setattr(G, "_post", fake_post)
    assert G.make_caller(G.PROVIDERS["gemini"], "gemini-x", "K", 0.7, None)("đề") == "ok"
    url, body, headers = seen[-1]
    assert url.endswith("/models/gemini-x:generateContent") and headers == {"x-goog-api-key": "K"}
    assert body["contents"][0]["parts"][0]["text"] == "đề" and body["generationConfig"]["temperature"] == 0.7
    for prov in ("deepseek", "qwen"):
        assert G.make_caller(G.PROVIDERS[prov], "m", "K", None, None)("đề") == "ok"
        url, body, headers = seen[-1]
        assert url == G.PROVIDERS[prov].url and headers["Authorization"] == "Bearer K"
        assert body == {"model": "m", "messages": [{"role": "user", "content": "đề"}]}
    G.make_caller(G.PROVIDERS["qwen"], "m", "K", None, "https://dashscope.aliyuncs.com/x")("đề")
    assert seen[-1][0] == "https://dashscope.aliyuncs.com/x"


def test_retries():
    calls, slept = [], []

    def flaky(p):
        calls.append(p)
        if len(calls) < 3:
            raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO())
        return "ok"

    assert G.with_retries(flaky, sleep=slept.append)("x") == "ok" and slept == [2, 4]

    def bad(p):
        raise urllib.error.HTTPError("u", 401, "no", {}, io.BytesIO())

    with pytest.raises(urllib.error.HTTPError):
        G.with_retries(bad, sleep=slept.append)("x")


def test_run_jobs_writes_resumes_and_logs(tmp_path):
    de = G.load_de_bai()
    jobs = G.plan_jobs(de, ["blog_essay"], ["A", "B"])[:6]  # topics 1–3; topic 3 is blocked

    def fake(prompt):
        if "bỏ mạng xã hội" in prompt:
            raise G.Blocked("SAFETY")
        if "học nấu ăn" in prompt:
            raise RuntimeError("mạng lỗi")
        return "Hôm ấy trời mưa. Tôi đi tàu."

    logs = []
    st = G.run_jobs(jobs, de, fake, tmp_path, "gemini", "gemini-x", delay=0, log=logs.append)
    assert st == {"written": 4, "skipped": 0, "blocked": 2, "failed": 0}
    files = sorted((tmp_path / "gemini" / "blog_essay").glob("*.txt"))
    d = read_doc(files[0])
    assert d.meta["genre"] == "blog_essay" and d.meta["source"] == "gemini" and d.meta["model"] == "gemini-x"
    assert d.meta["prompt_variant"] in "AB" and d.text == "Hôm ấy trời mưa. Tôi đi tàu."
    st2 = G.run_jobs(jobs, de, fake, tmp_path, "gemini", "gemini-x", delay=0, log=logs.append)
    assert st2 == {"written": 0, "skipped": 4, "blocked": 2, "failed": 0}  # blocked ones are retried
    jobs3 = G.plan_jobs(de, ["blog_essay"], ["A"])[:4]
    st3 = G.run_jobs(jobs3, de, fake, tmp_path, "gemini", "m", delay=0, log=logs.append)
    assert st3 == {"written": 0, "skipped": 2, "blocked": 1, "failed": 1}
    lines = (tmp_path / "gemini" / "_blocked.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[0])["reason"] == "SAFETY"


def test_dry_run_and_missing_key(monkeypatch, capsys, tmp_path):
    assert G.main(["gen", "--provider", "deepseek", "--dry-run", "--limit", "2", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.count("--- ") == 2 and not any(tmp_path.iterdir())
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert G.main(["gen", "--provider", "deepseek", "--limit", "1", "--out", str(tmp_path)]) == 2
    assert G.main(["gen", "--provider", "qwen", "--genre", "khong-co", "--dry-run"]) == 2


def test_topics_from_human_dir(tmp_path, human_text):
    d = tmp_path / "human" / "blog_essay"
    d.mkdir(parents=True)
    for i in range(3):
        (d / f"{i}.txt").write_text(f"title: Chuyện đi xe buýt số {i}\n---\n" + human_text, encoding="utf-8")
    (d / "x.txt").write_text("Ngắn.", encoding="utf-8")
    t = G.topics_from_dir(tmp_path / "human", per_genre=2)
    assert len(t["blog_essay"]) == 2
    topic, mau = t["blog_essay"][0]
    assert topic.startswith("Chuyện đi xe buýt số") and 40 <= len(mau.split()) <= 120


def test_manifest_and_score(tmp_path, human_text, ai_text):
    G.write_sample(tmp_path / "ai_ext" / "qwen" / "blog_essay" / "C_01.txt", ai_text,
                   {"genre": "blog_essay", "source": "qwen", "prompt_variant": "C"})
    G.write_sample(tmp_path / "ai_ext" / "gemini" / "forum_qa" / "A_01.txt", human_text,
                   {"genre": "forum_qa", "source": "gemini", "prompt_variant": "A"})
    M = _load("make_manifest")
    rows = M.build(tmp_path)
    assert {(r["set"], r["genre"], r["label"]) for r in rows} == {("qwen_C", "blog_essay", "ai"), ("gemini_A", "forum_qa", "ai")}
    s = G.score_dir(tmp_path / "ai_ext")
    assert s["all"]["n"] == 2 and set(s["by_variant"]) == {"A", "C"} and set(s["by_genre"]) == {"blog_essay", "forum_qa"}


def test_train_group_generated():
    T = _load("train_model")
    rows = [{"label": "ai", "set": f"gemini_{v}"} for v in "ABC"] + [{"label": "ai", "set": "claude_A"},
                                                                     {"label": "human", "set": "human"}]
    w = T.weights_for(rows)
    assert w[0] == pytest.approx(1 / 4)  # 4 AI groups, each gets 1/4
    T.group_generated()
    w = T.weights_for(rows)
    assert w[0] == pytest.approx(1 / 6) and w[3] == pytest.approx(1 / 2)  # gemini = one group of 3
    for v in "ABC":
        T.GROUP.pop(f"gemini_{v}"), T.GROUP.pop(f"deepseek_{v}"), T.GROUP.pop(f"qwen_{v}")
