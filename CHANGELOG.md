# Thay đổi

Ghi theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/). Phiên bản theo [SemVer](https://semver.org/lang/vi/).

## [Chưa phát hành]

## [0.3.0] - 2026-12-21

Điểm chấm của 7 thể loại cũ và khi không ghi thể loại giống hệt bản 0.2.0 (`tests/test_baseline.py`).

### Thêm

- Gợi ý viết lại: lệnh `vnstyle rewrite` (`--apply`, `--prompt`, `--json`), tool MCP `rewrite_hints`, prompt `viet_hai_luot` và `sua_ban_nhap`, `docs/prompt-hai-luot.md`.
- Giọng riêng: `vnstyle voice build|list|show|delete`, tham số `--voice` cho `check`, `rewrite` và các tool MCP; đánh dấu `in_voice`.
- Thể loại `tech_report`, `course_project`, `student_essay` (chưa có dữ liệu), 3 luật chỉ cho các thể loại này, lệnh `vnstyle genres` và `vnstyle merge-profile`, `docs/the-loai-moi.md`.
- Script sinh văn Gemini, DeepSeek, Qwen (`scripts/gen_ai_samples.py`) và bộ đề `scripts/de_bai.json`; `train_model.py --group-generated`.
- Tách từ ghép tùy chọn bằng `underthesea` hoặc `pyvi` (`--tokenizer`).
- File `LICENSE` (MIT), GitHub Actions chạy test và phát hành PyPI, hướng dẫn cài cho Cursor, Gemini CLI, Claude Code.
- Chấm theo đoạn: `vnstyle check --by-paragraph`, tool MCP `check_paragraphs` (`vnstyle/paragraphs.py`).
- Viết lại bằng LLM, tùy chọn: `vnstyle rewrite --llm claude|gemini|openai|ollama` với các chốt kiểm tra (`vnstyle/llm.py`); gói tùy chọn `vnstyle[claude]`.
- Cảnh báo sửa quá tay: trường `overuse` trong kết quả `check` và mục `kind="overuse"` trong `suggest`.
- Trang chạy trong trình duyệt bằng Pyodide (`web/index.html`, `scripts/build_web.py`), workflow GitHub Pages.
- Công cụ đo: `scripts/eval_voice.py`, `scripts/eval_rewrites.py`, `scripts/calibrate.py` (ngưỡng theo thể loại, `vnstyle/data/thresholds.json` nếu có), `scripts/eval_drift.py`; `docs/do-luong.md`.
- `ruff` và `mypy` trong CI; cấu hình trong `pyproject.toml`.

### Sửa

- Cảnh báo của setuptools về gói `vnstyle.data` khi build.
- Hai test cũ hỏng trên Python 3.10 và trên Windows.

## [0.2.0] - 2026-12

- Dữ liệu 1.520 bài người, 1.610 bài AI; 44 luật; chấm bằng hồi quy logistic. Xem `docs/bao-cao-so-sanh.md`.

## [0.1.0]

- Bản đầu: 31 luật, công thức chấm tay.
