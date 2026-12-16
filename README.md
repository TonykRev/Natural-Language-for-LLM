# vnstyle

`vnstyle` giúp LLM viết tiếng Việt đọc như người viết. Nó đo văn bản bằng các chỉ số rút ra từ văn người thật (viết trước khi ChatGPT ra mắt), dò các khuôn câu hay gặp ở văn máy, rồi chỉ ra chỗ cần sửa. Bản này là bản đầu, dựng trên mẫu nhỏ.

## Đo được gì

So 150 bài người (báo chí, blog, kỹ thuật, tạp chí khoa học, diễn đàn; bản thu 2013–2022) với 200 bài do Claude viết cùng chủ đề. Chi tiết ở [`docs/bao-cao-so-sanh.md`](docs/bao-cao-so-sanh.md).

- **Văn AI mặc định lộ ở hình thức:** chia mục có tiêu đề, in đậm, gạch đầu dòng, nhiều dấu hai chấm. Văn người trong mẫu không có tiêu đề mục và không in đậm lần nào.
- **Câu và đoạn của AI đều quá:** độ lệch chuẩn độ dài câu 9 âm tiết so với 15 ở người; người viết hay đặt câu rất dài cạnh câu rất ngắn.
- **Khi được dặn "viết như người", AI bỏ hình thức nhưng lộ nhịp:** các đoạn dài gần bằng nhau, từ nối đầu vế dày gấp đôi, xưng "tôi" nhiều hơn, gần như không có ngoặc đơn, con số, dấu ba chấm hay câu hỏi.
- **AI dùng từ đa dạng hơn người:** người viết lặp từ khóa và dùng khẩu ngữ ("thì", "thôi", "cái", "này", "vậy"); AI né lặp.
- **Cụm AI hay dùng:** "không phải … mà là", "không chỉ … mà còn", "không chỉ là", gạch ngang "–" ngắt ý, nhóm từ trữ tình (ký ức, hành trình, khoảnh khắc…), nhóm từ công văn (cân nhắc, bền vững, góp phần…), "người đọc", "thực sự".
- **Bộ chấm tách được đến đâu** (kiểm định chéo): với văn AI mặc định AUC 0,999; với văn AI "viết như người" AUC 0,76. Con số thứ hai mới là thước đo thật, và còn nhiều chỗ để cải thiện.

## Thành phần

- **Đo giọng văn** (`vnstyle.metrics`): hơn 40 chỉ số cho mỗi văn bản, như độ dài câu và độ biến thiên, nhịp đoạn, từ nối mở đoạn, cụm sáo, ngôi xưng, khẩu ngữ, gạch đầu dòng, chữ đậm, dấu câu, MATTR, liệt kê ba vế.
- **Profile và so sánh** (`vnstyle.profile`, `vnstyle.contrast`): dựng profile văn người theo thể loại, so với văn AI bằng Cohen's d và n-gram (weighted log-odds, Monroe et al. 2008).
- **Checker** (`vnstyle.checker`): chấm điểm 0–100 (càng cao càng giống văn máy) từ 31 luật regex (`vnstyle/data/rules.json`) và độ lệch so với khoảng p10–p90 của văn người, kèm gợi ý sửa. Profile văn người đã dựng sẵn ở `vnstyle/data/profiles/human_profile.json` (chỉ có số liệu, không có câu chữ).
- **Giọng riêng** (`vnstyle.voice`): dựng profile từ bài viết của chính bạn.
- **MCP server** (`vnstyle.server`): cắm vào Claude Desktop hoặc client MCP khác.

Chỉ dùng thư viện chuẩn Python; MCP server cần thêm gói `mcp`. "Từ" trong mọi chỉ số là **âm tiết** (tách theo khoảng trắng). Tách từ ghép bằng `underthesea` hoặc `pyvi` là tùy chọn cho sau này, hiện chưa dùng.

## Cài đặt

```bash
pip install -e .            # chỉ thư viện + CLI
pip install -e ".[mcp]"     # thêm MCP server
pip install -e ".[dev]"     # thêm pytest
```

Yêu cầu Python 3.10 trở lên (đã thử trên 3.13, `mcp` 2.3.0).

## Định dạng dữ liệu

Mỗi tài liệu là một file `.txt` UTF-8: vài dòng `khóa: giá trị`, rồi dòng `---`, rồi văn bản.

```
genre: blog_essay
source: example.com
date: 2019-05-01
---
Văn bản ở đây...
```

Thư mục được đọc đệ quy; file có tên bắt đầu bằng `_` bị bỏ qua. Nếu thiếu `genre`, tên thư mục cha được dùng làm thể loại (ví dụ `human/forum_qa/a.txt` có thể loại `forum_qa`).

## Dùng CLI

```bash
# Dựng profile văn người (đặt vào gói để checker và server tự dùng)
vnstyle build-profile --input data/human --out vnstyle/data/profiles/human_profile.json

# So sánh văn người và văn AI: ghi human_profile.json, ai_profile.json,
# comparison.json, ngrams.json, report.md
vnstyle compare --human data/human --ai data/ai --out-dir out/

# Kiểm tra một file ('-' để đọc từ stdin)
vnstyle check bai.txt --genre blog_essay
vnstyle check bai.txt --json

# Chạy MCP server (stdio)
vnstyle serve          # hoặc: python -m vnstyle.server
```

