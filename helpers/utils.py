import json
import os
import re
import subprocess
import time
from datetime import date, datetime
from pathlib import Path

import requests
from pygame import mixer

from helpers.logger import logger
from helpers.usb_power import UsbPower

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / 'state'
SETTINGS_FILE = STATE_DIR / 'settings.json'
PRAYER_TIMES_FILE = STATE_DIR / 'prayer_times.json'
REMOTE_CONFIG_CACHE = STATE_DIR / 'remote_config.json'

PRAYERS = ('Fajr', 'Sunrise', 'Zuhr', 'Asr', 'Maghrib', 'Isha')

DEFAULT_VOLUME = 100
MIN_VOLUME = 1
MAX_VOLUME = 100


def _read_json(path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _write_json(path, data):
    # Write to a temp file and rename, so a reader never sees a half-written file.
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=2))
    os.replace(tmp, path)


def get_volume():
    volume = _read_json(SETTINGS_FILE, {}).get('volume', DEFAULT_VOLUME)
    try:
        return max(MIN_VOLUME, min(MAX_VOLUME, int(volume)))
    except (TypeError, ValueError):
        return DEFAULT_VOLUME


def set_volume(level):
    level = int(level)
    if not MIN_VOLUME <= level <= MAX_VOLUME:
        raise ValueError(f"Volume must be between {MIN_VOLUME} and {MAX_VOLUME}, got {level}")
    settings = _read_json(SETTINGS_FILE, {})
    settings['volume'] = level
    _write_json(SETTINGS_FILE, settings)
    logger.info(f"Volume set to {level}")
    return level


def validate_config(data):
    """Check a remote config and return it normalised. Raises ValueError if invalid."""
    if not isinstance(data, dict):
        raise ValueError("config must be a JSON object")

    volume = data.get('volume')
    if volume is not None:
        if isinstance(volume, bool) or not isinstance(volume, int) or not MIN_VOLUME <= volume <= MAX_VOLUME:
            raise ValueError(f"volume must be a whole number {MIN_VOLUME}-{MAX_VOLUME}, got {volume!r}")

    mute = data.get('mute', {})
    if not isinstance(mute, dict):
        raise ValueError("mute must be an object like {\"Fajr\": false}")
    unknown = set(mute) - set(PRAYERS)
    if unknown:
        raise ValueError(f"unknown prayer(s) in mute: {sorted(unknown)}; expected {list(PRAYERS)}")
    for name, value in mute.items():
        if not isinstance(value, bool):
            raise ValueError(f"mute.{name} must be true or false, got {value!r}")

    return {'volume': volume, 'mute': {p: mute.get(p, False) for p in PRAYERS}}


def _amixer(*args):
    return subprocess.run(['amixer', *args], capture_output=True, text=True, timeout=10, check=True).stdout


def set_system_output(level):
    """Unmute every ALSA playback control and set it to `level`%.

    The program's own volume (S3 config) is applied on top of this, so with level=100
    the S3 volume is the real loudness, even if someone muted the Pi by hand.
    """
    try:
        cards = re.findall(r'^\s*(\d+) \[', Path('/proc/asound/cards').read_text(), re.M)
    except FileNotFoundError:
        return  # not Linux/ALSA (e.g. developing on a Mac)
    for card in cards:
        try:
            controls = re.findall(r"Simple mixer control '([^']+)',0", _amixer('-c', card, 'scontrols'))
            for control in controls:
                caps = re.search(r'Capabilities:(.*)', _amixer('-c', card, 'sget', control))
                caps = caps.group(1).split() if caps else []
                args = []
                if 'pvolume' in caps or 'volume' in caps:
                    args.append(f'{level}%')
                if 'pswitch' in caps or 'switch' in caps:
                    args.append('unmute')
                if args:
                    _amixer('-q', '-c', card, 'sset', control, *args)
                    logger.info(f"System audio card {card} '{control}': {' '.join(args)}")
        except FileNotFoundError:
            logger.warning("amixer not found; install alsa-utils to control system volume")
            return
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            logger.warning(f"Could not set system volume on card {card}: {e}")


