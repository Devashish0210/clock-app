from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional


_custom_playing = False


def _play_custom_file(path: Path) -> bool:
    """Attempt to play a custom .wav or .mp3 file in a loop. Returns True if playing."""
    global _custom_playing
    if _custom_playing:
        return True
    if not path.exists():
        return False

    # Try pygame if installed
    try:
        import pygame  # type: ignore

        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(str(path))
        pygame.mixer.music.play(-1)
        _custom_playing = True
        return True
    except Exception:
        pass

    # Try playsound if installed
    try:
        from playsound import playsound  # type: ignore

        playsound(str(path), block=False)
        _custom_playing = True
        return True
    except Exception:
        pass

    # Windows built-in .wav support
    if sys.platform == "win32" and path.suffix.lower() == ".wav":
        import winsound

        winsound.PlaySound(
            str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP
        )
        _custom_playing = True
        return True

    # macOS / Linux CLI players
    for player in ("afplay", "paplay", "aplay"):
        if shutil.which(player):
            subprocess.Popen(
                [player, str(path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            _custom_playing = True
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
    global _custom_playing
    _custom_playing = False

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
    if sys.platform == "win32":
        try:
            from winotify import Notification  # type: ignore

            toast = Notification(
                app_id="CLI Alarm Clock",
                title=title,
                msg=message,
                duration="short",
            )
            toast.show()
            return
        except Exception:
            pass

        safe_title = title.replace("'", "").replace('"', "")
        safe_msg = message.replace("'", "").replace('"', "")
        ps_script = (
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
            "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null;"
            "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument;"
            f'$xml.LoadXml("<toast><visual><binding template=\'ToastText02\'><text id=\'1\'>{safe_title}</text><text id=\'2\'>{safe_msg}</text></binding></visual></toast>");'
            "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml);"
            "$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe');"
            "$notifier.Show($toast)"
        )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    # Try plyer on non-Windows
    try:
        from plyer import notification  # type: ignore

        notification.notify(title=title, message=message, timeout=10)
        return
    except Exception:
        pass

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
