"""Tách từ ghép (tùy chọn). Không cần cài underthesea/pyvi: dùng bộ tách giả; có cài thì test thêm."""

import pytest

from vnstyle import segment as S
from vnstyle.checker import check
from vnstyle.cli import main
from vnstyle.contrast import contrast, doc_ngrams
from vnstyle.io import Doc
from vnstyle.profile import build_profile, compare
from vnstyle.voice import build_voice_profile

COMPOUNDS = ("hôm qua", "xe buýt", "cầu giấy", "kinh khủng", "con gái", "sài gòn", "xe máy", "anh trai",
             "trợ cấp", "thất nghiệp")


def fake_tokenizer(text):
    """Join a few known compounds, like a real segmenter would."""
    low = text.lower()
    for c in COMPOUNDS:
        low = low.replace(c, c.replace(" ", "_"))
    return low.split()


@pytest.fixture(autouse=True)
def _fake():
    S.register_tokenizer("gia", fake_tokenizer)
    yield
    S._BACKENDS.pop("gia", None)
    S._cached.cache_clear()


def test_default_is_syllable(human_text):
    assert S.word_tokenize("Xe buýt, đông!") == ["xe", "buýt", "đông"]
    m = S.word_metrics(human_text)
    assert m["tokenizer"] == "syllable" and m["compound_share"] == 0 and m["syll_per_word"] == 1


def test_fake_backend(human_text):
    assert S.word_tokenize("Hôm qua đi xe buýt.", "gia") == ["hôm_qua", "đi", "xe_buýt"]
    m = S.word_metrics(human_text, "gia")
    assert m["compound_share"] > 0 and m["syll_per_word"] > 1
    assert m["n_lex_words"] < S.word_metrics(human_text)["n_lex_words"]
    assert set(S.WORD_METRIC_KEYS) <= set(m)
    with pytest.raises(ValueError):
        S.word_tokenize("x", "khong-co")
    assert S.available("gia") and not S.available("khong-co")


def test_check_score_unchanged_with_tokenizer(human_text, ai_text):
    for t in (human_text, ai_text):
        a, b = check(t), check(t, tokenizer="gia")
        assert a["score"] == b["score"] and a["score_parts"] == b["score_parts"] and a["findings"] == b["findings"]
        assert "word_metrics" not in a and b["word_metrics"]["tokenizer"] == "gia"


def test_profile_and_compare_word_metrics(human_text, ai_text):
    hd = [Doc(meta={"genre": "blog_essay"}, text=human_text + "\nThêm." * i, id=f"h{i}") for i in range(5)]
    ad = [Doc(meta={"genre": "blog_essay"}, text=ai_text + "\nThêm." * i, id=f"a{i}") for i in range(5)]
    hp, ap = build_profile(hd, tokenizer="gia"), build_profile(ad, tokenizer="gia")
    assert hp["tokenizer"] == "gia" and "word_metrics" in hp["overall"] and "word_metrics" in hp["groups"]["blog_essay"]
    assert "word_metrics" in hp["docs"][0]
    plain = build_profile(hd)
    assert "tokenizer" not in plain and "word_metrics" not in plain["overall"]
    assert plain["overall"]["metrics"] == hp["overall"]["metrics"]  # syllable numbers unchanged
    keys = {r["metric"] for r in compare(hp, ap)}
    assert "compound_share" in keys and "compound_share" not in {r["metric"] for r in compare(plain, build_profile(ad))}


def test_contrast_units(human_text):
    assert ("xe_buýt",) in doc_ngrams(human_text, tokenizer="gia")
    assert ("xe", "buýt") in doc_ngrams(human_text)
    r = contrast([human_text] * 3, ["Ô tô chạy nhanh lắm."] * 3, min_count=1, min_docs=1, tokenizer="gia", top=10000)
    assert r["unit"] == "word:gia" and any(x["ngram"] == "xe_buýt" for x in r["a"])
    assert contrast([human_text], [human_text], min_count=1, min_docs=1)["unit"] == "syllable"


def test_voice_with_tokenizer(human_text, ai_text):
    v = build_voice_profile([human_text + "\nThêm." * i for i in range(5)], "tu", save=False, tokenizer="gia")
    assert v["tokenizer"] == "gia" and "word_metrics" in v["overall"]
    r = check(ai_text, voice=v)
    assert r["voice"]["tokenizer"] == "gia"
    plain = build_voice_profile([human_text + "\nThêm." * i for i in range(5)], "tu", save=False)
    r2 = check(ai_text, voice=plain)
    assert r["voice"]["metrics_checked"] > r2["voice"]["metrics_checked"]
    assert r["score"] == r2["score"]


def test_missing_backend_message(monkeypatch, tmp_path, capsys):
    def boom(text):
        raise S.TokenizerUnavailable('chưa cài pyvi: pip install "vnstyle[pyvi]"')

    monkeypatch.setitem(S._BACKENDS, "pyvi", boom)
    S._cached.cache_clear()
    f = tmp_path / "a.txt"
    f.write_text("Món này ngon lắm, tôi ăn hết hai bát luôn rồi đấy.", encoding="utf-8")
    assert main(["check", str(f), "--tokenizer", "pyvi"]) == 1
    assert "vnstyle[pyvi]" in capsys.readouterr().err


@pytest.mark.parametrize("backend", ["pyvi", "underthesea"])
def test_real_backends(backend, human_text):
    pytest.importorskip(backend)
    toks = S.word_tokenize("Hôm qua mình đi xe buýt lên Cầu Giấy.", backend)
    assert "xe_buýt" in toks and all(t == t.lower() for t in toks)
    m = S.word_metrics(human_text, backend)
    assert 0 < m["compound_share"] < 1 and m["syll_per_word"] > 1
