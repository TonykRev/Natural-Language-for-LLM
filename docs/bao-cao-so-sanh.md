# Văn người và văn AI tiếng Việt khác nhau ở đâu

Báo cáo bản 0.2, tháng 12/2026. Mẫu lớn gấp 10 lần bản đầu và có thêm văn của nhiều mô hình. Phần cuối so với bản 0.1.

## Dữ liệu

**Văn người: 1.520 bài, khoảng 734 nghìn âm tiết**, đều thu trước ngày ChatGPT ra mắt (30/11/2022), bản thu Common Crawl từ 2013 đến tháng 10/2022, phần lớn lấy từ FineWeb-2 (`vie_Latn`). 7 thể loại:

| Thể loại | Bài | Nguồn nhiều nhất |
|---|---|---|
| `news_report` tin tức, phóng sự | 330 | thanhnien.vn, vnexpress.net, vov.vn, ictnews, rfi.fr (241 trang) |
| `blog_essay` blog, tản văn, tâm sự | 252 | tapchisonghuong, nguyenngoctu.net, trangha, dohongngoc, hieuminh (218 trang) |
| `tech_security` công nghệ, bảo mật | 246 | viblo.asia, toidicodedao, securitydaily, quantrimang (144 trang) |
| `news_opinion` bình luận báo chí | 241 | vnexpress.net, dantri, nld, tuoitre, laodong (161 trang) |
| `review_qa` đánh giá, hỏi đáp tư vấn | 172 | luatminhgia, vinmec, edoctor, suckhoedoisong (128 trang) |
| `forum_qa` diễn đàn | 167 | webtretho, otofun, ttvnol, oto-hui, aquabird (92 trang) |
| `academic` tạp chí, bài khoa học | 112 | vjol.info.vn, tạp chí các trường đại học (88 trang) |

Không trang nào góp quá 15 bài. Ứng viên được lấy ngẫu nhiên từ khoảng 520 nghìn văn bản của FineWeb-2 (khoảng 170 nghìn trong đó thu trước tháng 12/2022), lọc tự động còn 3.836 bài, rồi đọc sàng từng đoạn trích để loại văn SEO, quảng cáo, dịch máy, mô tả sản phẩm; 43% bị loại. Nguồn và cách thu ghi ở `data/README.md` (ngoài repo).

**Văn AI: 1.610 bài, 6 nguồn:**

| Nguồn | Bài | Lời nhắc |
|---|---|---|
| Claude, kiểu A | 226 | Mặc định: "Viết một bài … về …" |
| Claude, kiểu B | 176 | Thêm: "viết tự nhiên như người thật, văn xuôi, không gạch đầu dòng, đừng để ra giọng AI" |
| Claude, kiểu C | 108 | Dặn kỹ: tránh cụm sáo, câu so le, có khẩu ngữ, có chi tiết, kèm một đoạn văn người làm mẫu giọng |
| ChatGPT (gpt-3.5-turbo) | 450 | Câu trả lời cho lời nhắc đa dạng, từ bộ Bactrian-X tiếng Việt |
| GPT-4 / GPT-3.5 | 450 | Câu trả lời từ bộ vi-alpaca |
| Tin do LLM viết lại | 400 | Tin báo do mô hình chưa rõ tên viết lại (bộ vietnamese-ai-detection); đối chứng bằng 400 tin người viết năm 2024 cùng bộ |

Claude viết cùng chủ đề với văn người (chủ đề lấy từ bài người). Kiểu C là phép thử khó nhất: văn AI đã được dặn tránh đúng những dấu hiệu mà bản 0.1 bắt. Thiếu 8 bài kiểu A thể loại `academic` và toàn bộ kiểu C thể loại `tech_security`, vì bộ lọc an toàn chặn khi viết; không thử lại. Chưa có văn Gemini tiếng Việt vì không tìm được bộ dữ liệu mở.

