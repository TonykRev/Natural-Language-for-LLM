"""Điểm của bản 0.2.0 không được đổi (snapshot chụp trước khi sửa, xem tests/data/baseline_v020.json)."""

import json
from pathlib import Path

import pytest

from vnstyle.checker import check

BASE = json.loads((Path(__file__).parent / "data" / "baseline_v020.json").read_text(encoding="utf-8"))


@pytest.fixture
def packaged_profile(monkeypatch):
    monkeypatch.delenv("VNSTYLE_HUMAN_PROFILE", raising=False)
    monkeypatch.delenv("VNSTYLE_MODEL", raising=False)


def test_scores_unchanged(packaged_profile):
    diffs = []
    for key, want in BASE["results"].items():
        name, genre = key.split("|")
        res = check(BASE["texts"][name], genre=None if genre == "None" else genre)
        got = {"score": res["score"], "legacy": res["score_parts"]["legacy_score"],
               "method": res["score_method"], "n_findings": len(res["findings"])}
        if got != want:
            diffs.append((key, want, got))
    assert not diffs, diffs[:5]
    assert len(BASE["results"]) == 455


def test_voice_does_not_change_ai_score(packaged_profile, tmp_path):
    from vnstyle.voice import build_voice_profile

    prof = build_voice_profile([BASE["texts"]["human"]] * 3, "x", save=False)
    for name in ("human", "ai", "mix"):
        a = check(BASE["texts"][name], genre="blog_essay")
        b = check(BASE["texts"][name], genre="blog_essay", voice=prof)
        assert a["score"] == b["score"] and a["score_parts"] == b["score_parts"]
        assert "voice" not in a and "voice" in b
