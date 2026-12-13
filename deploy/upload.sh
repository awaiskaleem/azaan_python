#!/bin/sh
# Validate deploy/config.json and upload it to S3. The Pi picks it up within 5 minutes,
# and always re-reads it right before a prayer call.
set -eu
cd "$(dirname "$0")"

# Deploys run from your own machine only. The Pi reads the public config over HTTPS
# and must never hold AWS credentials or deploy anything.
if grep -qs "Raspberry Pi" /proc/device-tree/model; then
    echo "Refusing to run on a Raspberry Pi: deploy from your own machine." >&2
    exit 1
fi

BUCKET=awaisk-azaan-pi-config

python3 - <<'PY'
import json, sys
PRAYERS = ['Fajr', 'Sunrise', 'Zuhr', 'Asr', 'Maghrib', 'Isha']
try:
    c = json.load(open('config.json'))
except json.JSONDecodeError as e:
    sys.exit(f"config.json is not valid JSON: {e}")
v = c.get('volume')
if v is not None and (isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 100):
    sys.exit(f"volume must be a whole number 1-100, got {v!r}")
mute = c.get('mute', {})
bad = set(mute) - set(PRAYERS)
if bad:
    sys.exit(f"unknown prayer(s) in mute: {sorted(bad)}; expected {PRAYERS}")
for k, val in mute.items():
    if not isinstance(val, bool):
        sys.exit(f"mute.{k} must be true or false, got {val!r}")
print(f"config.json OK: volume={v}, muted={[k for k, val in mute.items() if val] or 'none'}")
PY

aws s3 cp config.json "s3://$BUCKET/config.json" \
    --content-type application/json --cache-control no-cache
echo "Live at https://$BUCKET.s3.amazonaws.com/config.json"
