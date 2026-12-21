"""Genre registry: the 7 measured genres and the student / technical genres added in v0.3.

The measured genres have a human profile in ``vnstyle/data/profiles/human_profile.json``
(1,520 documents, see docs/bao-cao-so-sanh.md). The three new genres do not:
the repo has no data for them. For those genres:

* Rules that flag normal conventions of the genre are switched off
  (``excluded_rules``): section headings, "Kết luận", "Thứ nhất,", "Tóm lại,",
  formal words such as "nâng cao", "lưu ý".
* Metrics whose human range comes from web prose, not reports, are left out
  (``ignored_metrics``): their z-score is set to 0 in the model and they are
  not flagged. Reports have headings, lists and colons; they have little
  colloquial speech and few ellipses.
* A few genre-only rules (``"strict_genre": true`` in rules.json) apply only
  when the genre is given explicitly.

These choices are NOT measured. Build a profile from real texts of the genre
(``vnstyle build-profile`` then ``vnstyle merge-profile``, see
docs/the-loai-moi.md) to replace the overall human numbers the checker falls
back on.

Scores for the 7 measured genres and for ``genre=None`` are unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["Genre", "GENRES", "MEASURED_GENRES", "NEW_GENRES", "get_genre", "excluded_rules", "ignored_metrics"]


@dataclass(frozen=True)
class Genre:
    id: str
    label_vi: str
    measured: bool
    description_vi: str = ""
    excluded_rules: frozenset[str] = field(default_factory=frozenset)
    ignored_metrics: frozenset[str] = field(default_factory=frozenset)
    guidance: tuple[str, ...] = ()


_MEASURED = (
    ("news_report", "tin tức, phóng sự"),
    ("news_opinion", "bình luận báo chí"),
    ("blog_essay", "blog, tản văn, tâm sự"),
    ("tech_security", "công nghệ, bảo mật"),
    ("review_qa", "đánh giá, hỏi đáp tư vấn"),
    ("forum_qa", "diễn đàn"),
    ("academic", "tạp chí, bài khoa học"),
)

_STRUCTURE_RULES = frozenset({
    "markdown-heading", "heading-ket-luan", "thu-tu-liet-ke", "dem-y", "danh-sach-dan-nhap",
    "tu-hanh-chinh", "tom-lai-ket-luan",
})
_STRUCTURE_METRICS = frozenset({
    "heading_lines", "bullet_line_share", "colon_per_1k", "colloquial_per_1k", "ellipsis_per_1k",
    "first_person_per_1k",
})

_COMMON_GUIDANCE = (
    "Chia mục là bình thường ở thể loại này; cái lộ giọng máy là nội dung chung chung trong từng mục.",
    "Mở bài bằng vấn đề cụ thể và phạm vi (đối tượng, thời gian, số liệu), không mở bằng 'Trong thời đại công nghệ 4.0'.",
    "Mỗi nhận định đi kèm số liệu, nguồn, hình, bảng hoặc kết quả đo; bỏ câu chỉ khen chung ('vô cùng quan trọng', 'đóng vai trò then chốt').",
    "Câu dài ngắn khác nhau; đừng để đoạn nào cũng ba câu, câu nào cũng 20 chữ.",
    "Hạn chế in đậm trong câu và nhãn đậm đầu dòng ('**Ưu điểm:**'); dùng tiêu đề mục hoặc bảng.",
    "Kết luận nêu điều làm được, điều chưa làm được và việc tiếp theo, không chép lại phần mở bài.",
)

_NEW = (
    Genre(
        "tech_report", "báo cáo kỹ thuật", False,
        "Báo cáo thực tập, báo cáo kỹ thuật, tài liệu thiết kế, báo cáo sự cố.",
        _STRUCTURE_RULES, _STRUCTURE_METRICS,
        _COMMON_GUIDANCE + (
            "Ghi rõ môi trường, phiên bản, cấu hình, lệnh đã chạy và kết quả, để người khác làm lại được.",
            "Nói cả chỗ chưa chạy được và vì sao; báo cáo chỉ toàn thành công nghe như viết hộ.",
        ),
    ),
    Genre(
        "course_project", "bài tập lớn", False,
        "Báo cáo bài tập lớn, đồ án môn học, báo cáo nhóm.",
        _STRUCTURE_RULES, _STRUCTURE_METRICS,
        _COMMON_GUIDANCE + (
            "Kể việc nhóm đã làm: ai làm phần nào, chọn cách nào, bỏ cách nào và vì sao.",
            "Đưa số đo thật (thời gian chạy, độ chính xác, số mẫu) thay cho 'hiệu quả cao', 'tối ưu'.",
        ),
    ),
    Genre(
        "student_essay", "tiểu luận sinh viên", False,
        "Tiểu luận, bài luận môn học, bài thu hoạch.",
        _STRUCTURE_RULES, _STRUCTURE_METRICS,
        _COMMON_GUIDANCE + (
            "Nêu quan điểm của mình và lý do, dẫn tài liệu cụ thể (tác giả, năm, trang), không chỉ tóm tắt sách.",
            "Ví dụ lấy từ thực tế gần mình (trường, địa phương, số liệu năm gần đây) đọc thật hơn ví dụ chung.",
        ),
    ),
)

GENRES: dict[str, Genre] = {
    **{g: Genre(g, lab, True) for g, lab in _MEASURED},
    **{g.id: g for g in _NEW},
}
MEASURED_GENRES: tuple[str, ...] = tuple(g for g, _ in _MEASURED)
NEW_GENRES: tuple[str, ...] = tuple(g.id for g in _NEW)


def get_genre(genre: str | None) -> Genre | None:
    """The registered genre, or None for no/unknown genre."""
    return GENRES.get(genre or "")


def excluded_rules(genre: str | None) -> frozenset[str]:
    g = get_genre(genre)
    return g.excluded_rules if g else frozenset()


def ignored_metrics(genre: str | None) -> frozenset[str]:
    g = get_genre(genre)
    return g.ignored_metrics if g else frozenset()
