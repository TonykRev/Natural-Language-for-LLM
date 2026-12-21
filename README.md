# vnstyle

`vnstyle` giúp LLM viết tiếng Việt đọc như người viết. Nó đo văn bản bằng các chỉ số rút ra từ văn người thật (viết trước khi ChatGPT ra mắt), dò các khuôn câu hay gặp ở văn máy, rồi chỉ ra chỗ cần sửa và gợi ý câu viết lại. Đây là bản 0.3.

## Mới ở bản 0.3

- **Gợi ý viết lại.** Lệnh `vnstyle rewrite` và tool MCP `rewrite_hints` trả về từng chỗ bị luật bắt, câu chứa nó và câu gợi ý viết lại. Prompt `viet_hai_luot` và `sua_ban_nhap` cho quy trình hai lượt: viết nháp, chạy checker, tự sửa. Xem [`docs/prompt-hai-luot.md`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/docs/prompt-hai-luot.md).
- **Giọng riêng.** `vnstyle voice build` dựng profile từ thư mục bài của bạn. `vnstyle check --voice <tên>` cho biết bài lệch giọng bạn bao nhiêu và lệch ở đâu.
- **Thể loại mới:** `tech_report` (báo cáo kỹ thuật), `course_project` (bài tập lớn), `student_essay` (tiểu luận). Repo chưa có dữ liệu cho chúng; xem [`docs/the-loai-moi.md`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/docs/the-loai-moi.md) để biết checker làm gì khác và cách tự dựng profile.
- **Nguồn AI mới:** `scripts/gen_ai_samples.py` sinh văn từ Gemini, DeepSeek, Qwen theo bộ đề `scripts/de_bai.json`, để bạn tự đo và huấn luyện lại. Xem [`docs/sinh-van-ai.md`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/docs/sinh-van-ai.md).
- **Tách từ ghép (tùy chọn):** `--tokenizer underthesea` hoặc `--tokenizer pyvi` thêm số liệu theo từ ghép và cho phép so n-gram theo từ. Mặc định vẫn đếm theo âm tiết.
- **Chấm theo đoạn:** `vnstyle check --by-paragraph` chỉ ra đoạn nào đẩy điểm lên nhiều nhất trong bài dài.
- **Viết lại bằng LLM (tùy chọn):** `vnstyle rewrite --llm claude` nhờ mô hình viết lại theo gợi ý, rồi chỉ nhận bản viết lại khi điểm giảm thật, không bịa số liệu, không sửa quá tay.
- **Cảnh báo sửa quá tay:** báo khi bài rải dấu ba chấm, ngoặc đơn, khẩu ngữ dày hơn hẳn văn người, kiểu sửa chỉ để hạ điểm.
- **Chạy trong trình duyệt:** trang `web/index.html` chạy vnstyle bằng Pyodide, văn bản không rời máy.
- **Công cụ đo:** script đo độ lệch giọng, chất lượng gợi ý viết lại, ngưỡng theo thể loại và văn người sau 2022. Xem [`docs/do-luong.md`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/docs/do-luong.md).
- **Đóng gói:** file `LICENSE` (MIT), GitHub Actions chạy test trên Python 3.10–3.13, workflow phát hành lên PyPI, hướng dẫn cài cho Cursor và Gemini CLI.
- Điểm chấm của 7 thể loại cũ giống hệt bản 0.2. Test `tests/test_baseline.py` khóa điểm của 455 cặp văn bản và thể loại.

## Đo được gì

So 1.520 bài người (7 thể loại: tin tức, bình luận, blog, công nghệ, đánh giá và hỏi đáp, diễn đàn, bài khoa học; bản thu 2013–2022) với 1.610 bài AI từ 6 nguồn: Claude với ba kiểu lời nhắc (mặc định, "viết như người", dặn kỹ kèm đoạn mẫu), ChatGPT, GPT-4 và tin do LLM viết lại. Chi tiết ở [`docs/bao-cao-so-sanh.md`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/docs/bao-cao-so-sanh.md).

