"""Rewrite hints: for every rule hit, the sentence it sits in and a suggested rewrite.

No LLM involved: each rule has a small, deterministic strategy in
:data:`STRATEGIES`. A strategy turns one hit into an :class:`Edit` (a span of
the text and its replacement) or returns ``None`` when the fix needs judgement
(e.g. "kể một lần cụ thể"); those hits still get the rule's instruction and its
example pair, so an LLM (or a person) can rewrite them.

Each hint says how far to trust the suggestion:

* ``auto``: mechanical change that keeps the meaning (bỏ in đậm, bỏ "thực sự",
  "hai mươi năm" -> "20 năm").
* ``draft``: a structural rewrite that usually reads better but may shift the
  meaning a little; read it before accepting.
* ``manual``: no suggestion; follow ``fix`` and ``example_good``.

Scoring is untouched: this module only reads :func:`vnstyle.rules.find_matches`.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .rules import SEVERITY_WEIGHT, find_matches, load_rules
from .text import normalize

__all__ = [
    "Edit",
    "STRATEGIES",
    "MANUAL_RULES",
    "rewrite_hints",
    "apply_rewrites",
    "sentence_span",
    "vn_number",
    "render_hints",
    "revision_prompt",
]


@dataclass
class Edit:
    """Replace ``text[start:end]`` with ``replacement``. ``confidence`` is ``auto`` or ``draft``."""

    start: int
    end: int
    replacement: str
    confidence: str = "auto"


# --------------------------------------------------------------------------- sentence helpers

_TERM_RE = re.compile(r"(?:\.{3,}|…|[.!?]+)[\"”’»)\]]*(?=\s|$)")


def sentence_span(text: str, pos: int) -> tuple[int, int]:
    """``(start, end)`` of the sentence (or line) holding character ``pos``.

    A sentence ends at ``.``, ``!``, ``?``, ``…`` followed by whitespace, or at a
    line break. The end includes the terminator.
    """
    line_start = text.rfind("\n", 0, pos) + 1
    line_end = text.find("\n", pos)
    if line_end < 0:
        line_end = len(text)
    start = line_start
    for m in _TERM_RE.finditer(text, line_start, line_end):
        if m.end() <= pos:
            start = m.end()
        else:
            return _lstrip(text, start), m.end()
    return _lstrip(text, start), line_end


def _lstrip(text: str, i: int) -> int:
    while i < len(text) and text[i] in " \t":
        i += 1
    return i


_BULLET_PREFIX_RE = re.compile(r"^(\s*(?:[-*•+–]|\d{1,3}[.)])\s+)")
_FIRST_LETTER_RE = re.compile(r"^([\s\"“‘«(\[]*)(\w)")


def _cap_first(s: str) -> str:
    m = _BULLET_PREFIX_RE.match(s)
    pre, rest = (m.group(1), s[m.end():]) if m else ("", s)
    m2 = _FIRST_LETTER_RE.match(rest)
    if m2 and not m2.group(2).isdigit():
        rest = rest[: m2.start(2)] + m2.group(2).upper() + rest[m2.end(2):]
    return pre + rest


def _starts_upper(s: str) -> bool:
    m = _BULLET_PREFIX_RE.match(s)
    rest = s[m.end():] if m else s
    m2 = _FIRST_LETTER_RE.match(rest)
    return bool(m2 and m2.group(2).isupper())


def _cleanup(s: str, capitalize: bool) -> str:
    s = re.sub(r"[ \t]{2,}", " ", s)
    s = re.sub(r"[ \t]+([,.;:!?…])", r"\1", s)
    s = re.sub(r",\s*([,.;:!?])", r"\1", s)
    s = re.sub(r"^(\s*(?:[-*•+–]\s+)?)[,;:]\s*", r"\1", s)
    s = s.strip(" \t")
    if not re.search(r"\w", s):
        return ""
    return _cap_first(s) if capitalize else s


# --------------------------------------------------------------------------- numbers

_DIGITS = {"không": 0, "một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5,
           "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8, "chín": 9}
_SCALES = {"nghìn": 1_000, "ngàn": 1_000, "triệu": 1_000_000, "tỷ": 1_000_000_000, "tỉ": 1_000_000_000}
_NUM_WORDS = set(_DIGITS) | set(_SCALES) | {"mười", "mươi", "trăm", "linh", "lẻ", "chục"}
#: Units the ``so-viet-bang-chu`` rule looks for (scales are handled as part of the number).
_UNITS = {"tuổi", "tháng", "tuần", "ngày", "giờ", "phút", "lần", "người", "năm"}


def _below_1000(ws: list[str]) -> int | None:
    n, cur, i = 0, None, 0
    while i < len(ws):
        w = ws[i]
        if w in _DIGITS:
            if cur is not None:
                return None
            cur = _DIGITS[w]
        elif w == "trăm":
            n += (1 if cur is None else cur) * 100
            cur = None
        elif w in ("linh", "lẻ"):
            if cur is not None:
                return None
        elif w == "mười":
            if cur is not None:
                return None
            n += 10
        elif w == "mươi":
            if cur is None:
                return None
            n += cur * 10
            cur = None
        elif w == "chục":
            n += (1 if cur is None else cur) * 10
            cur = None
        else:
            return None
        i += 1
    return n + (cur or 0)


def vn_number(words: list[str]) -> int | None:
    """Value of a Vietnamese number written in words (``["hai", "mươi", "lăm"]`` -> 25), or None."""
    ws = [w.lower() for w in words]
    if not ws or any(w not in _NUM_WORDS for w in ws):
        return None
    if ws[0] in ("mốt", "lăm", "tư", "mươi", "linh", "lẻ"):
        return None
    total = 0
    chunk: list[str] = []
    for w in ws:
        if w in _SCALES:
            v = _below_1000(chunk) if chunk else 1
            if v is None:
                return None
            total += v * _SCALES[w]
            chunk = []
        else:
            chunk.append(w)
    if chunk:
        v = _below_1000(chunk)
        if v is None:
            return None
        total += v
    return total


def _fmt_number(n: int) -> str:
    for scale, word in ((1_000_000_000, "tỷ"), (1_000_000, "triệu")):
        if n >= scale and n % (scale // 10) == 0:
            v = n / scale
            return (f"{v:.1f}".replace(".", ",").replace(",0", "") if v != int(v) else str(int(v))) + " " + word
    return f"{n:,}".replace(",", ".")


_WORD_RE = re.compile(r"\w+")


def _number_edit(text: str, hit: dict[str, Any]) -> Edit | None:
    """Extend the hit to the whole number phrase and write it in digits."""
    toks = [(m.start(), m.end(), m.group()) for m in _WORD_RE.finditer(text)]
    idx = next((i for i, t in enumerate(toks) if t[0] == hit["start"]), None)
    if idx is None:
        return None
    if toks[idx][2].lower() not in _NUM_WORDS:
        return None  # mấy, vài, dăm: vague, needs a real number
    a = idx
    while a > 0 and toks[a - 1][2].lower() in _NUM_WORDS and text[toks[a - 1][1]:toks[a][0]] == " ":
        a -= 1
    b = idx
    while b + 1 < len(toks) and toks[b + 1][2].lower() in _NUM_WORDS and text[toks[b][1]:toks[b + 1][0]] == " ":
        b += 1
    words = [t[2] for t in toks[a:b + 1]]
    # "năm năm": the last "năm" is the unit (year), not the digit five.
    if words[-1].lower() == "năm" and len(words) > 1 and (
        b + 1 >= len(toks) or toks[b + 1][2].lower() not in _UNITS
    ):
        b -= 1
        words = words[:-1]
    n = vn_number(words)
    if n is None:
        return None
    return Edit(toks[a][0], toks[b][1], _fmt_number(n), "auto")


# --------------------------------------------------------------------------- strategies

Strategy = Callable[[str, dict[str, Any]], "Edit | None"]


def _replace(repl: str, confidence: str = "auto") -> Strategy:
    def f(text: str, hit: dict[str, Any]) -> Edit:
        return Edit(hit["start"], hit["end"], repl, confidence)
    return f


def _delete(confidence: str = "auto", eat_comma: bool = True) -> Strategy:
    """Delete the match (and a comma right after it)."""
    def f(text: str, hit: dict[str, Any]) -> Edit:
        end = hit["end"]
        if eat_comma:
            m = re.match(r"[ \t]*,", text[end:])
            if m:
                end += m.end()
        return Edit(hit["start"], end, "", confidence)
    return f


def _delete_sentence(confidence: str = "auto") -> Strategy:
    def f(text: str, hit: dict[str, Any]) -> Edit:
        s, e = sentence_span(text, hit["start"])
        return Edit(s, e, "", confidence)
    return f


def _sub(pattern: str, repl: str | Callable[[re.Match[str]], str], confidence: str = "auto") -> Strategy:
    """Apply a regex substitution inside the match."""
    rx = re.compile(pattern, re.IGNORECASE)

    def f(text: str, hit: dict[str, Any]) -> Edit | None:
        new = rx.sub(repl, hit["match"], count=1)
        return None if new == hit["match"] else Edit(hit["start"], hit["end"], new, confidence)
    return f


def _delete_line(text: str, hit: dict[str, Any]) -> Edit:
    s = text.rfind("\n", 0, hit["start"]) + 1
    e = text.find("\n", hit["start"])
    return Edit(s, len(text) if e < 0 else e, "", "auto")


def _para_connector(text: str, hit: dict[str, Any]) -> Edit | None:
    m = re.search(r"(?:Ngoài ra|Bên cạnh đó|Hơn nữa|Thêm vào đó|Đặc biệt|Nhìn chung|Đồng thời)[ \t]*,[ \t]*",
                  hit["match"] + text[hit["end"]:hit["end"] + 3], re.IGNORECASE)
    if not m:
        return None
    end = hit["start"] + m.end()
    return Edit(hit["start"] + m.start(), min(end, len(text)), "", "auto")


def _vai_tro(text: str, hit: dict[str, Any]) -> Edit:
    after = text[hit["end"]:hit["end"] + 12].lower()
    m = re.match(r"\s+(trong|đối với|với|cho)\b", after)
    if m:
        return Edit(hit["start"], hit["end"] + m.end(), "ảnh hưởng lớn đến", "draft")
    word = re.search(r"(quan trọng|then chốt|chủ chốt|trọng yếu)$", hit["match"], re.IGNORECASE)
    return Edit(hit["start"], hit["end"], "là phần " + (word.group(1) if word else "quan trọng"), "draft")


def _khong_chi_ma_con(text: str, hit: dict[str, Any]) -> Edit:
    inner = re.sub(r"^không (?:chỉ|những)\s+", "", hit["match"], flags=re.IGNORECASE)
    inner = re.sub(r",?\s*mà còn$", "", inner, flags=re.IGNORECASE)
    return Edit(hit["start"], hit["end"], inner + ", lại", "draft")


def _trong_boi_canh(text: str, hit: dict[str, Any]) -> Edit:
    s, _ = sentence_span(text, hit["start"])
    tail = re.match(r"[ \t]*,", text[hit["end"]:])
    if hit["start"] == s and tail:
        return Edit(hit["start"], hit["end"] + tail.end(), "", "auto")
    what = re.sub(r"^trong bối cảnh\s+", "", hit["match"], flags=re.IGNORECASE)
    if what.lower() in ("hiện nay", "ngày nay", "hiện tại"):
        return Edit(hit["start"], hit["end"], "bây giờ", "draft")
    return Edit(hit["start"], hit["end"], "trong " + what, "draft")


def _co_the_thay(text: str, hit: dict[str, Any]) -> Edit | None:
    if not hit["match"].lower().startswith("có thể thấy"):
        return None  # "Điều này cho thấy X": needs the real consequence
    return _delete("auto")(text, hit)


def _khong_phai_ma_la(text: str, hit: dict[str, Any]) -> Edit:
    m = re.search(r"mà (là|chính là|nằm ở)$", hit["match"], re.IGNORECASE)
    verb = (m.group(1) if m else "là").replace("chính là", "là")
    return Edit(hit["start"], hit["end"], verb, "draft")


def _chu_khong_phai(text: str, hit: dict[str, Any]) -> Edit | None:
    rest = text[hit["end"]:]
    if re.match(r"\s*\?", rest):
        return None  # "... chứ không?": a question, leave it
    m = re.match(r"[^,.;:!?\n]*", rest)
    end = hit["end"] + (m.end() if m else 0)
    start = hit["start"]
    while start > 0 and text[start - 1] in " \t,":
        start -= 1
    return Edit(start, end, "", "draft")


_KHAI_QUAT = {"nhà": "nhiều nhà", "người": "nhiều người", "chỗ": "nhiều chỗ", "nơi": "nhiều nơi",
              "lần": "thường", "ngày": "thường", "năm": "thường"}


def _khai_quat(text: str, hit: dict[str, Any]) -> Edit | None:
    low = hit["match"].lower()
    if low == "ai cũng":
        return Edit(hit["start"], hit["end"], "nhiều người", "draft")
    m = re.match(r"người ta (hay|thường|vẫn|cứ)$", low)
    if m:
        return Edit(hit["start"], hit["end"], "nhiều người " + m.group(1), "draft")
    m = re.match(r"(\w+) nào cũng$", low)
    if m and m.group(1) in _KHAI_QUAT:
        return Edit(hit["start"], hit["end"], _KHAI_QUAT[m.group(1)], "draft")
    return None


def _nam_o_cho(text: str, hit: dict[str, Any]) -> Edit | None:
    low = hit["match"].lower()
    before = text[max(0, hit["start"] - 4):hit["start"]].lower()
    if low == "nằm ở" and text[hit["end"]:hit["end"] + 4].lower() == " chỗ":
        return Edit(hit["start"], hit["end"] + 4, "là", "draft")
    if low == "ở chỗ" and before.endswith("nằm "):
        return None  # covered by the "nằm ở" hit
    if low == "ở chỗ" and before.endswith("là "):
        return Edit(hit["start"] - 1, hit["end"], "", "draft")
    return None  # "nằm ở" may be a real place; "là chuyện" needs judgement


def _nghe_thi(text: str, hit: dict[str, Any]) -> Edit | None:
    _, e = sentence_span(text, hit["start"])
    m = re.search(r",?\s*nhưng\s+", text[hit["end"]:e], re.IGNORECASE)
    if not m:
        return None
    return Edit(hit["start"], hit["end"] + m.end(), "", "draft")


def _de_dam_bao(text: str, hit: dict[str, Any]) -> Edit:
    if hit["match"].lower().startswith("đảm bảo"):
        return Edit(hit["start"], hit["end"], "chắc là", "draft")
    return Edit(hit["start"], hit["end"], "cho", "draft")


def _ban_co_the(text: str, hit: dict[str, Any]) -> Edit:
    return Edit(hit["start"], hit["end"] + (1 if text[hit["end"]:hit["end"] + 1] == " " else 0), "", "draft")


_HANH_CHINH = {"cân nhắc": "tính kỹ", "bền vững": "lâu dài", "góp phần": "giúp", "nâng cao": "tăng",
               "gắn liền": "đi liền", "lưu ý": "chú ý"}


def _hanh_chinh(text: str, hit: dict[str, Any]) -> Edit | None:
    repl = _HANH_CHINH.get(hit["match"].lower())
    return Edit(hit["start"], hit["end"], repl, "draft") if repl else None


def _opening_phrase(text: str, hit: dict[str, Any]) -> Edit | None:
    """Delete a stock opener at the start of a sentence ("Trong thời đại 4.0, ...", "Từ những phân tích trên, ...")."""
    s, _ = sentence_span(text, hit["start"])
    tail = re.match(r"[ \t]*,[ \t]*(?:(?:có thể )?(?:kết luận|thấy|nói) (?:rằng|là)[ \t]*)?", text[hit["end"]:])
    if hit["start"] != s or not tail:
        return None
    return Edit(hit["start"], hit["end"] + tail.end(), "", "draft")


def _strip_bold(text: str, hit: dict[str, Any]) -> Edit:
    return Edit(hit["start"], hit["end"], hit["match"].replace("**", ""), "auto")


def _heading(text: str, hit: dict[str, Any]) -> Edit:
    return _delete_line(text, hit)


#: rule id -> strategy. Rules missing here are listed in :data:`MANUAL_RULES`.
STRATEGIES: dict[str, Strategy] = {
    "para-open-connector": _para_connector,
    "vai-tro-quan-trong": _vai_tro,
    "khong-chi-ma-con": _khong_chi_ma_con,
    "trong-boi-canh": _trong_boi_canh,
    "dieu-nay-cho-thay": _co_the_thay,
    "mot-cach-adj": _sub(r"^một cách\s+", ""),
    "hay-cung-kham-pha": _delete_sentence("auto"),
    "tom-lai-ket-luan": _sub(r"(tóm lại|nói tóm lại|tổng kết lại|nhìn chung|kết luận lại)\s*,\s*", "", "draft"),
    "bold-label-bullet": _strip_bold,
    "da-dang-phong-phu": _replace("đa dạng", "draft"),
    "gop-phan-nang-cao": _sub(r"^góp phần (?:quan trọng |không nhỏ |to lớn )?(?:vào việc )?", "giúp ", "draft"),
    "vo-cung-adj": _sub(r"^(?:vô cùng|hết sức|cực kỳ|cực kì)\s+", ""),
    "khong-phai-ma-la": _khong_phai_ma_la,
    "heading-ket-luan": _heading,
    "markdown-heading": _heading,
    "in-dam-trong-cau": _strip_bold,
    "gach-ngang-ngat-y": _replace(", "),
    "tu-hanh-chinh": _hanh_chinh,
    "thuc-su": _delete("auto", eat_comma=False),
    "khong-phai-luc-nao": _replace("chưa chắc đã", "draft"),
    "dieu-quan-trong-la": _delete("draft"),
    "thu-tu-liet-ke": _sub(r"(Thứ nhất|Thứ hai|Thứ ba|Trước hết|Cuối cùng)[ \t]*,[ \t]*", "", "draft"),
    "cam-on-cuoi-bai": _delete_sentence("auto"),
    "chu-khong-phai": _chu_khong_phai,
    "gan-nhu": _delete("draft", eat_comma=False),
    "khai-quat-moi-nguoi": _khai_quat,
    "nam-o-cho": _nam_o_cho,
    "so-viet-bang-chu": _number_edit,
    "noi-that-gia": _delete("auto"),
    "nghe-thi": _nghe_thi,
    "de-dam-bao": _de_dam_bao,
    "ban-co-the": _ban_co_the,
    "thoi-dai-4-0": _opening_phrase,
    "tu-nhung-phan-tich-tren": _opening_phrase,
}

#: Rules whose fix needs content the text does not have (a concrete detail, a number).
MANUAL_RULES: frozenset[str] = frozenset({
    "chia-khoa", "tu-tru-tinh", "nguoi-doc", "danh-sach-dan-nhap", "khong-chi-la", "co-khi-co-luc",
    "khong-phai-vi", "la-du", "dieu-nay-giup", "day-la-mot", "su-danh-tu-hoa", "dem-y",
    "ngay-cang-chung-chung",
})


# --------------------------------------------------------------------------- public API

def _apply_in(s: str, base: int, edits: list[Edit]) -> str:
    for ed in sorted(edits, key=lambda e: -e.start):
        a, b = max(ed.start - base, 0), min(ed.end - base, len(s))
        s = s[:a] + ed.replacement + s[b:]
    return s


def _line_no(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def rewrite_hints(
    text: str,
    genre: str | None = None,
    findings: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """One hint per rule hit, in text order.

    Each hint: ``{rule_id, category, severity, line, start, end, match,
    sentence, suggestion, action, confidence, fix, why, example_bad,
    example_good}``. ``suggestion`` is the rewritten sentence (``""`` means
    delete the sentence or line) or ``None`` when ``confidence == "manual"``.
    Pass ``findings`` (e.g. from :func:`vnstyle.checker.check`) to reuse hits and
    keep any ``in_voice`` marks.
    """
    text = normalize(text)
    hits = findings if findings is not None else find_matches(text, genre=genre)
    rules = {r.id: r for r in load_rules()}
    out: list[dict[str, Any]] = []
    for h in hits:
        r = rules.get(h["rule_id"])
        strat = STRATEGIES.get(h["rule_id"])
        edit = strat(text, h) if strat else None
        s, e = sentence_span(text, h["start"])
        if edit is not None:
            s, e = min(s, edit.start), max(e, edit.end)
        sentence = text[s:e]
        hint: dict[str, Any] = {
            "rule_id": h["rule_id"],
            "category": h["category"],
            "severity": h["severity"],
            "line": _line_no(text, h["start"]),
            "start": h["start"],
            "end": h["end"],
            "match": h["match"],
            "sentence": sentence.strip(),
            "suggestion": None,
            "action": "manual",
            "confidence": "manual",
            "fix": h["fix"],
            "why": h["why"],
            "example_bad": r.example_bad if r else "",
            "example_good": r.example_good if r else "",
        }
        if "in_voice" in h:
            hint["in_voice"] = h["in_voice"]
        if edit is not None:
            new = _cleanup(_apply_in(sentence, s, [edit]), capitalize=_starts_upper(sentence))
            hint.update(suggestion=new, action="delete" if new == "" else "replace", confidence=edit.confidence)
        out.append(hint)
    return out


def apply_rewrites(
    text: str,
    genre: str | None = None,
    include_draft: bool = True,
    findings: list[dict[str, Any]] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Apply every non-overlapping suggested edit; return ``(new_text, applied_hints)``.

    ``auto`` edits are always applied, ``draft`` ones only if ``include_draft``.
    Hits marked ``in_voice`` (the user's own habit, see :mod:`vnstyle.voice`) are
    skipped. Edits are applied sentence by sentence, then each changed sentence
    is cleaned up (spaces, stray commas, capital letter).
    """
    text = normalize(text)
    hits = findings if findings is not None else find_matches(text, genre=genre)
    edits: list[tuple[Edit, dict[str, Any]]] = []
    for h in hits:
        if h.get("in_voice"):
            continue
        strat = STRATEGIES.get(h["rule_id"])
        ed = strat(text, h) if strat else None
        if ed is None or (ed.confidence == "draft" and not include_draft):
            continue
        edits.append((ed, h))
    edits.sort(key=lambda p: (p[0].start, -(p[0].end - p[0].start)))
    chosen: list[tuple[Edit, dict[str, Any]]] = []
    last = -1
    for ed, h in edits:
        if ed.start >= last:
            chosen.append((ed, h))
            last = max(ed.end, ed.start + 1)
    # Group by sentence span (a deleted line/sentence is its own group).
    groups: list[tuple[int, int, list[Edit]]] = []
    for ed, _ in chosen:
        s, e = sentence_span(text, ed.start)
        s, e = min(s, ed.start), max(e, ed.end)
        if groups and s < groups[-1][1]:
            gs, ge, eds = groups[-1]
            groups[-1] = (gs, max(ge, e), eds + [ed])
        else:
            groups.append((s, e, [ed]))
    out = text
    for s, e, eds in reversed(groups):
        seg = text[s:e]
        new = _cleanup(_apply_in(seg, s, eds), capitalize=_starts_upper(seg))
        out = out[:s] + new + out[e:]
    out = re.sub(r"[ \t]+\n", "\n", out)
    out = re.sub(r"\n{3,}", "\n\n", out).strip() + ("\n" if text.endswith("\n") else "")
    return out, [h for _, h in chosen]


