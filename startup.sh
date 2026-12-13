#!/bin/sh
# Start the scheduler with the project's pipenv Python (the same one `make` uses).
# Note: `pipenv run sudo python` would run the system Python instead, because sudo resets PATH.
cd "$(dirname "$0")"

# Find the virtualenv; if this script runs as root (e.g. at boot), ask as the project's owner.
PY=$(pipenv --py 2>/dev/null) || PY=$(sudo -u "$(stat -c %U .)" -H pipenv --py 2>/dev/null)
if [ -z "$PY" ]; then
    echo "pipenv virtualenv not found; run 'make setup' first. Falling back to system python." >&2
    PY=$(command -v python3 || command -v python)
fi

exec sudo "$PY" azaan.py