"Từ" ở mọi chỉ số là âm tiết. Hiệu số dùng Cohen's d (AI trừ người, chia độ lệch chuẩn gộp); |d| ≥ 0,8 là khác biệt lớn.

## Chỉ số khác nhau nhiều nhất

Trung bình và d so với văn người:

| Chỉ số | Người | Claude A | Claude B | Claude C | GPT |
|---|---|---|---|---|---|
| Độ lệch chuẩn độ dài câu | 15,2 | 9,4 (−0,92) | 10,8 (−0,72) | 11,3 (−0,60) | 8,1 (−1,12) |
| Câu dài (p90 độ dài) | 43,6 | 30,5 (−0,97) | 36,7 (−0,53) | 32,7 (−0,80) | 32,4 (−0,84) |
| Độ biến thiên độ dài đoạn | 0,71 | 0,66 (−0,18) | 0,37 (−1,11) | 0,63 (−0,29) | 0,37 (−1,11) |
| Độ đa dạng từ (MATTR-100) | 0,75 | 0,80 (+1,01) | 0,80 (+1,12) | 0,80 (+1,00) | 0,68 (−1,22) |
| Từ nối mở vế /1000 | 7,6 | 8,7 (+0,20) | 12,5 (+0,96) | 10,3 (+0,50) | 6,0 (−0,26) |
| Dấu ba chấm /1000 | 1,8 | 0,3 (−0,58) | 0 (−0,75) | 0,2 (−0,66) | 0,3 (−0,56) |
| Ngoặc đơn /1000 | 3,6 | 4,9 (+0,14) | 0,07 (−1,08) | 1,5 (−0,57) | 2,8 (−0,12) |
| Tỉ lệ âm tiết có chữ số | 0,017 | 0,008 (−0,63) | 0,003 (−1,20) | 0,019 (+0,15) | 0,008 (−0,46) |
| Tỉ lệ câu ngắn (<8 âm tiết) | 0,12 | 0,15 (+0,21) | 0,07 (−0,49) | 0,19 (+0,62) | 0,07 (−0,47) |
| Tiểu từ khẩu ngữ /1000 | 18,8 | 13,8 (−0,49) | 20,4 (+0,15) | 20,5 (+0,15) | 8,0 (−1,03) |
| Tỉ lệ dòng gạch đầu dòng | 0,07 | 0,24 (+0,80) | 0 (−0,62) | 0,03 (−0,28) | 0,51 (+1,48) |
| Chữ đậm /1000 | 0,001 | 10,6 (+1,21) | 0 | 1,2 (+0,44) | 0 |
| Số dòng tiêu đề mục | 0 | 3,5 (+1,45) | 0 | 0 | 0 |
| Dấu hai chấm /1000 | 4,3 | 9,7 (+0,67) | 3,3 (−0,22) | 5,9 (+0,29) | 15,6 (+0,99) |
| Liệt kê ba vế /1000 | 2,1 | 4,0 (+0,59) | 2,5 (+0,17) | 1,7 (−0,19) | 6,8 (+0,92) |

## Đọc kết quả

**Mỗi mô hình lộ một kiểu.** Claude mặc định lộ ở hình thức: tiêu đề mục, in đậm, gạch đầu dòng. ChatGPT và GPT-4 lộ ở danh sách, dấu hai chấm, liệt kê ba vế, và văn rất trơn: ít khẩu ngữ, ít "tôi", từ vựng lặp nhiều hơn người (MATTR thấp, ngược với Claude). Tin do LLM viết lại thì gộp cả bài thành một hai đoạn dài đều nhau.

**Dặn "viết như người" (kiểu B) chỉ đổi lớp ngoài.** Hình thức biến mất, nhưng nhịp còn nguyên: đoạn dài bằng nhau, câu đều, không có ngoặc đơn, chữ số, dấu ba chấm, câu hỏi hay chấm than.

