"""Ngưỡng theo thể loại (scripts/calibrate.py) và theo dõi theo năm (scripts/eval_drift.py)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from vnstyle.checker import check

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


CAL = _load("calibrate")
DR = _load("eval_drift")


@pytest.fixture
def packaged(monkeypatch, tmp_path):
    monkeypatch.delenv("VNSTYLE_HUMAN_PROFILE", raising=False)
    monkeypatch.setenv("VNSTYLE_THRESHOLDS", str(tmp_path / "thresholds.json"))
    return tmp_path / "thresholds.json"


def _docs(folder, human_text, ai_text, n=25):
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        year = 2019 + i % 6
        text = ai_text if i % 5 == 0 else human_text + "\nThêm một câu." * (i % 4)
        (folder / f"{i:03d}.txt").write_text(f"genre: blog_essay\ndate: {year}-05-01\n---\n{text}", encoding="utf-8")


def test_no_file_no_change(packaged, human_text):
    r = check(human_text, genre="blog_essay")
    assert "thresholds" not in r and "10% bài người" not in r["summary_vi"]


def test_calibrate_and_use(packaged, tmp_path, human_text, ai_text, capsys):
    _docs(tmp_path / "nguoi", human_text, ai_text)
    before = check(human_text, genre="blog_essay")
    assert CAL.main(["--human", str(tmp_path / "nguoi"), "--out", str(packaged)]) == 0
    t = json.loads(packaged.read_text(encoding="utf-8"))["genres"]["blog_essay"]
    assert t["n"] == 25 and t["fpr3"] >= t["fpr10"] and 0 < t["share_ge_50"] < 1
    after = check(human_text, genre="blog_essay")
    assert after["score"] == before["score"] and after["thresholds"]["fpr10"] == t["fpr10"]
    assert "10% bài người" in after["summary_vi"]
    assert "thresholds" not in check(human_text, genre="news_report")  # genre not calibrated
    assert CAL.thresholds({"x": [1] * 5}) == {}  # too few docs


def test_drift(packaged, tmp_path, human_text, ai_text, capsys):
    _docs(tmp_path / "nam", human_text, ai_text, n=12)
    (tmp_path / "nam" / "khong_ngay.txt").write_text(human_text, encoding="utf-8")
    years = DR.by_year(__import__("vnstyle.io", fromlist=["read_dir"]).read_dir(tmp_path / "nam"))
    assert sorted(years) == [2019, 2020, 2021, 2022, 2023, 2024] and sum(map(len, years.values())) == 12
    res = DR.summarise(years)
    assert "from_2023_share_ge_50" in res and res["by_year"][2019]["n"] == 2
    assert DR.main([str(tmp_path / "nam"), "--genre", "blog_essay"]) == 0
    assert "Bị chấm nhầm" in capsys.readouterr().out
