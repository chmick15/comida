import pytest
from fastapi.testclient import TestClient

from app.factory import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path, start_scheduler=False)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def data_dir(tmp_path):
    return tmp_path
