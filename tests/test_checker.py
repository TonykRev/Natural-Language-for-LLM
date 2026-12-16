import json

from vnstyle.checker import HEURISTIC_RANGES, check, metric_ranges, suggest
from vnstyle.io import Doc
from vnstyle.profile import build_profile


def test_ai_scores_higher(human_text, ai_text):
    h, a = check(human_text), check(ai_text)
    assert 0 <= h["score"] <= 100 and 0 <= a["score"] <= 100
    assert a["score"] > h["score"]
    assert a["score"] >= 50
    assert h["score"] <= 30
    assert a["findings"] and isinstance(a["summary_vi"], str) and "Điểm" in a["summary_vi"]
    assert a["range_source"] == "heuristic"
    json.dumps(a, ensure_ascii=False)


def test_metric_flags_with_heuristics(ai_text):
    res = check(ai_text)
    flagged = {f["metric"] for f in res["metric_flags"]}
    assert "bullet_line_share" in flagged or "para_open_connector_share" in flagged
    for f in res["metric_flags"]:
        assert f["value"] < f["p10"] or f["value"] > f["p90"]


def test_short_text_no_metric_flags():
    res = check("Ngoài ra, hãy cùng tìm hiểu nhé.")
    assert res["metric_flags"] == [] and res["metrics_checked"] == 0
    assert res["short"] is True and res["score"] > 0


def test_with_profile(human_text, ai_text):
    docs = [Doc(meta={"genre": "blog_essay"}, text=human_text + ("\nThêm câu." * i), id=str(i)) for i in range(6)]
    prof = build_profile(docs)
    ranges, src = metric_ranges(prof, "blog_essay")
    assert src == "profile:blog_essay" and "sent_len_mean" in ranges
    res = check(ai_text, genre="blog_essay", profile=prof)
    assert res["range_source"] == "profile:blog_essay"
    assert len(res["metric_flags"]) > 0
    _, src2 = metric_ranges(None)
    assert src2 == "heuristic" and set(_) == set(HEURISTIC_RANGES)


def test_suggest_order_and_grouping(ai_text):
    items = suggest(ai_text)
    assert items
    sev = {"high": 3, "medium": 2, "low": 1}
    weights = [sev[i["severity"]] for i in items]
    assert weights == sorted(weights, reverse=True)
    ids = [i["id"] for i in items if i["kind"] == "rule"]
    assert len(ids) == len(set(ids))  # grouped per rule
    bold = next(i for i in items if i["id"] == "bold-label-bullet")
    assert bold["count"] == 3 and len(bold["examples"]) == 3
    assert all(i["instruction"] for i in items)
