from pathlib import Path
import time

from app.factory import create_app
from fastapi.testclient import TestClient


def test_backup_restore_and_corruption(client, data_dir):
    profile = {"first_name": "Avant", "birth_date": None, "sex": None, "height_cm": None, "weight_kg": None}
    assert client.put("/api/profile", json=profile).status_code == 200
    created = client.post("/api/backups")
    assert created.status_code == 201, created.text
    backup = created.json()
    assert backup["status"] == "verified"
    assert client.get(f"/api/backups/{backup['filename']}/verify").status_code == 200

    client.put("/api/profile", json={**profile, "first_name": "Après"})
    restored = client.post(f"/api/backups/{backup['filename']}/restore")
    assert restored.status_code == 200, restored.text
    assert client.get("/api/profile").json()["first_name"] == "Avant"

    backup_path = Path(data_dir) / "backups" / backup["filename"]
    backup_path.write_bytes(b"corrompu")
    assert client.get(f"/api/backups/{backup['filename']}/verify").status_code == 422
    assert client.post(f"/api/backups/{backup['filename']}/restore").status_code == 422
    assert client.get("/api/profile").json()["first_name"] == "Avant"


def test_scheduler_starts_and_creates_initial_backup(data_dir):
    app = create_app(data_dir, start_scheduler=True)
    try:
        assert app.state.backup_thread.is_alive()
        for _ in range(20):
            if app.state.backup_manager.list():
                break
            time.sleep(0.05)
        assert app.state.backup_manager.list()
    finally:
        app.state.backup_thread.stop()


def test_persistence_without_duplicate_seed(data_dir):
    with TestClient(create_app(data_dir, start_scheduler=False)) as first:
        first.put("/api/profile", json={"first_name": "Persistant"})
    with TestClient(create_app(data_dir, start_scheduler=False)) as second:
        assert second.get("/api/profile").json()["first_name"] == "Persistant"
        assert len(second.get("/api/exercises").json()) == 24
