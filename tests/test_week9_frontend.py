import pytest

from apps.accounts.models import User
from apps.tickets.models import Ticket
from apps.tickets.tests.factories import (
    CategoryFactory,
    PriorityFactory,
    TicketFactory,
    UserFactory,
)

pytestmark = pytest.mark.django_db


class TestWeek9HTMXAndTemplates:
    def test_htmx_search_returns_table_partial(self, client):
        """Thứ 5: HTMX tìm kiếm trả về partial _table.html thay vì full page."""
        manager = UserFactory(role=User.Role.MANAGER)
        cat = CategoryFactory(name="Mạng / VPN")
        prio = PriorityFactory(name="Cao", level_weight=3)
        TicketFactory(title="Lỗi VPN phòng kế toán", category=cat, priority=prio)
        TicketFactory(title="Hỏng chuột máy tính", category=cat, priority=prio)

        client.force_login(manager)
        resp = client.get("/tickets/?q=VPN", HTTP_HX_REQUEST="true")

        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert "Lỗi VPN phòng kế toán" in html
        assert "Hỏng chuột máy tính" not in html
        assert "<html" not in html  # chỉ trả về partial bảng

    def test_htmx_status_update_without_reload(self, client):
        """Thứ 5: Đổi trạng thái qua HTMX không tải lại trang."""
        manager = UserFactory(role=User.Role.MANAGER)
        ticket = TicketFactory(status=Ticket.Status.NEW)

        client.force_login(manager)
        resp = client.post(
            f"/tickets/{ticket.pk}/status/",
            {"status": Ticket.Status.IN_PROGRESS},
            HTTP_HX_REQUEST="true",
        )

        assert resp.status_code == 200
        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.IN_PROGRESS
        assert "Đã cập nhật trạng thái" in resp.content.decode("utf-8")

    def test_htmx_assign_ticket_without_reload(self, client):
        """Thứ 5: Phân công người xử lý qua HTMX."""
        manager = UserFactory(role=User.Role.MANAGER)
        agent = UserFactory(role=User.Role.AGENT, username="lebinh")
        ticket = TicketFactory(status=Ticket.Status.NEW)

        client.force_login(manager)
        resp = client.post(
            f"/tickets/{ticket.pk}/assign/",
            {"assigned_to": agent.pk},
            HTTP_HX_REQUEST="true",
        )

        assert resp.status_code == 200
        ticket.refresh_from_db()
        assert ticket.assigned_to == agent
        assert ticket.status == Ticket.Status.IN_PROGRESS

    def test_manager_sees_admin_sections_on_dashboard(self, client):
        """Thứ 6: Quản lý thấy nút Xuất Excel và bảng Tài khoản & phân quyền."""
        manager = UserFactory(role=User.Role.MANAGER)
        client.force_login(manager)

        resp = client.get("/tickets/stats/")
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert "Xuất Excel" in html
        assert "Tài khoản và phân quyền" in html
        assert "Làm mới số liệu (Fetch API)" in html
