"""Control commands for the azaan scheduler. Usually run through `make` (see README)."""
import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

import yaml  # noqa: E402

from helpers.utils import (  # noqa: E402
    MAX_VOLUME, MIN_VOLUME, PRAYER_TIMES_FILE, Utils, get_volume, set_volume,
)

ENV = yaml.safe_load((Path(__file__).resolve().parent / 'helpers' / 'env.yaml').read_text())
PRAYERS = ['Fajr', 'Sunrise', 'Zuhr', 'Asr', 'Maghrib', 'Isha', 'qadha']


def cmd_volume(args):
    if args.level is None:
        print(f"Current volume: {get_volume()}")
        return 0
    try:
        print(f"Volume set to {set_volume(args.level)}")
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


def cmd_test(args):
    print(f"Playing test call: {args.prayer} at volume {get_volume()}")
    Utils(ENV).play_audio(args.prayer)
    return 0


def cmd_sync(_args):
    times = Utils(ENV).get_prayer_times(play_startup=False)
    if not times:
        print("Sync failed, see logs/log.txt", file=sys.stderr)
        return 1
    print("Prayer times synced:")
    for name, t in times.items():
        print(f"  {name:<8} {t}")
    print(f"Saved to {PRAYER_TIMES_FILE}; the running scheduler picks them up automatically.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('volume', help='show or set the volume for all calls')
    p.add_argument('level', nargs='?', type=int, help=f'{MIN_VOLUME}-{MAX_VOLUME}')
    p.set_defaults(func=cmd_volume)

    p = sub.add_parser('test', help='play a prayer call now')
    p.add_argument('prayer', nargs='?', default='Zuhr', choices=PRAYERS)
    p.set_defaults(func=cmd_test)

    p = sub.add_parser('sync', help='fetch today\'s prayer times now')
    p.set_defaults(func=cmd_sync)

    args = parser.parse_args()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
