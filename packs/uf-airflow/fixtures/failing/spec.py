from schedule_config import SCHEDULE


def test_orders_schedule():
    assert SCHEDULE == "@daily"
