import asyncio

from vnstyle import server
from vnstyle.voice import list_voice_profiles, load_voice_profile


def test_tool_functions(human_text, ai_text):
    r = server.check_text(ai_text)
    assert r["score"] > 0 and r["findings"] and "metrics" not in r
    s = server.suggest_fixes(ai_text, genre="blog_essay")
    assert s["suggestions"] and "Mức" in s["instructions_vi"]
    rules = server.list_rules()
    assert rules["count"] >= 10 and "connector" in rules["categories"]
    only = server.list_rules("formatting")
    assert only["count"] >= 1 and all(r["category"] == "formatting" for r in only["rules"])
    prof = server.get_style_profile("blog_essay")
    assert prof["source"] == "heuristic" and prof["guidance"]
    g = server.list_genres()
    assert g["genres"] == [] and "note" in g


def test_voice_profile_roundtrip(human_text):
    out = server.build_voice_profile([human_text, human_text + "\nMột câu nữa thôi."], "huy-test")
    assert out["n_samples"] == 2 and out["path"].endswith("huy-test.json")
    assert list_voice_profiles() == ["huy-test"]
    assert load_voice_profile("huy-test")["kind"] == "voice"
    p = server.get_style_profile(name="huy-test")
    assert p["source"] == "voice:huy-test" and p["key_metrics"]
    assert "error" in server.get_style_profile(name="khong-co")
    assert server.list_genres()["voice_profiles"] == ["huy-test"]


def test_prompt_text():
    t = server.viet_nhu_nguoi("xe buýt", "blog_essay")
    assert "check_text" in t and "xe buýt" in t
    t2 = server.viet_hai_luot("xe buýt", "blog_essay", "toi")
    assert "rewrite_hints" in t2 and 'voice="toi"' in t2 and "Lượt 2" in t2 and "in_voice" in t2
    assert "get_style_profile()" in server.viet_hai_luot()


def test_rewrite_tool_and_fix_prompt(ai_text, human_text):
    r = server.rewrite_hints(ai_text, genre="blog_essay")
    assert r["n_hits"] == len(r["hints"]) > 0 and r["draft_text"] and "Câu gốc" in r["instructions_vi"]
    assert {h["confidence"] for h in r["hints"]} == {"auto", "draft", "manual"}
    assert server.rewrite_hints(human_text)["n_hits"] == 0
    p = server.sua_ban_nhap(ai_text, "blog_essay")
    assert "Bản nháp:" in p and "Gợi ý" in p


def test_voice_params(tmp_path, human_text, ai_text):
    d = tmp_path / "bai"
    d.mkdir()
    for i in range(5):
        (d / f"{i}.txt").write_text(human_text + "\nThêm câu." * i, encoding="utf-8")
    out = server.build_voice_profile(name="toi", folder=str(d))
    assert out["n_samples"] == 5 and out["path"].endswith("toi.json")
    assert "error" in server.build_voice_profile(name="x", folder=str(tmp_path / "khong"))
    assert "error" in server.build_voice_profile([], "x")
    c = server.check_text(ai_text, voice="toi")
    assert c["voice"]["score"] > 40
    assert "voice" in server.rewrite_hints(ai_text, voice="toi")
    assert server.suggest_fixes(ai_text, voice="toi")["suggestions"]
    for fn in (server.check_text, server.suggest_fixes, server.rewrite_hints):
        assert "error" in fn(ai_text, voice="khong-co")


def test_server_lists_tools_and_prompt():
    srv = server.create_server()

    async def run():
        tools = {t.name for t in await srv.list_tools()}
        prompts = {p.name for p in await srv.list_prompts()}
        res = await srv.call_tool("list_rules", {"category": "connector"})
        rw = await srv.call_tool("rewrite_hints", {"text": "Món này thực sự rất ngon."})
        pr = await srv.get_prompt("viet_hai_luot", {"topic": "xe buýt"})
        return tools, prompts, (res, rw, pr)

    tools, prompts, (res, rw, pr) = asyncio.run(run())
    assert set(server.TOOL_NAMES) <= tools
    assert set(server.PROMPT_NAMES) <= prompts
    assert not getattr(res, "is_error", False) and not getattr(rw, "is_error", False)
    assert "rewrite_hints" in str(pr)