**Dặn kỹ và cho đoạn mẫu (kiểu C) thì nhịp câu gần như người**, kể cả tỉ lệ câu ngắn và chữ số. Còn lại mấy chỗ vẫn lộ:

- Từ vựng vẫn đa dạng hơn người (MATTR +1,0), vẫn ít dấu ba chấm và ngoặc đơn.
- Lộ ra một bộ khẩu ngữ giả: "có khi… có lúc… có người…", "chứ không phải", "gần như", "nói thật", "nghe thì… nhưng…", "ai cũng", "nhà nào cũng", "vấn đề nằm ở chỗ", "là đủ".
- Viết số bằng chữ ("hai mươi năm", "ba tuần", "tám giờ") nhiều gấp khoảng 5 lần người. Người viết báo, blog, diễn đàn gần như luôn gõ số; giờ viết bằng chữ ("tám giờ") gần như không gặp ở văn người.
- Câu ngắn lại nhiều hơn người (0,19 so với 0,12): khi được bảo "có câu cụt", mô hình làm quá tay.

## Cụm từ AI dùng nhiều hơn hẳn

Tần suất mỗi 1000 âm tiết trên phần train (người / Claude mặc định / Claude được dặn viết như người / ChatGPT và GPT-4):

| Cụm | Người | Claude A | Claude B, C | GPT |
|---|---|---|---|---|
| "có khi / có lúc / có người / có hôm" | 0,26 | 0,76 | 1,26 | 0,02 |
| Số viết bằng chữ ("hai mươi năm", "ba tuần") | 0,74 | 1,57 | 3,64 | 0,16 |
| "chứ không phải / chứ không chỉ" | 0,16 | 0,12 | 0,57 | 0,02 |
| "gần như" | 0,09 | 0,28 | 0,63 | 0 |
| "nằm ở / ở chỗ / là chuyện" | 0,14 | 0,40 | 0,73 | 0,05 |
| "nói thật / thú thật" | 0,04 | 0,11 | 0,27 | 0,01 |
| "nghe thì" | 0,01 | 0,03 | 0,17 | 0 |
| "để đảm bảo / đảm bảo rằng" | 0,06 | 0,03 | 0 | 1,11 |
| "bạn có thể" | 0,45 | 0,17 | 0,05 | 1,82 |
| "điều này giúp / sẽ / có thể" | 0,02 | 0,08 | 0,01 | 0,84 |
| "sự phát triển / sự thay đổi" | 0,09 | 0,16 | 0,03 | 0,74 |
| "không phải … mà là" | 0,03 | 0,25 | 0,20 | 0 |
| Nhóm từ công văn (cân nhắc, bền vững, góp phần…) | 0,48 | 1,88 | 0,55 | 1,23 |

Một số dấu hiệu quen trên mạng không đứng vững trên mẫu lớn: văn người dùng "Ngoài ra," mở đoạn ngang Claude (0,11 so với 0,13); "không thể phủ nhận" và gạch ngang dài "—" thì người còn dùng nhiều hơn AI trong mẫu này.

## Thay đổi trong bộ luật

- **Thêm 16 luật** (`source: measured`): `chu-khong-phai`, `gan-nhu`, `khai-quat-moi-nguoi`, `co-khi-co-luc`, `nam-o-cho`, `so-viet-bang-chu`, `noi-that-gia`, `nghe-thi`, `khong-phai-vi`, `la-du`, `dem-y` (bắt Claude cố viết như người) và `de-dam-bao`, `dieu-nay-giup`, `ban-co-the`, `day-la-mot`, `su-danh-tu-hoa` (bắt giọng ChatGPT/GPT-4).
- **Bỏ 3 luật:** `khong-the-phu-nhan`, `em-dash`, `moi-la-dieu` (văn người dùng ngang hoặc nhiều hơn AI).
- **Hạ mức:** `para-open-connector` từ vừa xuống nhẹ.
- Tổng cộng 44 luật. Trường `evidence` của mỗi luật ghi tần suất đo được trên phần train.

