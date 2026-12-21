"""Đóng gói: phiên bản khớp nhau, có LICENSE, dữ liệu gói được khai báo."""

import re
import sys
from pathlib import Path

import pytest

import vnstyle

ROOT = Path(__file__).resolve().parents[1]

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    tomllib = None


def _pyproject():
    if tomllib is None:
        pytest.skip("tomllib needs Python 3.11+")
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_version_matches():
    assert _pyproject()["project"]["version"] == vnstyle.__version__ == "0.3.0"


def test_license_mit():
    proj = _pyproject()["project"]
    assert proj["license"] == "MIT" and proj["license-files"] == ["LICENSE"]
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License") and "Permission is hereby granted" in text


def test_extras_and_package_data():
    pp = _pyproject()
    extras = pp["project"]["optional-dependencies"]
    assert {"mcp", "pyvi", "underthesea", "dev", "all"} <= set(extras)
    assert pp["project"]["dependencies"] == []  # the core stays stdlib-only
    pkgs = pp["tool"]["setuptools"]["packages"]
    assert {"vnstyle", "vnstyle.data", "vnstyle.data.profiles"} == set(pkgs)
    for f in ("rules.json", "model.json", "lexicon.json", "profiles/human_profile.json"):
        assert (ROOT / "vnstyle" / "data" / f).is_file()


def test_core_imports_only_stdlib():
    """vnstyle/*.py may import mcp, underthesea, pyvi only lazily (inside functions)."""
    optional = ("mcp", "underthesea", "pyvi")
    for py in (ROOT / "vnstyle").glob("*.py"):
        for line in py.read_text(encoding="utf-8").splitlines():
            if re.match(r"^(import|from) ", line):
                assert not any(re.match(rf"^(import|from) {m}\b", line) for m in optional), (py.name, line)


def test_workflows_present():
    wf = ROOT / ".github" / "workflows"
    test = (wf / "test.yml").read_text(encoding="utf-8")
    assert "pytest" in test and '"3.10"' in test and '"3.13"' in test
    pub = (wf / "publish.yml").read_text(encoding="utf-8")
    assert "pypa/gh-action-pypi-publish" in pub and "id-token: write" in pub
