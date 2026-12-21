"""MCP server (stdio) exposing vnstyle to Claude Desktop and other MCP clients.

Run: ``python -m vnstyle.server`` (or ``vnstyle serve``).

The tool functions are plain module-level functions so they can be tested and
reused without MCP; :func:`create_server` registers them on an ``MCPServer``
(mcp >= 2; falls back to ``FastMCP`` on mcp 1.x).
"""

from __future__ import annotations

from typing import Any

from . import checker as _checker
from . import genres as _genres
from . import rewrite as _rewrite
from . import voice as _voice
from .profile import METRIC_LABELS_VI
from .rules import load_rules

__all__ = [
    "get_style_profile",
    "check_text",
    "suggest_fixes",
    "rewrite_hints",
    "check_paragraphs",
    "list_rules",
    "build_voice_profile",
    "list_genres",
    "viet_nhu_nguoi",
    "viet_hai_luot",
    "sua_ban_nhap",
    "PROMPT_NAMES",
    "create_server",
    "TOOL_NAMES",
    "main",
]

TOOL_NAMES = ("get_style_profile", "check_text", "suggest_fixes", "rewrite_hints", "check_paragraphs", "list_rules",
              "build_voice_profile", "list_genres")
PROMPT_NAMES = ("viet_nhu_nguoi", "viet_hai_luot", "sua_ban_nhap")

SUMMARY_METRICS: tuple[str, ...] = (
    "sent_len_mean", "sent_len_cv", "short_sent_share", "long_sent_share", "para_sent_mean",
    "para_open_connector_share", "connector_per_1k", "stock_phrase_per_1k", "first_person_per_1k",
    "colloquial_per_1k", "bullet_line_share", "bold_per_1k", "comma_per_sent", "dash_per_1k",
    "triad_per_1k", "mattr_100",
)

GENERAL_GUIDANCE: tuple[str, ...] = (
    "Vào thẳng ý, không mở bài bằng 'Trong bối cảnh hiện nay' hay lời mời 'Hãy cùng tìm hiểu'.",
    "Đừng mở đoạn bằng 'Ngoài ra,', 'Bên cạnh đó,', 'Hơn nữa,'; để ý trước dẫn sang ý sau.",
    "Câu dài ngắn xen kẽ; đoạn cũng vậy, có đoạn chỉ một câu.",
    "Thay cụm sáo (đóng vai trò quan trọng, góp phần nâng cao, đa dạng và phong phú) bằng chi tiết, số liệu, ví dụ thật.",
    "Hạn chế gạch đầu dòng, chữ đậm và nhãn 'Ý chính:'; viết thành đoạn văn.",
    "Không kết bài bằng 'Tóm lại,' nhắc lại toàn bộ; kết bằng ý mới hoặc việc cụ thể.",
    "Ít gạch dài (—); dùng dấu phẩy, ngoặc đơn hoặc tách câu.",
)


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") if abs(v) < 100 else f"{v:.0f}"


def _profile_guidance(mets: dict[str, dict[str, float]]) -> list[str]:
    g: list[str] = []

    def rng(k: str) -> tuple[float, float, float] | None:
        v = mets.get(k)
        return (v["p10"], v["p50"], v["p90"]) if v and v.get("n", 0) else None

    if r := rng("sent_len_mean"):
        g.append(f"Câu trung bình khoảng {_fmt(r[1])} âm tiết (đa số bài trong {_fmt(r[0])}–{_fmt(r[2])}).")
    if r := rng("short_sent_share"):
        g.append(f"Khoảng {r[1]:.0%} câu là câu ngắn dưới 8 âm tiết.")
    if r := rng("para_sent_mean"):
        g.append(f"Mỗi đoạn trung bình {_fmt(r[1])} câu.")
    if r := rng("para_open_connector_share"):
        g.append(f"Chỉ khoảng {r[1]:.0%} đoạn mở bằng từ nối (tối đa thường gặp {r[2]:.0%}).")
    if r := rng("first_person_per_1k"):
        g.append(f"Đại từ ngôi thứ nhất khoảng {_fmt(r[1])} lần/1000 âm tiết.")
    if r := rng("bullet_line_share"):
        g.append(f"Dòng gạch đầu dòng chiếm khoảng {r[1]:.0%} số dòng (p90 {r[2]:.0%}).")
    if r := rng("comma_per_sent"):
        g.append(f"Khoảng {_fmt(r[1])} dấu phẩy mỗi câu.")
    return g


