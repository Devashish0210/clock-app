from __future__ import annotations

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from sound import play_alarm_sound, send_notification, stop_alarm_sound
from storage import Alarm, DEFAULT_ALARMS_FILE, format_repeat, load_alarms, save_alarms


def _read_key_nonblocking() -> Optional[str]:
    """Return a single lowercase key if pressed, else None."""
    if sys.platform == "win32":
        import msvcrt

        if msvcrt.kbhit():
            ch = msvcrt.getwch()
            return ch.lower()
        return None
    else:
        import select

        dr, _, _ = select.select([sys.stdin], [], [], 0)
        if dr:
            return sys.stdin.read(1).lower()
        return None


def _format_timedelta(td: timedelta) -> str:
    total_seconds = max(0, int(td.total_seconds()))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours > 0:
        return f"{hours}h {minutes:02d}m {seconds:02d}s"
    return f"{minutes}m {seconds:02d}s"


def _render_clock(alarms: list[Alarm], now: datetime) -> None:
    lines: list[str] = []
    lines.append("=" * 50)
    lines.append("              PYTHON CLI ALARM CLOCK")
    lines.append("=" * 50)
    lines.append(f"  Date : {now.strftime('%A, %Y-%m-%d')}")
    lines.append(f"  Time : {now.strftime('%H:%M:%S')}")
    lines.append("-" * 50)

    enabled = [a for a in alarms if a.enabled]
    if not enabled:
        lines.append("  No active alarms. Use 'add' to create one.")
    else:
        lines.append("  Active Alarms:")
        upcoming: list[tuple[datetime, Alarm]] = []
        for a in enabled:
            nxt = a.next_trigger(now)
            if nxt:
                upcoming.append((nxt, a))
        upcoming.sort(key=lambda x: x[0])

        for nxt, a in upcoming[:6]:
            status = " (snoozed)" if a.snooze_until else ""
            countdown = _format_timedelta(nxt - now)
            lines.append(
                f"  [{a.id}] {a.time}  {format_repeat(a.repeat):<9}  {a.label}{status}  (in {countdown})"
            )

    lines.append("-" * 50)
    lines.append("  Press 'q' to quit.")
    lines.append("=" * 50)

    sys.stdout.write("\033[H\033[J" + "\n".join(lines) + "\n")
    sys.stdout.flush()


def _ring_alarm(alarm: Alarm, alarms: list[Alarm], alarms_file: Path) -> None:
    """Ring the alarm until the user presses 's' (snooze) or 'd'/Enter (dismiss)."""
    if alarm.notify:
        send_notification("CLI Alarm Clock", f"{alarm.label} ({alarm.time})")

    step = 0
    while True:
        sys.stdout.write("\033[H\033[J")
        sys.stdout.write("=" * 50 + "\n")
        sys.stdout.write("  *** ALARM RINGING! ***\n")
        sys.stdout.write(f"  Time  : {datetime.now().strftime('%H:%M:%S')}\n")
        sys.stdout.write(f"  Label : {alarm.label}\n")
        sys.stdout.write("-" * 50 + "\n")
        sys.stdout.write(
            f"  [s] Snooze ({alarm.snooze_minutes} min)   [d / Enter] Dismiss\n"
        )
        sys.stdout.write("=" * 50 + "\n")
        sys.stdout.flush()

        play_alarm_sound(
            sound_file=alarm.sound_file, step=step, escalate=alarm.escalate
        )
        step += 1

        # Poll for key for ~0.5s between beeps
        for _ in range(10):
            key = _read_key_nonblocking()
            if key == "s":
                stop_alarm_sound()
                snooze_dt = datetime.now() + timedelta(minutes=alarm.snooze_minutes)
                alarm.snooze_until = snooze_dt.isoformat(timespec="seconds")
                save_alarms(alarms, alarms_file)
                return
            if key in ("d", "\r", "\n"):
                stop_alarm_sound()
                alarm.snooze_until = None
                alarm.target_dt = None
                if not alarm.repeat:
                    alarm.enabled = False
                save_alarms(alarms, alarms_file)
                return
            time.sleep(0.05)


def run_clock(alarms_file: Path = DEFAULT_ALARMS_FILE) -> None:
    """Run the live terminal clock and trigger alarms when due."""
    last_triggered: dict[int, str] = {}

    try:
        while True:
            now = datetime.now()
            alarms = load_alarms(alarms_file)
            minute_key = now.strftime("%Y-%m-%d %H:%M")

            for alarm in alarms:
                if not alarm.enabled:
                    continue
                if last_triggered.get(alarm.id) == minute_key:
                    continue

                should_fire = False
                if alarm.snooze_until:
                    snooze_dt = datetime.fromisoformat(alarm.snooze_until)
                    if now >= snooze_dt:
                        should_fire = True
                elif alarm.target_dt:
                    target = datetime.fromisoformat(alarm.target_dt)
                    if now >= target:
                        should_fire = True
                else:
                    if now.strftime("%H:%M") == alarm.time:
                        if not alarm.repeat or now.weekday() in alarm.repeat:
                            should_fire = True

                if should_fire:
                    last_triggered[alarm.id] = minute_key
                    _ring_alarm(alarm, alarms, alarms_file)
                    break

            _render_clock(alarms, now)

            key = _read_key_nonblocking()
            if key == "q":
                print("\nExiting clock.")
                break

            time.sleep(1)
    except KeyboardInterrupt:
        print("\nExiting clock.")
