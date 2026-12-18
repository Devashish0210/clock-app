from __future__ import annotations

import random
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from rich.align import Align
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from sound import play_alarm_sound, send_notification, stop_alarm_sound
from storage import Alarm, DEFAULT_ALARMS_FILE, format_repeat, load_alarms, save_alarms

console = Console()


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


def _build_clock_view(alarms: list[Alarm], now: datetime) -> Panel:
    """Build the Rich TUI layout for the live clock."""
    time_text = Text(now.strftime("%H:%M:%S"), style="bold cyan")
    date_text = Text(now.strftime("%A, %Y-%m-%d"), style="dim white")
    header = Align.center(Group(Align.center(time_text), Align.center(date_text)))

    enabled = [a for a in alarms if a.enabled]
    upcoming: list[tuple[datetime, Alarm]] = []
    for a in enabled:
        nxt = a.next_trigger(now)
        if nxt:
            upcoming.append((nxt, a))
    upcoming.sort(key=lambda x: x[0])

    if upcoming:
        nxt_dt, nxt_alarm = upcoming[0]
        next_banner = Text.assemble(
            ("Next Alarm: ", "bold yellow"),
            (f"{nxt_alarm.label} ", "bold white"),
            (f"at {nxt_dt.strftime('%H:%M:%S')} ", "green"),
            (f"(in {_format_timedelta(nxt_dt - now)})", "bold magenta"),
        )
    else:
        next_banner = Text("No active alarms. Use 'alarm add' or 'alarm timer' to create one.", style="dim")

    table = Table(expand=True, box=None, padding=(0, 1))
    table.add_column("ID", style="cyan", width=4)
    table.add_column("Time", style="bold white", width=7)
    table.add_column("Repeat", style="blue", width=11)
    table.add_column("Label", style="white")
    table.add_column("Remaining", style="magenta", justify="right")

    for nxt, a in upcoming[:6]:
        label = f"{a.label} [yellow](snoozed)[/yellow]" if a.snooze_until else a.label
        table.add_row(
            str(a.id),
            a.time,
            format_repeat(a.repeat),
            label,
            _format_timedelta(nxt - now),
        )

    footer = Text("Press 'q' to quit", style="dim", justify="center")
    content = Group(header, Text(""), next_banner, Text(""), table, Text(""), Align.center(footer))
    return Panel(content, title="[bold green]Python CLI Alarm Clock[/bold green]", border_style="bright_blue")


def _run_challenge() -> bool:
    """Prompt the user with a quick math challenge. Returns True if solved."""
    a = random.randint(4, 15)
    b = random.randint(3, 12)
    c = random.randint(2, 20)
    expected = a * b + c
    console.print(f"\n[bold yellow]Wake-up Challenge:[/bold yellow] What is {a} * {b} + {c}?")
    try:
        ans = console.input("[bold cyan]Answer: [/bold cyan]").strip()
        if int(ans) == expected:
            console.print("[bold green]Correct! Alarm dismissed.[/bold green]")
            return True
    except (ValueError, EOFError):
        pass
    console.print("[bold red]Incorrect! Try again...[/bold red]")
    time.sleep(1)
    return False


def _solve_challenge_while_ringing(alarm: Alarm, step: int, live: Live) -> bool:
    """Keep ringing in a background thread while the user solves the wake-up challenge."""
    live.stop()
    stop_beep = threading.Event()

    def _beep_loop(start_step: int = step) -> None:
        s = start_step
        while not stop_beep.is_set():
            play_alarm_sound(
                sound_file=alarm.sound_file,
                step=s,
                escalate=alarm.escalate,
            )
            s += 1
            stop_beep.wait(0.5)

    t = threading.Thread(target=_beep_loop, daemon=True)
    t.start()
    try:
        return _run_challenge()
    finally:
        stop_beep.set()
        t.join(timeout=1.0)


