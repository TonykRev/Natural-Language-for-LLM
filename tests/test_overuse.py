"""Cảnh báo sửa quá tay: rải dấu ba chấm, ngoặc đơn, khẩu ngữ để hạ điểm."""

import pytest

from vnstyle.checker import OVERUSE_ADVICE, OVERUSE_METRICS, check, suggest

GAMED = ("Hôm qua mình đi chợ... Đông lắm nhé! Ừ thì thế đấy... (mà cũng chẳng sao). Bác bán rau kể chuyện nhé... "
         "thương lắm cơ! Sao lại thế nhỉ? (chả biết nữa). Thôi kệ đi mà... Mai lại đi nhé! Vui ghê cơ... (thật đấy). "
         "Hay là thôi nhỉ? Ừ, thôi mà... Chán thế cơ chứ! Đi về thôi nhé... (trời mưa). ") * 2


@pytest.fixture
def packaged(monkeypatch):
    monkeypatch.delenv("VNSTYLE_HUMAN_PROFILE", raising=False)


def test_gamed_text_low_score_but_flagged(packaged, human_text):
    r = check(GAMED, genre="blog_essay")
    assert r["score"] <= 20  # the model is fooled...
    flagged = {o["metric"] for o in r["overuse"]}
    assert {"ellipsis_per_1k", "paren_per_1k"} <= flagged  # ...the warning is not
    assert "sửa quá tay" in r["summary_vi"]
    for o in r["overuse"]:
        assert o["value"] > o["limit"] > 0 and o["advice_vi"]
    items = [i for i in suggest(GAMED, genre="blog_essay", result=r) if i["kind"] == "overuse"]
    assert len(items) == len(r["overuse"])
    assert check(human_text, genre="blog_essay")["overuse"] == []


def test_no_profile_no_overuse():
    r = check(GAMED, genre="blog_essay")  # conftest hides the profile
    assert r["range_source"] == "heuristic" and r["overuse"] == []


def test_short_text_skipped(packaged):
    assert check("Ừ... (thế đấy) nhé!", genre="blog_essay")["overuse"] == []


def test_advice_covers_metrics():
    assert set(OVERUSE_ADVICE) == set(OVERUSE_METRICS)
    import json

    from vnstyle.lexicon import DATA_DIR

    w = json.loads((DATA_DIR / "model.json").read_text(encoding="utf-8"))["weights"]
    assert all(w[f"z:{k}"] < 0 for k in OVERUSE_METRICS)  # only features the model reads as human
