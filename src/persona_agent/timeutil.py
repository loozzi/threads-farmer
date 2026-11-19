"""Tiện ích thời gian theo múi giờ persona."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def as_utc(dt: datetime) -> datetime:
    """Datetime naive (SQLite trả về) được coi là UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def local_now(now_utc: datetime, tz: str) -> datetime:
    return as_utc(now_utc).astimezone(ZoneInfo(tz))


def local_day_bounds(now_utc: datetime, tz: str) -> tuple[datetime, datetime]:
    """[start, end) của ngày địa phương hiện tại, trả về UTC aware."""
    zone = ZoneInfo(tz)
    local = local_now(now_utc, tz)
    start_local = datetime(local.year, local.month, local.day, tzinfo=zone)
    end_local = datetime.combine(start_local.date() + timedelta(days=1), time(), tzinfo=zone)
    return start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc)


def in_active_hours(local: datetime, active_from: time, active_to: time) -> bool:
    t = local.time().replace(tzinfo=None)
    if active_from <= active_to:
        return active_from <= t < active_to
    return t >= active_from or t < active_to  # khung giờ qua đêm


def seconds_until_active(local: datetime, active_from: time, active_to: time) -> float:
    if in_active_hours(local, active_from, active_to):
        return 0.0
    target = local.replace(hour=active_from.hour, minute=active_from.minute,
                           second=active_from.second, microsecond=0)
    if target <= local:
        target += timedelta(days=1)
    return (target - local).total_seconds()
