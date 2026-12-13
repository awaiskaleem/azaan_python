"""Switch the Pi's USB port power around each sound.

The speaker draws its power from the Pi's USB and hisses while idle, so USB power is
only switched on shortly before a sound and off again shortly after it. Uses `uhubctl`
(needs root). On a Raspberry Pi 3B all USB ports switch together, so the keyboard and
mouse are also off between sounds; Wi-Fi is not affected.
"""
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from helpers.logger import logger

USERS_DIR = Path(__file__).resolve().parent.parent / 'state' / 'usb_users'


class UsbPower:
    def __init__(self, env):
        cfg = env.get('usb_power', {}) or {}
        self.enabled = bool(cfg.get('enabled', False))
        self.hub = str(cfg.get('hub', '1-1'))
        self.port = str(cfg.get('port', 2))
        self.warmup = cfg.get('warmup_seconds', 10)
        self.cooldown = cfg.get('cooldown_seconds', 10)

    def set(self, on):
        action = 'on' if on else 'off'
        cmd = ['uhubctl', '-l', self.hub, '-p', self.port, '-a', action]
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=20)
            logger.info(f"USB power {action}")
            return True
        except FileNotFoundError:
            logger.warning("uhubctl not found; run `make setup`")
        except subprocess.CalledProcessError as e:
            logger.warning(f"uhubctl {action} failed: {(e.stderr or e.stdout).strip()}")
        except subprocess.TimeoutExpired:
            logger.warning(f"uhubctl {action} timed out")
        return False

    @staticmethod
    def _active_users():
        """PIDs of processes currently playing a sound (stale entries are removed)."""
        active = []
        for f in USERS_DIR.glob('*'):
            try:
                pid = int(f.name)
                os.kill(pid, 0)
                active.append(pid)
            except PermissionError:
                active.append(pid)  # alive, owned by another user
            except (ValueError, ProcessLookupError):
                f.unlink(missing_ok=True)
        return active

    @contextmanager
    def powered(self):
        """Keep USB power on for the duration of the block (with warm-up and cool-down)."""
        if not self.enabled:
            yield
            return
        USERS_DIR.mkdir(parents=True, exist_ok=True)
        me = USERS_DIR / str(os.getpid())
        already_on = bool(self._active_users())
        me.touch()
        try:
            if not already_on:
                self.set(True)
                time.sleep(self.warmup)
            yield
        finally:
            me.unlink(missing_ok=True)
            time.sleep(self.cooldown)
            # Another sound (e.g. a test during a call) may have started meanwhile.
            if not self._active_users():
                self.set(False)