- **Mỗi mô hình lộ một kiểu.** Claude mặc định lộ ở hình thức: tiêu đề mục, in đậm, gạch đầu dòng. ChatGPT và GPT-4 lộ ở danh sách, dấu hai chấm, liệt kê ba vế, ít khẩu ngữ, và "bạn có thể", "để đảm bảo", "điều này giúp".
- **Câu của AI đều quá:** độ lệch chuẩn độ dài câu 8–11 âm tiết so với 15 ở người; người viết hay đặt câu rất dài cạnh câu rất ngắn.
- **Dặn "viết như người" chỉ đổi lớp ngoài:** hình thức biến mất nhưng đoạn dài bằng nhau, không có ngoặc đơn, chữ số, dấu ba chấm.
- **Dặn kỹ thì nhịp câu gần như người, nhưng lộ ra khẩu ngữ giả:** "có khi… có lúc…", "chứ không phải", "gần như", "nói thật", "nghe thì… nhưng…", "nằm ở chỗ", và viết số bằng chữ ("tám giờ", "hai mươi năm") nhiều gấp khoảng 5 lần người.
- **Bộ chấm tách được đến đâu** (AUC trên tập test giữ riêng, 0,5 là đoán mò): Claude mặc định 0,94, Claude "viết như người" 0,96, Claude dặn kỹ 0,88, ChatGPT 0,95, GPT-4 0,95, tin LLM viết lại so với tin người cùng năm 0,83. Bản 0.1 trên cùng tập chỉ đạt 0,58 với văn Claude cố viết như người.

## Thành phần

- **Đo giọng văn** (`vnstyle.metrics`): hơn 40 chỉ số cho mỗi văn bản, như độ dài câu và độ biến thiên, nhịp đoạn, từ nối mở đoạn, cụm sáo, ngôi xưng, khẩu ngữ, gạch đầu dòng, chữ đậm, dấu câu, MATTR, liệt kê ba vế.
- **Profile và so sánh** (`vnstyle.profile`, `vnstyle.contrast`): dựng profile văn người theo thể loại, so với văn AI bằng Cohen's d và n-gram (weighted log-odds, Monroe et al. 2008).
- **Checker** (`vnstyle.checker`, `vnstyle.model`): chấm điểm 0–100 (càng cao càng giống văn máy) từ 44 luật regex chung (`vnstyle/data/rules.json`; thêm 3 luật chỉ cho thể loại báo cáo, tiểu luận) và độ lệch so với văn người cùng thể loại, bằng một mô hình hồi quy logistic nhỏ (`vnstyle/data/model.json`), kèm gợi ý sửa và danh sách tín hiệu đẩy điểm lên nhiều nhất. Profile văn người đã dựng sẵn ở `vnstyle/data/profiles/human_profile.json` (chỉ có số liệu, không có câu chữ).
- **Gợi ý viết lại** (`vnstyle.rewrite`): với mỗi chỗ bị luật bắt, đưa ra câu viết lại. Sinh bằng luật, không gọi LLM.
- **Giọng riêng** (`vnstyle.voice`): dựng profile từ bài viết của chính bạn, đo độ lệch so với giọng đó.
- **Chấm theo đoạn** (`vnstyle.paragraphs`): mỗi đoạn góp bao nhiêu vào điểm cả bài.
- **Viết lại bằng LLM** (`vnstyle.llm`, tùy chọn): vòng viết lại có kiểm tra, dùng Claude, Gemini, API tương thích OpenAI hoặc Ollama.
- **MCP server** (`vnstyle.server`): cắm vào Claude Desktop hoặc client MCP khác.

Chỉ dùng thư viện chuẩn Python; MCP server cần thêm gói `mcp`. "Từ" trong mọi chỉ số là **âm tiết** (tách theo khoảng trắng). Tách từ ghép bằng `underthesea` hoặc `pyvi` là tùy chọn (`--tokenizer`, xem mục "Tách từ ghép"); nó thêm số liệu theo từ, không đổi điểm.

## Cài đặt

