import subprocess

import numpy as np

from .common import RAW, SAMPLE_RATE, sha256


def raw_path(h):
    return RAW / f"{h['source']['id']}.{h['source']['ext']}"


def fetch(h):
    src = h["source"]
    path = raw_path(h)
    if not path.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["yt-dlp", "-f", src["format"], "-o", str(path), f"https://www.youtube.com/watch?v={src['id']}"],
            check=True,
        )
    got = sha256(path)
    if src.get("sha256") and got != src["sha256"]:
        raise SystemExit(f"source hash mismatch: expected {src['sha256']}, got {got}")
    return path, got


def extract(h, wav):
    import av
    import soundfile as sf

    path, _ = fetch(h)
    chunks = []
    with av.open(str(path)) as c:
        rs = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
        for frame in c.decode(c.streams.audio[0]):
            chunks += [f.to_ndarray().reshape(-1) for f in rs.resample(frame)]
        chunks += [f.to_ndarray().reshape(-1) for f in rs.resample(None)]
    audio = np.concatenate(chunks)
    trim = h.get("trim", {})
    lo = int(trim.get("start", 0) * SAMPLE_RATE)
    hi = int(trim["end"] * SAMPLE_RATE) if trim.get("end") else len(audio)
    sf.write(str(wav), audio[lo:hi], SAMPLE_RATE, subtype="PCM_16", format="WAV")
    return wav
