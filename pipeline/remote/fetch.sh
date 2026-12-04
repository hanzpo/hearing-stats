#!/usr/bin/env bash
set -euo pipefail
RUN=${1:?usage: fetch.sh <run-id> <instance-id>}
ID=${2:?usage: fetch.sh <run-id> <instance-id>}
export AWS_REGION=us-east-1
BUCKET=hearing-stats-pipeline-$(aws sts get-caller-identity --query Account --output text)
HERE=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d)
until aws s3api head-object --bucket "$BUCKET" --key "runs/$RUN/DONE" >/dev/null 2>&1; do sleep 60; done
aws s3 cp "s3://$BUCKET/runs/$RUN/host.log" "$TMP/host.log" --only-show-errors && tail -20 "$TMP/host.log"
aws s3 cp "s3://$BUCKET/runs/$RUN/out.tgz" "$TMP/out.tgz" --only-show-errors && tar xzf "$TMP/out.tgz" -C "$HERE"
aws ec2 terminate-instances --instance-ids "$ID" >/dev/null || true
aws ec2 wait instance-terminated --instance-ids "$ID"
echo "results in $HERE/hearings; instance $ID terminated"
