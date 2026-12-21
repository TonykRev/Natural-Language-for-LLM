"""Viết lại bằng LLM: không gọi mạng, dùng backend giả và SDK anthropic giả."""

import json
import sys
import types

import pytest

from vnstyle import llm as L
from vnstyle.cli import main

GOOD = """Đi xe buýt rẻ hơn đi xe máy nhiều. Vé tháng chỉ bằng mấy bữa cà phê, lại không phải lo chỗ gửi xe hay đổ xăng giữa đường.

Tuyến gần nhà tôi giờ chạy dày hơn trước. Sáng nào cũng đông, nhưng chờ một lúc là có chuyến, ngồi trên xe còn đọc được vài trang sách.

Cái dở là giờ tan tầm. Xe chen nhau trên đường, có hôm đứng suốt từ đầu đến cuối tuyến, mỏi chân lắm.

Dù vậy, tôi vẫn đi. Bớt được một cái xe máy trên phố cũng là bớt khói, bớt ồn, mà người đi cũng đỡ mệt hơn tự lái giữa dòng xe đông đúc."""


@pytest.fixture
def packaged(monkeypatch):
    monkeypatch.delenv("VNSTYLE_HUMAN_PROFILE", raising=False)


def fixed(answer):
    seen = []

    def backend(system, prompt):
        seen.append((system, prompt))
        return answer if isinstance(answer, str) else answer.pop(0)
    backend.seen = seen
    return backend


def test_accepts_better_rewrite(packaged, ai_text):
    b = fixed("```\n" + GOOD + "\n```")
    out = L.llm_rewrite(ai_text, b, genre="blog_essay", rounds=2)
    assert out["accepted"] == 1 and out["text"] == GOOD and out["score_after"] < out["score_before"]
    system, prompt = b.seen[0]
    assert system == L.SYSTEM_PROMPT and "Bản nháp:" in prompt and "Câu gốc" in prompt
    assert "Nhịp văn cần sửa" in prompt  # rhythm advice from the metric flags


@pytest.mark.parametrize("answer,reason", [
    ("", "rỗng"),
    ("Xe buýt tốt.", "độ dài"),
    (None, "con số"),
    (None, "quá tay"),
])
def test_rejections(packaged, ai_text, answer, reason):
    if answer is None and reason == "con số":
        answer = GOOD.replace("Vé tháng", "Vé tháng 200.000 đồng")
        src = ai_text
    elif answer is None:
        answer = ("Ừ... (thế đấy) nhé! Mình đi chợ... đông lắm cơ! Sao thế nhỉ? (chả biết). Thôi mà... "
                  "Vui ghê cơ... (thật). Hay thôi nhỉ? Ừ... Chán thế cơ chứ! Về thôi nhé... (mưa). ") * 5
        src = ai_text
    else:
        src = ai_text
    out = L.llm_rewrite(src, fixed(answer), genre="blog_essay")
    assert out["accepted"] == 0 and out["text"] == L.normalize(src).strip()
    assert reason in out["rounds"][0]["reason"]


def test_no_improvement_and_target(packaged, ai_text, human_text):
    out = L.llm_rewrite(ai_text, fixed(ai_text), genre="blog_essay")
    assert "không giảm" in out["rounds"][0]["reason"]
    calls = fixed(GOOD)
    out = L.llm_rewrite(human_text, calls, genre="blog_essay", target=30)
    assert out["rounds"] == [] and calls.seen == []  # already under target: no call


def test_stops_after_rounds(packaged, ai_text):
    worse_then_better = [GOOD, GOOD]
    out = L.llm_rewrite(ai_text, fixed(worse_then_better), genre="blog_essay", rounds=2, target=0)
    assert out["accepted"] == 1 and len(out["rounds"]) == 2 and not out["rounds"][1]["accepted"]


def test_numbers_and_cleanup():
    assert L.numbers_in("Hơn hai mươi năm, giá 150.000 đồng, 3,5 kg") == {20, 150000, "3,5"}
    assert L.numbers_in("Một năm có một lần.") == set()
    assert 20 in L.numbers_in("hơn 20 năm") and 20 in L.numbers_in("hơn hai mươi năm")
    assert L.clean_output("Bản đã sửa:\n<<<\nXin chào.\n>>>") == "Xin chào."
    assert L.clean_output("```text\nA.\n```") == "A."


def test_backend_errors(monkeypatch):
    with pytest.raises(L.LLMError):
        L.make_backend("khong-co")
    with pytest.raises(L.LLMError, match="--model"):
        L.make_backend("openai")
    with pytest.raises(L.LLMError, match="--model"):
        L.make_backend("ollama")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(L.LLMError, match="GEMINI_API_KEY"):
        L.make_backend("gemini")


