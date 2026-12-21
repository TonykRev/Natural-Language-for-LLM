import pytest

from vnstyle.rewrite import (
    MANUAL_RULES,
    STRATEGIES,
    apply_rewrites,
    render_hints,
    revision_prompt,
    rewrite_hints,
    sentence_span,
    vn_number,
)
from vnstyle.rules import Rule, find_matches, load_rules

RULES = load_rules()


def _genre(rule: Rule):
    return rule.genres[0] if rule.strict_genre else None
# Rules whose strategy only covers some phrasings; the other phrasings stay manual.
PARTIAL = {"dieu-nay-cho-thay": "Có thể thấy rằng, giá nhà tăng nhanh.",
           "nam-o-cho": "Cái khó nằm ở chỗ không ai chịu làm."}


def test_every_rule_has_a_plan():
    ids = {r.id for r in RULES}
    assert ids == set(STRATEGIES) | MANUAL_RULES
    assert not set(STRATEGIES) & MANUAL_RULES


@pytest.mark.parametrize("rule", [r for r in RULES if r.id not in MANUAL_RULES], ids=lambda r: r.id)
def test_rewrite_removes_the_hit(rule: Rule):
    text = PARTIAL.get(rule.id, rule.example_bad)
    assert rule.regex.search(text)
    new, applied = apply_rewrites(text, genre=_genre(rule))
    assert applied, rule.id
    assert not rule.regex.search(new), (rule.id, new)
    hint = next(h for h in rewrite_hints(text, genre=_genre(rule)) if h["rule_id"] == rule.id)
    assert hint["confidence"] in ("auto", "draft") and hint["suggestion"] is not None


@pytest.mark.parametrize("rid", sorted(MANUAL_RULES))
def test_manual_rules_give_instruction_and_example(rid):
    r = next(x for x in RULES if x.id == rid)
    h = next(h for h in rewrite_hints(r.example_bad, genre=_genre(r)) if h["rule_id"] == rid)
    assert h["suggestion"] is None and h["confidence"] == "manual" and h["action"] == "manual"
    assert h["fix"] and h["example_good"] == r.example_good


@pytest.mark.parametrize("text,want", [
    ("Món này thực sự rất ngon.", "Món này rất ngon."),
    ("Nói thật, tôi chưa bao giờ thích món này.", "Tôi chưa bao giờ thích món này."),
    ("Điều cần nhớ là **luôn sao lưu dữ liệu**.", "Điều cần nhớ là luôn sao lưu dữ liệu."),
    ("Tôi làm nghề này hơn hai mươi năm.", "Tôi làm nghề này hơn 20 năm."),
    ("Tàu chạy lúc tám giờ.", "Tàu chạy lúc 8 giờ."),
    ("Có ba trăm người đến.", "Có 300 người đến."),
    ("Bạn có thể dùng giấm để lau kính.", "Dùng giấm để lau kính."),
    ("Sản phẩm không chỉ đẹp mà còn bền.", "Sản phẩm đẹp, lại bền."),
    ("Vấn đề không phải là thiếu tiền, mà là thiếu người làm.", "Vấn đề là thiếu người làm."),
])
def test_suggestions(text, want):
    hints = rewrite_hints(text)
    assert hints and hints[0]["suggestion"] == want
    assert hints[0]["sentence"] == text


def test_vague_numbers_stay_manual():
    h = rewrite_hints("Mấy tháng nay trời mưa suốt.")
    assert h[0]["rule_id"] == "so-viet-bang-chu" and h[0]["suggestion"] is None


def test_question_chu_khong_left_alone():
    h = [x for x in rewrite_hints("Mai đi chứ không?") if x["rule_id"] == "chu-khong-phai"]
    assert h and h[0]["suggestion"] is None


@pytest.mark.parametrize("words,n", [
    ("hai mươi lăm", 25), ("một trăm linh năm", 105), ("ba nghìn hai trăm", 3200), ("mười", 10),
    ("mười lăm", 15), ("năm mươi tư", 54), ("hai triệu", 2_000_000), ("bốn chục", 40), ("vài", None),
    ("lăm", None), ("hai hai", None),
])
def test_vn_number(words, n):
    assert vn_number(words.split()) == n


def test_sentence_span():
    t = "Câu một. Câu hai có gì? Câu ba\nDòng mới."
    s, e = sentence_span(t, t.index("hai"))
    assert t[s:e] == "Câu hai có gì?"
    s, e = sentence_span(t, t.index("ba"))
    assert t[s:e] == "Câu ba"


def test_hint_fields_and_positions(ai_text):
    hints = rewrite_hints(ai_text)
    assert len(hints) == len(find_matches(ai_text))
    for h in hints:
        assert ai_text[h["start"]:h["end"]] == h["match"]
        assert h["match"] in h["sentence"] or h["rule_id"] in ("markdown-heading", "heading-ket-luan")
        assert h["line"] == ai_text.count("\n", 0, h["start"]) + 1
        assert h["confidence"] in ("auto", "draft", "manual")


def test_apply_lowers_hits_and_keeps_human_text(ai_text, human_text):
    new, applied = apply_rewrites(ai_text)
    assert applied and len(find_matches(new)) < len(find_matches(ai_text)) / 2
    assert "##" not in new and "**" not in new and "Hãy cùng" not in new
    auto_only, applied2 = apply_rewrites(ai_text, include_draft=False)
    assert len(applied2) < len(applied)
    assert apply_rewrites(human_text) == (human_text, [])


def test_apply_skips_in_voice(ai_text):
    hits = [{**h, "in_voice": h["rule_id"] == "thuc-su"} for h in find_matches("Món này thực sự rất ngon.")]
    new, applied = apply_rewrites("Món này thực sự rất ngon.", findings=hits)
    assert new == "Món này thực sự rất ngon." and applied == []


def test_render_and_prompt(ai_text):
    hints = rewrite_hints(ai_text)
    txt = render_hints(hints)
    assert "Câu gốc" in txt and "Gợi ý" in txt and "tự viết lại" in txt
    assert txt.index("[nặng]") < txt.index("[vừa]") < txt.index("[nhẹ]")
    assert "bold-label-bullet, in-dam-trong-cau" in txt  # same fix shown once
    assert render_hints([]) == "Không có chỗ nào khớp luật."
    p = revision_prompt(ai_text, hints, score=90, voice="toi")
    assert "90/100" in p and "<<<" in p and "giọng" in p and "Câu gốc" in p
