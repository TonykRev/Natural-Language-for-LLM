"""Shared sample texts (tự viết cho test, không phải dữ liệu thật)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HUMAN_TEXT = """Hôm qua mình đi xe buýt số 32 lên Cầu Giấy. Đông kinh khủng.

Xe đến muộn gần hai mươi phút, cả bến đứng chờ mà chẳng ai nói gì. Mình đứng cạnh một bác bán rau, bác kể con gái mới thi đỗ, học ở tận Sài Gòn, mỗi tháng gửi tiền vào hơn ba triệu. Nghe mà thương.

Lên xe thì hết chỗ ngồi. Thôi kệ.

Đến trường đã gần tám giờ, lớp vào được một lúc rồi. Thầy nhìn mình một cái, không nói gì, nhưng mình biết thế là bị ghi tên đấy. Mai chắc phải dậy sớm hơn, hoặc đi xe máy của anh trai, mà anh ấy thì chẳng mấy khi cho mượn.
"""

AI_TEXT = """## Giới thiệu

Trong bối cảnh hiện nay, giao thông công cộng đóng vai trò vô cùng quan trọng trong cuộc sống của người dân đô thị. Hãy cùng tìm hiểu những lợi ích nổi bật của xe buýt.

Ngoài ra, xe buýt không chỉ giúp tiết kiệm chi phí mà còn góp phần nâng cao chất lượng môi trường. Điều này cho thấy tầm quan trọng của việc phát triển hệ thống giao thông một cách bền vững.

Bên cạnh đó, mạng lưới tuyến xe ngày càng đa dạng và phong phú, đáp ứng nhu cầu đi lại, học tập và làm việc của người dân. Không thể phủ nhận rằng xe buýt là chìa khóa để giảm ùn tắc.

- **Tiết kiệm chi phí:** Giá vé thấp, phù hợp với nhiều đối tượng.
- **Thân thiện với môi trường:** Giảm khí thải, tiếng ồn và bụi mịn.
- **An toàn:** Tài xế được đào tạo bài bản.

Tóm lại, xe buýt là phương tiện vô cùng cần thiết — một lựa chọn thông minh cho mọi người.
"""


@pytest.fixture
def human_text() -> str:
    return HUMAN_TEXT


@pytest.fixture
def ai_text() -> str:
    return AI_TEXT


@pytest.fixture(autouse=True)
def _isolate_home(tmp_path, monkeypatch):
    """Keep voice profiles and the default human profile out of the real home/package."""
    monkeypatch.setenv("VNSTYLE_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("VNSTYLE_HUMAN_PROFILE", str(tmp_path / "no_human_profile.json"))