Khi gói đã lên PyPI:

```bash
pip install vnstyle            # thư viện + CLI
pip install "vnstyle[mcp]"     # thêm MCP server
```

Từ mã nguồn:

```bash
pip install -e .            # chỉ thư viện + CLI
pip install -e ".[mcp]"     # thêm MCP server
pip install -e ".[dev]"     # thêm pytest
pip install -e ".[pyvi]"    # tách từ ghép bằng pyvi (hoặc ".[underthesea]")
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

# Đoạn nào đẩy điểm lên nhiều nhất
vnstyle check bai.txt --by-paragraph

# Gợi ý viết lại từng chỗ
vnstyle rewrite bai.txt --genre blog_essay
vnstyle rewrite bai.txt --apply        # in bài đã áp gợi ý (--auto-only: chỉ chỗ chắc giữ nghĩa)
vnstyle rewrite bai.txt --prompt       # in lời nhắc để LLM sửa lượt hai
vnstyle rewrite bai.txt --json
vnstyle rewrite bai.txt --llm claude   # nhờ LLM viết lại, có kiểm tra (cần vnstyle[claude])

# Giọng riêng
vnstyle voice build --input ~/bai-cua-toi --name toi
vnstyle voice list
vnstyle voice show toi
vnstyle check bai.txt --voice toi

# Thể loại và profile tự dựng
vnstyle genres
vnstyle merge-profile the-loai-moi.json --out human_profile_moi.json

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

## Gợi ý viết lại

`vnstyle rewrite` in từng chỗ bị bắt theo mức nặng:

```
3. [nặng] bold-label-bullet, in-dam-trong-cau, dòng 9: «- **Tiết kiệm chi phí:**»
   Câu gốc: - **Tiết kiệm chi phí:** Giá vé thấp, phù hợp với nhiều đối tượng.
   Gợi ý:   - Tiết kiệm chi phí: Giá vé thấp, phù hợp với nhiều đối tượng.  [sửa máy móc, giữ nghĩa]