def get_style_profile(genre: str | None = None, name: str | None = None) -> dict[str, Any]:
    """Style profile of human Vietnamese writing for a genre (or a saved personal voice if ``name``).

    Returns readable guidance plus the key metrics (p10/p50/p90).
    """
    if name:
        try:
            prof = _voice.load_voice_profile(name)
        except FileNotFoundError:
            return {"error": f"Không có profile giọng '{name}'.", "available": _voice.list_voice_profiles()}
        block, source = prof.get("overall", {}), f"voice:{name}"
    else:
        human = _checker.load_default_human_profile()
        if human is None:
            return {
                "source": "heuristic",
                "genre": genre,
                "note": "Chưa có profile văn người (data/profiles/human_profile.json). Chỉ dẫn dưới đây là chung.",
                "guidance": list(GENERAL_GUIDANCE),
                "key_metrics": {
                    k: {"label_vi": METRIC_LABELS_VI.get(k, k), "p10": lo, "p90": hi}
                    for k, (lo, hi) in _checker.HEURISTIC_RANGES.items()
                },
            }
        groups = human.get("groups") or {}
        if genre and genre in groups:
            block, source = groups[genre], f"profile:{genre}"
        else:
            block, source = human.get("overall", {}), "profile:overall"
    gi = _genres.get_genre(genre)
    general = list(gi.guidance) if gi and gi.guidance else list(GENERAL_GUIDANCE)
    mets = block.get("metrics", {})
    key = {
        k: {"label_vi": METRIC_LABELS_VI.get(k, k), **{q: round(mets[k][q], 4) for q in ("p10", "p50", "p90")}}
        for k in SUMMARY_METRICS
        if k in mets and mets[k].get("n", 0)
    }
    out: dict[str, Any] = {
        "source": source,
        "genre": genre,
        "n_docs": block.get("n_docs", 0),
        "n_words": block.get("n_words", 0),
        "guidance": _profile_guidance(mets) + general,
        "key_metrics": key,
        "top_para_openers": block.get("top_para_openers", [])[:10],
    }
    if gi:
        out["genre_label_vi"] = gi.label_vi
    if genre and not name and source == "profile:overall":
        out["note"] = f"Không có nhóm thể loại '{genre}', dùng số liệu tổng."
        if gi and not gi.measured:
            out["note"] += " Thể loại này chưa có dữ liệu trong repo; xem docs/the-loai-moi.md để tự dựng profile."
    return out


def _voice_missing(name: str) -> dict[str, Any]:
    return {"error": f"Không có profile giọng '{name}'.", "available": _voice.list_voice_profiles()}


def check_text(text: str, genre: str | None = None, voice: str | None = None) -> dict[str, Any]:
    """Check Vietnamese text: score 0–100 (higher = more AI-like), rule findings and metric flags.

    With ``voice`` (a saved personal voice name) also returns how far the text is from that voice.
    """
    try:
        res = _checker.check(text, genre=genre, voice=voice)
    except FileNotFoundError:
        return _voice_missing(voice or "")
    res.pop("metrics", None)
    return res