Nếu chưa cài gói, chạy được bằng `python -m vnstyle.cli ...` từ thư mục repo.

Checker tìm profile văn người theo thứ tự: tham số `--profile`, biến môi trường `VNSTYLE_HUMAN_PROFILE`, rồi `vnstyle/data/profiles/human_profile.json` (có sẵn trong gói). Nếu xóa file đó, checker dùng vài ngưỡng tạm (`HEURISTIC_RANGES` trong `checker.py`).

Đo lại luật và bộ chấm trên dữ liệu của bạn:

```bash
python scripts/eval_rules.py --set nguoi=../data/human --set ai_mac_dinh="../data/ai:*[0-9].txt" --set ai_tu_nhien="../data/ai:*_b.txt"
python scripts/eval_checker.py --human ../data/human --set ai_mac_dinh="../data/ai:*[0-9].txt" --set ai_tu_nhien="../data/ai:*_b.txt"
```

Profile giọng riêng được lưu ở `~/.vnstyle/profiles/<tên>.json`, đổi thư mục bằng biến `VNSTYLE_HOME`.

## Cắm vào Claude Desktop / client MCP

Thêm vào `claude_desktop_config.json` (hoặc file cấu hình MCP của client khác):

```json
{
  "mcpServers": {
    "vnstyle": {
      "command": "python",
      "args": ["-m", "vnstyle.server"],
      "env": {
        "VNSTYLE_HOME": "/đường/dẫn/tới/.vnstyle"
      }
    }
  }
}
```

`python` phải là trình thông dịch đã cài `vnstyle` và `mcp`. Nếu chưa cài gói, thêm `"cwd": "/đường/dẫn/tới/repo"` hoặc đặt `PYTHONPATH` trong `env`.

Các tool:

| Tool | Việc |
|---|---|
| `get_style_profile(genre?, name?)` | Chỉ dẫn và số liệu chính của văn người theo thể loại, hoặc của giọng riêng `name` |
| `check_text(text, genre?)` | Điểm 0–100, các chỗ khớp luật, chỉ số lệch |
| `suggest_fixes(text, genre?)` | Chỉ dẫn sửa, mức nặng trước |
| `list_rules(category?)` | Danh sách luật |
| `build_voice_profile(samples, name)` | Dựng và lưu profile giọng riêng |
| `list_genres()` | Thể loại có trong profile văn người và các profile giọng riêng |

Prompt `viet_nhu_nguoi(topic, genre)`: quy trình hai lượt, viết nháp, gọi `check_text`, sửa theo `suggest_fixes`, kiểm tra lại.

## Cách chấm điểm

Xem docstring `vnstyle/checker.py`. Tóm tắt:

- `density` = tổng trọng số luật khớp (nhẹ 1, vừa 2, nặng 3) × 1000 / max(số âm tiết, 100)
- `R = min(1, density / 20)`; `M` = tỉ lệ chỉ số lệch khỏi khoảng p10–p90 của văn người **theo chiều giống máy**. Chỉ xét 14 chỉ số tách tốt nhất (`CHECKED_METRICS`), mỗi chỉ số có một chiều: ví dụ chữ đậm chỉ bị tính khi nhiều hơn người, độ biến thiên độ dài câu chỉ bị tính khi thấp hơn người. Khoảng p10–p90 lấy theo thể loại nếu thể loại đó có ít nhất 5 bài.
- `điểm = 100 × (0,6·R + 0,4·M)`; văn bản dưới 50 âm tiết thì chỉ tính `R`

## Thêm luật và từ

- `vnstyle/data/rules.json`: mỗi luật có `id`, `category`, `pattern` (regex Python, mặc định không phân biệt hoa thường), `severity` (low, medium, high), `why`, `fix`, `example_bad`, `example_good`, `genres` (null là mọi thể loại), `source` (`measured`: đo ra từ dữ liệu, `known`: dấu hiệu đã biết, mẫu chưa đủ để đo), `evidence` (tần suất đo được trên văn người, AI mặc định, AI "viết như người"). Test kiểm tra `example_bad` phải khớp và `example_good` không được khớp.
- `vnstyle/data/lexicon.json`: các nhóm từ (connectors, stock_phrases, hedges, intensifiers, first_person, second_person, passive, colloquial). Dùng `...` cho khoảng trống trong cụm, ví dụ `không chỉ ... mà còn`.

## Kiểm thử

```bash
python3 -m pytest -q
```

Văn bản trong `tests/` là đoạn tự viết, không phải dữ liệu thật.

## Dữ liệu

Văn bản gốc nằm ngoài repo, ở `../data/` (xem `../data/README.md`), vì phần lớn có bản quyền của trang gốc. Repo chỉ giữ số liệu thống kê.

## Hạn chế của bản đầu

- Mẫu nhỏ: 150 bài người, 200 bài AI.
- Văn AI mới có Claude. Một số dấu hiệu quen của ChatGPT (gạch ngang dài "—", "đóng vai trò quan trọng", "hãy cùng khám phá") có trong bộ luật dưới dạng `known` nhưng chưa đo được.
- Bộ chấm bắt văn AI đã cố viết như người còn yếu (AUC 0,76).
