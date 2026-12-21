"""Trang trình duyệt: zip đủ gói, trang gọi đúng hàm. Thử thật trong Chromium khi VNSTYLE_E2E=1."""

import importlib.util
import os
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_web", ROOT / "scripts" / "build_web.py")
BW = importlib.util.module_from_spec(spec)
sys.modules["build_web"] = BW
spec.loader.exec_module(BW)


def test_build(tmp_path):
    out = BW.build(tmp_path / "site")
    names = set(zipfile.ZipFile(out / "vnstyle.zip").namelist())
    for f in ("vnstyle/__init__.py", "vnstyle/checker.py", "vnstyle/rewrite.py", "vnstyle/paragraphs.py",
              "vnstyle/data/rules.json", "vnstyle/data/model.json", "vnstyle/data/profiles/human_profile.json"):
        assert f in names
    assert not any("__pycache__" in n for n in names)
    assert (out / "index.html").is_file() and (out / ".nojekyll").is_file()


def test_page_uses_existing_api():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert "vnstyle.zip" in html and "pyodide" in html
    for mod, fn in re.findall(r"from vnstyle\.(\w+) import ([\w, ]+)", html):
        m = importlib.import_module(f"vnstyle.{mod}")
        for name in fn.split(","):
            assert hasattr(m, name.strip()), (mod, name)
    assert "fetch(" in html and "vnstyle.zip" in html
    assert html.count("http") < 10  # only the CDN script and the repo link leave the page


@pytest.mark.skipif(os.environ.get("VNSTYLE_E2E") != "1", reason="set VNSTYLE_E2E=1 (needs Playwright and network)")
def test_in_browser(tmp_path):  # pragma: no cover - manual
    import http.server
    import threading
    from functools import partial

    playwright = pytest.importorskip("playwright.sync_api")
    out = BW.build(tmp_path / "site")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(http.server.SimpleHTTPRequestHandler, directory=str(out)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with playwright.sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page()
            page.goto(f"http://127.0.0.1:{srv.server_port}/")
            page.wait_for_function("!document.getElementById('run').disabled", timeout=120000)
            page.click("#sample")
            page.click("#run")
            page.wait_for_function("document.getElementById('status').textContent === 'Xong.'", timeout=60000)
            assert int(page.text_content("#score")) >= 70
            assert page.locator("#hints li").count() > 5
            b.close()
    finally:
        srv.shutdown()