```

Mỗi gợi ý có một mức tin cậy:

- `auto`: sửa máy móc, giữ nghĩa. Ví dụ bỏ in đậm, bỏ "thực sự", "hai mươi năm" thành "20 năm".
- `draft`: đổi cấu trúc câu, thường đọc tốt hơn nhưng có thể lệch nghĩa. Ví dụ "không chỉ đẹp mà còn bền" thành "đẹp, lại bền".
- `manual`: không có câu gợi ý, vì cần thêm chi tiết mà bài chưa có. Có chỉ dẫn và ví dụ của luật.

34 trong 47 luật có cách sửa tự động. Cách sửa của từng luật nằm trong `STRATEGIES` ở `vnstyle/rewrite.py`. Test kiểm tra rằng sau khi sửa, `example_bad` của luật không còn bị bắt.

### Viết lại bằng LLM

Gợi ý theo luật chỉ sửa từng cụm từ, không đổi được nhịp câu và nhịp đoạn, nên điểm thường giảm ít (đoạn AI mẫu trong test: 100 còn 98). `--llm` giao bài, các gợi ý và lời khuyên về nhịp văn cho một mô hình, rồi kiểm tra bản viết lại. Bản viết lại **bị bỏ** (giữ bản cũ) khi:

- rỗng, hoặc dài ngắn lệch quá 40% so với bản cũ (dễ mất hoặc thêm ý);
- có con số không có trong bản cũ, viết bằng chữ số hay bằng chữ (bịa số liệu);
- có thêm cảnh báo sửa quá tay;
- điểm không giảm.

Mặc định tối đa 2 lượt, dừng khi điểm xuống 30 (`--rounds`, `--target`). Bài in ra stdout, nhật ký từng lượt in ra stderr.

```bash
pip install "vnstyle[claude]"
ant auth login                      # hoặc đặt ANTHROPIC_API_KEY
vnstyle rewrite nhap.txt --llm claude > ban-sua.txt
```

| `--llm` | Cần | Mô hình mặc định |
|---|---|---|
| `claude` | gói `anthropic` (`vnstyle[claude]`); `ant auth login` hoặc `ANTHROPIC_API_KEY` | `claude-opus-5-5` |
| `gemini` | `GEMINI_API_KEY` | `gemini-2.5-flash` |
| `openai` | `VNSTYLE_LLM_API_KEY`, `VNSTYLE_LLM_BASE_URL` (DeepSeek, Qwen, máy chủ tự dựng…) | phải ghi `--model` |
| `ollama` | Ollama chạy trên máy (`OLLAMA_HOST`) | phải ghi `--model` |

Với `claude`, yêu cầu bật cơ chế dự phòng phía máy chủ (`fallbacks="default"`): nếu mô hình từ chối, API tự chạy lại trên một mô hình dự phòng. Mỗi lượt là một lần gọi API có tính phí.

## Chấm theo đoạn

`vnstyle check bai.txt --by-paragraph` (tool MCP `check_paragraphs`) bỏ lần lượt từng đoạn ra khỏi bài, xem điểm giảm bao nhiêu, rồi xếp đoạn theo phần đóng góp. Danh sách gạch đầu dòng liền nhau tính là một đoạn; tiêu đề mục gắn với đoạn ngay sau. Mức đóng góp tính trên thang logit của mô hình (trước khi đổi ra 0–100), vì điểm 0–100 bão hòa: bài 100 điểm bỏ một đoạn vẫn 100. Điểm cả bài không đổi.

## Sửa quá tay

Mô hình đọc dấu ba chấm, ngoặc đơn, khẩu ngữ, chấm than, câu hỏi, chữ số và ngoặc kép là dấu hiệu văn người, nên rải chúng vào là hạ được điểm. Ví dụ trong `tests/test_overuse.py`: một đoạn rải đầy "...", "(...)", "nhé", "cơ" được **0 điểm**. Vì vậy `check` có thêm trường `overuse`: chỉ số nào vượt `p90 + (p90 − p10)` của văn người cùng thể loại thì bị báo, kèm lời khuyên. Cảnh báo không đổi điểm; cần có profile văn người.

## Chạy trong trình duyệt

```bash
python scripts/build_web.py              # ghi site/index.html và site/vnstyle.zip
python -m http.server -d site 8000       # mở http://localhost:8000
```

Trang tải Pyodide từ cdn.jsdelivr.net, giải nén gói vnstyle (khoảng 95 KB) rồi chạy hoàn toàn trong trình duyệt: điểm, gợi ý viết lại, đoạn đẩy điểm, cảnh báo sửa quá tay. Văn bản không được gửi đi đâu. Workflow `.github/workflows/pages.yml` tự đưa trang lên GitHub Pages khi gộp vào `main`; cần bật một lần ở Settings, Pages, Source: GitHub Actions.

## Giọng riêng

Đặt bài của bạn (`.txt` hoặc `.md`, có hoặc không có phần đầu `khóa: giá trị`) vào một thư mục rồi chạy `vnstyle voice build`. Nên có ít nhất 5 bài và 3.000 âm tiết; ít hơn vẫn dựng được nhưng có cảnh báo. File tên bắt đầu bằng `_` hoặc `.` bị bỏ qua.

Profile chỉ lưu số liệu, không lưu câu chữ, ở `~/.vnstyle/profiles/<tên>.json` (đổi thư mục bằng biến `VNSTYLE_HOME`). `--voice` nhận tên profile hoặc đường dẫn tới file `.json`.

Khi có `--voice`, kết quả có thêm khối `voice`:

- `score` 0–100: càng cao càng khác giọng bạn. Với mỗi chỉ số, `z = (giá trị − trung vị của bạn) / (p90 − p10 của bạn)`, có mức sàn theo đơn vị để profile ít bài không làm z vọt lên. `score = 100 × trung bình(min(|z|, 2)) / 2`. Bài nằm trong khoảng p10–p90 của bạn ở mọi chỉ số được khoảng 10–20 điểm.
- `flags`: các chỉ số lệch nhiều nhất (|z| > 0,5), kèm câu so sánh như "Độ dài câu trung bình: bài này 28, cao hơn giọng bạn (thường 17, khoảng 12–22)".
- Mỗi chỗ khớp luật có thêm `in_voice`: bài mẫu của bạn cũng dùng cụm đó với tần suất tương đương. `rewrite --apply` giữ nguyên những chỗ này.

Điểm giống văn máy (`score`) không đổi khi thêm `--voice`. Mô hình chấm được huấn luyện so với văn người cùng thể loại, nên không thay profile đó bằng giọng riêng.

## Tách từ ghép

Mặc định mọi chỉ số đếm theo âm tiết. Mô hình chấm, các luật và profile văn người trong gói đều dựa trên âm tiết, nên tách từ **không đổi điểm**. Khi chọn một bộ tách từ, vnstyle thêm:

- `word_metrics` trong kết quả `check`: số từ, số âm tiết mỗi từ, tỉ lệ từ ghép, MATTR tính theo từ, độ dài câu tính theo từ.
- Khối `word_metrics` trong profile (`build-profile`, `voice build`), và các chỉ số này trong bảng so sánh của `compare` khi cả hai profile dùng cùng bộ tách.
- N-gram theo từ trong `compare` (`xe_buýt` là một đơn vị).
- Profile giọng riêng dựng có `--tokenizer` sẽ tự dùng bộ tách đó khi `check --voice`, và tính cả chỉ số theo từ vào độ lệch giọng.

```bash
pip install -e ".[pyvi]"            # hoặc ".[underthesea]"
vnstyle check bai.txt --tokenizer pyvi
vnstyle compare --human data/human --ai data/ai --out-dir out/ --tokenizer underthesea
vnstyle voice build --input ~/bai-cua-toi --name toi --tokenizer pyvi
```

Hai bộ tách cho kết quả gần nhau nhưng không giống hệt, nên đừng so profile dựng bằng bộ này với văn bản đo bằng bộ kia. Trên hai đoạn mẫu trong `tests/conftest.py`, tỉ lệ từ ghép của đoạn văn người khoảng 8%, của đoạn văn AI khoảng 50%. Đó mới là hai đoạn, chưa đo trên bộ dữ liệu.

## Cắm vào client MCP

Server chạy qua stdio bằng lệnh `python -m vnstyle.server` (hoặc `vnstyle serve`). `python` phải là trình thông dịch đã cài `vnstyle[mcp]`. Dùng đường dẫn đầy đủ (ví dụ `/home/ban/.venv/bin/python`) nếu client không thấy đúng môi trường.

Khi gói đã lên PyPI, có thể chạy không cần cài trước bằng [uv](https://docs.astral.sh/uv/): thay `"command": "python", "args": ["-m", "vnstyle.server"]` bằng `"command": "uvx", "args": ["--from", "vnstyle[mcp]", "vnstyle", "serve"]`. Trước đó, cài từ GitHub:

```bash
pip install "vnstyle[mcp] @ git+https://github.com/TonykRev/Natural-Language-for-LLM"
```

`VNSTYLE_HOME` (thư mục profile giọng riêng) và `VNSTYLE_HUMAN_PROFILE` (profile văn người tự gộp) đặt trong `env` nếu cần.

### Claude Desktop

Thêm vào `claude_desktop_config.json`:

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

### Claude Code

```bash
claude mcp add vnstyle -- python -m vnstyle.server
```

### Cursor

Tạo `.cursor/mcp.json` trong thư mục dự án (hoặc `~/.cursor/mcp.json` cho mọi dự án):

```json
{
  "mcpServers": {
    "vnstyle": {
      "command": "python",
      "args": ["-m", "vnstyle.server"]
    }
  }
}
```

Mở Cursor Settings, mục MCP, kiểm tra `vnstyle` đã bật và hiện đủ tool. Để agent tự làm hai lượt, dán đoạn lời nhắc trong [`docs/prompt-hai-luot.md`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/docs/prompt-hai-luot.md) vào Rules của dự án.

### Gemini CLI

```bash
gemini mcp add vnstyle python -m vnstyle.server
```

Hoặc thêm vào `~/.gemini/settings.json` (hoặc `.gemini/settings.json` trong dự án):

```json
{
  "mcpServers": {
    "vnstyle": {
      "command": "python",
      "args": ["-m", "vnstyle.server"]
    }
  }
}
```

Trong Gemini CLI, gõ `/mcp` để xem server và tool. Các prompt MCP (`viet_hai_luot`, `sua_ban_nhap`) hiện thành lệnh gạch chéo nếu bản Gemini CLI của bạn hỗ trợ prompt MCP; nếu không, dán đoạn lời nhắc trong `docs/prompt-hai-luot.md` vào `GEMINI.md`.

Nếu chạy từ mã nguồn mà chưa cài gói, thêm `"cwd": "/đường/dẫn/tới/repo"` hoặc đặt `PYTHONPATH` trong `env`.

Các tool:

| Tool | Việc |
|---|---|
| `get_style_profile(genre?, name?)` | Chỉ dẫn và số liệu chính của văn người theo thể loại, hoặc của giọng riêng `name` |
| `check_text(text, genre?, voice?)` | Điểm 0–100, các chỗ khớp luật, chỉ số lệch; có `voice` thì so thêm với giọng riêng |
| `suggest_fixes(text, genre?, voice?)` | Chỉ dẫn sửa, mức nặng trước |
| `check_paragraphs(text, genre?)` | Đoạn nào đẩy điểm lên nhiều nhất |
| `rewrite_hints(text, genre?, voice?)` | Từng chỗ bị bắt, câu gốc, câu gợi ý viết lại, và cả bài đã áp gợi ý (`draft_text`) |
| `list_rules(category?)` | Danh sách luật |
| `build_voice_profile(samples?, name, folder?)` | Dựng và lưu profile giọng riêng, từ danh sách bài hoặc từ thư mục |
| `list_genres()` | Thể loại có trong profile văn người, mọi thể loại đã biết (`known_genres`), và các profile giọng riêng |

Các prompt:

| Prompt | Việc |
|---|---|
| `viet_hai_luot(topic, genre?, voice?)` | Lượt 1 viết nháp, lượt 2 gọi `rewrite_hints` và tự sửa, rồi `check_text` lại |
| `sua_ban_nhap(text, genre?, voice?)` | Chỉ lượt 2, cho bản nháp có sẵn; prompt kèm danh sách chỗ cần sửa |
| `viet_nhu_nguoi(topic, genre?)` | Quy trình cũ của bản 0.2: nháp, `check_text`, sửa theo `suggest_fixes` |

## Cách chấm điểm

Xem docstring `vnstyle/checker.py` và `vnstyle/model.py`. Tóm tắt:

- Mỗi văn bản được biến thành 81 đặc trưng: mật độ khớp của từng luật (`log(1 + trọng số × 1000 / max(số âm tiết, 100))`, trọng số nhẹ 1, vừa 2, nặng 3) và z-score của từng chỉ số so với văn người cùng thể loại (`(giá trị − trung vị) / (p90 − p10)`, cắt ở ±4; bằng 0 nếu bài dưới 50 âm tiết).
- `điểm = 100 × sigmoid(w·x + b)`, với trọng số trong `vnstyle/data/model.json`. Mô hình không dùng độ dài bài.
- Kết quả có `score_method` (`model` hoặc `legacy`), `top_signals` (các luật hoặc chỉ số đẩy điểm lên nhiều nhất) và `score_parts.legacy_score` để so.
- Nếu không có profile văn người hoặc file mô hình, checker dùng công thức của bản 0.1: `100 × (0,6·R + 0,4·M)`, với `R = min(1, mật độ luật / 20)` và `M` là tỉ lệ chỉ số lệch khỏi khoảng p10–p90 của văn người theo chiều giống máy.

Ở ngưỡng 50 điểm, 10% bài người trong tập test bị chấm là giống AI, và tỉ lệ này khác nhau giữa các thể loại. `scripts/calibrate.py` tính ngưỡng riêng cho từng thể loại từ văn người chưa dùng để huấn luyện, ghi ra `vnstyle/data/thresholds.json` (hoặc file trong biến `VNSTYLE_THRESHOLDS`). Có file đó thì kết quả có thêm trường `thresholds` và một câu trong `summary_vi`; điểm không đổi. Repo chưa kèm file này vì cần dữ liệu ngoài repo. Điểm là tín hiệu để sửa văn, không đủ để kết luận một bài cụ thể do máy viết.

## Thêm luật và từ

- `vnstyle/data/rules.json`: mỗi luật có `id`, `category`, `pattern` (regex Python, mặc định không phân biệt hoa thường), `severity` (low, medium, high), `why`, `fix`, `example_bad`, `example_good`, `genres` (null là mọi thể loại), `source` (`measured`: đo ra từ dữ liệu, `known`: dấu hiệu đã biết, mẫu chưa đủ để đo), `strict_genre` (true: chỉ chạy khi ghi rõ một thể loại trong `genres`), `evidence` (tần suất đo được trên văn người, AI mặc định, AI "viết như người"). Test kiểm tra `example_bad` phải khớp và `example_good` không được khớp.
- `vnstyle/data/lexicon.json`: các nhóm từ (connectors, stock_phrases, hedges, intensifiers, first_person, second_person, passive, colloquial). Dùng `...` cho khoảng trống trong cụm, ví dụ `không chỉ ... mà còn`.

## Kiểm thử

```bash
python3 -m pytest -q
```

Kiểm tra mã: `ruff check vnstyle scripts tests` và `mypy vnstyle` (cấu hình trong `pyproject.toml`).

GitHub Actions (`.github/workflows/test.yml`) chạy `ruff`, `mypy` và test trên Python 3.10–3.13 (Linux), 3.13 trên Windows và macOS, một lượt có cài `pyvi` và `underthesea`, và một lượt dựng gói rồi cài thử. Phát hành lên PyPI: xem [`docs/phat-hanh.md`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/docs/phat-hanh.md).

Văn bản trong `tests/` là đoạn tự viết, không phải dữ liệu thật.

## Dữ liệu

Văn bản gốc nằm ngoài repo, ở `../data/` (xem `../data/README.md`), vì phần lớn có bản quyền của trang gốc. Repo chỉ giữ số liệu thống kê.

## Hạn chế

- Văn Claude dặn kỹ chỉ có 108 bài và thiếu thể loại công nghệ, bảo mật. Chưa có văn Gemini, DeepSeek, Qwen trong dữ liệu huấn luyện; có script để tự sinh (`docs/sinh-van-ai.md`).
- Văn ChatGPT/GPT-4 là câu trả lời cho lời nhắc đa dạng, không cùng chủ đề với văn người, nên một phần chênh lệch là do loại văn bản.
- Với văn Claude đã dặn kỹ, ở ngưỡng 50 điểm bộ chấm chỉ bắt được khoảng một nửa. Một kiểu dặn mới có thể né được.
- Một số đặc trưng có trọng số (dấu ba chấm, ngoặc đơn) dễ bị thêm vào cho có. Cảnh báo sửa quá tay bắt được trường hợp lộ liễu, nhưng rải vừa phải vẫn có thể hạ điểm. Gợi ý sửa nên đọc như lời khuyên về nhịp văn, không phải mẹo né bộ chấm.
- Nhiều phần của bản 0.3 (độ lệch giọng, thể loại mới, gợi ý viết lại, văn Gemini/DeepSeek/Qwen) chưa được đo trên dữ liệu thật. Danh sách việc cần đo ở [`docs/do-luong.md`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/docs/do-luong.md).

## Giấy phép

MIT, xem [`LICENSE`](https://github.com/TonykRev/Natural-Language-for-LLM/blob/main/LICENSE). Profile và mô hình trong gói chỉ chứa số liệu thống kê, không chứa văn bản gốc.
