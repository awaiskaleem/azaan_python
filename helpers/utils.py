import json
import os
import time
from datetime import date, datetime
from pathlib import Path

import requests
from pygame import mixer

from helpers.logger import logger

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / 'state'
SETTINGS_FILE = STATE_DIR / 'settings.json'
PRAYER_TIMES_FILE = STATE_DIR / 'prayer_times.json'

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

    @staticmethod
    def _resolve(path):
        path = Path(path)
        return path if path.is_absolute() else ROOT / path

    def play_audio(self, audio_name, loop=1):
        volume = get_volume()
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
