# Local Azaan Program

`azaan.py` plays the azaan at each prayer time, a reminder 10 minutes before each prayer, and an hourly bell. Prayer times come from the [Aladhan API](https://aladhan.com/prayer-times-api) and are refreshed several times a day.

## Setup

On a new Pi, run this once. It installs the SDL2 audio libraries that pygame needs, `uhubctl` for [USB power control](#usb-power-speaker-noise), and the Python packages:

```sh
make setup
```

After that, `git pull` is all you need for updates. System libraries aren't affected by pulls, so only run `make setup` again on a fresh SD card or a new Pi.

Start the scheduler:

```sh
./startup.sh    # runs in the background on the Pi, using the pipenv Python
make run        # or in the foreground, for debugging
```

The script runs an infinite loop and is meant to stay running.

### Location

The location is set in [helpers/env.yaml](helpers/env.yaml) and currently points to **Maidenhead, Windsor and Maidenhead, UK**:

```yaml
location:
    city_name: Maidenhead
    country_name: United Kingdom
    latitude: 51.5218
    longitude: -0.7177
    method: 2
```

Coordinates are used when present. Otherwise the city and country are looked up by name. `method` is the Aladhan [calculation method](https://aladhan.com/calculation-methods).

Prayer times are compared against the device's local clock, so the device's timezone must match the location (`Europe/London`):

```sh
sudo timedatectl set-timezone Europe/London
```

## Make commands

Run `make help` to list every command. All of them work while the scheduler is running, and changes take effect without a restart.

### Volume

One volume level (1–100) applies to every call: the azaan, the reminder, the startup sound and the hourly bell.

```sh
make volume              # show the volume in use and where it comes from
make volume LEVEL=60     # set the local volume to 60
```

The volume in the [S3 config](#remote-config-s3) takes precedence. The local level, saved in `state/settings.json`, is used only when the S3 config has no `volume`. The level is read again before each call, and the default is 100.

Before each sound, the Pi's own sound card is unmuted and set to 100% (`audio.system_volume` in [helpers/env.yaml](helpers/env.yaml)). That way the volume above is the real loudness, even if someone muted the Pi by hand.

### Test a prayer call

Plays a call right away at the current volume, so you can check the speaker and the level. It runs with `sudo`, the same way the scheduler does, so the sound goes straight to the sound card and not through the desktop's PulseAudio, which has its own mute.

```sh
make test-azaan                  # plays the Zuhr azaan
make test-azaan PRAYER=Fajr      # Fajr, Sunrise, Zuhr, Asr, Maghrib, Isha or qadha
```

### Sync prayer times

Fetches today's prayer times now and prints them.

```sh
make sync
```

The times are saved to `state/prayer_times.json`, and the running scheduler picks them up within about 15 seconds. The scheduler also syncs on its own at 00:01, 01:00, 02:00 and 12:00.

> The commands use `pipenv run python` by default. To use another interpreter, pass it in: `make sync PYTHON=python3`.

## Remote config (S3)

Volume and per-prayer mute are controlled by a JSON file on S3, so you can change them without logging in to the Pi.

**File:** [deploy/config.json](deploy/config.json), published at `https://awaisk-azaan-pi-config.s3.amazonaws.com/config.json`

```json
{
  "volume": 100,
  "mute": {
    "Fajr": false,
    "Sunrise": false,
    "Zuhr": false,
    "Asr": false,
    "Maghrib": false,
    "Isha": false
  }
}
```

- `volume` is a whole number from 1 to 100. It applies to every sound the program plays.
- `mute` holds one entry per prayer, and all of them are `false` (playing) by default. Setting one to `true` silences that prayer's azaan and its 10-minute reminder. The hourly bell is not affected.

### Changing the config

Do this from your own machine, which has AWS credentials, never from the Pi:

```sh
# edit deploy/config.json, then:
make deploy-config      # validates the JSON and uploads it
make config             # shows what the Pi will read
```

The Pi re-reads the file every 5 minutes, and again right before each prayer call and reminder. If S3 can't be reached, the Pi uses the last good copy (`state/remote_config.json`). If it has never downloaded a copy, every prayer plays at the local volume. An invalid file is ignored and the previous config stays in use.

### Security

- **No credentials on the Pi.** The Pi reads the file with a plain HTTPS GET. It has no AWS credentials and no AWS SDK, and it never needs any. The deploy scripts refuse to run on a Raspberry Pi.
- **Public read on one file only.** The bucket policy ([deploy/bucket-policy.json](deploy/bucket-policy.json)) allows anonymous `GetObject` on `config.json` only. Listing, writing, deleting, other files, ACL changes and plain-HTTP requests are all denied.
- **Versioning is on**, so a bad upload can be rolled back in the S3 console. Old versions are not public.

### One-time setup

This has already been done, and the script is safe to re-run:

```sh
make deploy-setup       # creates/updates the bucket, its policy and versioning
make deploy-config
```

## USB power (speaker noise)

The speaker is powered from the Pi's USB, and it hisses whenever it has power. To keep it silent between calls, the Pi only powers its USB ports around each sound:

1. USB power on
2. wait 1 second
3. play the sound (azaan, reminder, hourly bell or startup sound)
4. wait 1 second
5. USB power off

If two sounds overlap, for example a test during a scheduled call, the power stays on until the last one finishes.

On a Raspberry Pi 3B, all USB ports switch together, so **the keyboard and mouse are also off between sounds**. The Pi stays reachable over Wi‑Fi and SSH. To power the ports manually:

```sh
make usb-on      # on until the next sound finishes
make usb-off
```

From your Mac: `ssh pi 'cd ~/Desktop/azaan_python && make usb-on'`

### Settings

These live in [helpers/env.yaml](helpers/env.yaml). Restart the scheduler after changing them.

```yaml
usb_power:
    enabled: true          # false = leave USB always on
    hub: "1-1"             # from `sudo uhubctl`
    port: 2
    warmup_seconds: 1      # power on this long before a sound
    cooldown_seconds: 1    # and keep it on this long after
```

Power is switched with [`uhubctl`](https://github.com/mvp/uhubctl), which needs root. The scheduler and the `make` commands that play sound already run with `sudo`.

## Logs

Everything is logged to `logs/log.txt`.