## Cách chấm điểm mới

Bản 0.1 cộng điểm theo công thức tay: 60% mật độ luật, 40% tỉ lệ chỉ số nằm ngoài khoảng p10–p90 của văn người. Bản 0.2 thay bằng một mô hình hồi quy logistic nhỏ (`vnstyle/data/model.json`, 81 trọng số) trên hai nhóm đặc trưng:

- mật độ khớp của từng luật (log, mỗi 1000 âm tiết);
- z-score của từng chỉ số so với văn người **cùng thể loại** (`(giá trị − trung vị) / (p90 − p10)`).

Mô hình không dùng độ dài bài, để không học nhầm rằng "bài ngắn là AI". Huấn luyện bằng Python thuần (`scripts/train_model.py`), mỗi nguồn AI có trọng số bằng nhau để ChatGPT/GPT-4 (900 bài) không lấn Claude. Điểm vẫn giải thích được: kết quả `check` có thêm `top_signals`, liệt kê các luật hoặc chỉ số đẩy điểm lên nhiều nhất. Nếu không có profile văn người hoặc không có file mô hình, checker dùng lại công thức cũ.

Các trọng số lớn nhất: độ biến thiên số câu mỗi đoạn, dấu ba chấm, độ lệch chuẩn độ dài câu, độ biến thiên độ dài đoạn (thấp là giống AI); tỉ lệ câu ngắn, dấu hai chấm, chữ đậm, tiêu đề, từ nối mở vế (cao là giống AI); và các luật `in-dam-trong-cau`, `thu-tu-liet-ke`, `nam-o-cho`, `gan-nhu`, `noi-that-gia`.

## Bộ chấm tách được đến đâu

Dữ liệu chia đôi theo băm tên file. Profile văn người, luật mới và mô hình đều chỉ rút từ phần train; số dưới đây là trên **phần test** (693 bài người). Văn người và văn Claude của bản 0.1 luôn nằm ở train, vì luật cũ đã rút ra từ chúng. AUC là xác suất một bài AI bất kỳ có điểm cao hơn một bài người bất kỳ (0,5 là đoán mò).

| Tập test | Bài | Bản 0.1 | Luật mới, công thức cũ | Bản 0.2 |
|---|---|---|---|---|
| Claude kiểu A | 42 | 0,850 | 0,855 | **0,940** |
| Claude kiểu B | 61 | 0,588 | 0,846 | **0,963** |
| Claude kiểu C | 56 | 0,580 | 0,839 | **0,877** |
| ChatGPT (3.5) | 222 | 0,767 | 0,731 | **0,950** |
| GPT-4 / 3.5 (vi-alpaca) | 233 | 0,813 | 0,843 | **0,951** |
| Tin LLM viết lại, so với văn người | 192 | 0,573 | 0,523 | **0,932** |
| Tin LLM viết lại, so với tin người 2024 | 192 / 197 | 0,603 | 0,610 | **0,834** |

Đọc bảng:

- **Bản 0.1 yếu hơn nhiều so với con số nó báo** (0,999 và 0,76). Trên dữ liệu mới, đa dạng hơn, nó chỉ đạt 0,58 với văn Claude cố viết như người. Con số cũ đo trên chính dữ liệu đã dùng để viết luật.
- **Luật mới** đưa kiểu B và C lên khoảng 0,84. **Cách chấm mới** đưa mọi tập lên 0,88 đến 0,96.
- Cho mô hình học chỉ với 31 luật cũ thì kiểu C còn 0,828, kiểu B 0,946: luật mới góp phần lớn ở văn cố viết như người.
- Hàng "so với tin người 2024" là phép thử sạch nhất cho tin viết lại, vì hai bên cùng thời điểm, cùng loại tin báo. Khoảng cách 0,93 xuống 0,83 cho thấy một phần điểm cao ở hàng trên đến từ chênh lệch thời điểm (2024 so với trước 2022), không chỉ từ giọng văn.
- Hệ số phạt L2 đặt trước là 0,01. Thử 0,003 và 0,03 thì AUC kiểu C dao động 0,870–0,881, các tập khác lệch không quá 0,02.

