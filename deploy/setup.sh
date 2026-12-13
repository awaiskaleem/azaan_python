#!/bin/sh
# One-time (idempotent) creation of the S3 bucket that holds the Pi's config.
# Only config.json is publicly readable; nothing can be written without your AWS credentials.
set -eu
cd "$(dirname "$0")"

# Deploys run from your own machine only. The Pi reads the public config over HTTPS
# and must never hold AWS credentials or deploy anything.
if grep -qs "Raspberry Pi" /proc/device-tree/model; then
    echo "Refusing to run on a Raspberry Pi: deploy from your own machine." >&2
    exit 1
fi

BUCKET=awaisk-azaan-pi-config
REGION=us-east-1

if aws s3api head-bucket --bucket "$BUCKET" >/dev/null 2>&1; then
    echo "Bucket $BUCKET already exists"
else
    echo "Creating bucket $BUCKET in $REGION"
    aws s3api create-bucket --bucket "$BUCKET" --region "$REGION" >/dev/null
fi

# Block ACL-based public access, but allow the bucket policy below.
aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=false,RestrictPublicBuckets=false

aws s3api put-bucket-policy --bucket "$BUCKET" --policy file://bucket-policy.json

# Keep old versions so a bad upload can be rolled back (old versions are not public).
aws s3api put-bucket-versioning --bucket "$BUCKET" --versioning-configuration Status=Enabled

aws s3api put-bucket-tagging --bucket "$BUCKET" --tagging \
    'TagSet=[{Key=user:Application,Value=AzaanPi}]'

echo "Bucket ready. Upload the config with: make deploy-config"
