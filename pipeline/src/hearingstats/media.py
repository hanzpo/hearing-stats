import subprocess

from .common import RAW, SAMPLE_RATE, sha256


def raw_path(h):
    src = h["source"]
    return RAW / f"{h['slug']}.{src['ext']}"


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


def ffmpeg_version():
    out = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, check=True).stdout
    return out.splitlines()[0]


def extract(h, wav):
    path, _ = fetch(h)
    trim = h.get("trim", {})
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(path)]
    if trim.get("start"):
        cmd += ["-ss", str(trim["start"])]
    if trim.get("end"):
        cmd += ["-t", str(trim["end"] - trim.get("start", 0))]
    cmd += ["-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
            "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(wav)]
    subprocess.run(cmd, check=True)
    return wav
