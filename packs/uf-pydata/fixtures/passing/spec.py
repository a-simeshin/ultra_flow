from example import normalize


def test_normalize():
    assert normalize(" NORTH ") == "north"
