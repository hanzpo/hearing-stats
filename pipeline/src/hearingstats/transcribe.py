from huggingface_hub import snapshot_download

from .common import WHISPER_REPO, WHISPER_REV, r3

SETTINGS = {
    "language": "en",
    "temperature": 0.0,
    "condition_on_previous_text": False,
    "word_timestamps": True,
    "hallucination_silence_threshold": 2.0,
}


def run(wav):
    import mlx_whisper

    model = snapshot_download(WHISPER_REPO, revision=WHISPER_REV)
    res = mlx_whisper.transcribe(str(wav), path_or_hf_repo=model, **SETTINGS)
    words = []
    for seg in res["segments"]:
        for w in seg.get("words", []):
            if w["word"].strip():
                words.append({"s": r3(w["start"]), "e": r3(w["end"]), "w": w["word"], "p": r3(w["probability"])})
    return {"model": WHISPER_REPO, "revision": WHISPER_REV, "settings": SETTINGS, "words": words}
