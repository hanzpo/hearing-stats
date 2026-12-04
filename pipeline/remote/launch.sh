#!/usr/bin/env bash
set -euo pipefail

SLUGS="$*"
[ -n "$SLUGS" ] || { echo "usage: launch.sh <slug> [slug...]" >&2; exit 1; }
REGION=us-east-1
TYPES="${TYPES:-g6.2xlarge g6.4xlarge g6.xlarge}"
ROLE=hearing-stats-runner
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
BUCKET=hearing-stats-pipeline-$ACCOUNT
RUN=$(date -u +%Y%m%dT%H%M%SZ)
HERE=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d)
export AWS_REGION=$REGION

if ! aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null; then
  aws s3api create-bucket --bucket "$BUCKET" >/dev/null
  aws s3api put-public-access-block --bucket "$BUCKET" --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
fi

if ! aws iam get-role --role-name "$ROLE" >/dev/null 2>&1; then
  aws iam create-role --role-name "$ROLE" --assume-role-policy-document \
    '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name "$ROLE" --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
  aws iam create-instance-profile --instance-profile-name "$ROLE" >/dev/null
  aws iam add-role-to-instance-profile --instance-profile-name "$ROLE" --role-name "$ROLE"
  sleep 15
fi
aws iam put-role-policy --role-name "$ROLE" --policy-name bucket --policy-document "{
  \"Version\":\"2012-10-17\",
  \"Statement\":[{\"Effect\":\"Allow\",\"Action\":[\"s3:GetObject\",\"s3:PutObject\",\"s3:ListBucket\"],
  \"Resource\":[\"arn:aws:s3:::$BUCKET\",\"arn:aws:s3:::$BUCKET/*\"]}]}"

tar czf "$TMP/code.tgz" -C "$HERE/.." --exclude=.venv --exclude=data --exclude=out pipeline
aws s3 cp "$TMP/code.tgz" "s3://$BUCKET/runs/$RUN/code.tgz" --only-show-errors
aws s3 sync "$HERE/data/raw" "s3://$BUCKET/raw" --exclude "official/*" --only-show-errors
PYREV=$(sed -n 's/^PYANNOTE_REV = "\(.*\)"/\1/p' "$HERE/src/hearingstats/common.py")
if ! aws s3api head-object --bucket "$BUCKET" --key "hf/pyannote-$PYREV.tgz" >/dev/null 2>&1; then
  tar czhf "$TMP/pyannote.tgz" -C "$HOME/.cache/huggingface" hub/models--pyannote--speaker-diarization-community-1
  aws s3 cp "$TMP/pyannote.tgz" "s3://$BUCKET/hf/pyannote-$PYREV.tgz" --only-show-errors
fi

sed -e "s|__BUCKET__|$BUCKET|" -e "s|__RUN__|$RUN|" -e "s|__SLUGS__|$SLUGS|" -e "s|__REGION__|$REGION|" -e "s|__PYREV__|$PYREV|" \
  "$HERE/remote/userdata.sh" > "$TMP/userdata.sh"
AMI=$(aws ssm get-parameter --name /aws/service/deeplearning/ami/x86_64/base-oss-nvidia-driver-gpu-amazon-linux-2023/latest/ami-id --query Parameter.Value --output text)
VPC=$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)
ID=""
SUBNETS=$(aws ec2 describe-subnets --filters Name=vpc-id,Values="$VPC" --query 'Subnets[].SubnetId' --output text)
for TYPE in $TYPES; do
  for SUBNET in $SUBNETS; do
    ID=$(aws ec2 run-instances --image-id "$AMI" --instance-type "$TYPE" --subnet-id "$SUBNET" \
      --iam-instance-profile Name="$ROLE" \
      --instance-initiated-shutdown-behavior terminate \
      --block-device-mappings '[{"DeviceName":"/dev/xvda","Ebs":{"VolumeSize":150,"VolumeType":"gp3","DeleteOnTermination":true}}]' \
      --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=hearing-stats-$RUN}]" \
      --user-data "file://$TMP/userdata.sh" --query 'Instances[0].InstanceId' --output text 2>"$TMP/err") && break 2
    ID=""
    echo "no $TYPE in $SUBNET"
  done
done
[ -n "$ID" ] || { echo "no zone had capacity for $TYPES"; exit 1; }
echo "run $RUN on $ID ($TYPE, $AMI)"

for _ in $(seq 1 420); do
  aws s3api head-object --bucket "$BUCKET" --key "runs/$RUN/DONE" >/dev/null 2>&1 && break
  STATE=$(aws ec2 describe-instances --instance-ids "$ID" --query 'Reservations[0].Instances[0].State.Name' --output text)
  [ "$STATE" = terminated ] && ! aws s3api head-object --bucket "$BUCKET" --key "runs/$RUN/DONE" >/dev/null 2>&1 && { echo "instance ended without results"; break; }
  sleep 60
done

aws s3 cp "s3://$BUCKET/runs/$RUN/host.log" "$TMP/host.log" --only-show-errors || true
tail -20 "$TMP/host.log" 2>/dev/null || true
if aws s3 cp "s3://$BUCKET/runs/$RUN/out.tgz" "$TMP/out.tgz" --only-show-errors; then
  tar xzf "$TMP/out.tgz" -C "$HERE"
  echo "results in $HERE/hearings/*/out"
fi

aws ec2 terminate-instances --instance-ids "$ID" >/dev/null
aws ec2 wait instance-terminated --instance-ids "$ID"
echo "instance $ID terminated"
