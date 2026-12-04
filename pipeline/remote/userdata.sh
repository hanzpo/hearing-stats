#!/bin/bash
exec > /var/log/hs.log 2>&1
set -x
shutdown -h +420
export AWS_REGION=__REGION__
B=__BUCKET__
RUN=__RUN__

finish() {
  cd /work/pipeline 2>/dev/null && tar czf /tmp/out.tgz --exclude='*.wav' hearings && aws s3 cp /tmp/out.tgz "s3://$B/runs/$RUN/out.tgz"
  aws s3 cp /var/log/hs.log "s3://$B/runs/$RUN/host.log"
  echo done | aws s3 cp - "s3://$B/runs/$RUN/DONE"
  shutdown -h now
}
trap finish EXIT

mkdir -p /work /hf
cd /work
aws s3 cp "s3://$B/runs/$RUN/code.tgz" . && tar xzf code.tgz
mkdir -p pipeline/data/raw
aws s3 cp "s3://$B/raw/" pipeline/data/raw/ --recursive
aws s3 cp "s3://$B/hf/pyannote-__PYREV__.tgz" - | tar xz -C /hf
nvidia-smi
systemctl start docker
cd pipeline
docker build -t hs .
docker run --rm --gpus all \
  -v /work/pipeline/hearings:/app/hearings -v /work/pipeline/data:/app/data -v /hf:/hf \
  hs __SLUGS__
nvidia-smi --query-gpu=name,driver_version --format=csv > hearings/gpu.txt
