from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from clock import run_clock, run_pomodoro
from storage import (
    Alarm,
    DEFAULT_ALARMS_FILE,
    format_repeat,
    load_alarms,
    next_id,
    parse_duration,
    parse_repeat,
    parse_time,
    resolve_timezone,
    save_alarms,
)


def cmd_add(args: argparse.Namespace, alarms_file: Path) -> None:
    norm_time = parse_time(args.time)
    repeat_days = parse_repeat(args.repeat)
    tz_iana = resolve_timezone(args.tz)
    alarms = load_alarms(alarms_file)
    alarm = Alarm(
        id=next_id(alarms),
        time=norm_time,
        label=args.label,
        repeat=repeat_days,
        enabled=True,
        snooze_minutes=args.snooze,
        sound_file=args.sound,
        escalate=args.escalate,
        notify=args.notify,
        challenge=args.challenge,
        timezone=tz_iana,
    )
    alarms.append(alarm)
    save_alarms(alarms, alarms_file)
    tz_info = f" [{tz_iana}]" if tz_iana else ""
    print(
        f"Added alarm [{alarm.id}] at {alarm.time}{tz_info} ({format_repeat(alarm.repeat)}) - {alarm.label}"
    )


def cmd_timer(args: argparse.Namespace, alarms_file: Path) -> None:
    delta = parse_duration(args.duration)
    target = datetime.now() + delta
    alarms = load_alarms(alarms_file)
    alarm = Alarm(
        id=next_id(alarms),
        time=target.strftime("%H:%M"),
        label=args.label or f"Timer ({args.duration})",
        repeat=[],
        enabled=True,
        snooze_minutes=args.snooze,
        target_dt=target.isoformat(timespec="seconds"),
        sound_file=args.sound,
        escalate=args.escalate,
        notify=args.notify,
        challenge=args.challenge,
    )
    alarms.append(alarm)
    save_alarms(alarms, alarms_file)
    print(
        f"Added timer [{alarm.id}] firing at {target.strftime('%H:%M:%S')} - {alarm.label}"
    )


def cmd_list(alarms_file: Path) -> None:
    alarms = load_alarms(alarms_file)
    if not alarms:
        print("No alarms configured.")
        return
    print(f"{'ID':<4} {'Time':<7} {'State':<9} {'Repeat':<12} {'Snooze':<8} Label")
    print("-" * 60)
    for a in alarms:
        state = "ON" if a.enabled else "OFF"
        print(
            f"{a.id:<4} {a.time:<7} {state:<9} {format_repeat(a.repeat):<12} {a.snooze_minutes}m{'':<5} {a.label}"
        )


def cmd_delete(args: argparse.Namespace, alarms_file: Path) -> None:
    alarms = load_alarms(alarms_file)
    remaining = [a for a in alarms if a.id != args.id]
    if len(remaining) == len(alarms):
        print(f"Alarm [{args.id}] not found.")
        return
    save_alarms(remaining, alarms_file)
    print(f"Deleted alarm [{args.id}].")


def cmd_toggle(args: argparse.Namespace, alarms_file: Path) -> None:
    alarms = load_alarms(alarms_file)
    for a in alarms:
        if a.id == args.id:
            a.enabled = not a.enabled
            a.snooze_until = None
            save_alarms(alarms, alarms_file)
            state = "enabled" if a.enabled else "disabled"
            print(f"Alarm [{a.id}] is now {state}.")
            return
    print(f"Alarm [{args.id}] not found.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="alarm",
        description="Python CLI Alarm Clock with ~/.alarms.json persistence and Rich live TUI.",
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_ALARMS_FILE,
        help="Path to alarms JSON file (default: ~/.alarms.json)",
    )

    subparsers = parser.add_subparsers(dest="command")

    p_add = subparsers.add_parser("add", help="Add a new alarm")
    p_add.add_argument("time", help="Alarm time (e.g. 07:30 or 7:30pm)")
    p_add.add_argument("--label", "-l", default="Alarm", help="Alarm label")
    p_add.add_argument(
        "--repeat",
        "-r",
        default=None,
        help="Repeat schedule: daily, weekdays, weekends, or mon,wed,fri",
    )
    p_add.add_argument(
        "--snooze", "-s", type=int, default=5, help="Snooze duration in minutes (default: 5)"
    )
    p_add.add_argument("--sound", default=None, help="Path to custom .wav/.mp3 audio file")
    p_add.add_argument("--escalate", action="store_true", help="Gradually escalate beep intensity")
    p_add.add_argument("--notify", action="store_true", help="Send OS desktop notification")
    p_add.add_argument("--challenge", action="store_true", help="Require math challenge to dismiss")
    p_add.add_argument("--tz", default=None, help="Timezone (e.g. EST, PST, UTC, America/New_York)")

    p_timer = subparsers.add_parser("timer", help="Set a countdown timer (e.g. 25m, 1h30m)")
    p_timer.add_argument("duration", help="Duration (e.g. 25m, 1h30m, 45s)")
    p_timer.add_argument("--label", "-l", default=None, help="Timer label")
    p_timer.add_argument(
        "--snooze", "-s", type=int, default=5, help="Snooze duration in minutes (default: 5)"
    )
    p_timer.add_argument("--sound", default=None, help="Path to custom .wav/.mp3 audio file")
    p_timer.add_argument("--escalate", action="store_true", help="Gradually escalate beep intensity")
    p_timer.add_argument("--notify", action="store_true", help="Send OS desktop notification")
    p_timer.add_argument("--challenge", action="store_true", help="Require math challenge to dismiss")

    p_pomo = subparsers.add_parser("pomodoro", help="Start Pomodoro cycle timer (25m work / 5m break)")
    p_pomo.add_argument("--work", type=int, default=25, help="Work minutes (default: 25)")
    p_pomo.add_argument("--break", dest="break_min", type=int, default=5, help="Break minutes (default: 5)")
    p_pomo.add_argument("--cycles", type=int, default=4, help="Number of work cycles (default: 4)")
    p_pomo.add_argument("--notify", action="store_true", help="Send OS desktop notification")

    subparsers.add_parser("list", help="List all alarms")

    p_del = subparsers.add_parser("delete", help="Delete an alarm by ID")
    p_del.add_argument("id", type=int, help="Alarm ID")

    p_tog = subparsers.add_parser("toggle", help="Enable or disable an alarm by ID")
    p_tog.add_argument("id", type=int, help="Alarm ID")

    subparsers.add_parser("run", help="Run the live terminal clock (default)")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    alarms_file: Path = args.file

    if args.command == "add":
        cmd_add(args, alarms_file)
    elif args.command == "timer":
        cmd_timer(args, alarms_file)
    elif args.command == "pomodoro":
        run_pomodoro(
            work_minutes=args.work,
            break_minutes=args.break_min,
            cycles=args.cycles,
            notify=args.notify,
        )
    elif args.command == "list":
        cmd_list(alarms_file)
    elif args.command == "delete":
        cmd_delete(args, alarms_file)
    elif args.command == "toggle":
        cmd_toggle(args, alarms_file)
    else:
        run_clock(alarms_file)


if __name__ == "__main__":
    main()
