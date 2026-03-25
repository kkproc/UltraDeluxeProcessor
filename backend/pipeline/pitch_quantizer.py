import statistics

import librosa
import numpy as np

from backend.config import settings
from backend.models import SentenceGroup


def quantize(sentences: list[SentenceGroup]) -> list[SentenceGroup]:
    """
    Normalize and bucket pitches per sentence into UltraStar semitone values.
    """
    for sentence in sentences:
        valid_midi = [
            librosa.hz_to_midi(w.pitch_hz)
            for w in sentence.words
            if w.pitch_hz is not None and w.pitch_hz > 0
        ]

        if not valid_midi:
            for w in sentence.words:
                w.pitch_semitone = 60  # C4 fallback
            continue

        min_m = min(valid_midi)
        max_m = max(valid_midi)

        # Monotone check
        if max_m - min_m < 0.5:
            norm = {
                i: 0.5
                for i, w in enumerate(sentence.words)
                if w.pitch_hz is not None and w.pitch_hz > 0
            }
        else:
            word_midi = {}
            for i, w in enumerate(sentence.words):
                if w.pitch_hz is not None and w.pitch_hz > 0:
                    word_midi[i] = librosa.hz_to_midi(w.pitch_hz)
            norm = {
                i: (midi - min_m) / (max_m - min_m)
                for i, midi in word_midi.items()
            }

        variance = np.var(list(norm.values())) if norm else 0.0

        # Bucket offsets
        if variance < settings.PITCH_VARIANCE_THRESHOLD:
            buckets = [(0.5, 0), (1.0, 6)]  # 2-bucket mode
        else:
            buckets = [(0.25, 0), (0.5, 4), (0.75, 7), (1.0, 12)]  # 4-bucket mode

        def _bucket(n: float) -> int:
            for threshold, offset in buckets:
                if n < threshold:
                    return offset
            return buckets[-1][1]

        base_midi = max(48, min(72, round(statistics.median(valid_midi))))

        for i, w in enumerate(sentence.words):
            if i in norm:
                w.pitch_semitone = base_midi + _bucket(norm[i])
            else:
                w.pitch_semitone = base_midi

    return sentences
