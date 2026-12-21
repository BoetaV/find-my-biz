from datetime import date, datetime
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("Africa/Johannesburg")


def local_today() -> date:
    return datetime.now(LOCAL).date()
