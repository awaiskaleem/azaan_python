"""Control commands for the azaan scheduler. Usually run through `make` (see README)."""
import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')

import yaml  # noqa: E402

from helpers.utils import (  # noqa: E402
    MAX_VOLUME, MIN_VOLUME, PRAYER_TIMES_FILE, RemoteConfig, Utils, get_volume, set_volume,
)

ENV = yaml.safe_load((Path(__file__).resolve().parent / 'helpers' / 'env.yaml').read_text())
PRAYERS = ['Fajr', 'Sunrise', 'Zuhr', 'Asr', 'Maghrib', 'Isha', 'qadha']


def cmd_volume(args):
    remote = RemoteConfig(ENV)
    remote.refresh(force=True)
    if args.level is not None:
        try:
            print(f"Local volume set to {set_volume(args.level)}")
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
    if remote.volume():
        print(f"Volume in use: {remote.volume()} (from S3 config, which takes precedence)")
        print(f"Local fallback: {get_volume()} (used only if the S3 config has no volume)")
    else:
        print(f"Volume in use: {get_volume()} (local)")
    return 0


def cmd_test(args):
    ut = Utils(ENV)
    ut.remote.refresh(force=True)
    note = " (muted in S3 config, playing anyway for the test)" if ut.remote.is_muted(args.prayer) else ""
    print(f"Playing test call: {args.prayer} at volume {ut.effective_volume()}{note}")
    try:
        ut.play_audio(args.prayer)
    except NotImplementedError as e:
        # pygame raises this when its SDL audio libraries are missing on the system
        print(f"Audio not available: {e}\nRun `make setup` to install the system audio libraries.", file=sys.stderr)
        return 1
    return 0


def cmd_usb(args):
    from helpers.usb_power import UsbPower
    usb = UsbPower(ENV)
    if not usb.set(args.state == 'on'):
        print("Could not switch USB power, see logs/log.txt", file=sys.stderr)
        return 1
    print(f"USB power {args.state}" + (" (the next sound will switch it off again afterwards)" if args.state == 'on' and usb.enabled else ""))
    return 0


def cmd_config(_args):
    remote = RemoteConfig(ENV)
    fetched = remote.refresh(force=True)
    if not fetched:
        print(f"No remote config available from {remote.url}", file=sys.stderr)
        return 1
    print(f"Remote config ({remote.url}):")
    print(f"  volume   {fetched['volume'] or f'not set, using local {get_volume()}'}")
    for name, muted in fetched['mute'].items():
        print(f"  {name:<8} {'MUTED' if muted else 'on'}")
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

    p = sub.add_parser('usb', help='switch USB power (speaker, keyboard, mouse) on or off')
    p.add_argument('state', choices=['on', 'off'])
    p.set_defaults(func=cmd_usb)

    p = sub.add_parser('config', help='show the volume/mute config read from S3')
    p.set_defaults(func=cmd_config)

    p = sub.add_parser('sync', help='fetch today\'s prayer times now')
    p.set_defaults(func=cmd_sync)

    args = parser.parse_args()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
