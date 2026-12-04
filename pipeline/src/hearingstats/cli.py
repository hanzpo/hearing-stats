import argparse
import platform
import re
import shutil
import tempfile
from importlib.metadata import version
from pathlib import Path

from . import media
from .common import SITE_DATA, load_hearing, out_dir, r3, read_json, sha256, write_json

PACKAGES = ["faster-whisper", "ctranslate2", "av", "torch", "pyannote.audio", "numpy"]
STAGES = ["audio", "transcribe", "diarize", "stats"]


def env_info():
    return {
        "python": platform.python_version(),
        "machine": platform.machine(),
        "system": platform.system(),
        "packages": {p: version(p) for p in PACKAGES},
        "gpu": gpu_name(),
    }


def gpu_name():
    import torch
    return torch.cuda.get_device_name(0) if torch.cuda.is_available() else None


def manifest_path(slug):
    return out_dir(slug) / "manifest.json"


def record(slug, stage, files):
    path = manifest_path(slug)
    m = read_json(path) if path.exists() else {"stages": {}}
    m["env"] = env_info()
    m["stages"][stage] = {f.name: sha256(f) for f in files}
    write_json(path, m)


def stage_audio(h, od):
    _, src_hash = media.fetch(h)
    return [media.extract(h, od / "audio.wav")], {"source_sha256": src_hash}


def stage_transcribe(h, od):
    from . import transcribe
    path = od / "words.json"
    write_json(path, transcribe.run(od / "audio.wav"))
    return [path], {}


def stage_diarize(h, od):
    from . import diarize
    path = od / "diarization.json"
    write_json(path, diarize.run(od / "audio.wav", h.get("num_speakers")))
    return [path], {}


def stage_stats(h, od):
    from . import stats
    path = od / "stats.json"
    write_json(path, stats.compute(h, read_json(od / "words.json"), read_json(od / "diarization.json")))
    return [path], {}


RUN = {"audio": stage_audio, "transcribe": stage_transcribe, "diarize": stage_diarize, "stats": stage_stats}


def run(slug, stages, od=None):
    h = load_hearing(slug)
    od = od or out_dir(slug)
    for st in stages:
        print(f"[{slug}] {st}", flush=True)
        files, _ = RUN[st](h, od)
        if od == out_dir(slug):
            record(slug, st, files)


def summary(data):
    wit = {k for k, v in data["people"].items() if v["role"] == "witness"}
    qs = sum(r["questioner_seconds"] for r in data["rounds"])
    ws = sum(r["witness_seconds"] for r in data["rounds"])
    return {
        "share": r3(ws / (ws + qs)) if ws + qs else 0,
        "by_questioners": sum(1 for x in data["interruptions"] if x["of"] in wit and x["by"] not in wit),
        "by_witness": sum(1 for x in data["interruptions"] if x["by"] in wit),
        "rounds": len(data["rounds"]),
    }


def export(slug):
    h = load_hearing(slug)
    st = read_json(out_dir(slug) / "stats.json")
    m = read_json(manifest_path(slug))
    data = {
        "slug": slug,
        "title": h["title"],
        "date": str(h["date"]),
        "committee": h["committee"],
        "chamber": h.get("chamber", "senate"),
        "source": {k: h["source"][k] for k in ("kind", "id", "publisher")},
        "offset": h.get("trim", {}).get("start", 0),
        "notes": h.get("site_notes", []),
        "people": {k: {**v, **st["people"].get(k, {})} for k, v in h["people"].items()},
        "unknown": st["people"].get("unknown"),
        **{k: st[k] for k in ("rules", "duration", "questioning_start", "exclude", "rounds", "interruptions", "turns")},
        "manifest": m["stages"],
    }
    for n in h.get("round_notes", []):
        for r in data["rounds"]:
            if r["s"] <= n["at"] < r["e"]:
                r["note"] = n["note"]
    SITE_DATA.mkdir(parents=True, exist_ok=True)
    write_json(SITE_DATA / f"{slug}.json", data)
    idx_path = SITE_DATA / "index.json"
    idx = read_json(idx_path) if idx_path.exists() else []
    idx = [x for x in idx if x["slug"] != slug] + [{
        "slug": slug, "title": h["title"], "date": str(h["date"]), "committee": h["committee"], "chamber": h.get("chamber", "senate"),
        "witnesses": [v["name"] for v in h["people"].values() if v["role"] == "witness"],
        **summary(data),
        "source": data["source"],
        "manifest": data["manifest"],
    }]
    if h.get("official_transcript"):
        from .validate import accuracy
        acc = accuracy(slug)
        idx[-1]["accuracy"] = {
            "official_transcript": h["official_transcript"],
            "max_error": r3(acc["max_error"]),
            "official_words": acc["official_words"],
            "our_words": acc["our_words"],
        }
    write_json(idx_path, sorted(idx, key=lambda x: x["date"], reverse=True))
    print(f"wrote {SITE_DATA / f'{slug}.json'}")


