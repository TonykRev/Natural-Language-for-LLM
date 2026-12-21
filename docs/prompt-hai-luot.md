# Prompt mẫu: viết hai lượt

Quy trình: LLM viết nháp, chạy checker, rồi tự sửa theo kết quả. Có hai cách dùng.

## Cách 1: qua MCP

Client MCP (Claude Desktop, Cursor, Gemini CLI…) đã cắm `vnstyle` thì gọi prompt có sẵn:

- `viet_hai_luot(topic, genre, voice)`: viết bài mới. Lượt 1 viết nháp theo `get_style_profile`. Lượt 2 gọi `rewrite_hints`, sửa từng chỗ, rồi `check_text` lại. Tối đa hai vòng sửa.
- `sua_ban_nhap(text, genre, voice)`: đã có bản nháp, chỉ cần lượt 2. Prompt kèm sẵn danh sách chỗ cần sửa.

Nếu client không hỗ trợ prompt MCP, dán đoạn dưới đây vào lời nhắc hệ thống:

```
Khi viết tiếng Việt, làm hai lượt.
Lượt 1: gọi get_style_profile(genre=...) rồi viết nháp. Vào thẳng ý, câu dài ngắn xen kẽ,
đoạn dài ngắn khác nhau, có chi tiết cụ thể, không tiêu đề mục, không gạch đầu dòng, không in đậm.
Lượt 2: gọi rewrite_hints(text=<bản nháp>, genre=...). Với từng chỗ trong hints, mức nặng trước:
- confidence "auto": nhận câu trong suggestion (chuỗi rỗng là bỏ câu).
- confidence "draft": dùng suggestion nếu giữ đúng nghĩa, nếu không thì viết lại theo fix.
- confidence "manual": viết lại theo fix và example_good. Không bịa số liệu.
- in_voice = true: thói quen của người viết, giữ nguyên.
Gọi check_text cho bản đã sửa. Điểm còn trên 30 thì sửa thêm một vòng, rồi dừng.
Chỉ trả về bài cuối.
```

## Cách 2: không có MCP

Dùng CLI để tạo lời nhắc cho lượt 2, rồi dán vào bất kỳ LLM nào:

```bash
vnstyle rewrite nhap.txt --genre blog_essay --prompt > luot2.txt
```

`luot2.txt` gồm cách sửa, từng chỗ bị bắt kèm câu gợi ý, và bản nháp. Lượt 1 thì tự viết lời nhắc, ví dụ:

```
Viết một bài blog tiếng Việt khoảng 600 chữ về <chủ đề>.
Vào thẳng ý. Câu dài ngắn xen kẽ, có câu chỉ vài chữ.
Đoạn dài ngắn khác nhau. Dùng chi tiết, con số cụ thể, gõ số bằng chữ số.
Không tiêu đề mục, không gạch đầu dòng, không in đậm.
Không mở đoạn bằng "Ngoài ra", "Bên cạnh đó". Không kết bằng "Tóm lại".
```

Muốn sửa máy móc trước rồi mới đưa LLM: `vnstyle rewrite nhap.txt --apply > nhap2.txt`. Thêm `--auto-only` để chỉ áp các chỗ chắc chắn giữ nghĩa.

## Đọc kết quả `rewrite_hints`

| Trường | Nghĩa |
|---|---|
| `sentence` | Câu (hoặc dòng) chứa chỗ bị bắt |
| `suggestion` | Câu gợi ý. `""` là bỏ câu. `null` là phải tự viết |
| `confidence` | `auto`: sửa máy móc, giữ nghĩa. `draft`: đổi cấu trúc, đọc lại nghĩa. `manual`: không có gợi ý |
| `fix`, `example_good` | Chỉ dẫn và ví dụ của luật |
| `in_voice` | Chỉ có khi dùng `voice`: bài mẫu của bạn cũng hay dùng cụm này |

Gợi ý được sinh bằng luật, không dùng LLM. Trong 47 luật (44 luật chung và 3 luật cho báo cáo, tiểu luận), 34 luật có cách sửa tự động (một số chỉ cho vài cách viết), 13 luật cần tự viết vì phải thêm chi tiết mà bài chưa có (ví dụ `co-khi-co-luc`: "kể một lần cụ thể").

Đừng sửa chỉ để hạ điểm. Thêm dấu ba chấm, ngoặc đơn hay khẩu ngữ cho có thì văn không hay hơn.
