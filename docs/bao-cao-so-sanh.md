# Văn người và văn AI tiếng Việt khác nhau ở đâu

Báo cáo đo lần đầu, tháng 12/2026. Mẫu còn nhỏ, nên các con số dưới đây là hướng đi, chưa phải kết luận chắc.

## Dữ liệu

- **Văn người:** 150 bài, khoảng 64 nghìn âm tiết, 30 bài cho mỗi thể loại: bình luận báo chí (`news_opinion`), blog và tản văn (`blog_essay`), blog kỹ thuật và bảo mật (`tech_security`), bài tạp chí khoa học (`academic`), hỏi đáp diễn đàn (`forum_qa`). Tất cả lấy từ các bản thu Common Crawl trước 30/11/2022, tức trước khi ChatGPT ra mắt. Nguồn và cách thu ghi ở `data/README.md` (ngoài repo).
- **Văn AI, kiểu A (mặc định):** 150 bài cùng chủ đề và thể loại với văn người, mỗi bài một lời nhắc ngắn kiểu "viết một bài blog về…".
- **Văn AI, kiểu B ("viết như người"):** 50 bài, 10 bài mỗi thể loại, lời nhắc thêm "viết tự nhiên như người thật, văn xuôi, không gạch đầu dòng".
- Toàn bộ văn AI do Claude viết. Chưa có văn ChatGPT hay Gemini, nên một số dấu hiệu quen của các mô hình đó (như gạch ngang dài "—", "đóng vai trò quan trọng") gần như không xuất hiện trong mẫu.
- "Từ" ở mọi chỉ số là âm tiết. Hiệu số dùng Cohen's d (AI trừ người, chia độ lệch chuẩn gộp); |d| ≥ 0,8 là khác biệt lớn.

## Chỉ số khác nhau nhiều nhất

| Chỉ số | Người | AI A | d (A) | AI B | d (B) |
|---|---|---|---|---|---|
| Số dòng tiêu đề mục | 0 | 4,56 | +2,04 | 0 | 0 |
| Chữ đậm /1000 âm tiết | 0 | 13,1 | +1,38 | 0 | 0 |
| Độ lệch chuẩn độ dài câu | 15,3 | 8,9 | −1,09 | 9,9 | −0,83 |
| Độ biến thiên độ dài câu (CV) | 0,61 | 0,49 | −0,74 | 0,43 | −1,15 |
| Độ biến thiên độ dài đoạn | 0,73 | 0,64 | −0,24 | 0,28 | −1,19 |
| Độ biến thiên số câu mỗi đoạn | 0,57 | 0,45 | −0,52 | 0,29 | −1,05 |
| Từ nối mở vế /1000 | 7,7 | 8,4 | +0,12 | 14,0 | +1,09 |
| Độ đa dạng từ (MATTR-100) | 0,75 | 0,80 | +0,93 | 0,80 | +1,03 |
| Câu dài (p90 độ dài, âm tiết) | 43,1 | 29,9 | −0,98 | 34,3 | −0,63 |
| Tỉ lệ dòng gạch đầu dòng | 0,06 | 0,27 | +0,93 | 0 | −0,49 |
| Tỉ lệ âm tiết có chữ số | 0,014 | 0,006 | −0,65 | 0,001 | −0,98 |
| Ngoặc đơn /1000 | 4,8 | 5,6 | +0,07 | 0,2 | −0,89 |
| Dấu ba chấm /1000 | 2,5 | 0,4 | −0,74 | 0 | −0,81 |
| Tỉ lệ câu dài (>35 âm tiết) | 0,23 | 0,09 | −0,77 | 0,14 | −0,47 |
| Tỉ lệ câu ngắn (<8 âm tiết) | 0,12 | 0,14 | +0,15 | 0,05 | −0,73 |
| Ngôi thứ nhất /1000 | 17,2 | 15,2 | −0,11 | 29,1 | +0,72 |
| Tiểu từ khẩu ngữ /1000 | 22,1 | 14,2 | −0,70 | 23,1 | +0,08 |
| Dấu hai chấm /1000 | 4,3 | 10,2 | +0,67 | 2,1 | −0,42 |
| Dấu hỏi mỗi câu | 0,077 | 0,064 | −0,11 | 0,020 | −0,56 |
| Liệt kê ba vế /1000 | 2,6 | 4,2 | +0,43 | 2,0 | −0,20 |

## Đọc kết quả

**AI mặc định (A) lộ ở hình thức.** Văn người trong mẫu không có tiêu đề mục, không in đậm, rất ít gạch đầu dòng. Văn AI kiểu A chia mục, in đậm, liệt kê, dùng nhiều dấu hai chấm. Câu của AI ngắn và đều hơn: người viết hay để một câu 50 âm tiết cạnh một câu 6 âm tiết, AI thì giữ câu quanh 20 âm tiết. Người viết dùng nhiều khẩu ngữ hơn ("thì", "thôi", "cái", "này", "vậy", "rồi", "nhé"), nhiều con số hơn, nhiều dấu ba chấm và dấu chấm than hơn.

**Khi được dặn "viết như người" (B), hình thức hết lộ nhưng nhịp văn lộ rõ hơn.** Bài kiểu B bỏ hết tiêu đề và gạch đầu dòng, nhưng:

