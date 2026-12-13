# Local Azaan Program

`azaan.py` plays the azaan at each prayer time, a reminder 10 minutes before each prayer, and an hourly bell. Prayer times come from the [Aladhan API](https://aladhan.com/prayer-times-api) and are refreshed several times a day.

## Setup

```sh
pipenv install
make run        # or: pipenv run python azaan.py
```

The script runs an infinite loop and is meant to stay running in the background (see `startup.sh`).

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
make volume              # show the current volume
make volume LEVEL=60     # set the volume to 60
```

The level is saved in `state/settings.json` and is read again before each call. The default is 100.

### Test a prayer call

Plays a call right away at the current volume, so you can check the speaker and the level.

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

## Logs

Everything is logged to `logs/log.txt`.
