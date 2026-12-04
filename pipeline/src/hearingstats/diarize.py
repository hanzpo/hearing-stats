from .common import PYANNOTE_REPO, PYANNOTE_REV, SAMPLE_RATE, r3

THREADS = 8


def run(wav, num_speakers=None):
    import soundfile as sf
    import torch
    from pyannote.audio import Pipeline

    torch.manual_seed(0)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(THREADS)

    pipe = Pipeline.from_pretrained(PYANNOTE_REPO, revision=PYANNOTE_REV)
    pipe.to(torch.device("cpu"))
    data, sr = sf.read(str(wav), dtype="float32")
    assert sr == SAMPLE_RATE
    audio = {"waveform": torch.from_numpy(data)[None], "sample_rate": sr}
    kw = {"num_speakers": num_speakers} if num_speakers else {}
    out = pipe(audio, **kw)

    def segs(ann):
        rows = [{"s": r3(t.start), "e": r3(t.end), "spk": spk} for t, spk in ann]
        return sorted(rows, key=lambda r: (r["s"], r["e"], r["spk"]))

    return {
        "model": PYANNOTE_REPO,
        "revision": PYANNOTE_REV,
        "threads": THREADS,
        "device": "cpu",
        "num_speakers": num_speakers,
        "segments": segs(out.speaker_diarization),
        "exclusive": segs(out.exclusive_speaker_diarization),
    }
