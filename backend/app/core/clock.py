from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("Africa/Johannesburg")


def utc_now() -> datetime:
    return datetime.now(UTC)


def local_text(moment: datetime) -> str:
    """For example "Monday 21 December 2026 at 08:00"."""
    local = moment.astimezone(LOCAL)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def month_start(day: date) -> date:
    return day.replace(day=1)


def next_month(day: date) -> date:
    return (day.replace(day=1) + timedelta(days=32)).replace(day=1)


def local_today() -> date:
    return datetime.now(LOCAL).date()
