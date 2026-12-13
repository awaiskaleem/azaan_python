#!/bin/sh
# Start the scheduler with the project's pipenv Python (the same one `make` uses).
# Note: `pipenv run sudo python` would run the system Python instead, because sudo resets PATH.
cd "$(dirname "$0")"

# Always use the project owner's virtualenv (the one `make setup` prepares). At boot this
# runs as root from cron, and root's own pipenv virtualenv is a different, stale one.
OWNER=$(stat -c %U .)
if [ "$(id -un)" = "$OWNER" ]; then
    PY=$(pipenv --py 2>/dev/null)
else
    PY=$(sudo -u "$OWNER" -H pipenv --py 2>/dev/null)
fi
if [ -z "$PY" ]; then
    echo "pipenv virtualenv not found; run 'make setup' first. Falling back to system python." >&2
    PY=$(command -v python3 || command -v python)
fi

exec sudo "$PY" azaan.py