def test_http_backends(monkeypatch):
    seen = []

    def fake_post(url, body, headers, timeout=300.0):
        seen.append((url, body, headers))
        if "googleapis" in url:
            return {"candidates": [{"content": {"parts": [{"text": "G"}]}}]}
        if "/api/chat" in url:
            return {"message": {"content": "O"}}
        return {"choices": [{"message": {"content": "C"}}]}

    monkeypatch.setattr(L, "_post", fake_post)
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("VNSTYLE_LLM_API_KEY", "k2")
    monkeypatch.setenv("VNSTYLE_LLM_BASE_URL", "https://api.deepseek.com/chat/completions")
    assert L.make_backend("gemini")("S", "P") == "G"
    assert seen[-1][1]["systemInstruction"]["parts"][0]["text"] == "S"
    assert L.make_backend("openai", "deepseek-chat")("S", "P") == "C"
    assert seen[-1][0].startswith("https://api.deepseek.com") and seen[-1][2]["Authorization"] == "Bearer k2"
    assert L.make_backend("ollama", "qwen2.5")("S", "P") == "O"


class _Err(Exception):
    def __init__(self, msg="x", status_code=500):
        super().__init__(msg)
        self.message, self.status_code = msg, status_code


def fake_anthropic(monkeypatch, response=None, raise_=None):
    mod = types.ModuleType("anthropic")
    for n in ("AuthenticationError", "RateLimitError", "APIStatusError", "APIConnectionError"):
        setattr(mod, n, type(n, (_Err,), {}))
    calls = []

    class Messages:
        def create(self, **kw):
            calls.append(kw)
            if raise_:
                raise getattr(mod, raise_)("lỗi", 401)
            return response

    class Client:
        def __init__(self):
            self.beta = types.SimpleNamespace(messages=Messages())

    mod.Anthropic = Client
    monkeypatch.setitem(sys.modules, "anthropic", mod)
    return calls


def _resp(text, stop="end_turn"):
    return types.SimpleNamespace(stop_reason=stop, content=[types.SimpleNamespace(type="thinking", thinking=""),
                                                            types.SimpleNamespace(type="text", text=text)])


def test_claude_backend_request(monkeypatch):
    calls = fake_anthropic(monkeypatch, _resp("Bản sửa."))
    assert L.make_backend("claude")("S", "P") == "Bản sửa."
    kw = calls[0]
    assert kw["model"] == "claude-opus-5-5" and kw["fallbacks"] == "default"
    assert kw["betas"] == ["server-side-fallback-2026-07-01"] and kw["system"] == "S"
    assert kw["messages"] == [{"role": "user", "content": "P"}] and "thinking" not in kw
    assert L.make_backend("claude", "claude-sonnet-5-5")("S", "P") and calls[-1]["model"] == "claude-sonnet-5-5"


def test_claude_refusal_and_errors(monkeypatch):
    fake_anthropic(monkeypatch, _resp("", stop="refusal"))
    with pytest.raises(L.LLMError, match="từ chối"):
        L.make_backend("claude")("S", "P")
    fake_anthropic(monkeypatch, raise_="AuthenticationError")
    with pytest.raises(L.LLMError, match="ant auth login"):
        L.make_backend("claude")("S", "P")
    monkeypatch.setitem(sys.modules, "anthropic", None)
    with pytest.raises(L.LLMError, match="vnstyle\\[claude\\]"):
        L.make_backend("claude")


def test_cli(packaged, monkeypatch, tmp_path, capsys, ai_text):
    L.register_backend("gia", lambda model: fixed(GOOD))
    try:
        f = tmp_path / "a.txt"
        f.write_text(ai_text, encoding="utf-8")
        monkeypatch.setattr("vnstyle.cli.build_parser", _parser_with("gia"))
        assert main(["rewrite", str(f), "--llm", "gia", "--genre", "blog_essay"]) == 0
        cap = capsys.readouterr()
        assert cap.out.strip() == GOOD and "Lượt 1" in cap.err
        assert main(["rewrite", str(f), "--llm", "gia", "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["accepted"] == 1
    finally:
        L.BACKENDS.pop("gia", None)
    monkeypatch.setitem(sys.modules, "anthropic", None)
    monkeypatch.undo()
    assert main(["rewrite", str(f), "--llm", "openai"]) == 1
    assert "--model" in capsys.readouterr().err


def _parser_with(extra):
    from vnstyle import cli

    orig = cli.__dict__["build_parser"]

    def build():
        p = orig()
        for act in p._subparsers._group_actions[0].choices["rewrite"]._actions:
            if act.dest == "llm":
                act.choices = list(act.choices) + [extra]
        return p
    return build
