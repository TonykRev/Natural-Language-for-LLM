"""Thể loại mới (v0.3): tech_report, course_project, student_essay. Văn bản mẫu là đoạn tự viết."""

import json
from pathlib import Path

import pytest

from vnstyle import server
from vnstyle.checker import check
from vnstyle.cli import main
from vnstyle.genres import GENRES, MEASURED_GENRES, NEW_GENRES, excluded_rules, ignored_metrics
from vnstyle.io import Doc
from vnstyle.model import feature_vector
from vnstyle.profile import build_profile, merge_profiles
from vnstyle.rules import find_matches, load_rules

REPORT = (Path(__file__).parent / "data" / "bao_cao_tu_viet.txt").read_text(encoding="utf-8")
AI_REPORT = """## Giới thiệu

Trong thời đại công nghệ 4.0, chuyển đổi số ngày càng phát triển mạnh mẽ và đóng vai trò vô cùng quan trọng đối với giáo dục. Hãy cùng tìm hiểu hệ thống quản lý lịch khám thông minh.

## Ưu điểm nổi bật

- **Tiết kiệm thời gian:** Hệ thống giúp người dùng đặt lịch một cách nhanh chóng.
- **Hiệu quả cao:** Giải pháp không chỉ tối ưu mà còn bền vững.
- **Thân thiện:** Giao diện đa dạng và phong phú.

Từ những phân tích trên, có thể thấy rằng hệ thống mang lại nhiều lợi ích thiết thực, góp phần nâng cao chất lượng dịch vụ.
"""


@pytest.fixture
def packaged(monkeypatch):
    monkeypatch.delenv("VNSTYLE_HUMAN_PROFILE", raising=False)


def test_registry():
    assert set(MEASURED_GENRES) | set(NEW_GENRES) == set(GENRES)
    assert len(MEASURED_GENRES) == 7 and set(NEW_GENRES) == {"tech_report", "course_project", "student_essay"}
    for g in MEASURED_GENRES:
        assert excluded_rules(g) == frozenset() and ignored_metrics(g) == frozenset()
    rule_ids = {r.id for r in load_rules()}
    for g in NEW_GENRES:
        assert excluded_rules(g) <= rule_ids and GENRES[g].guidance and not GENRES[g].measured
    assert excluded_rules(None) == frozenset() and excluded_rules("khong-co") == frozenset()


def test_strict_rules_only_with_their_genre():
    strict = [r for r in load_rules() if r.strict_genre]
    assert {r.id for r in strict} == {"thoi-dai-4-0", "tu-nhung-phan-tich-tren", "ngay-cang-chung-chung"}
    for r in strict:
        assert set(r.genres) == set(NEW_GENRES) and r.source == "known"
        assert not r.applies_to(None) and not r.applies_to("blog_essay") and r.applies_to("student_essay")
        assert r.id not in {h["rule_id"] for h in find_matches(r.example_bad)}
        assert r.id in {h["rule_id"] for h in find_matches(r.example_bad, genre="tech_report")}
        assert "strict_genre" in r.to_dict()
    assert "strict_genre" not in load_rules()[0].to_dict()


def test_structure_rules_off_for_reports():
    ids = {h["rule_id"] for h in find_matches(REPORT, genre="tech_report")}
    assert "markdown-heading" not in ids
    assert "markdown-heading" in {h["rule_id"] for h in find_matches(REPORT)}


def test_human_report_scores_low_ai_report_high(packaged):
    assert check(REPORT)["score"] >= 70  # measured genres expect no headings
    for g in NEW_GENRES:
        h, a = check(REPORT, genre=g), check(AI_REPORT, genre=g)
        assert h["score"] <= 35 < 80 <= a["score"], (g, h["score"], a["score"])
        assert "chưa có profile văn người" in h["summary_vi"]
        assert not any(f["metric"] in ignored_metrics(g) for f in h["metric_flags"])


def test_ignored_metrics_zero_in_features(packaged):
    from vnstyle.checker import load_default_human_profile
    from vnstyle.metrics import compute

    prof = load_default_human_profile()
    m = compute(REPORT)
    fv = feature_vector(m, [], prof, "tech_report", [])
    assert all(fv[f"z:{k}"] == 0.0 for k in ignored_metrics("tech_report"))
    assert feature_vector(m, [], prof, None, [])["z:heading_lines"] != 0.0


def test_merge_profile_adds_group_keeps_overall(packaged, tmp_path):
    from vnstyle.checker import load_default_human_profile

    base = load_default_human_profile()
    docs = [Doc(meta={"genre": "tech_report"}, text=REPORT + "\nThêm một dòng." * i, id=str(i)) for i in range(6)]
    extra = build_profile(docs)
    merged = merge_profiles(base, extra)
    assert merged["overall"] == base["overall"] and "tech_report" in merged["groups"]
    assert set(base["groups"]) < set(merged["groups"]) and "tech_report" not in base["groups"]
    again = merge_profiles(merged, extra)
    assert again["merged"][-1]["groups"] == []
    r = check(REPORT, genre="tech_report", profile=merged)
    assert r["range_source"] == "profile:tech_report"
    # Merging does not move scores of the measured genres.
    assert check(REPORT, genre="blog_essay", profile=merged)["score"] == check(REPORT, genre="blog_essay")["score"]


def test_cli_genres_and_merge(packaged, tmp_path, capsys):
    d = tmp_path / "tech_report"
    d.mkdir()
    for i in range(5):
        (d / f"{i}.txt").write_text(REPORT + "\nThêm." * i, encoding="utf-8")
    assert main(["genres"]) == 0
    assert "student_essay" in capsys.readouterr().out
    assert main(["build-profile", "--input", str(tmp_path), "--out", str(tmp_path / "extra.json")]) == 0
    out = tmp_path / "merged.json"
    assert main(["merge-profile", str(tmp_path / "extra.json"), "--out", str(out)]) == 0
    assert "tech_report" in json.loads(out.read_text(encoding="utf-8"))["groups"]
    assert main(["merge-profile", str(tmp_path / "extra.json"), "--base", str(out), "--out", str(out)]) == 1


def test_server_genre_info(packaged):
    p = server.get_style_profile("student_essay")
    assert p["genre_label_vi"] == "tiểu luận sinh viên" and "docs/the-loai-moi.md" in p["note"]
    assert any("Chia mục" in g for g in p["guidance"])
    assert not any("Hạn chế gạch đầu dòng" in g for g in p["guidance"])
    known = {g["genre"]: g for g in server.list_genres()["known_genres"]}
    assert known["tech_report"]["has_profile"] is False and known["academic"]["has_profile"] is True
