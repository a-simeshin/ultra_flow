import pytest
from example import item


def test_item():
    assert item(7) == {"id": 7}


def test_client():
    fastapi = pytest.importorskip("fastapi")
    pytest.importorskip("httpx2")
    from fastapi.testclient import TestClient

    app = fastapi.FastAPI()
    app.get("/items/{item_id}")(item)
    with TestClient(app) as client:
        assert client.get("/items/7").json() == {"id": 7}
