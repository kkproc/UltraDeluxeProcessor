from functools import lru_cache
from pathlib import Path

import whisper_timestamped as whisper

from backend.models import WordTimestamp


@lru_cache(maxsize=4)
def _load_model(model_name: str):
    # HuggingFace model IDs contain a slash (e.g. "openai/whisper-large-v3-turbo")
    # and require the transformers backend
    backend = "transformers" if "/" in model_name else "openai-whisper"
    return whisper.load_model(model_name, backend=backend)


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
