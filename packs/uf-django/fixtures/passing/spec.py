import pytest
from example import item


def test_item():
    assert item(7) == {"id": 7}


def test_client(request):
    pytest.importorskip("pytest_django")
    client = request.getfixturevalue("client")
    assert client.get("/items/7").json() == {"id": 7}
