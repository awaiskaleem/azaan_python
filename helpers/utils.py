import requests
from pygame import mixer
import time
from helpers.logger import logger
from datetime import date

class Utils:
    def __init__(self, env):
        self.env = env
        self.city = self.env.get("city_name", "Stockholm")
        self.country = self.env.get("country_name", "Sweden")
        self.prayer_dict = {}

    def play_audio(self, audio_name, loop=1):
        logger.info(f"Playing an audio now {audio_name}")
        mixer.init()
        if audio_name == 'Fajr':
            mixer.music.set_volume(0.5)
        mixer.music.set_volume(1.0)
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

        audio_file = sound_map.get(audio_name, fs.get('normal'))
        mixer.music.load(audio_file)

        for _ in range(loop):
            mixer.music.play()
            while mixer.music.get_busy():
                time.sleep(1)

    def get_prayer_times(self):
        try:
            today = date.today()
            url = (
                f"https://api.aladhan.com/v1/timingsByCity?"
                f"city={self.city}&country={self.country}&method=2"
            )

            response = requests.get(url)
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

            # optional startup audio
            self.play_audio('startup')

        except Exception as e:
            logger.error(f"Fetching prayers failed with error: {e}")
            pass
