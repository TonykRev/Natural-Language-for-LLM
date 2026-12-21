"""Dựng trang chạy vnstyle trong trình duyệt (Pyodide) vào một thư mục tĩnh.

    python scripts/build_web.py            # ghi site/index.html và site/vnstyle.zip
    python -m http.server -d site 8000     # mở http://localhost:8000

vnstyle.zip chứa gói vnstyle (mã Python và dữ liệu JSON). Trang tải Pyodide từ
cdn.jsdelivr.net, giải nén gói rồi chạy; văn bản người dùng không rời trình duyệt.
Workflow .github/workflows/pages.yml chạy script này và đưa site/ lên GitHub Pages.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(out: str | Path = ROOT / "site") -> Path:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "web" / "index.html", out / "index.html")
    pkg = ROOT / "vnstyle"
    with zipfile.ZipFile(out / "vnstyle.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(pkg.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix in (".py", ".json"):
                z.write(p, p.relative_to(ROOT).as_posix())
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "site"))
    a = ap.parse_args(argv)
    out = build(a.out)
    size = (out / "vnstyle.zip").stat().st_size
    print(f"Đã ghi {out}/index.html và vnstyle.zip ({size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
