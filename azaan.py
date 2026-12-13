import datetime
import time
import yaml
from pathlib import Path
from helpers.utils import Utils
from helpers.logger import logger

# environment constants

ENV = yaml.safe_load((Path(__file__).resolve().parent / 'helpers' / 'env.yaml').read_text())
ut = Utils(ENV)


def prayer_at(hhmm):
    """Name of the prayer scheduled at HH:MM, or None."""
    for name, t in ut.prayer_dict.items():
        if t == hhmm:
            return name
    return None


def todays_scheduler():
    logger.info(f"Initiating startup time...")
    ut.remote.refresh(force=True)
    ut.play_audio('startup')
    ut.get_prayer_times()
    handled = set()  # (event, minute) pairs already acted on, so nothing fires twice in one minute
    while True:
        ut.reload_prayer_times_if_changed()
        ut.remote.refresh()
        now = datetime.datetime.now()
        minute = now.strftime('%Y-%m-%d %H:%M')
        if len(handled) > 200:
            handled = {h for h in handled if h[1] == minute}

        # ut.prayer_dict['Fajr'] = now.strftime('%H:%M')

        if now.strftime('%H:%M') in ['00:01', '01:00', '02:00', '12:00']:
            ut.get_prayer_times()
            time.sleep(120)

        prayer = prayer_at(now.strftime('%H:%M'))
        if prayer and ('call', minute) not in handled:
            handled.add(('call', minute))
            ut.remote.refresh(force=True)
            if ut.remote.is_muted(prayer):
                logger.info(f"{prayer} is muted in remote config, skipping")
            else:
                logger.info(f"Initiating {prayer} time...")
                ut.play_audio(prayer)

        upcoming = prayer_at((now + datetime.timedelta(minutes=10)).strftime('%H:%M'))
        if upcoming and ('reminder', minute) not in handled:
            handled.add(('reminder', minute))
            ut.remote.refresh(force=True)
            if ut.remote.is_muted(upcoming):
                logger.info(f"{upcoming} is muted in remote config, skipping its reminder")
            else:
                logger.info(f"Initiating qadha reminder for {upcoming}...")
                ut.play_audio('qadha', loop=10)

        if now.strftime('%M') == '00':
            logger.info(f"Hour check {now.strftime('%H %M')}")
            ut.play_audio('hour-bell')
            time.sleep(60)

        time.sleep(15)


if __name__ == '__main__':
    todays_scheduler()