Theo thể loại, kiểu C khó nhất ở `news_report` (0,78) và `academic` (0,82), dễ nhất ở `news_opinion` (0,98). Mỗi ô chỉ có 6 đến 11 bài, nên xem là hướng chứ không chắc.

Ở ngưỡng 50 điểm: 10% bài người bị chấm là giống AI; bắt được 86–89% bài Claude A, B, ChatGPT, GPT-4, 81% tin viết lại, nhưng chỉ 52% Claude kiểu C. Ở ngưỡng 70: 3% bài người, và còn 38% kiểu C. Điểm là tín hiệu để sửa văn, không đủ để kết luận một bài cụ thể do máy viết.

## Hạn chế

- Văn Claude kiểu C chỉ có 108 bài, thiếu thể loại `tech_security`. Chưa có văn Gemini và các mô hình tiếng Việt.
- Văn ChatGPT/GPT-4 là câu trả lời cho lời nhắc đa dạng (công thức, giải thích, danh sách…), không cùng chủ đề với văn người như Claude, nên một phần chênh lệch là do loại văn bản.
- Thể loại `academic` chỉ có 112 bài; bài khoa học trong FineWeb-2 ít và lẫn nhiều văn hành chính.
- Mô hình học từ các mô hình AI và cách dặn có trong mẫu. Một kiểu dặn mới có thể né được; cần thêm dữ liệu khi có.
- Một số đặc trưng có trọng số (dấu ba chấm, ngoặc đơn, chấm than) dễ bị thêm vào cho có. Gợi ý sửa nên đọc như lời khuyên về nhịp văn, không phải mẹo né bộ chấm.

## Chạy lại

Từ thư mục repo, với dữ liệu ở `../data` (bố cục trong `scripts/make_manifest.py`):

```bash
python scripts/make_manifest.py ../data > /tmp/manifest.json
python scripts/train_model.py /tmp/manifest.json --report          # train, rồi đo trên test
python scripts/train_model.py /tmp/manifest.json --all \
    --out vnstyle/data/model.json --profile-out vnstyle/data/profiles/human_profile.json
python scripts/eval_rules.py --set nguoi=../data/human_v2 --set claude=../data/ai_v2/claude
```

## So với bản 0.1

| | Bản 0.1 | Bản 0.2 |
|---|---|---|
| Văn người | 150 bài, 5 thể loại | 1.520 bài, 7 thể loại |
| Văn AI | 200 bài Claude, 2 kiểu lời nhắc | 1.610 bài: Claude 3 kiểu, ChatGPT, GPT-4, tin viết lại |
| Luật | 31 | 44 |
| Cách chấm | Công thức tay | Hồi quy logistic, có `top_signals` |
| Đánh giá | Kiểm định chéo trên dữ liệu đã dùng để viết luật | Tập test giữ riêng, theo từng nguồn và kiểu lời nhắc |

## Bản 0.3

Bản 0.3 thêm gợi ý viết lại, giọng riêng và ba thể loại chưa có dữ liệu (`tech_report`, `course_project`, `student_essay`, xem [`the-loai-moi.md`](the-loai-moi.md)). Mô hình và profile không đổi; 44 luật cũ không đổi, có thêm 3 luật chỉ chạy khi ghi rõ một trong ba thể loại mới. Với 7 thể loại cũ và khi không ghi thể loại, điểm giống hệt bản 0.2; `tests/test_baseline.py` kiểm tra điều này trên 455 cặp văn bản và thể loại. Số liệu trong báo cáo này vẫn đúng.