_SEV_VI = {"high": "nặng", "medium": "vừa", "low": "nhẹ"}
_CONF_VI = {"auto": "sửa máy móc, giữ nghĩa", "draft": "bản nháp, đọc lại nghĩa", "manual": "cần tự viết lại"}


def render_hints(hints: list[dict[str, Any]], max_items: int | None = None) -> str:
    """Plain-text list of hints (Vietnamese), heaviest first, for the CLI and MCP."""
    order = sorted(hints, key=lambda h: (-SEVERITY_WEIGHT[h["severity"]], h["start"]))
    if max_items is not None:
        order = order[:max_items]
    if not order:
        return "Không có chỗ nào khớp luật."
    # Two rules often hit the same sentence with the same fix (e.g. bold label + bold): show it once.
    merged: list[tuple[dict[str, Any], list[str]]] = []
    seen: dict[tuple[int, str, str | None], int] = {}
    for h in order:
        key = (h["line"], h["sentence"], h["suggestion"])
        if h["suggestion"] is not None and key in seen:
            merged[seen[key]][1].append(h["rule_id"])
            continue
        if h["suggestion"] is not None:
            seen[key] = len(merged)
        merged.append((h, [h["rule_id"]]))
    lines: list[str] = []
    for i, (h, ids) in enumerate(merged, 1):
        tag = " (giọng riêng của bạn)" if h.get("in_voice") else ""
        lines.append(f"{i}. [{_SEV_VI[h['severity']]}] {', '.join(ids)}, dòng {h['line']}{tag}: «{h['match']}»")
        lines.append(f"   Câu gốc: {h['sentence']}")
        if h["suggestion"] is None:
            lines.append(f"   Gợi ý:   (tự viết lại) {h['fix']}")
            if h["example_good"]:
                lines.append(f"   Ví dụ:   «{h['example_bad']}» -> «{h['example_good']}»")
        else:
            sug = h["suggestion"] or "(bỏ câu/dòng này)"
            lines.append(f"   Gợi ý:   {sug}  [{_CONF_VI[h['confidence']]}]")
            if h["confidence"] == "draft":
                lines.append(f"   Lưu ý:   {h['fix']}")
    return "\n".join(lines)


