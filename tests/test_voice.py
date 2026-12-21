import json

import pytest

from vnstyle import voice as V
from vnstyle.checker import check, suggest
from vnstyle.metrics import compute


def _write_samples(folder, text, n=6):
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        (folder / f"bai{i}.txt").write_text(text.replace("32", str(30 + i)) + "\nThêm một câu ngắn." * i, encoding="utf-8")


def test_build_from_dir(tmp_path, human_text):
    d = tmp_path / "bai"
    _write_samples(d, human_text)
    (d / "ghichu.md").write_text("title: x\n---\n" + human_text, encoding="utf-8")
    (d / "_bo.txt").write_text(human_text, encoding="utf-8")
    (d / ".an").mkdir()
    (d / ".an" / "x.txt").write_text(human_text, encoding="utf-8")
    prof = V.build_voice_profile_from_dir(d, "toi")
    assert prof["source_files"] == 7 and prof["n_samples"] == 7
    assert prof["kind"] == "voice" and prof["name"] == "toi"
    saved = json.loads(open(prof["path"], encoding="utf-8").read())
    assert human_text[:30] not in json.dumps(saved, ensure_ascii=False)  # numbers only, no text
    assert V.list_voice_profiles() == ["toi"]
    assert any("3000" in w for w in prof["warnings"])
    assert V.delete_voice_profile("toi") and V.list_voice_profiles() == []


def test_build_errors(tmp_path):
    with pytest.raises(NotADirectoryError):
        V.build_voice_profile_from_dir(tmp_path / "khong-co", "x")
    (tmp_path / "rong").mkdir()
    with pytest.raises(ValueError):
        V.build_voice_profile_from_dir(tmp_path / "rong", "x")
    with pytest.raises(ValueError):
        V.build_voice_profile(["abc"], "tên có dấu cách")
    with pytest.raises(ValueError):
        V.build_voice_profile(["", "  "], "x")


def test_warning_for_few_samples(human_text):
    prof = V.build_voice_profile([human_text], "it", save=False)
    assert any("ít nhất 5" in w for w in prof["warnings"])
    big = V.build_voice_profile([human_text * 5] * 6, "du", save=False)
    assert big["warnings"] == []


def test_distance_own_text_low_ai_text_high(tmp_path, human_text, ai_text):
    _write_samples(tmp_path / "bai", human_text)
    prof = V.build_voice_profile_from_dir(tmp_path / "bai", "toi")
    own = V.voice_distance(compute(human_text), prof)
    other = V.voice_distance(compute(ai_text), prof)
    assert own["score"] < 25 < 45 < other["score"]
    assert other["flags"] and abs(other["flags"][0]["z"]) >= abs(other["flags"][-1]["z"])
    f = other["flags"][0]
    assert "giọng bạn" in f["advice_vi"] and f["direction"] in ("high", "low")
    assert V.voice_distance(compute("Ngắn quá."), prof)["score"] is None


def test_spread_floor_keeps_z_bounded(human_text):
    prof = V.build_voice_profile([human_text] * 3, "giong", save=False)  # identical samples: p10 == p90
    out = V.voice_distance(compute(human_text + "\nThêm một câu."), prof)
    assert out["score"] is not None and out["score"] <= 25
    assert all(abs(f["z"]) < 50 for f in out["flags"])
    assert V.spread_floor("bold_per_1k") == 1.0 and V.spread_floor("bullet_line_share") == 0.05


def test_check_with_voice_name_and_path(tmp_path, human_text, ai_text):
    prof = V.build_voice_profile([human_text] * 6, "toi")
    r1 = check(ai_text, voice="toi")
    r2 = check(ai_text, voice=prof["path"])
    assert r1["voice"]["score"] == r2["voice"]["score"] and r1["voice"]["name"] == "toi"
    assert "Lệch giọng 'toi'" in r1["summary_vi"]
    assert all("in_voice" in h for h in r1["findings"])
    with pytest.raises(FileNotFoundError):
        check(ai_text, voice="khong-co")


def test_in_voice_marks_own_habits():
    mine = ["Món này thực sự ngon. Tôi thực sự thích quán này, thực sự đấy. " * 3] * 5
    prof = V.build_voice_profile(mine, "thuc-su", save=False)
    assert prof["rule_rates"]["thuc-su"] > 0
    res = check("Quán này thực sự đông vào cuối tuần, phải chờ khá lâu mới có bàn.", voice=prof)
    assert [h["in_voice"] for h in res["findings"] if h["rule_id"] == "thuc-su"] == [True]
    res2 = check("Trong bối cảnh hiện nay, quán này thực sự đông.", voice=prof)
    marks = {h["rule_id"]: h["in_voice"] for h in res2["findings"]}
    assert marks["trong-boi-canh"] is False
    items = suggest("", result=res)
    assert any(i.get("in_voice") for i in items if i["kind"] == "rule")


def test_suggest_has_voice_items(human_text, ai_text):
    prof = V.build_voice_profile([human_text] * 6, "toi", save=False)
    items = suggest(ai_text, voice=prof)
    v = [i for i in items if i["kind"] == "voice"]
    assert v and all("giọng bạn" in i["instruction"] for i in v)


def test_old_profile_without_rule_rates(human_text, ai_text):
    prof = V.build_voice_profile([human_text] * 6, "cu", save=False)
    prof.pop("rule_rates")
    res = check(ai_text, voice=prof)
    assert not any(h["in_voice"] for h in res["findings"])
