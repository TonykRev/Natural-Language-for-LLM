"""Optional second pass with an LLM: rewrite, re-check, keep only real improvements.

The rule-based hints (:mod:`vnstyle.rewrite`) fix phrases but not rhythm, and 13
rules need a human-style rewrite. This module hands the text, the hints and the
rhythm advice to an LLM, then checks the answer before accepting it.

Each round is **rejected** (the previous text is kept) when the rewrite:

* is empty, or its length moves outside 60–140% of the input (ideas lost or added);
* contains a number that is not in the input, written in digits or in words
  (made-up figures);
* triggers a new "sửa quá tay" warning (sprinkled ellipses, brackets, particles);
* does not lower the score.

Backends (none is needed for the rest of vnstyle):

* ``claude``: the official ``anthropic`` SDK (``pip install "vnstyle[claude]"``),
  model ``claude-opus-5-5`` by default, with the server-side refusal fallback
  (``fallbacks="default"``). Credentials: ``ant auth login`` or ``ANTHROPIC_API_KEY``.
* ``gemini``: Gemini API over HTTPS, ``GEMINI_API_KEY``.
* ``openai``: any OpenAI-compatible chat endpoint (DeepSeek, Qwen, a local
  server...): ``VNSTYLE_LLM_BASE_URL`` (default OpenAI), ``VNSTYLE_LLM_API_KEY``; ``--model`` required.
* ``ollama``: a local Ollama server (``OLLAMA_HOST``, default ``http://localhost:11434``); ``--model`` required.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

from .checker import check, suggest
from .rewrite import _NUM_WORDS, revision_prompt, rewrite_hints, vn_number
from .text import normalize, tokenize

__all__ = [
    "LLMError", "Backend", "BACKENDS", "DEFAULT_MODELS", "register_backend", "make_backend",
    "build_prompt", "clean_output", "numbers_in", "llm_rewrite", "SYSTEM_PROMPT",
]

Backend = Callable[[str, str], str]  # (system, prompt) -> text


class LLMError(RuntimeError):
    """A backend is missing, misconfigured, refused, or failed."""


SYSTEM_PROMPT = (
    "Bạn là biên tập viên tiếng Việt. Bạn sửa bản nháp cho đọc như người viết, "
    "giữ nguyên ý, giữ nguyên mọi sự kiện và con số, không thêm thông tin mới. "
    "Chỉ trả về văn bản đã sửa, không lời dẫn, không giải thích, không markdown."
)
DEFAULT_MODELS = {"claude": "claude-opus-5-5", "gemini": "gemini-2.5-flash"}


# --------------------------------------------------------------------------- backends

def _claude(model: str | None) -> Backend:
    try:
        import anthropic
    except ImportError as e:
        raise LLMError('chưa cài SDK của Anthropic: pip install "vnstyle[claude]"') from e
    client = anthropic.Anthropic()
    mdl = model or DEFAULT_MODELS["claude"]

    def call(system: str, prompt: str) -> str:
        try:
            resp = client.beta.messages.create(
                model=mdl,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",  # re-run on a fallback model if the request is declined
                output_config={"effort": "medium"},
                system=system,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.AuthenticationError as e:
            raise LLMError("chưa đăng nhập Claude API: chạy 'ant auth login' hoặc đặt ANTHROPIC_API_KEY") from e
        except anthropic.RateLimitError as e:
            raise LLMError("Claude API báo vượt giới hạn tốc độ, thử lại sau") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Claude API trả lỗi {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise LLMError("không kết nối được Claude API") from e
        if resp.stop_reason == "refusal":
            raise LLMError("Claude từ chối yêu cầu này")
        return "".join(b.text for b in resp.content if b.type == "text")

    return call


def _post(url: str, body: dict[str, Any], headers: dict[str, str], timeout: float = 300.0) -> dict[str, Any]:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise LLMError(f"{url} trả lỗi {e.code}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise LLMError(f"không kết nối được {url}: {e}") from e


def _need(env: str) -> str:
    v = os.environ.get(env)
    if not v:
        raise LLMError(f"thiếu biến môi trường {env}")
    return v


def _gemini(model: str | None) -> Backend:
    key = _need("GEMINI_API_KEY")
    mdl = model or DEFAULT_MODELS["gemini"]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent"

    def call(system: str, prompt: str) -> str:
        data = _post(url, {"systemInstruction": {"parts": [{"text": system}]},
                           "contents": [{"role": "user", "parts": [{"text": prompt}]}]}, {"x-goog-api-key": key})
        cands = data.get("candidates") or []
        if not cands:
            raise LLMError("Gemini không trả kết quả (có thể bị bộ lọc chặn)")
        return "".join(p.get("text", "") for p in (cands[0].get("content") or {}).get("parts", []) if not p.get("thought"))

    return call


def _openai(model: str | None) -> Backend:
    if not model:
        raise LLMError("cần --model cho nhà cung cấp openai")
    url = os.environ.get("VNSTYLE_LLM_BASE_URL", "https://api.openai.com/v1/chat/completions")
    key = _need("VNSTYLE_LLM_API_KEY")

    def call(system: str, prompt: str) -> str:
        data = _post(url, {"model": model, "messages": [{"role": "system", "content": system},
                                                        {"role": "user", "content": prompt}]},
                     {"Authorization": f"Bearer {key}"})
        return ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""

    return call


def _ollama(model: str | None) -> Backend:
    if not model:
        raise LLMError("cần --model cho ollama (ví dụ qwen2.5:14b)")
    url = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/") + "/api/chat"

    def call(system: str, prompt: str) -> str:
        data = _post(url, {"model": model, "stream": False,
                           "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}, {})
        return (data.get("message") or {}).get("content") or ""

    return call


BACKENDS: dict[str, Callable[[str | None], Backend]] = {
    "claude": _claude, "gemini": _gemini, "openai": _openai, "ollama": _ollama,
}


def register_backend(name: str, factory: Callable[[str | None], Backend]) -> None:
    BACKENDS[name] = factory


def make_backend(provider: str, model: str | None = None) -> Backend:
    if provider not in BACKENDS:
        raise LLMError(f"không có nhà cung cấp '{provider}' (có: {', '.join(BACKENDS)})")
    return BACKENDS[provider](model)


# --------------------------------------------------------------------------- prompt and checks

def build_prompt(text: str, res: dict[str, Any], hints: list[dict[str, Any]]) -> str:
    """The revision prompt (:func:`vnstyle.rewrite.revision_prompt`) plus rhythm advice from the checker."""
    base = revision_prompt(text, hints, score=res["score"], voice=(res.get("voice") or {}).get("name"))
    rhythm = [i["instruction"] for i in suggest(text, result=res) if i["kind"] in ("metric", "voice")]
    if not rhythm:
        return base
    extra = "Nhịp văn cần sửa (quan trọng hơn từng cụm từ):\n" + "\n".join(f"- {r}" for r in rhythm[:6])
    return base.replace("\n\nCác chỗ cần sửa:\n", "\n\n" + extra + "\n\nCác chỗ cần sửa:\n", 1)


_FENCE_RE = re.compile(r"^```[\w-]*\n(.*?)\n```$", re.DOTALL)
_LEAD_RE = re.compile(r"^(?:bản (?:đã )?sửa|văn bản đã sửa|kết quả)\s*:\s*\n", re.IGNORECASE)


def clean_output(out: str) -> str:
    """Strip code fences, the ``<<< >>>`` markers and a leading "Bản đã sửa:" line."""
    s = normalize(out).strip()
    m = _FENCE_RE.match(s)
    if m:
        s = m.group(1).strip()
    s = _LEAD_RE.sub("", s)
    if s.startswith("<<<"):
        s = s[3:]
    if s.endswith(">>>"):
        s = s[:-3]
    return s.strip()


_DIGITS_RE = re.compile(r"\d+(?:[.,]\d+)*")
#: Single words that are usually not numbers ("một" = "a", "năm" = "year", "tư" = "private").
_AMBIGUOUS = {"một", "năm", "tư", "lẻ", "không", "mười"}


def numbers_in(text: str) -> set[int | str]:
    """Numbers in *text*: digit strings (``1.000`` -> 1000 when it parses) and numbers written in words."""
    out: set[int | str] = set()
    for d in _DIGITS_RE.findall(text):
        plain = d.replace(".", "")
        out.add(int(plain) if plain.isdigit() else d)
    run: list[str] = []
    for w in tokenize(text) + [""]:
        if w in _NUM_WORDS:
            run.append(w)
            continue
        if len(run) > 1 and run[-1] == "năm":  # "hai mươi năm": the last "năm" is "year"
            run = run[:-1]
        if run and not (len(run) == 1 and run[0] in _AMBIGUOUS):
            n = vn_number(run)
            if n is not None:
                out.add(n)
        run = []
    return out


def _guard(old: str, new: str, old_res: dict[str, Any], new_res: dict[str, Any]) -> str | None:
    """Reason to reject *new*, or None to accept it."""
    if not new.strip():
        return "bản viết lại rỗng"
    a, b = len(tokenize(old)), len(tokenize(new))
    if a and not 0.6 <= b / a <= 1.4:
        return f"độ dài đổi quá nhiều ({a} -> {b} âm tiết), có thể mất hoặc thêm ý"
    extra = numbers_in(new) - numbers_in(old)
    if extra:
        return "có con số không có trong bản gốc: " + ", ".join(sorted(map(str, extra)))[:80]
    before = {o["metric"] for o in old_res.get("overuse", [])}
    added = [o["label_vi"] for o in new_res.get("overuse", []) if o["metric"] not in before]
    if added:
        return "sửa quá tay: " + ", ".join(added)
    if new_res["score"] >= old_res["score"]:
        return f"điểm không giảm ({old_res['score']} -> {new_res['score']})"
    return None


def llm_rewrite(
    text: str,
    backend: Backend,
    genre: str | None = None,
    voice: Any = None,
    rounds: int = 2,
    target: int = 30,
) -> dict[str, Any]:
    """Rewrite with *backend* for up to *rounds* rounds, stopping at *target* or the first rejection.

    Returns ``{text, score_before, score_after, accepted, rounds: [{round, score_before,
    score_after, accepted, reason}]}``; ``text`` is the input when no round was accepted.
    """
    cur = normalize(text).strip()
    res = check(cur, genre=genre, voice=voice)
    first = res["score"]
    log: list[dict[str, Any]] = []
    for r in range(1, rounds + 1):
        if res["score"] <= target:
            break
        hints = rewrite_hints(cur, findings=res["findings"])
        out = clean_output(backend(SYSTEM_PROMPT, build_prompt(cur, res, hints)))
        new_res = check(out, genre=genre, voice=voice) if out else {"score": 101, "overuse": []}
        reason = _guard(cur, out, res, new_res)
        log.append({"round": r, "score_before": res["score"],
                    "score_after": None if not out else new_res["score"], "accepted": reason is None, "reason": reason})
        if reason:
            break
        cur, res = out, new_res
    return {"text": cur, "score_before": first, "score_after": res["score"],
            "accepted": sum(1 for x in log if x["accepted"]), "rounds": log}