def _render(items: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    cur = None
    for it in items:
        sev = {"high": "nặng", "medium": "vừa", "low": "nhẹ"}[it["severity"]]
        if it["severity"] != cur:
            cur = it["severity"]
            lines.append(f"## Mức {sev}")
        ex = f" Ví dụ trong bài: {'; '.join(repr(e) for e in it['examples'])}." if it["examples"] else ""
        lines.append(f"- [{it['category']}] {it['instruction']} ({it['count']} lần).{ex}")
    return "\n".join(lines) if lines else "Không có gì cần sửa theo luật và chỉ số hiện có."


def suggest_fixes(text: str, genre: str | None = None, voice: str | None = None) -> dict[str, Any]:
    """Concrete, prioritised fix instructions for the text (high severity first)."""
    try:
        res = _checker.check(text, genre=genre, voice=voice)
    except FileNotFoundError:
        return _voice_missing(voice or "")
    items = _checker.suggest(text, genre=genre, result=res)
    return {"score": res["score"], "summary_vi": res["summary_vi"], "suggestions": items, "instructions_vi": _render(items)}


def rewrite_hints(text: str, genre: str | None = None, voice: str | None = None) -> dict[str, Any]:
    """Every rule hit with its sentence and a suggested rewrite of that sentence.

    ``confidence``: ``auto`` (safe, keeps meaning), ``draft`` (read before using) or
    ``manual`` (no suggestion; follow ``fix`` and ``example_good``). ``draft_text`` is the
    whole text with all suggestions applied, a starting point for the second pass.
    """
    try:
        res = _checker.check(text, genre=genre, voice=voice)
    except FileNotFoundError:
        return _voice_missing(voice or "")
    hints = _rewrite.rewrite_hints(text, findings=res["findings"])
    draft, applied = _rewrite.apply_rewrites(text, findings=res["findings"])
    out: dict[str, Any] = {
        "score": res["score"],
        "summary_vi": res["summary_vi"],
        "n_hits": len(hints),
        "hints": hints,
        "draft_text": draft,
        "n_applied": len(applied),
        "instructions_vi": _rewrite.render_hints(hints),
    }
    if res.get("voice"):
        out["voice"] = res["voice"]
    return out


def check_paragraphs(text: str, genre: str | None = None) -> dict[str, Any]:
    """Which paragraphs push the AI-likeness score up most (leave-one-out), for long texts.

    Each block has ``share`` (percent of the total push), ``own_score`` and rule ``findings``.
    Fix the blocks listed in ``top`` first.
    """
    from .paragraphs import paragraph_report, render_paragraphs

    rep = paragraph_report(text, genre=genre)
    rep["summary_vi"] = render_paragraphs(rep)
    return rep


def list_rules(category: str | None = None) -> dict[str, Any]:
    """List detection rules, optionally filtered by category."""
    rs = load_rules()
    cats = sorted({r.category for r in rs})
    sel = [r.to_dict() for r in rs if category is None or r.category == category]
    return {"count": len(sel), "categories": cats, "rules": sel}


def build_voice_profile(samples: list[str] | None = None, name: str = "", folder: str | None = None) -> dict[str, Any]:
    """Build and save a personal voice profile from the user's own writing.

    Give either ``samples`` (texts) or ``folder`` (a local folder of .txt/.md files). Only numbers
    are saved, never the texts.
    """
    try:
        if folder:
            prof = _voice.build_voice_profile_from_dir(folder, name)
        else:
            prof = _voice.build_voice_profile(samples or [], name)
    except (ValueError, NotADirectoryError) as e:
        return {"error": str(e)}
    mets = prof["overall"]["metrics"]
    return {
        "name": name,
        "path": prof.get("path"),
        "n_samples": prof["n_samples"],
        "n_words": prof["overall"]["n_words"],
        "warnings": prof.get("warnings", []),
        "key_metrics": {k: round(mets[k]["p50"], 4) for k in SUMMARY_METRICS if k in mets},
        "guidance": _profile_guidance(mets),
    }


def list_genres() -> dict[str, Any]:
    """Genres available in the human profile, plus saved voice profiles."""
    prof = _checker.load_default_human_profile()
    genres = [
        {"genre": g, "n_docs": b.get("n_docs", 0), "n_words": b.get("n_words", 0)}
        for g, b in sorted((prof or {}).get("groups", {}).items())
    ]
    have = {g["genre"] for g in genres}
    known = [
        {"genre": g.id, "label_vi": g.label_vi, "measured": g.measured, "has_profile": g.id in have,
         **({"description_vi": g.description_vi} if g.description_vi else {})}
        for g in _genres.GENRES.values()
    ]
    out: dict[str, Any] = {"genres": genres, "known_genres": known, "voice_profiles": _voice.list_voice_profiles()}
    if prof is None:
        out["note"] = "Chưa có profile văn người; dựng bằng 'vnstyle build-profile'."
    return out


def viet_nhu_nguoi(topic: str = "", genre: str = "") -> str:
    """Prompt: two-pass workflow (draft -> check_text -> revise) for human-sounding Vietnamese."""
    g = f" thuộc thể loại '{genre}'" if genre else ""
    t = f" về: {topic}" if topic else ""
    gen_arg = f', genre="{genre}"' if genre else ""
    return (
        f"Hãy viết một bài tiếng Việt{g}{t}, đọc như người viết.\n\n"
        "Quy trình:\n"
        f"1. Gọi get_style_profile(genre{'=' + repr(genre) if genre else '=None'}) để xem chỉ dẫn và số liệu văn người.\n"
        "2. Viết bản nháp theo chỉ dẫn: vào thẳng ý, câu dài ngắn xen kẽ, ít từ nối mở đoạn, không cụm sáo, "
        "không gạch đầu dòng/in đậm nếu không thật cần.\n"
        f"3. Gọi check_text(text=<bản nháp>{gen_arg}). Nếu điểm trên 30 hoặc có lỗi mức nặng, "
        f"gọi suggest_fixes(text=<bản nháp>{gen_arg}) và sửa theo từng chỉ dẫn, mức nặng trước.\n"
        "4. Gọi check_text lần nữa cho bản đã sửa. Chỉ trả về bản cuối, không kèm điểm hay giải thích, "
        "trừ khi người dùng hỏi.\n"
        "Không thêm thông tin mới khi sửa; chỉ đổi cách diễn đạt."
    )


def viet_hai_luot(topic: str = "", genre: str = "", voice: str = "") -> str:
    """Prompt: write a draft, run rewrite_hints, then revise from the result (two passes, at most two rounds)."""
    g = f" thuộc thể loại '{genre}'" if genre else ""
    t = f" về: {topic}" if topic else ""
    args = (f', genre="{genre}"' if genre else "") + (f', voice="{voice}"' if voice else "")
    style = f'get_style_profile(name="{voice}")' if voice else f"get_style_profile(genre={genre!r})" if genre else "get_style_profile()"
    return (
        f"Viết một bài tiếng Việt{g}{t}. Làm đúng hai lượt.\n\n"
        "Lượt 1, viết nháp:\n"
        f"1. Gọi {style} và đọc phần guidance.\n"
        "2. Viết bản nháp: vào thẳng ý, câu dài ngắn xen kẽ, đoạn dài ngắn khác nhau, "
        "dùng chi tiết và con số cụ thể, không tiêu đề mục, không gạch đầu dòng, không in đậm.\n\n"
        "Lượt 2, tự sửa theo checker:\n"
        f"3. Gọi rewrite_hints(text=<bản nháp>{args}).\n"
        "4. Sửa từng chỗ trong 'hints', mức nặng (high) trước:\n"
        "   - confidence 'auto': nhận câu trong 'suggestion' (chuỗi rỗng là bỏ câu đó).\n"
        "   - confidence 'draft': dùng 'suggestion' nếu giữ đúng nghĩa, nếu không thì viết câu khác theo 'fix'.\n"
        "   - confidence 'manual': viết lại theo 'fix', tham khảo 'example_good'. Chỉ dùng chi tiết có trong bài; "
        "không bịa số liệu.\n"
        "   - chỗ có in_voice=true là thói quen của người viết: giữ nguyên.\n"
        + ("   - xem 'voice.flags': kéo các chỉ số lệch về gần giọng của người viết.\n" if voice else "")
        + f"5. Gọi check_text(text=<bản đã sửa>{args}). Nếu điểm vẫn trên 30 hoặc còn lỗi mức nặng, "
        "làm lại bước 3–4 thêm một vòng nữa, rồi dừng.\n\n"
        "Không thêm ý mới khi sửa, không rải dấu ba chấm hay khẩu ngữ cho có. "
        "Chỉ trả về bài cuối cùng, không kèm điểm hay giải thích, trừ khi người dùng hỏi."
    )


def sua_ban_nhap(text: str, genre: str = "", voice: str = "") -> str:
    """Prompt: revise an existing draft using vnstyle's rewrite hints (the second pass only)."""
    res = _checker.check(text, genre=genre or None, voice=voice or None)
    hints = _rewrite.rewrite_hints(text, findings=res["findings"])
    return _rewrite.revision_prompt(text, hints, score=res["score"], voice=voice or None)


def create_server(name: str = "vnstyle") -> Any:
    """Create the MCP server with all tools and the ``viet_nhu_nguoi`` prompt registered."""
    try:
        from mcp.server.mcpserver import MCPServer as _Server  # mcp >= 2
    except ImportError:  # pragma: no cover - mcp 1.x
        from mcp.server.fastmcp import FastMCP as _Server  # type: ignore[no-redef,attr-defined,unused-ignore]

    srv = _Server(name, instructions="Công cụ kiểm tra và hướng dẫn viết tiếng Việt tự nhiên như người viết.")
    for fn in (get_style_profile, check_text, suggest_fixes, rewrite_hints, check_paragraphs, list_rules,
               build_voice_profile, list_genres):
        srv.add_tool(fn)
    if hasattr(srv, "prompt"):
        srv.prompt(name="viet_nhu_nguoi", description="Viết tiếng Việt như người: nháp -> check_text -> sửa.")(viet_nhu_nguoi)
        srv.prompt(name="viet_hai_luot", description="Hai lượt: viết nháp, chạy rewrite_hints, tự sửa theo kết quả.")(viet_hai_luot)
        srv.prompt(name="sua_ban_nhap", description="Lượt hai cho một bản nháp có sẵn: kèm gợi ý viết lại từng chỗ.")(sua_ban_nhap)
    return srv


def main() -> None:
    """Entry point: run the server on stdio."""
    create_server().run()


if __name__ == "__main__":
    main()