def review(slug):
    od = out_dir(slug)
    words = read_json(od / "words.json")["words"]
    diar = read_json(od / "diarization.json")
    from .stats import assign_words, merge_turns, transcript_turns
    excl = [{"s": s["s"], "e": s["e"], "p": s["spk"]} for s in diar["exclusive"]]
    turns = transcript_turns(assign_words(words, sorted(excl, key=lambda x: x["s"])))
    total = {}
    for t in merge_turns(excl, 0.5):
        total[t["p"]] = total.get(t["p"], 0.0) + t["e"] - t["s"]
    for spk in sorted(total, key=lambda k: -total[k]):
        mine = [t for t in turns if t["p"] == spk]
        print(f"\n=== {spk}  {total[spk] / 60:.1f} min  {len(mine)} turns")
        for t in sorted(mine, key=lambda t: -(t["e"] - t["s"]))[:3]:
            print(f"  [{t['s']:.0f}s] {t['text'][:220]}")
        first = min((t["s"] for t in mine if t["e"] - t["s"] > 8), default=None)
        if first is not None:
            before = " ".join(t["text"] for t in turns if first - 40 <= t["s"] < first and t["p"] != spk)
            names = re.findall(r"(?:Senator|Chairman|Chair|Ranking Member|Mr\.|Ms\.)\s+[A-Z][\w'-]+", before)
            print(f"  addressed before first long turn ({first:.0f}s): {names[-3:]}")


def verify(slug):
    m = read_json(manifest_path(slug))
    h = load_hearing(slug)
    with tempfile.TemporaryDirectory() as tmp:
        od = Path(tmp)
        bad = 0
        missing = [s for s in STAGES[:3] if s not in m["stages"]]
        if missing:
            print(f"missing stages: {missing}")
            raise SystemExit(1)
        for st in [s for s in STAGES if s in m["stages"]]:
            if st == "stats":
                for f in ("words.json", "diarization.json"):
                    if not (od / f).exists():
                        shutil.copy(out_dir(slug) / f, od / f)
            print(f"[verify] {st}", flush=True)
            files, _ = RUN[st](h, od)
            for f in files:
                want = m["stages"].get(st, {}).get(f.name)
                got = sha256(f)
                ok = want == got
                bad += not ok
                print(f"  {f.name}: {'same' if ok else f'DIFFERENT {want} -> {got}'}")
        raise SystemExit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser(prog="hs")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "review", "export", "verify", "validate", "match"):
        p = sub.add_parser(name)
        p.add_argument("slug")
        if name == "run":
            p.add_argument("--stages", default=",".join(STAGES))
    a = ap.parse_args()
    if a.cmd == "run":
        run(a.slug, a.stages.split(","))
    elif a.cmd == "review":
        review(a.slug)
    elif a.cmd == "export":
        export(a.slug)
    elif a.cmd == "verify":
        verify(a.slug)
    elif a.cmd == "validate":
        from .validate import compare
        compare(a.slug)
    elif a.cmd == "match":
        from .validate import match
        match(a.slug)