def revision_prompt(text: str, hints: list[dict[str, Any]], score: int | None = None, voice: str | None = None) -> str:
    """Prompt for the second pass: hand the draft and the hints to any LLM to revise."""
    head = "Đây là bản nháp tiếng Việt và kết quả kiểm tra của vnstyle"
    head += f" (điểm {score}/100, càng cao càng giống văn máy)." if score is not None else "."
    rules = [
        "Sửa lần lượt từng chỗ dưới đây, mức nặng trước.",
        "Chỗ có 'Gợi ý': dùng câu gợi ý nếu giữ đúng nghĩa; nếu không, viết câu khác theo cùng hướng.",
        "Chỗ 'tự viết lại': làm theo chỉ dẫn và ví dụ. Chỉ dùng chi tiết có sẵn trong bài; "
        "nếu bài không có chi tiết cụ thể thì bỏ câu đó hoặc nói ngắn lại, đừng bịa số liệu.",
        "Không thêm ý mới, không thêm tiêu đề, gạch đầu dòng hay chữ đậm.",
        "Đừng cố rải dấu ba chấm, ngoặc đơn hay khẩu ngữ cho có; giữ nhịp tự nhiên của bài.",
    ]
    if voice:
        rules.append(f"Giữ giọng '{voice}': chỗ đánh dấu 'giọng riêng của bạn' là thói quen của người viết, được giữ.")
    return (
        f"{head}\n\nCách sửa:\n" + "\n".join(f"- {r}" for r in rules)
        + "\n\nCác chỗ cần sửa:\n" + render_hints(hints)
        + "\n\nBản nháp:\n<<<\n" + text.strip() + "\n>>>\n\n"
        "Chỉ trả về bản đã sửa, không giải thích."
    )
