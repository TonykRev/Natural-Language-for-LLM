# Đo các tính năng của bản 0.3

Nhiều con số trong bản 0.3 mới thử trên vài đoạn tự viết. Trang này liệt kê việc cần đo và lệnh để đo. Mọi phép đo cần dữ liệu hoặc khóa API nằm ngoài repo. Kết quả nào làm đổi cách chấm thì ghi vào `docs/bao-cao-so-sanh.md`.

## 1. Văn Gemini, DeepSeek, Qwen

Xem `docs/sinh-van-ai.md`. Tóm tắt:

```bash
python scripts/gen_ai_samples.py gen --provider gemini --out ../data/ai_ext
python scripts/gen_ai_samples.py score ../data/ai_ext/gemini       # không cần văn người
python scripts/make_manifest.py ../data > /tmp/manifest.json
python scripts/train_model.py /tmp/manifest.json --report --group-generated
```

Cần báo lại: AUC từng nguồn và từng kiểu lời nhắc, tỉ lệ bắt được ở ngưỡng 50.

## 2. Độ lệch giọng

Gom bài của 10–20 người, mỗi người ít nhất 6 bài, mỗi người một thư mục:

```bash
python scripts/eval_voice.py tac_gia/ --min-docs 6
```

Script chia bài mỗi người làm hai nửa, dựng giọng từ một nửa, chấm nửa kia của chính người đó và bài của người khác. Cần báo lại:

- AUC: điểm lệch tách "cùng người" với "khác người" tốt đến đâu.
- Ngưỡng mà 10% bài của chính tác giả vượt qua. README hiện nói "bài đúng giọng được khoảng 10–20 điểm"; câu đó cần sửa theo số đo.

Nếu AUC thấp, thử `--tokenizer pyvi`, hoặc đổi mức sàn trong `spread_floor` (`vnstyle/voice.py`).

## 3. Thể loại mới

Cần văn người (trước 12/2022) và văn AI cùng thể loại. Văn AI sinh bằng `gen_ai_samples.py --genre tech_report`. Đo trước và sau khi dựng profile riêng:

```bash
python scripts/eval_checker.py --human du-lieu/nguoi --set gemini="../data/ai_ext/gemini:*.txt"
vnstyle build-profile --input du-lieu/nguoi --out the-loai.json
vnstyle merge-profile the-loai.json --out human_profile_moi.json
VNSTYLE_HUMAN_PROFILE=human_profile_moi.json python scripts/eval_checker.py --human du-lieu/nguoi --set ...
```

Cần xem lại:

- 7 luật bị tắt và 6 chỉ số bị bỏ qua (`vnstyle/genres.py`) có hợp lý không: luật nào văn người cũng dùng nhiều thì tắt là đúng.
- 3 luật riêng (`thoi-dai-4-0`, `tu-nhung-phan-tich-tren`, `ngay-cang-chung-chung`): đo tần suất trên văn người và văn AI bằng `scripts/eval_rules.py`, rồi đổi `source` thành `measured` và ghi `evidence`.

## 4. Gợi ý viết lại

Không cần người chấm, đo được ngay:

```bash
python scripts/eval_rewrites.py score-drop ../data/ai_v2/claude
```

Áp gợi ý tự động chỉ đổi từng cụm, không đổi nhịp câu và nhịp đoạn, nên điểm thường chỉ giảm ít. Trên đoạn AI mẫu trong test, điểm từ 100 còn 98. Điều này là đúng ý: bộ chấm không nên dễ né bằng sửa máy móc.

Cần người chấm:

```bash
python scripts/eval_rewrites.py export ../data/ai_v2/claude --n 200 --out goi_y.csv
# mở goi_y.csv, điền giu_nghia và doc_tot_hon (1 hoặc 0) cho từng dòng
python scripts/eval_rewrites.py summary goi_y.csv
```

Luật trong danh sách `flagged` (mức auto dưới 90% giữ nghĩa, draft dưới 70%) thì hạ mức hoặc bỏ cách sửa trong `vnstyle/rewrite.py`.

## 5. Văn người sau 2022

Xem `scripts/eval_drift.py`: đo tỉ lệ văn người bị chấm nhầm theo năm, để biết bộ chấm có lệch dần theo thời gian không.
