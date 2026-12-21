"""scripts/eval_voice.py và scripts/eval_rewrites.py trên văn bản tự sinh."""

import csv
import importlib.util
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


EV = _load("eval_voice")
ER = _load("eval_rewrites")

NOUNS = ["xe", "nhà", "chợ", "quán", "trường", "bến", "phố", "sông", "cầu", "làng"]


def colloquial(rng, n):
    paras = []
    for _ in range(n):
        s = [f"Hôm ấy mình ra {rng.choice(NOUNS)} sớm." if rng.random() < .5 else "Đông lắm.",
             f"Bác bán {rng.choice(NOUNS)} kể chuyện con cái, nghe mà thương, thôi kệ.",
             "Ừ thì thế."] * rng.randint(1, 2)
        paras.append(" ".join(s[: rng.randint(2, len(s))]))
    return "\n\n".join(paras)


def formal(rng, n):
    paras = []
    for _ in range(n):
        s = [f"Hệ thống {rng.choice(NOUNS)} được đánh giá dựa trên nhiều tiêu chí khác nhau, bao gồm chi phí vận hành, "
             f"mức độ an toàn, khả năng mở rộng và sự thuận tiện cho người sử dụng trong dài hạn.",
             f"Kết quả khảo sát cho thấy phần lớn người tham gia đánh giá tích cực về chất lượng dịch vụ {rng.choice(NOUNS)}."]
        paras.append(" ".join(s * rng.randint(1, 2)))
    return "\n\n".join(paras)


@pytest.fixture
def authors(tmp_path):
    rng = random.Random(1)
    for name, fn in (("an", colloquial), ("binh", formal), ("chi", colloquial)):
        d = tmp_path / name
        d.mkdir()
        for i in range(6):
            (d / f"{i}.txt").write_text(fn(rng, rng.randint(3, 5)), encoding="utf-8")
    (tmp_path / "it").mkdir()
    (tmp_path / "it" / "x.txt").write_text("Một bài thôi.", encoding="utf-8")
    return tmp_path


def test_eval_voice(authors, tmp_path, capsys):
    a = EV.load_authors(authors, min_docs=6)
    assert sorted(a) == ["an", "binh", "chi"]
    res = EV.evaluate(a)
    assert res["n_authors"] == 3 and res["n_same_pairs"] > 0 and res["n_other_pairs"] > res["n_same_pairs"]
    assert res["per_author"]["binh"]["auc"] > 0.9  # formal vs colloquial: easy
    assert res["same_median"] < res["other_median"]
    assert EV.main([str(authors), "--json-out", str(tmp_path / "v.json")]) == 0
    assert "AUC" in capsys.readouterr().out and (tmp_path / "v.json").is_file()
    with pytest.raises(ValueError):
        EV.evaluate({"an": a["an"]})
    assert EV.auc([2, 3], [1]) == 1.0 and EV.auc([1], [1]) == 0.5


def test_eval_rewrites(tmp_path, ai_text, human_text):
    d = tmp_path / "van"
    d.mkdir()
    (d / "a.txt").write_text("genre: blog_essay\n---\n" + ai_text, encoding="utf-8")
    (d / "h.txt").write_text(human_text, encoding="utf-8")
    rows = ER.export(d, n=10)
    assert 0 < len(rows) <= 10 and all(r["confidence"] in ("auto", "draft") for r in rows)
    assert [r["id"] for r in rows] == list(range(1, len(rows) + 1))
    out = tmp_path / "g.csv"
    ER.write_csv(rows, out)
    # simulate a rater: auto keeps meaning, draft does not
    with open(out, encoding="utf-8-sig", newline="") as f:
        rated = list(csv.DictReader(f))
    for r in rated:
        r["giu_nghia"] = "1" if r["confidence"] == "auto" else "0"
        r["doc_tot_hon"] = "1"
    rated += [{**rated[0], "id": 100 + i, "rule_id": "gan-nhu", "confidence": "draft", "giu_nghia": "0"} for i in range(5)]
    ER.write_csv(rated, out)
    s = ER.summary(out)
    assert s["by_confidence"]["auto"]["giu_nghia"] in (1.0, None)
    assert "gan-nhu" in s["flagged"]
    drop = ER.score_drop(d)
    assert drop["n"] == 2 and drop["mean_after_draft"] <= drop["mean_before"]
    assert ER.main(["export", str(d), "--n", "3", "--out", str(tmp_path / "x.csv")]) == 0
