# Phát hành lên PyPI

Tên `vnstyle` còn trống trên PyPI (kiểm tra ngày 21/12/2026). Nên đăng ký sớm.

## Cấu hình một lần

Dùng Trusted Publishing: PyPI tin GitHub Actions của repo, không cần lưu token.

1. Tạo tài khoản trên [pypi.org](https://pypi.org) và [test.pypi.org](https://test.pypi.org), bật xác thực hai lớp.
2. Trên mỗi trang, vào Account settings, Publishing, "Add a new pending publisher":
   - PyPI Project Name: `vnstyle`
   - Owner: `TonykRev`, Repository: `Natural-Language-for-LLM`
   - Workflow name: `publish.yml`
   - Environment name: `pypi` (trên test.pypi.org thì ghi `testpypi`)
3. Trên GitHub, vào Settings, Environments, tạo hai environment `pypi` và `testpypi`. Có thể đặt "Required reviewers" cho `pypi` để mỗi lần phát hành phải bấm duyệt.

## Mỗi lần phát hành

1. Nâng `version` trong `pyproject.toml` và `__version__` trong `vnstyle/__init__.py`. Test `tests/test_packaging.py` kiểm tra hai chỗ khớp nhau.
2. Chạy test và dựng thử:

   ```bash
   pip install -e ".[dev,mcp]"
   python -m pytest -q
   python -m build && python -m twine check --strict dist/*
   ```

3. Thử lên TestPyPI: trên GitHub, tab Actions, chọn workflow `publish`, "Run workflow", để `target` là `testpypi`. Rồi cài thử:

   ```bash
   pip install -i https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ "vnstyle[mcp]"
   ```

4. Gộp vào `main`, tạo tag trùng phiên bản rồi đẩy lên:

   ```bash
   git tag v0.3.0
   git push origin v0.3.0
   ```

   Workflow `publish` kiểm tra tag khớp `version`, chạy test, dựng gói rồi đẩy lên PyPI.

Không xóa được một phiên bản đã lên PyPI rồi đẩy lại cùng số. Lỗi thì nâng lên `0.3.1`.
