set -uo pipefail
cd /app
hs() { uv run --frozen --no-dev hs "$@"; }
uv run --frozen --no-dev python -c "
from huggingface_hub import snapshot_download
from hearingstats.common import WHISPER_REPO, WHISPER_REV
snapshot_download(WHISPER_REPO, revision=WHISPER_REV)"
export HF_HUB_OFFLINE=1
mkdir -p /app/hearings/check-huang-slice/out
hs run check-huang-slice --stages audio,transcribe,diarize > /app/hearings/check-huang-slice/out/run.log 2>&1
if hs verify check-huang-slice >> /app/hearings/check-huang-slice/out/run.log 2>&1; then
  echo same > /app/hearings/check-huang-slice/out/verify.txt
else
  echo different > /app/hearings/check-huang-slice/out/verify.txt
  exit 1
fi
for slug in "$@"; do
  mkdir -p "/app/hearings/$slug/out"
  hs run "$slug" --stages audio,transcribe,diarize > "/app/hearings/$slug/out/run.log" 2>&1
done
