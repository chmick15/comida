from fastapi.testclient import TestClient

from app.factory import create_app


def test_lan_authentication_and_csrf(data_dir):
    app = create_app(data_dir, start_scheduler=False)
    with TestClient(app) as local:
        response = local.put("/api/meta/lan", json={"enabled": True, "pin": "1234"})
        assert response.status_code == 200, response.text
    with TestClient(app, client=("192.168.1.50", 50000)) as remote:
        assert remote.get("/api/bootstrap").status_code == 401
        assert remote.get("/").status_code == 200
        login = remote.post("/api/auth/login", json={"pin": "1234"})
        assert login.status_code == 200, login.text
        csrf = login.json()["csrf_token"]
        assert remote.get("/api/bootstrap").status_code == 200
        assert remote.put("/api/profile", json={}).status_code == 403
        response = remote.put("/api/profile", json={}, headers={"X-CSRF-Token": csrf})
        assert response.status_code == 200, response.text