- Các đoạn dài gần bằng nhau (độ biến thiên độ dài đoạn 0,28, người 0,73). Đây là khác biệt lớn nhất của kiểu B.
- Câu vẫn đều, và gần như không có câu cụt ngắn.
- Từ nối đầu vế ("nhưng", "và", "rồi", "còn") dày gấp đôi người.
- Xưng "tôi" gấp rưỡi người, kể chuyện bản thân nhiều hơn.
- Gần như không có ngoặc đơn, con số, dấu ba chấm, dấu chấm than, câu hỏi.
- Dùng từ "lại", "chuyện", "ngồi", "ấy", "tôi nghĩ", "những gì", "điều", "người đọc" nhiều bất thường. Đây là kiểu "giả giọng đời thường" đặc trưng.

**Ở cả hai kiểu, AI dùng từ đa dạng hơn người** (MATTR cao hơn). Người viết lặp từ khóa và đại từ chỉ trỏ tự nhiên; AI né lặp bằng từ đồng nghĩa.

## Cụm từ AI dùng nhiều hơn hẳn

Tần suất mỗi 1000 âm tiết, theo thứ tự người / AI A / AI B:

| Cụm | Người | A | B |
|---|---|---|---|
| Tiêu đề "Kết luận/Lời kết" | 0 | 0,84 | 0 |
| "không phải … mà là" | 0,03 | 0,25 | 0,36 |
| "không chỉ … mà còn" | 0,06 | 0,45 | 0,05 |
| "không chỉ là" | 0,02 | 0,35 | 0,13 |
| Gạch ngang "–" ngắt ý giữa câu | 0,42 | 1,98 | 0,05 |
| Nhóm từ trữ tình (ký ức, hành trình, khoảnh khắc, lặng lẽ, giản dị, bình yên…) | 0,17 | 1,13 | 0,58 |
| Nhóm từ công văn (cân nhắc, bền vững, góp phần, gắn bó, nâng cao, thay vì, lưu ý) | 0,34 | 2,21 | 0,36 |
| "người đọc" | 0,05 | 0,40 | 0,58 |
| "thực sự / thật sự" | 0,25 | 0,66 | 0,76 |
| In đậm trong câu | 0 | 9,97 | 0 |

Cụm hai âm tiết nghiêng về AI (đo bằng weighted log-odds): người đọc, không chỉ, không phải, mà là, còn là, kết hợp, cảm ơn, thay vì, đồng thời, tôi nghĩ, những gì, điều tôi, phát triển bền vững, góp phần, là nơi, gắn với, niềm tin, quen thuộc, kiên nhẫn, nhắc đến, rõ ràng.

Cụm nghiêng về người: thì, thôi, cái, này, vậy, rồi, cứ, lắm, đấy, bây giờ, tại sao, cho nên, bởi vì, giống như, cần phải, thật là, đúng là, ở đây, do đó, như là, các bạn, viết tắt kiểu "ko", "e".

## Các mẫu câu hay gặp ở văn AI

Đọc tay các bài AI thấy thêm mấy khuôn lặp lại:

- Câu đối lập dựng sẵn: "Câu hỏi không phải là X, mà là Y."
- Tiêu đề câu hỏi tự đặt rồi tự trả lời: "Vậy giải pháp là gì?" (đo ra thì văn người cũng dùng ngang mức, nên không đưa thành luật).
- Câu dẫn danh sách: "Một số hướng có thể cân nhắc:" theo sau là các dòng gạch đầu dòng có nhãn in đậm.
- Câu chốt kiểu châm ngôn ở cuối bài: "Hai điều đó không phải lúc nào cũng đi cùng nhau.", "Có lẽ chính … mới là điều quý nhất."
- Thổi phồng: "X không chỉ là …, nó là …"

## Bộ chấm điểm tách được đến đâu

Kiểm định chéo hai phần: dựng profile từ nửa văn người, chấm nửa còn lại, rồi đổi vai (`scripts/eval_checker.py`).

| Tập | Điểm TB | Người TB | AUC điểm tổng | AUC phần luật | AUC phần chỉ số |
|---|---|---|---|---|---|
| AI A | 74,8 | 8,7 | 0,999 | 0,999 | 0,950 |
| AI B | 17,7 | 8,7 | 0,757 | 0,650 | 0,763 |

AUC là xác suất một bài AI bất kỳ có điểm cao hơn một bài người bất kỳ (0,5 là đoán mò). Phần luật được rút ra từ chính các bài này, nên AUC của phần luật trên tập A là lạc quan. Con số đáng tin hơn là tập B: khi AI đã cố viết như người, bộ chấm chỉ tách được ở mức vừa phải, và phần chỉ số (nhịp câu, nhịp đoạn, từ nối) làm việc nhiều hơn phần luật.

## Hạn chế

- Mẫu nhỏ: 150 bài người, 200 bài AI. Một số chỉ số (dấu chấm than, câu hỏi) dao động nhiều theo bài.
- Văn AI chỉ từ một mô hình (Claude). Cần thêm ChatGPT, Gemini và các mô hình tiếng Việt.
- Văn người trong mẫu thể loại `blog_essay` và `forum_qa` lệch về văn nói, còn `academic` lệch về văn hành chính; khi chấm, nên truyền đúng thể loại.
- Một số cụm "nghiêng về người" ở bảng n-gram là từ chủ đề (Việt Nam, xã hội, phát triển) do chủ đề hai bên chưa khớp hoàn toàn; không nên dùng chúng làm luật.

## Chạy lại

```bash
python -m vnstyle.cli compare --human ../data/human --ai ../data/ai --out-dir out/
python scripts/eval_rules.py --set nguoi=../data/human --set ai_mac_dinh="../data/ai:*[0-9].txt" --set ai_tu_nhien="../data/ai:*_b.txt"
python scripts/eval_checker.py --human ../data/human --set ai_mac_dinh="../data/ai:*[0-9].txt" --set ai_tu_nhien="../data/ai:*_b.txt"
```