class RemoteConfig:
    """Volume and per-prayer mute settings read from a JSON file on S3.

    The last good copy is cached in state/, so the Pi keeps working when offline.
    """

    def __init__(self, env):
        rc = env.get('remote_config', {}) or {}
        self.url = rc.get('url')
        self.refresh_seconds = rc.get('refresh_seconds', 300)
        self._last_fetch = 0.0
        self.config = None
        cached = _read_json(REMOTE_CONFIG_CACHE, None)
        if cached is not None:
            try:
                self.config = validate_config(cached)
            except ValueError:
                pass

    def refresh(self, force=False):
        if not self.url:
            return self.config
        if not force and time.time() - self._last_fetch < self.refresh_seconds:
            return self.config
        self._last_fetch = time.time()
        try:
            response = requests.get(self.url, timeout=5, headers={'Cache-Control': 'no-cache'})
            response.raise_for_status()
            config = validate_config(response.json())
        except Exception as e:
            logger.warning(f"Could not read remote config ({e}); using {'cached copy' if self.config else 'local defaults'}")
            return self.config
        if config != self.config:
            logger.info(f"Remote config loaded: {config}")
            _write_json(REMOTE_CONFIG_CACHE, config)
        self.config = config
        return self.config

    def volume(self):
        return (self.config or {}).get('volume')

    def is_muted(self, prayer):
        return bool((self.config or {}).get('mute', {}).get(prayer, False))


class Utils:
    def __init__(self, env):
        self.env = env
        loc = self.env.get("location", {})
        self.city = loc.get("city_name", "Maidenhead")
        self.country = loc.get("country_name", "United Kingdom")
        self.latitude = loc.get("latitude")
        self.longitude = loc.get("longitude")
        self.method = loc.get("method", 2)
        self.prayer_dict = {}
        self._prayer_times_mtime = None
        self.remote = RemoteConfig(env)
        self.usb = UsbPower(env)

    def effective_volume(self):
        """S3 config volume if set, otherwise the local `make volume` setting."""
        return self.remote.volume() or get_volume()

    @staticmethod
    def _resolve(path):
        path = Path(path)
        return path if path.is_absolute() else ROOT / path

    def play_audio(self, audio_name, loop=1):
        # USB powers the speaker; it is only switched on around each sound (see usb_power.py).
        with self.usb.powered():
            self._play(audio_name, loop)

    def _play(self, audio_name, loop=1):
        volume = self.effective_volume()
        system_level = self.env.get('audio', {}).get('system_volume')
        if system_level:
            set_system_output(system_level)
        logger.info(f"Playing an audio now {audio_name} at volume {volume}")
        mixer.init()
        fs = self.env['file_system']

        sound_map = {
            'startup': fs.get('startup'),
            'hour-clock': fs.get('hour-clock'),
            'hour-bell': fs.get('hour-bell'),
            'Fajr': fs.get('fajr'),
            'qadha': fs.get('qadha'),
            'Sunrise': fs.get('morning'),
            'normal': fs.get('normal'),
        }

        audio_file = sound_map.get(audio_name) or fs.get('normal')
        mixer.music.load(str(self._resolve(audio_file)))
        # Set after load: pygame resets music volume when a new file is loaded.
        mixer.music.set_volume(volume / 100)

        for _ in range(loop):
            mixer.music.play()
            while mixer.music.get_busy():
                time.sleep(1)

    def get_prayer_times(self, play_startup=True):
        try:
            if self.latitude is not None and self.longitude is not None:
                url = "https://api.aladhan.com/v1/timings"
                params = {"latitude": self.latitude, "longitude": self.longitude, "method": self.method}
            else:
                url = "https://api.aladhan.com/v1/timingsByCity"
                params = {"city": self.city, "country": self.country, "method": self.method}

            response = requests.get(url, params=params, timeout=30)
            data = response.json()

            if data["code"] != 200:
                raise Exception(f"Bad response code: {data['code']}")

            times = data["data"]["timings"]

            self.prayer_dict = {
                "Fajr": times["Fajr"],
                "Sunrise": times["Sunrise"],
                "Zuhr": times["Dhuhr"],
                "Asr": times["Asr"],
                "Maghrib": times["Maghrib"],
                "Isha": times["Isha"],
            }

            logger.info(f"Extracted Prayer Times: {self.prayer_dict}")

            # Share the times with the running scheduler (see reload_prayer_times_if_changed).
            _write_json(PRAYER_TIMES_FILE, {
                "date": date.today().isoformat(),
                "fetched_at": datetime.now().isoformat(timespec='seconds'),
                "city": self.city,
                "country": self.country,
                "times": self.prayer_dict,
            })
            self._prayer_times_mtime = PRAYER_TIMES_FILE.stat().st_mtime

            if play_startup:
                self.play_audio('startup')

            return self.prayer_dict

        except Exception as e:
            logger.error(f"Fetching prayers failed with error: {e}")
            return None

    def reload_prayer_times_if_changed(self):
        """Pick up times written by another process, e.g. `make sync`."""
        try:
            mtime = PRAYER_TIMES_FILE.stat().st_mtime
        except FileNotFoundError:
            return
        if mtime == self._prayer_times_mtime:
            return
        times = _read_json(PRAYER_TIMES_FILE, {}).get('times')
        self._prayer_times_mtime = mtime
        if times:
            self.prayer_dict = times
            logger.info(f"Reloaded Prayer Times: {self.prayer_dict}")
