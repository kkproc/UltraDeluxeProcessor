from pathlib import Path

import crepe
import librosa
import numpy as np
import soundfile as sf

from backend.config import settings
from backend.models import SentenceGroup


def analyze(vocals_path: Path, sentences: list[SentenceGroup]) -> list[SentenceGroup]:
    """
    Run CREPE pitch detection on the full vocals file once,
    then assign per-word median pitch to each word in each sentence.
    """
    audio, sr = sf.read(str(vocals_path))
    # Ensure mono
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    audio = audio.astype(np.float32)

    times, frequencies, confidences, _ = crepe.predict(
        audio,
        sr,
        step_size=settings.CREPE_STEP_SIZE,
        model_capacity=settings.CREPE_MODEL,
        viterbi=True,
        verbose=0,
    )

    for sentence in sentences:
        for word in sentence.words:
            # Extract frames within [word.start, word.end]
            mask = (times >= word.start) & (times <= word.end)
            # Filter by confidence >= 0.5
            conf_mask = mask & (confidences >= 0.5)
            valid_freqs = frequencies[conf_mask]

            if len(valid_freqs) > 0:
                word.pitch_hz = float(np.median(valid_freqs))
            else:
                word.pitch_hz = None

    return sentences
