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


def test_server_lists_tools_and_prompt():
    srv = server.create_server()

    async def run():
        tools = {t.name for t in await srv.list_tools()}
        prompts = {p.name for p in await srv.list_prompts()}
        res = await srv.call_tool("list_rules", {"category": "connector"})
        return tools, prompts, res

    tools, prompts, res = asyncio.run(run())
    assert set(server.TOOL_NAMES) <= tools
    assert "viet_nhu_nguoi" in prompts
    assert not getattr(res, "is_error", False)
