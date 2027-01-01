import pytest
from example import item


def test_item():
    assert item(7) == {"id": 7}


def test_client():
    flask = pytest.importorskip("flask")
    app = flask.Flask(__name__)
    app.get("/items/<int:item_id>")(item)
    with app.test_client() as client:
        assert client.get("/items/7").json == {"id": 7}
