# Sinh văn mẫu từ Gemini, DeepSeek, Qwen

Báo cáo bản 0.2 chưa có văn Gemini và các mô hình Trung Quốc. Script `scripts/gen_ai_samples.py` giúp bạn tự sinh văn này, đo xem bộ chấm bắt được đến đâu, rồi huấn luyện lại nếu muốn.

Repo không kèm văn đã sinh, và các script chưa được chạy với API thật (repo không có khóa API). Phần test dùng hàm giả thay cho API.

## Bộ đề

`scripts/de_bai.json` có 10 thể loại, mỗi thể loại 8 chủ đề, và ba kiểu lời nhắc như trong báo cáo:

- **A**, mặc định: "Viết {kiểu bài} {độ dài} về: {chủ đề}."
- **B**: thêm "viết tự nhiên như người thật, văn xuôi, không gạch đầu dòng, không tiêu đề mục, đừng để ra giọng AI".
- **C**, dặn kỹ: tránh cụm sáo, câu so le, có khẩu ngữ, có chi tiết, kèm một đoạn văn người làm mẫu giọng.

Chủ đề và đoạn mẫu giọng trong file là tự viết. Văn Claude ở bản 0.2 dùng chủ đề lấy từ bài người, nằm ngoài repo. Nếu bạn có dữ liệu đó, dùng `--topics-from` để làm đúng như cũ: chủ đề lấy từ trường `title`/`topic` hoặc câu đầu bài, đoạn mẫu giọng lấy từ một bài **khác** cùng thể loại.

## Chạy

Đặt khóa API vào biến môi trường:

```bash
export GEMINI_API_KEY=...       # Google AI Studio
export DEEPSEEK_API_KEY=...     # platform.deepseek.com
export DASHSCOPE_API_KEY=...    # Alibaba Cloud Model Studio (Qwen)
```

Xem trước lời nhắc, không tốn tiền:

```bash
python scripts/gen_ai_samples.py gen --provider gemini --dry-run --limit 3
```

Sinh văn (mỗi nguồn 240 bài: 10 thể loại × 8 chủ đề × 3 kiểu):

```bash
python scripts/gen_ai_samples.py gen --provider gemini   --out ../data/ai_ext
python scripts/gen_ai_samples.py gen --provider deepseek --out ../data/ai_ext
python scripts/gen_ai_samples.py gen --provider qwen     --out ../data/ai_ext
```

Tùy chọn hay dùng:

| Tùy chọn | Việc |
|---|---|
| `--model` | Đổi mô hình. Mặc định `gemini-2.5-flash`, `deepseek-chat`, `qwen-plus`. Tên mô hình đổi thường xuyên, nên kiểm tra trang của nhà cung cấp |
| `--genre`, `--variant` | Chỉ chạy một phần (lặp lại được) |
| `--topics-from DIR --per-genre N` | Lấy chủ đề từ văn người của bạn |
| `--temperature` | Mặc định dùng nhiệt độ của nhà cung cấp |
| `--base-url` | Đổi địa chỉ API, ví dụ DashScope khu vực Trung Quốc `https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions` |
| `--delay` | Nghỉ giữa hai lần gọi, mặc định 1 giây |

File ra: `../data/ai_ext/<nguồn>/<thể loại>/<kiểu>_<NN>.txt`, có phần đầu `genre`, `source`, `model`, `prompt_variant`, `topic`, `created`. File đã có thì bỏ qua, nên bị ngắt thì chạy lại. Bài bị bộ lọc an toàn chặn được ghi vào `_blocked.jsonl`, không thử lại liên tục. Khối `<think>…</think>` của mô hình suy luận bị bỏ khỏi bài.

Văn sinh ra thuộc điều khoản của từng nhà cung cấp. Giữ nó ngoài repo, như dữ liệu người.

## Đo bằng bộ chấm hiện tại

Không cần văn người:

```bash
python scripts/gen_ai_samples.py score ../data/ai_ext/gemini
```

In điểm trung bình và tỉ lệ bài từ 50 điểm trở lên, theo kiểu lời nhắc và theo thể loại. Để so: ở ngưỡng 50, bộ chấm bản 0.2 bắt được 86–89% văn Claude A, B, ChatGPT, GPT-4 và 52% Claude kiểu C, với 10% văn người bị chấm nhầm.

## Đo AUC và huấn luyện lại

Cần văn người ở `../data/human_v2` (bố cục ở `scripts/make_manifest.py`). `make_manifest.py` nhận thư mục mới thành các nguồn `gemini_A`, `gemini_B`, `gemini_C`, `deepseek_A`…

```bash
python scripts/make_manifest.py ../data > /tmp/manifest.json
python scripts/train_model.py /tmp/manifest.json --report --group-generated
```

`--report` học trên phần train và in AUC trên phần test cho từng nguồn. `--group-generated` coi mỗi mô hình mới là một nguồn (thay vì mỗi kiểu lời nhắc một nguồn), để 9 nguồn mới không lấn 6 nguồn cũ khi chia trọng số.

Nếu kết quả tốt hơn và muốn đóng gói:

```bash
python scripts/train_model.py /tmp/manifest.json --all --group-generated \
    --out vnstyle/data/model.json --profile-out vnstyle/data/profiles/human_profile.json
```

Làm vậy sẽ **đổi điểm** của mọi văn bản. `tests/test_baseline.py` sẽ báo lỗi. Trước khi cập nhật file `tests/data/baseline_v020.json`, ghi vào `docs/bao-cao-so-sanh.md`: dữ liệu mới, AUC trước và sau theo từng nguồn, và tỉ lệ văn người bị chấm nhầm ở ngưỡng 50.
