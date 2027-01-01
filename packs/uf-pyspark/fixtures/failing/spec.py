from example import partition_key


def test_partition_key():
    assert partition_key("2026-01-02T03:04:05Z") == "2026-01-02"
