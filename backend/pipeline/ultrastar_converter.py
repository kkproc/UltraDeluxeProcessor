from backend.config import settings
from backend.models import SentenceGroup


def convert(sentences: list[SentenceGroup], metadata: dict) -> str:
    """
    Convert pitched sentences to UltraStar Deluxe .txt format.

    Uses fixed BPM=480 (BEAT_MS=125ms per beat).
    """
    if not sentences or not sentences[0].words:
        raise ValueError("No sentences to convert")

    gap_ms = sentences[0].words[0].start * 1000.0

    lines: list[str] = []

    # Header
    title = metadata.get("title", "Unknown")
    artist = metadata.get("artist", "Unknown")
    lines.append(f"#TITLE:{title}")
    lines.append(f"#ARTIST:{artist}")
    mp3_filename = metadata.get("mp3_filename", "audio.mp3")
    lines.append(f"#MP3:{mp3_filename}")
    video_filename = metadata.get("video_filename")
    if video_filename:
        lines.append(f"#VIDEO:{video_filename}")
    cover_filename = metadata.get("cover_filename")
    if cover_filename:
        lines.append(f"#COVER:{cover_filename}")
    lines.append(f"#BPM:{settings.BPM}")
    lines.append(f"#GAP:{gap_ms:.0f}")

    for sentence in sentences:
        # Compute beat positions for each word
        beat_words = []
        for w in sentence.words:
            start_beat = round((w.start * 1000.0 - gap_ms) / settings.BEAT_MS)
            duration_beats = max(1, round((w.end - w.start) * 1000.0 / settings.BEAT_MS))
            beat_words.append((w, start_beat, duration_beats))

        # Overlap resolution: backward pass
        for i in range(len(beat_words) - 2, -1, -1):
            w_cur, start_cur, dur_cur = beat_words[i]
            w_next, start_next, _ = beat_words[i + 1]
            if start_cur + dur_cur > start_next:
                new_dur = max(1, start_next - start_cur)
                beat_words[i] = (w_cur, start_cur, new_dur)

        # Emit note lines
        for w, start_beat, duration_beats in beat_words:
            lines.append(f": {start_beat} {duration_beats} {w.pitch_semitone} {w.word}")

        # Emit line break marker for hard breaks
        if sentence.break_type == "hard" and beat_words:
            last_w, last_start, last_dur = beat_words[-1]
            break_beat = last_start + last_dur + 1
            lines.append(f"- {break_beat}")
        # Note: break_type="soft" intentionally produces no separator line per spec.
        # Only hard breaks emit "- {beat}" markers in UltraStar format.

    lines.append("E")
    return "\n".join(lines)
