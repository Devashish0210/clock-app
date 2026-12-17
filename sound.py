from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional


def _play_custom_file(path: Path) -> bool:
    """Attempt to play a custom .wav or .mp3 file. Returns True if playback started."""
    if not path.exists():
        return False

    # Try pygame if installed
    try:
        import pygame  # type: ignore

        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(str(path))
        pygame.mixer.music.play()
        return True
    except Exception:
        pass

    # Try playsound if installed
    try:
        from playsound import playsound  # type: ignore

        playsound(str(path), block=False)
        return True
    except Exception:
        pass

    # Windows built-in .wav support
    if sys.platform == "win32" and path.suffix.lower() == ".wav":
        import winsound

        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        return True

    # macOS / Linux CLI players
    for player in ("afplay", "paplay", "aplay"):
        if shutil.which(player):
            subprocess.Popen(
                [player, str(path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True

    return False


def play_alarm_sound(
    sound_file: Optional[str] = None, step: int = 0, escalate: bool = False
) -> None:
    """Play alarm sound (custom file or cross-platform beep, optionally escalating)."""
    if sound_file and _play_custom_file(Path(sound_file)):
        return

    # Escalation: higher pitch, longer beeps, shorter pause as step increases
    level = min(step, 6) if escalate else 2
    base_freq = 700 + level * 110
    dur_ms = 140 + level * 30
    pause = max(0.02, 0.12 - level * 0.015)

    if sys.platform == "win32":
        import winsound

        for offset in (0, 200, 400):
            winsound.Beep(min(base_freq + offset, 3000), dur_ms)
            time.sleep(pause)
    else:
        count = 2 + (level // 2)
        for _ in range(count):
            sys.stdout.write("\a")
            sys.stdout.flush()
            time.sleep(pause + 0.08)


def stop_alarm_sound() -> None:
    """Stop any looping/async custom audio playback."""
    try:
        import pygame  # type: ignore

        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
    except Exception:
        pass

    if sys.platform == "win32":
        import winsound

        winsound.PlaySound(None, winsound.SND_PURGE)


def send_notification(title: str, message: str) -> None:
    """Send a non-blocking OS desktop notification."""
    # Try plyer
    try:
        from plyer import notification  # type: ignore

        notification.notify(title=title, message=message, timeout=10)
        return
    except Exception:
        pass

    # Try win10toast on Windows
    if sys.platform == "win32":
        try:
            from win10toast import ToastNotifier  # type: ignore

            ToastNotifier().show_toast(title, message, duration=8, threaded=True)
            return
        except Exception:
            pass

        # Zero-dependency Windows PowerShell balloon notification
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms;"
            "$n = New-Object System.Windows.Forms.NotifyIcon;"
            "$n.Icon = [System.Drawing.SystemIcons]::Information;"
            f"$n.BalloonTipTitle = '{title.replace(chr(39), '')}';"
            f"$n.BalloonTipText = '{message.replace(chr(39), '')}';"
            "$n.Visible = $true;"
            "$n.ShowBalloonTip(8000);"
            "Start-Sleep -Seconds 2;"
            "$n.Dispose()"
        )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    # macOS
    if sys.platform == "darwin" and shutil.which("osascript"):
        subprocess.Popen(
            ["osascript", "-e", f'display notification "{message}" with title "{title}"'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    # Linux
    if shutil.which("notify-send"):
        subprocess.Popen(
            ["notify-send", title, message],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
