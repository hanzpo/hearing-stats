from huggingface_hub import snapshot_download

from .common import THREADS, WHISPER_REPO, WHISPER_REV, r3

SETTINGS = {
    "language": "en",
    "beam_size": 5,
    "temperature": 0.0,
    "condition_on_previous_text": False,
    "word_timestamps": True,
    "hallucination_silence_threshold": 2.0,
    "vad_filter": False,
}


def run(wav):
    import ctranslate2
    from faster_whisper import WhisperModel

    device = "cuda" if ctranslate2.get_cuda_device_count() else "cpu"
    compute = "float16" if device == "cuda" else "int8"
    model = WhisperModel(
        snapshot_download(WHISPER_REPO, revision=WHISPER_REV),
        device=device, compute_type=compute, cpu_threads=THREADS, num_workers=1,
    )
    import soundfile as sf

    audio, _ = sf.read(str(wav), dtype="float32")
    segments, _ = model.transcribe(audio, **SETTINGS)
    words = []
    for seg in segments:
        for w in seg.words or []:
            if w.word.strip():
                words.append({"s": r3(w.start), "e": r3(w.end), "w": w.word, "p": r3(w.probability)})
    return {"model": WHISPER_REPO, "revision": WHISPER_REV, "device": device, "compute": compute, "threads": THREADS,
            "settings": SETTINGS, "words": words}
