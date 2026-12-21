import json

import pytest

from vnstyle import server
from vnstyle.checker import check, load_default_human_profile
from vnstyle.cli import main
from vnstyle.model import sigmoid
from vnstyle.paragraphs import _logit_fn, paragraph_report, render_paragraphs, split_blocks


@pytest.fixture
def packaged(monkeypatch):
    monkeypatch.delenv("VNSTYLE_HUMAN_PROFILE", raising=False)


def test_split_blocks(ai_text):
    b = split_blocks(ai_text)
    assert [(x["line_start"], x["line_end"]) for x in b] == [(1, 3), (5, 5), (7, 7), (9, 11), (13, 13)]
    assert b[0]["text"].startswith("## Giới thiệu")  # heading attached to next paragraph
    assert b[3]["text"].count("\n") == 2  # the three bullet lines are one block
    assert split_blocks("## Chỉ có tiêu đề") == [{"line_start": 1, "line_end": 1, "text": "## Chỉ có tiêu đề"}]
    assert split_blocks("") == []


def test_logit_matches_model(packaged, ai_text, human_text):
    prof = load_default_human_profile()
    for t in (human_text, human_text + "\n" + ai_text):
        res = check(t, genre="blog_essay")
        lg = _logit_fn(prof, "blog_essay", res["score_method"])(t)
        assert abs(sigmoid(lg) - res["score_parts"]["model_prob"]) < 1e-4


def test_ai_blocks_push_human_blocks_do_not(packaged, ai_text, human_text):
    mix = human_text + "\n" + ai_text
    rep = paragraph_report(mix, genre="blog_essay")
    assert rep["score"] == check(mix, genre="blog_essay")["score"]  # whole-text score unchanged
    assert rep["push_unit"] == "logit" and rep["n_blocks"] == len(rep["blocks"]) == 9
    human_blocks = [b for b in rep["blocks"] if b["line_end"] <= 7]
    assert all(b["push"] <= 0.1 for b in human_blocks)
    top = rep["blocks"][rep["top"][0]]
    assert top["line_start"] > 7 and "bold-label-bullet" in top["findings"]
    assert abs(sum(b["share"] for b in rep["blocks"]) - 100) < 0.5
    txt = render_paragraphs(rep)
    assert "Đoạn đẩy điểm" in txt and "dòng 17–19" in txt


def test_fallback_without_model(ai_text, human_text):
    rep = paragraph_report(human_text + "\n" + ai_text)  # conftest hides the human profile -> legacy
    assert rep["score_method"] == "rules+metrics" and rep["push_unit"] == "điểm"
    assert rep["top"]
    assert "Không đoạn nào" in render_paragraphs(paragraph_report(human_text))


def test_cli_and_server(packaged, tmp_path, capsys, ai_text, human_text):
    f = tmp_path / "a.txt"
    f.write_text(human_text + "\n" + ai_text, encoding="utf-8")
    assert main(["check", str(f), "--by-paragraph"]) == 0
    assert "Đoạn đẩy điểm" in capsys.readouterr().out
    assert main(["check", str(f), "--by-paragraph", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["paragraphs"]["top"]
    r = server.check_paragraphs(ai_text)
    assert r["blocks"] and "summary_vi" in r
