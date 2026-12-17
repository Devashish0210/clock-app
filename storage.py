from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

DEFAULT_ALARMS_FILE = Path(__file__).parent / "alarms.json"

DAY_MAP = {
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
    "sun": 6,
}
DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def parse_repeat(repeat_str: Optional[str]) -> list[int]:
    """Parse a repeat specification into a sorted list of weekday ints (0=Mon..6=Sun)."""
    if not repeat_str:
        return []
    val = repeat_str.strip().lower()
    if val == "daily":
        return list(range(7))
    if val == "weekdays":
        return [0, 1, 2, 3, 4]
    if val == "weekends":
        return [5, 6]

    days: set[int] = set()
    for part in val.split(","):
        key = part.strip()[:3]
        if key not in DAY_MAP:
            raise ValueError(
                f"Invalid day '{part.strip()}'. Use daily, weekdays, weekends, or mon,tue,..."
            )
        days.add(DAY_MAP[key])
    return sorted(days)


def format_repeat(days: list[int]) -> str:
    """Format a list of weekday ints into a human-readable string."""
    if not days:
        return "Once"
    s = sorted(set(days))
    if s == list(range(7)):
        return "Daily"
    if s == [0, 1, 2, 3, 4]:
        return "Weekdays"
    if s == [5, 6]:
        return "Weekends"
    return ",".join(DAY_NAMES[d].capitalize() for d in s)


def parse_time(time_str: str) -> str:
    """Normalize a time string (e.g. '7:30', '07:30', '7:30pm') to 'HH:MM' 24-hour format."""
    cleaned = time_str.strip().upper()
    for fmt in ("%H:%M", "%I:%M%p", "%I:%M %p"):
        try:
            dt = datetime.strptime(cleaned, fmt)
            return dt.strftime("%H:%M")
        except ValueError:
            continue
    raise ValueError(f"Invalid time format '{time_str}'. Use HH:MM (24h) or HH:MM AM/PM.")


@dataclass
class Alarm:
    id: int
    time: str  # "HH:MM" 24-hour
    label: str = "Alarm"
    repeat: list[int] = field(default_factory=list)  # 0=Mon..6=Sun, empty = one-time
    enabled: bool = True
    snooze_minutes: int = 5
    snooze_until: Optional[str] = None  # ISO timestamp if currently snoozed

    def next_trigger(self, now: Optional[datetime] = None) -> Optional[datetime]:
        """Return the next datetime this alarm will fire, or None if disabled."""
        if not self.enabled:
            return None
        now = now or datetime.now()

        if self.snooze_until:
            snooze_dt = datetime.fromisoformat(self.snooze_until)
            if snooze_dt > now:
                return snooze_dt

        hour, minute = map(int, self.time.split(":"))
        today_target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

        if not self.repeat:
            if today_target > now:
                return today_target
            return today_target + timedelta(days=1)

        for offset in range(8):
            candidate = today_target + timedelta(days=offset)
            if candidate.weekday() in self.repeat and candidate > now:
                return candidate
        return None


def load_alarms(path: Path = DEFAULT_ALARMS_FILE) -> list[Alarm]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return [Alarm(**item) for item in data]


def save_alarms(alarms: list[Alarm], path: Path = DEFAULT_ALARMS_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump([asdict(a) for a in alarms], f, indent=2)


def next_id(alarms: list[Alarm]) -> int:
    return max((a.id for a in alarms), default=0) + 1
