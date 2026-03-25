from functools import lru_cache
from pathlib import Path

import whisper_timestamped as whisper

from backend.models import WordTimestamp


@lru_cache(maxsize=4)
def _load_model(model_name: str):
    return whisper.load_model(model_name)


def transcribe(vocals_path: Path, model_name: str) -> list[WordTimestamp]:
    """
    Transcribe vocals using whisper-timestamped.
    Returns a flat list of WordTimestamp objects.
    """
    model = _load_model(model_name)
    audio = whisper.load_audio(str(vocals_path))
    result = whisper.transcribe(model, audio)

    words: list[WordTimestamp] = []
    for segment in result.get("segments", []):
        for word in segment.get("words", []):
            words.append(
                WordTimestamp(
                    word=word["text"],
                    start=float(word["start"]),
                    end=float(word["end"]),
                    confidence=float(word.get("probability", 0.0)),
                )
            )
    return words
