import json
import math
import sys
from pathlib import Path

import pytest

from vnstyle.checker import check
from vnstyle.lexicon import DATA_DIR
from vnstyle.metrics import compute
from vnstyle.model import contributions, feature_vector, load_model, predict, sigmoid
from vnstyle.rules import find_matches, load_rules

ROOT = Path(__file__).resolve().parents[1]
PROFILE = DATA_DIR / "profiles" / "human_profile.json"
MODEL = DATA_DIR / "model.json"


def test_packaged_model_matches_rules():
    model = load_model(MODEL)
    assert model is not None
    rule_feats = {f.split(":", 1)[1] for f in model["features"] if f.startswith("rule:")}
    # strict_genre rules (genres with no data, see vnstyle/genres.py) are not model features.
    assert rule_feats == {r.id for r in load_rules() if not r.strict_genre}, "rules changed: retrain with scripts/train_model.py"
    assert all(f.startswith(("rule:", "z:")) for f in model["features"])
    assert not any(f in model["features"] for f in ("z:n_words", "z:n_chars", "z:n_sentences", "z:n_paragraphs"))


def test_feature_vector_and_predict(human_text, ai_text):
    prof = json.loads(PROFILE.read_text(encoding="utf-8"))
    model = load_model(MODEL)
    ids = [r.id for r in load_rules()]
    probs = []
    for t in (human_text, ai_text):
        fv = feature_vector(compute(t), find_matches(t), prof, "blog_essay", ids)
        assert set(model["features"]) <= set(fv)
        assert all(-4.0 <= v <= 4.0 for k, v in fv.items() if k.startswith("z:"))
        assert all(v >= 0 for k, v in fv.items() if k.startswith("rule:"))
        p = predict(model, fv)
        logit = model["bias"] + sum(v for _, v in contributions(model, fv))
        assert math.isclose(p, sigmoid(logit), rel_tol=1e-9)
        probs.append(p)
    assert probs[1] > probs[0]


def test_short_text_has_zero_metric_features():
    prof = json.loads(PROFILE.read_text(encoding="utf-8"))
    fv = feature_vector(compute("Ngắn thôi."), [], prof, None, [])
    assert all(v == 0.0 for k, v in fv.items() if k.startswith("z:"))


def test_check_uses_model_with_profile(monkeypatch, human_text, ai_text):
    monkeypatch.setenv("VNSTYLE_HUMAN_PROFILE", str(PROFILE))
    h, a = check(human_text, genre="blog_essay"), check(ai_text, genre="blog_essay")
    assert h["score_method"] == a["score_method"] == "model"
    assert a["score"] >= 80 and h["score"] <= 50 and a["score"] > h["score"]
    assert a["top_signals"] and all(s["push"] > 0 for s in a["top_signals"])
    assert a["score_parts"]["model_prob"] is not None and "legacy_score" in a["score_parts"]
    json.dumps(a, ensure_ascii=False)


def test_check_falls_back_without_model(monkeypatch, tmp_path, ai_text):
    monkeypatch.setenv("VNSTYLE_HUMAN_PROFILE", str(PROFILE))
    monkeypatch.setenv("VNSTYLE_MODEL", str(tmp_path / "missing.json"))
    res = check(ai_text)
    assert res["score_method"] == "rules+metrics" and res["top_signals"] == []
    assert res["score"] == res["score_parts"]["legacy_score"]


def test_no_profile_means_legacy(ai_text):
    res = check(ai_text)  # conftest points the profile at a missing file
    assert res["range_source"] == "heuristic" and res["score_method"] == "rules+metrics"


@pytest.fixture
def scripts(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import make_manifest
    import train_model
    return make_manifest, train_model


def test_manifest_split_is_stable(tmp_path, scripts):
    make_manifest, _ = scripts
    for g in ("blog_essay", "forum_qa"):
        d = tmp_path / "human_v2" / g
        d.mkdir(parents=True)
        for i in range(6):
            (d / f"{i:04d}.txt").write_text(f"genre: {g}\n---\nCâu {i}.\n", encoding="utf-8")
    (tmp_path / "human_v2" / "blog_essay" / "0000.txt").write_text("genre: blog_essay\nset: v0\n---\nA.\n", encoding="utf-8")
    a, b = make_manifest.build(tmp_path), make_manifest.build(tmp_path)
    assert a == b and len(a) == 12
    assert next(r for r in a if Path(r["path"]).parts[-2:] == ("blog_essay", "0000.txt"))["split"] == "train"
    assert {r["split"] for r in a} == {"train", "test"}


def test_fit_separates_toy_data(scripts):
    _, train_model = scripts
    X = [[1.0, 0.0], [0.9, 0.1], [0.0, 1.0], [0.1, 0.8]]
    y = [1.0, 1.0, 0.0, 0.0]
    beta, b = train_model.fit(X, y, [1.0] * 4, ["a", "b"], l2=0.001, iters=300, lr=0.1)
    assert beta[0] > 0 > beta[1]
    assert train_model.auc([0.9, 0.8], [0.1, 0.2]) == 1.0
