from __future__ import annotations

import sys
import time


def play_beep_pattern() -> None:
    """Play a short, attention-grabbing alarm beep pattern."""
    if sys.platform == "win32":
        import winsound

        for freq, dur in ((880, 180), (1175, 180), (1397, 260)):
            winsound.Beep(freq, dur)
            time.sleep(0.05)
    else:
        for _ in range(3):
            sys.stdout.write("\a")
            sys.stdout.flush()
            time.sleep(0.2)
