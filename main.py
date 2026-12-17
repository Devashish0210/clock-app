from __future__ import annotations

import argparse
from pathlib import Path

from clock import run_clock
from storage import (
    Alarm,
    DEFAULT_ALARMS_FILE,
    format_repeat,
    load_alarms,
    next_id,
    parse_repeat,
    parse_time,
    save_alarms,
)


def cmd_add(args: argparse.Namespace, alarms_file: Path) -> None:
    norm_time = parse_time(args.time)
    repeat_days = parse_repeat(args.repeat)
    alarms = load_alarms(alarms_file)
    alarm = Alarm(
        id=next_id(alarms),
        time=norm_time,
        label=args.label,
        repeat=repeat_days,
        enabled=True,
        snooze_minutes=args.snooze,
    )
    alarms.append(alarm)
    save_alarms(alarms, alarms_file)
    print(
        f"Added alarm [{alarm.id}] at {alarm.time} ({format_repeat(alarm.repeat)}) - {alarm.label}"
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
        prog="clock",
        description="Python CLI Alarm Clock with JSON persistence and live terminal display.",
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_ALARMS_FILE,
        help="Path to alarms JSON file (default: alarms.json)",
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
