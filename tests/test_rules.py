import json

import pytest

from vnstyle.lexicon import DATA_DIR
from vnstyle.rules import Rule, find_matches, load_rules

RULES = load_rules()


def test_rule_count_and_schema():
    assert 20 <= len(RULES) <= 60
    raw = json.loads((DATA_DIR / "rules.json").read_text(encoding="utf-8"))
    for r in raw["rules"]:
        for key in ("id", "category", "pattern", "severity", "why", "fix", "example_bad", "example_good", "genres", "source"):
            assert key in r, (r.get("id"), key)
    assert len({r.id for r in RULES}) == len(RULES)


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.id)
def test_examples(rule: Rule):
    assert rule.regex.search(rule.example_bad), f"{rule.id}: example_bad must match"
    assert not rule.regex.search(rule.example_good), f"{rule.id}: example_good must not match"


def test_find_matches_positions(ai_text):
    hits = find_matches(ai_text)
    ids = {h["rule_id"] for h in hits}
    assert {"trong-boi-canh", "vai-tro-quan-trong", "hay-cung-kham-pha", "bold-label-bullet", "tom-lai-ket-luan"} <= ids
    for h in hits:
        assert ai_text[h["start"]:h["end"]] == h["match"]
        assert h["match"] in h["excerpt"].replace("…", "") or h["excerpt"]


def test_genre_filter(ai_text):
    all_ids = {h["rule_id"] for h in find_matches(ai_text)}
    acad = {h["rule_id"] for h in find_matches(ai_text, genre="academic")}
    assert "bold-label-bullet" in all_ids and "bold-label-bullet" not in acad


def test_case_insensitive_default():
    assert find_matches("TRONG BỐI CẢNH HIỆN NAY thì khó.")


def test_bad_severity():
    with pytest.raises(ValueError):
        Rule(id="x", category="c", pattern="a", severity="huge", why="", fix="")
