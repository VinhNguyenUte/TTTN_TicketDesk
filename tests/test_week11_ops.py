import pytest

pytestmark = pytest.mark.django_db


def test_healthz_endpoint(client):
    """Kiểm tra endpoint /healthz/ trả về 200 OK và kết nối DB thành công."""
    resp = client.get("/healthz/")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
