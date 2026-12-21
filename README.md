# vnstyle

`vnstyle` giúp LLM viết tiếng Việt đọc như người viết. Nó đo văn bản bằng các chỉ số rút ra từ văn người thật (viết trước khi ChatGPT ra mắt), dò các khuôn câu hay gặp ở văn máy, rồi chỉ ra chỗ cần sửa. Đây là bản 0.2.

## Đo được gì

So 2.212 bài người (7 thể loại: tin tức, bình luận, blog, công nghệ, đánh giá và hỏi đáp, diễn đàn, bài khoa học; bản thu 2013–2022 và các bộ dữ liệu thu trước 12/2022) với 3.918 bài AI từ 10 nguồn: Claude với ba kiểu lời nhắc (mặc định, "viết như người", dặn kỹ kèm đoạn mẫu), ChatGPT, GPT-4, Gemini, Qwen, tin do GPT-4o mini hoặc Gemini viết lại, tin do Sailor2 viết tiếp và tin do LLM không rõ viết lại. Chi tiết ở [`docs/bao-cao-so-sanh.md`](docs/bao-cao-so-sanh.md).

- **Mỗi mô hình lộ một kiểu.** Claude mặc định lộ ở hình thức: tiêu đề mục, in đậm, gạch đầu dòng. ChatGPT và GPT-4 lộ ở danh sách, dấu hai chấm, liệt kê ba vế, ít khẩu ngữ, và "bạn có thể", "để đảm bảo", "điều này giúp".
- **Câu của AI đều quá:** độ lệch chuẩn độ dài câu 8–11 âm tiết so với 15 ở người; người viết hay đặt câu rất dài cạnh câu rất ngắn.
- **Dặn "viết như người" chỉ đổi lớp ngoài:** hình thức biến mất nhưng đoạn dài bằng nhau, không có ngoặc đơn, chữ số, dấu ba chấm.
- **Dặn kỹ thì nhịp câu gần như người, nhưng lộ ra khẩu ngữ giả:** "có khi… có lúc…", "chứ không phải", "gần như", "nói thật", "nghe thì… nhưng…", "nằm ở chỗ", và viết số bằng chữ ("tám giờ", "hai mươi năm") nhiều gấp khoảng 5 lần người.
- **Bộ chấm tách được đến đâu** (AUC trên tập test giữ riêng, 0,5 là đoán mò): Claude mặc định 0,94 (riêng bài khoa học 0,74), Claude "viết như người" 0,96, Claude dặn kỹ 0,87, ChatGPT 0,93, GPT-4 0,94, Gemini 0,99, Qwen 0,99, tin GPT-4o mini hoặc Gemini viết lại 0,95, tin Sailor2 viết tiếp 0,90, tin LLM không rõ viết lại so với tin người cùng năm 0,82. Bản 0.1 trên cùng tập chỉ đạt 0,58 với văn Claude cố viết như người.

## Thành phần

- **Đo giọng văn** (`vnstyle.metrics`): hơn 40 chỉ số cho mỗi văn bản, như độ dài câu và độ biến thiên, nhịp đoạn, từ nối mở đoạn, cụm sáo, ngôi xưng, khẩu ngữ, gạch đầu dòng, chữ đậm, dấu câu, MATTR, liệt kê ba vế.
- **Profile và so sánh** (`vnstyle.profile`, `vnstyle.contrast`): dựng profile văn người theo thể loại, so với văn AI bằng Cohen's d và n-gram (weighted log-odds, Monroe et al. 2008).
- **Checker** (`vnstyle.checker`, `vnstyle.model`): chấm điểm 0–100 (càng cao càng giống văn máy) từ 44 luật regex (`vnstyle/data/rules.json`) và độ lệch so với văn người cùng thể loại, bằng một mô hình hồi quy logistic nhỏ (`vnstyle/data/model.json`), kèm gợi ý sửa và danh sách tín hiệu đẩy điểm lên nhiều nhất. Profile văn người đã dựng sẵn ở `vnstyle/data/profiles/human_profile.json` (chỉ có số liệu, không có câu chữ).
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

Đo lại luật, huấn luyện lại mô hình và đánh giá trên dữ liệu của bạn (bố cục thư mục ghi trong `scripts/make_manifest.py`):

```bash
python scripts/make_manifest.py ../data > /tmp/manifest.json
python scripts/train_model.py /tmp/manifest.json --report       # học trên phần train, đo AUC trên phần test
python scripts/train_model.py /tmp/manifest.json --all \
    --out vnstyle/data/model.json --profile-out vnstyle/data/profiles/human_profile.json
python scripts/eval_rules.py --set nguoi=../data/human_v2 --set claude=../data/ai_v2/claude
```

Checker tìm file mô hình ở biến môi trường `VNSTYLE_MODEL`, rồi `vnstyle/data/model.json`.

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

Xem docstring `vnstyle/checker.py` và `vnstyle/model.py`. Tóm tắt:

- Mỗi văn bản được biến thành 81 đặc trưng: mật độ khớp của từng luật (`log(1 + trọng số × 1000 / max(số âm tiết, 100))`, trọng số nhẹ 1, vừa 2, nặng 3) và z-score của từng chỉ số so với văn người cùng thể loại (`(giá trị − trung vị) / (p90 − p10)`, cắt ở ±4; bằng 0 nếu bài dưới 50 âm tiết).
- `điểm = 100 × sigmoid(w·x + b)`, với trọng số trong `vnstyle/data/model.json`. Mô hình không dùng độ dài bài.
- Kết quả có `score_method` (`model` hoặc `legacy`), `top_signals` (các luật hoặc chỉ số đẩy điểm lên nhiều nhất) và `score_parts.legacy_score` để so.
- Nếu không có profile văn người hoặc file mô hình, checker dùng công thức của bản 0.1: `100 × (0,6·R + 0,4·M)`, với `R = min(1, mật độ luật / 20)` và `M` là tỉ lệ chỉ số lệch khỏi khoảng p10–p90 của văn người theo chiều giống máy.

Ở ngưỡng 50 điểm, 10% bài người trong tập test bị chấm là giống AI. Điểm là tín hiệu để sửa văn, không đủ để kết luận một bài cụ thể do máy viết.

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

## Hạn chế

- Văn Claude dặn kỹ chỉ có 108 bài và thiếu thể loại công nghệ, bảo mật. Chưa có văn Gemini và các mô hình tiếng Việt.
- Văn ChatGPT/GPT-4 là câu trả lời cho lời nhắc đa dạng, không cùng chủ đề với văn người, nên một phần chênh lệch là do loại văn bản.
- Với văn Claude đã dặn kỹ, ở ngưỡng 50 điểm bộ chấm chỉ bắt được khoảng một nửa. Một kiểu dặn mới có thể né được.
- Một số đặc trưng có trọng số (dấu ba chấm, ngoặc đơn) dễ bị thêm vào cho có. Gợi ý sửa nên đọc như lời khuyên về nhịp văn, không phải mẹo né bộ chấm.