def _ring_alarm(alarm: Alarm, alarms: list[Alarm], alarms_file: Path) -> None:
    """Ring the alarm until the user presses 's' (snooze) or 'd'/Enter (dismiss)."""
    if alarm.notify:
        send_notification("CLI Alarm Clock", f"{alarm.label} ({alarm.time})")

    step = 0
    ring_panel = Panel(
        Align.center(
            Group(
                Align.center(Text("ALARM RINGING!", style="bold red")),
                Align.center(Text(f"{alarm.label} — {alarm.time}", style="bold white")),
                Text(""),
                Align.center(
                    Text(
                        f"[s] Snooze ({alarm.snooze_minutes} min)   [d / Enter] Dismiss",
                        style="bold yellow",
                    )
                ),
            )
        ),
        title="[bold red]WAKE UP[/bold red]",
        border_style="red",
    )

    live = Live(ring_panel, console=console, refresh_per_second=4, screen=True)
    live.start()
    try:
        while True:
            play_alarm_sound(
                sound_file=alarm.sound_file, step=step, escalate=alarm.escalate
            )
            step += 1

            for _ in range(10):
                key = _read_key_nonblocking()
                if key == "s":
                    if alarm.challenge and not _solve_challenge_while_ringing(alarm, step, live):
                        live.start()
                        break
                    stop_alarm_sound()
                    snooze_dt = datetime.now() + timedelta(minutes=alarm.snooze_minutes)
                    alarm.snooze_until = snooze_dt.isoformat(timespec="seconds")
                    save_alarms(alarms, alarms_file)
                    return
                if key in ("d", "\r", "\n"):
                    if alarm.challenge and not _solve_challenge_while_ringing(alarm, step, live):
                        live.start()
                        break
                    stop_alarm_sound()
                    alarm.snooze_until = None
                    alarm.target_dt = None
                    if not alarm.repeat:
                        alarm.enabled = False
                    save_alarms(alarms, alarms_file)
                    return
                time.sleep(0.05)
    finally:
        live.stop()


def run_clock(alarms_file: Path = DEFAULT_ALARMS_FILE) -> None:
    """Run the live terminal clock and trigger alarms when due."""
    last_triggered: dict[int, str] = {}

    try:
        with Live(console=console, refresh_per_second=2, screen=True) as live:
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
                        check_now = (
                            datetime.now(ZoneInfo(alarm.timezone))
                            if alarm.timezone
                            else now
                        )
                        if check_now.strftime("%H:%M") == alarm.time:
                            if not alarm.repeat or check_now.weekday() in alarm.repeat:
                                should_fire = True

                    if should_fire:
                        last_triggered[alarm.id] = minute_key
                        live.stop()
                        _ring_alarm(alarm, alarms, alarms_file)
                        live.start()
                        break

                live.update(_build_clock_view(alarms, now))

                key = _read_key_nonblocking()
                if key == "q":
                    break

                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    console.print("[dim]Exiting clock.[/dim]")


def run_pomodoro(
    work_minutes: int = 25,
    break_minutes: int = 5,
    cycles: int = 4,
    notify: bool = True,
) -> None:
    """Run a Pomodoro work/break cycle timer with Rich live display."""
    try:
        with Live(console=console, refresh_per_second=2, screen=True) as live:
            for cycle in range(1, cycles + 1):
                phases = [("WORK", work_minutes, "green"), ("BREAK", break_minutes, "cyan")]
                if cycle == cycles:
                    phases = [("WORK", work_minutes, "green")]

                for phase_name, mins, color in phases:
                    end_time = datetime.now() + timedelta(minutes=mins)
                    while True:
                        remaining = end_time - datetime.now()
                        if remaining.total_seconds() <= 0:
                            break
                        panel = Panel(
                            Align.center(
                                Group(
                                    Align.center(
                                        Text(
                                            f"Cycle {cycle}/{cycles} — {phase_name}",
                                            style=f"bold {color}",
                                        )
                                    ),
                                    Text(""),
                                    Align.center(
                                        Text(
                                            _format_timedelta(remaining),
                                            style="bold white",
                                        )
                                    ),
                                    Text(""),
                                    Align.center(Text("Press 'q' to quit", style="dim")),
                                )
                            ),
                            title="[bold magenta]Pomodoro Mode[/bold magenta]",
                            border_style=color,
                        )
                        live.update(panel)
                        if _read_key_nonblocking() == "q":
                            return
                        time.sleep(0.5)

                    play_alarm_sound(escalate=False)
                    if notify:
                        send_notification(
                            "Pomodoro",
                            f"Cycle {cycle}/{cycles} {phase_name} complete!",
                        )
    except KeyboardInterrupt:
        pass
    console.print("[dim]Pomodoro finished.[/dim]")
