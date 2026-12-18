# Python CLI Alarm Clock

A terminal-only alarm clock, countdown timer, and Pomodoro CLI built with Python and [Rich](https://github.com/Textualize/rich). No web UI, no database—alarms are persisted locally in `~/.alarms.json`.

## Features

- **Fixed-Time & Recurring Alarms**: Schedule alarms in 24-hour (`07:30`) or 12-hour (`7:30pm`) format with `daily`, `weekdays`, `weekends`, or custom day schedules (`mon,wed,fri`).
- **Countdown Timers**: Set quick relative timers (`25m`, `1h30m`, `45s`).
- **Rich Live TUI**: Real-time terminal display showing the current date/time, the next upcoming alarm, and live countdowns.
- **Audio & Notifications**:
  - Cross-platform built-in beeps (`winsound` on Windows, terminal bell `\a` elsewhere).
  - Custom `.wav` / `.mp3` audio support (`--sound`), looped cleanly until snoozed or dismissed.
  - Escalating beep mode (`--escalate`) that increases pitch and speed over time.
  - Optional OS desktop notifications (`--notify`) via `winotify` on Windows and `plyer`/OS-native tools on macOS/Linux.
- **Wake-up Challenge**: Optional math problem (`--challenge`) required before **snoozing or dismissing** an alarm, while the alarm continues ringing in the background.
- **Pomodoro Mode**: Built-in `25m` work / `5m` break cycle timer with live TUI.
- **Timezone Support**: Schedule alarms in another timezone (`--tz EST`, `PST`, `UTC`, `IST`, `America/New_York`, etc.) using Python's built-in `zoneinfo`.
- **JSON Persistence**: Stored in `~/.alarms.json` (override with `--file <path>`).

## Installation

Requires Python 3.10+.

```powershell
python -m pip install -e .
```

This installs the `alarm` CLI command along with `rich` and `winotify` (on Windows) / `plyer` (on macOS/Linux).
*(If `alarm` is not on your `PATH`, run commands with `python main.py ...` instead.)*

## Usage

### Add Fixed-Time Alarms
```powershell
alarm add 07:30 --label "Wake up" --repeat weekdays
alarm add "9:15 pm" --label "Stretch" --snooze 10 --notify
alarm add 09:00 --tz EST --label "NY Standup" --challenge
alarm add 08:00 --sound "C:\path\to\ringtone.wav" --escalate
```

**Options for `add`:**
| Flag | Description |
| :--- | :--- |
| `--label`, `-l` | Alarm label (default: `Alarm`) |
| `--repeat`, `-r` | `daily`, `weekdays`, `weekends`, or `mon,tue,...` |
| `--snooze`, `-s` | Snooze duration in minutes (default: `5`) |
| `--sound` | Path to a custom `.wav` or `.mp3` file |
| `--escalate` | Gradually increase beep pitch and speed |
| `--notify` | Send an OS desktop notification when triggered |
| `--challenge` | Require solving a math problem to snooze or dismiss |
| `--tz` | Target timezone (e.g., `EST`, `PST`, `UTC`, `America/New_York`) |

### Countdown Timers
```powershell
alarm timer 25m --label "Focus" --notify
alarm timer 1h30m --label "Laundry" --escalate --challenge
```

### Manage Alarms
```powershell
alarm list          # List all alarms
alarm toggle 1      # Enable or disable alarm ID 1
alarm delete 2      # Delete alarm ID 2
```

### Live Terminal Clock
```powershell
alarm run           # Also the default when running `alarm` with no arguments
```
**Controls:**
- `q` — Quit the live clock.
- When an alarm is ringing:
  - `s` — Snooze for the configured `--snooze` minutes.
  - `d` or `Enter` — Dismiss the alarm.

### Pomodoro Mode
```powershell
alarm pomodoro --work 25 --break 5 --cycles 4 --notify
```

## Project Structure

- `main.py` — CLI argument parser and subcommand handlers (`add`, `timer`, `list`, `toggle`, `delete`, `run`, `pomodoro`).
- `clock.py` — Rich live TUI, alarm watcher loop, wake-up challenge, and Pomodoro runner.
- `storage.py` — `Alarm` dataclass, time/duration/timezone parsing, and `~/.alarms.json` persistence.
- `sound.py` — Cross-platform beeps, custom audio playback, and OS desktop notifications.
- `pyproject.toml` — Package metadata, dependencies, and `alarm` console script entry point.
