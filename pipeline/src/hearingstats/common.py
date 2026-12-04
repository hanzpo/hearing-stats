import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
HEARINGS = ROOT / "hearings"
RAW = ROOT / "data" / "raw"
SITE_DATA = ROOT.parent / "site" / "public" / "data"

WHISPER_REPO = "Systran/faster-whisper-large-v3"
WHISPER_REV = "edaa852ec7e145841d8ffdb056a99866b5f0a478"
PYANNOTE_REPO = "pyannote/speaker-diarization-community-1"
PYANNOTE_REV = "3533c8cf8e369892e6b79ff1bf80f7b0286a54ee"
SAMPLE_RATE = 16000
THREADS = 8


def hearing_dir(slug):
    return HEARINGS / slug


def out_dir(slug):
    d = hearing_dir(slug) / "out"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_hearing(slug):
    return yaml.safe_load((hearing_dir(slug) / "hearing.yaml").read_text())


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r3(x):
    return round(float(x), 3)


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n")


def read_json(path):
    return json.loads(Path(path).read_text())
