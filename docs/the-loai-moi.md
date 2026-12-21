# Thể loại mới: báo cáo kỹ thuật, bài tập lớn, tiểu luận

Bản 0.3 thêm ba thể loại:

| Tên | Gồm |
|---|---|
| `tech_report` | Báo cáo thực tập, báo cáo kỹ thuật, tài liệu thiết kế, báo cáo sự cố |
| `course_project` | Báo cáo bài tập lớn, đồ án môn học, báo cáo nhóm |
| `student_essay` | Tiểu luận, bài luận môn học, bài thu hoạch |

Repo **chưa có dữ liệu** cho ba thể loại này. Mọi điều chỉnh dưới đây là phán đoán, chưa đo trên văn thật. Muốn chấm chuẩn hơn, hãy tự dựng profile (phần cuối).

## Vì sao cần thể loại riêng

Profile văn người của repo lấy từ báo, blog, diễn đàn. Văn ở đó gần như không chia mục. Vì vậy một báo cáo người thật viết, có tiêu đề mục và danh sách, bị chấm như văn máy.

Thử trên một báo cáo ngắn tự viết (`tests/data/bao_cao_tu_viet.txt`) và một báo cáo giả giọng máy (trong `tests/test_genres.py`):

| Thể loại khi chấm | Báo cáo tự viết | Báo cáo giọng máy |
|---|---|---|
| không ghi | 96 | 100 |
| `academic` | 94 | 100 |
| `tech_report`, `course_project`, `student_essay` | 19 | 99 |

Đây chỉ là hai văn bản. Nó cho thấy hướng, chưa đủ để nói bộ chấm tách đúng bao nhiêu phần trăm.

## Checker làm gì khác với ba thể loại này

**Tắt 7 luật** vì đó là quy ước bình thường của văn báo cáo: `markdown-heading`, `heading-ket-luan`, `thu-tu-liet-ke`, `dem-y`, `danh-sach-dan-nhap`, `tu-hanh-chinh`, `tom-lai-ket-luan`.

**Bỏ qua 6 chỉ số** khi chấm (z-score đặt bằng 0, không báo lệch): số dòng tiêu đề, tỉ lệ gạch đầu dòng, dấu hai chấm, tiểu từ khẩu ngữ, dấu ba chấm, ngôi thứ nhất. Khoảng thường gặp của các chỉ số này lấy từ văn báo, blog, nên không hợp với báo cáo.

**Thêm 3 luật riêng**, chỉ chạy khi ghi rõ thể loại (`strict_genre: true` trong `rules.json`):

- `thoi-dai-4-0`: "Trong thời đại công nghệ 4.0", "cách mạng công nghiệp lần thứ tư".
- `tu-nhung-phan-tich-tren`: "Từ những phân tích trên", "Qua các nội dung đã nêu".
- `ngay-cang-chung-chung`: "ngày càng phát triển", "ngày càng được quan tâm".

Ba luật này có `source: known`, chưa đo tần suất. Chúng không nằm trong mô hình chấm, vì không có dữ liệu để học trọng số. Chúng chỉ góp vào danh sách chỗ cần sửa, vào gợi ý viết lại và vào công thức dự phòng.

**Chỉ dẫn viết riêng** trong `get_style_profile`: chia mục là bình thường; cần số liệu, phiên bản, kết quả đo; kết luận nêu cả việc chưa làm được.

Điểm của 7 thể loại cũ và khi không ghi thể loại vẫn giống hệt bản 0.2.

## Tự dựng profile

Khi chưa có profile, checker so với số liệu chung của 7 thể loại cũ và ghi rõ điều đó trong `summary_vi`. Có văn thật của thể loại thì làm như sau.

**1. Gom văn bản.** Cần ít nhất 30 bài, tốt hơn là trên 100, của nhiều người viết. Chỉ lấy bài viết **trước tháng 12/2022**, vì sau đó nhiều bài đã có máy viết hộ. Nguồn gợi ý: kho luận văn, báo cáo của trường, bài của chính lớp bạn từ các năm trước (xin phép người viết).

**2. Đặt theo thư mục thể loại.** Mỗi bài một file `.txt` UTF-8. Bỏ trang bìa, mục lục, tài liệu tham khảo và phụ lục. Giữ tiêu đề mục ở dạng `## Tên mục` nếu muốn đo cả cách chia mục.

```
du-lieu/
  tech_report/bai01.txt
  tech_report/bai02.txt
  student_essay/bai01.txt
```

Có thể thêm phần đầu `genre: tech_report` rồi dòng `---`; nếu không có, tên thư mục được dùng làm thể loại.

**3. Dựng profile và gộp vào profile của gói.**

```bash
vnstyle build-profile --input du-lieu --out the-loai-moi.json
vnstyle merge-profile the-loai-moi.json --out human_profile_moi.json
```

`merge-profile` chỉ thêm nhóm thể loại mới. Phần số liệu chung giữ nguyên, nên điểm của 7 thể loại cũ không đổi. Thêm `--replace` nếu muốn ghi đè một nhóm đã có.

**4. Dùng profile mới.**

```bash
vnstyle check bai.txt --genre tech_report --profile human_profile_moi.json
export VNSTYLE_HUMAN_PROFILE=$PWD/human_profile_moi.json   # cho MCP server và mọi lệnh
vnstyle genres                                             # kiểm tra: "có"
```

Profile chỉ chứa số liệu, không chứa câu chữ. Nếu muốn đóng góp vào repo, gửi file profile, đừng gửi văn bản gốc.

**5. Huấn luyện lại (tùy chọn).** Nếu có cả văn AI cùng thể loại, có thể học lại mô hình bằng `scripts/train_model.py` (xem README). Khi đó nên bỏ bớt các chỉ số bị bỏ qua ở `vnstyle/genres.py` nếu profile riêng đã đo đúng chúng, rồi đo lại AUC và ghi vào `docs/bao-cao-so-sanh.md`.

## Thêm một thể loại khác

Thêm một mục `Genre(...)` vào `_NEW` trong `vnstyle/genres.py`: tên, nhãn tiếng Việt, luật cần tắt, chỉ số cần bỏ qua, chỉ dẫn viết. Luật riêng thì thêm vào `rules.json` với `genres` là danh sách thể loại và `strict_genre: true`, kèm cách sửa trong `vnstyle/rewrite.py`. Test sẽ báo nếu thiếu.
