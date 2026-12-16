from vnstyle.io import parse_doc, read_dir
from vnstyle.text import (
    find_bold,
    is_bullet_line,
    is_heading_line,
    normalize,
    split_paragraphs,
    split_sentences,
    tokenize,
)


def test_normalize_nfc():
    decomposed = "Việt"  # NFD form of "Việt"
    assert normalize(decomposed) == "Việt"
    assert normalize("a\r\nb") == "a\nb"


def test_paragraphs_blank_and_single_newline():
    text = "Đoạn một.\n\nĐoạn hai.\nĐoạn ba.\n# Tiêu đề\n"
    assert split_paragraphs(text) == ["Đoạn một.", "Đoạn hai.", "Đoạn ba."]
    assert len(split_paragraphs(text, include_headings=True)) == 4


def test_sentences_basic():
    s = split_sentences("Trời mưa. Tôi ở nhà! Bạn thì sao? Thôi được… Mai tính.")
    assert s == ["Trời mưa.", "Tôi ở nhà!", "Bạn thì sao?", "Thôi được…", "Mai tính."]


def test_sentences_abbreviations():
    s = split_sentences("PGS. TS. Nguyễn Văn A làm việc ở TP. Hồ Chí Minh. Ông ấy giỏi.")
    assert len(s) == 2
    s = split_sentences("ThS. Lê B và BS. Trần C đã đến. Họ ngồi xuống.")
    assert len(s) == 2
    s = split_sentences("Anh ấy là Th.S kinh tế ở TP.HCM. Chị ấy cũng vậy.")
    assert len(s) == 2


def test_sentences_numbers_and_ellipsis():
    s = split_sentences("Giá là 1.000 đồng, lãi 3,5%. Rẻ thật.")
    assert s == ["Giá là 1.000 đồng, lãi 3,5%.", "Rẻ thật."]
    s = split_sentences("Mua táo, cam, v.v. rồi về. Xong.")
    assert len(s) == 2
    s = split_sentences("Mua táo, cam, v.v. Sau đó về nhà.")
    assert len(s) == 2
    s = split_sentences("Chờ mãi... rồi cũng đến. Vui.")
    assert s == ["Chờ mãi... rồi cũng đến.", "Vui."]
    s = split_sentences("Chờ mãi... Cuối cùng cũng đến.")
    assert len(s) == 2


def test_sentences_markdown_lines():
    s = split_sentences("# Tiêu đề\n- **Một:** câu thứ nhất\n- Câu thứ hai")
    assert s == ["Một: câu thứ nhất", "Câu thứ hai"]


def test_tokenize():
    assert tokenize("Xin chào, Việt Nam! (năm 2024) 1.000đ COVID-19.") == [
        "xin", "chào", "việt", "nam", "năm", "2024", "1.000đ", "covid-19",
    ]


def test_markdown_detection():
    assert is_bullet_line("- mục")
    assert is_bullet_line("• mục")
    assert is_bullet_line("2. mục")
    assert not is_bullet_line("2.5 triệu")
    assert is_heading_line("## Tiêu đề")
    assert not is_heading_line("#hashtag")
    assert find_bold("a **b** c **d e**") == ["b", "d e"]


def test_parse_doc_and_read_dir(tmp_path):
    d = parse_doc("genre: blog_essay\nsource: x\n---\nVăn bản.\n")
    assert d.meta == {"genre": "blog_essay", "source": "x"} and d.text == "Văn bản."
    plain = parse_doc("Không có header.\nDòng hai.")
    assert plain.meta == {} and plain.text.startswith("Không")
    (tmp_path / "academic").mkdir()
    (tmp_path / "academic" / "a.txt").write_text("id: a1\n---\nMột hai ba.", encoding="utf-8")
    (tmp_path / "academic" / "_skip.txt").write_text("bỏ qua", encoding="utf-8")
    (tmp_path / "b.txt").write_text("genre: forum_qa\n---\nBốn năm.", encoding="utf-8")
    docs = read_dir(tmp_path)
    assert [d.id for d in docs] == ["a1", "b"]
    assert docs[0].meta["genre"] == "academic"
    assert docs[1].meta["genre"] == "forum_qa"
