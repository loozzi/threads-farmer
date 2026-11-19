from datetime import datetime, time, timezone

from src.persona_agent.timeutil import (
    as_utc, in_active_hours, local_day_bounds, local_now, seconds_until_active,
)


def _t(h, m=0):
    return datetime(2026, 11, 19, h, m)


def test_in_active_hours_normal():
    f, t = time(7), time(23)
    assert not in_active_hours(_t(6, 59), f, t)
    assert in_active_hours(_t(7), f, t)
    assert in_active_hours(_t(22, 59), f, t)
    assert not in_active_hours(_t(23), f, t)


def test_in_active_hours_overnight():
    f, t = time(20), time(2)
    assert in_active_hours(_t(23, 30), f, t)
    assert in_active_hours(_t(1), f, t)
    assert not in_active_hours(_t(3), f, t)
    assert not in_active_hours(_t(19, 59), f, t)


def test_seconds_until_active_overnight():
    assert seconds_until_active(_t(3), time(20), time(2)) == 17 * 3600


def test_seconds_until_active_after_close():
    assert seconds_until_active(_t(23, 30), time(7), time(23)) == 7.5 * 3600


def test_seconds_until_active_when_awake_is_zero():
    assert seconds_until_active(_t(10), time(7), time(23)) == 0


def test_local_day_bounds_vn():
    now = datetime(2026, 11, 19, 16, 30, tzinfo=timezone.utc)
    start, end = local_day_bounds(now, "Asia/Ho_Chi_Minh")
    assert start == datetime(2026, 11, 18, 17, tzinfo=timezone.utc)
    assert end == datetime(2026, 11, 19, 17, tzinfo=timezone.utc)


def test_local_now():
    now = datetime(2026, 11, 19, 16, 30, tzinfo=timezone.utc)
    assert local_now(now, "Asia/Ho_Chi_Minh").hour == 23


def test_as_utc_naive():
    assert as_utc(datetime(2026, 1, 1)).tzinfo == timezone.utc
