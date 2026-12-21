import math

from vnstyle.contrast import contrast
from vnstyle.metrics import METRIC_KEYS, aggregate, compute, percentile
from vnstyle.profile import build_profile, compare, write_report_md
from vnstyle.io import Doc


def test_all_keys_present(human_text):
    m = compute(human_text)
    for k in METRIC_KEYS:
        assert k in m, k
        assert isinstance(m[k], (int, float)) and math.isfinite(m[k])
    assert m["short"] is False


def test_short_flag():
    m = compute("Ngắn thôi.")
    assert m["short"] is True and m["n_words"] == 2


def test_basic_counts():
    m = compute("Tôi đi học. Bạn đi làm.\n\nNgoài ra, tôi được khen.")
    assert m["n_sentences"] == 3
    assert m["n_paragraphs"] == 2
    assert m["n_words"] == 11
    assert m["para_open_connector_share"] == 0.5
    assert abs(m["duoc_per_1k"] - 1000 / 11) < 1e-6
    assert m["first_person_per_1k"] > 0 and m["second_person_per_1k"] > 0


def test_ai_vs_human_direction(human_text, ai_text):
    h, a = compute(human_text), compute(ai_text)
    assert a["stock_phrase_per_1k"] > h["stock_phrase_per_1k"]
    assert a["para_open_connector_share"] > h["para_open_connector_share"]
    assert a["bullet_line_share"] > 0 and h["bullet_line_share"] == 0
    assert a["bold_per_1k"] > 0 and a["heading_lines"] == 1
    assert a["triad_per_1k"] > 0
    assert h["colloquial_per_1k"] > a["colloquial_per_1k"]
    assert h["first_person_per_1k"] > a["first_person_per_1k"]
    assert a["dash_per_1k"] > 0


def test_mattr_and_repeats():
    m = compute(" ".join(["một"] * 200))
    assert abs(m["mattr_100"] - 1 / 100) < 1e-12  # sum() differs in the last bits before Python 3.12
    m = compute("Tôi thích mèo. Tôi thích chó. Trời đẹp quá.")
    assert abs(m["repeated_opener_share"] - 2 / 3) < 1e-9


def test_aggregate_and_percentile():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([1, 2], 10) == 1.1
    agg = aggregate([{"x": 1.0}, {"x": 3.0}, {"x": True}], keys=["x"])
    assert agg["x"]["n"] == 2 and agg["x"]["mean"] == 2.0 and agg["x"]["p50"] == 2.0


def test_profile_compare_report(human_text, ai_text, tmp_path):
    hdocs = [Doc(meta={"genre": "blog_essay"}, text=human_text, id=f"h{i}") for i in range(3)]
    adocs = [Doc(meta={"genre": "blog_essay"}, text=ai_text, id=f"a{i}") for i in range(3)]
    hdocs[1].text += "\nThêm một câu nữa cho khác đi chút."
    adocs[1].text += "\nNgoài ra, đây là một câu bổ sung."
    hp, ap = build_profile(hdocs), build_profile(adocs)
    assert hp["overall"]["n_docs"] == 3 and "blog_essay" in hp["groups"]
    assert len(hp["docs"]) == 3 and "text" not in hp["docs"][0]
    comp = compare(hp, ap)
    assert comp and all(abs(comp[i]["cohens_d"]) >= abs(comp[i + 1]["cohens_d"]) for i in range(len(comp) - 1))
    row = {r["metric"]: r for r in comp}["stock_phrase_per_1k"]
    assert row["cohens_d"] > 0 and row["ratio_ai_human"] is None or row["ratio_ai_human"] > 1
    md = write_report_md(comp, tmp_path / "r.md", human_profile=hp, ai_profile=ap)
    assert (tmp_path / "r.md").exists() and "Cohen" in md


def test_contrast_log_odds():
    a = ["mình đi chơi nhé mình vui lắm"] * 6
    b = ["ngoài ra chúng ta cần lưu ý điều này"] * 6
    res = contrast(a, b, top=50, label_a="human", label_b="ai")
    assert res["human"] and res["ai"]
    assert res["human"][0]["z"] > 0 and res["ai"][0]["z"] < 0
    assert any(it["ngram"] == "mình" for it in res["human"])
    assert any(it["ngram"] == "ngoài ra" for it in res["ai"])
    # n-grams under the count/doc thresholds are dropped
    res2 = contrast(["hiếm"] * 2, ["khác"] * 2, min_count=5, min_docs=3)
    assert res2["a"] == [] and res2["b"] == []
