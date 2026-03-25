from backend.config import settings
from backend.models import WordTimestamp, PitchedWord, SentenceGroup

_HARD_BREAK_CHARS = frozenset(".!?")
_SOFT_BREAK_CHARS = frozenset(",;:")


def split(words: list[WordTimestamp]) -> list[SentenceGroup]:
    """
    Group words into SentenceGroup objects based on punctuation and pauses.
    Punctuation is stripped from word text in output.
    """
    if not words:
        return []

    sentences: list[SentenceGroup] = []
    current: list[PitchedWord] = []

    def _flush(break_type: str) -> None:
        if current:
            sentences.append(SentenceGroup(words=list(current), break_type=break_type))
            current.clear()

    for i, w in enumerate(words):
        stripped = w.word.strip()
        # Determine break type from trailing punctuation
        last_char = stripped[-1] if stripped else ""
        text = stripped.rstrip("".join(_HARD_BREAK_CHARS | _SOFT_BREAK_CHARS)).strip()

        if not text:
            continue  # skip empty words after stripping

        pw = PitchedWord(
            word=text,
            start=w.start,
            end=w.end,
            pitch_hz=None,
            pitch_semitone=0,
        )
        current.append(pw)

        # Determine break type
        is_last = i == len(words) - 1
        next_gap = (
            words[i + 1].start - w.end
            if not is_last
            else settings.SENTENCE_PAUSE_THRESHOLD + 1.0  # force break at end
        )
        sentence_full = len(current) >= settings.MAX_SENTENCE_WORDS

        if last_char in _HARD_BREAK_CHARS or next_gap >= settings.SENTENCE_PAUSE_THRESHOLD or sentence_full:
            _flush("hard")
        elif last_char in _SOFT_BREAK_CHARS:
            _flush("soft")

    # Flush any remaining words
    _flush("none")

    return sentences
