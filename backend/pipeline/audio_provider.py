from dataclasses import dataclass
from pathlib import Path
import subprocess
from typing import Literal

import yt_dlp


@dataclass
class AcquireResult:
    audio_path: Path
    title: str
    artist: str
    duration_seconds: float


def acquire_audio(source_type: Literal["youtube", "upload"], source_value: str | Path, tmp_dir: Path) -> AcquireResult:
    """
    Acquire audio from a source and return the path to a WAV file.

    Args:
        source_type: "youtube" or "upload"
        source_value: YouTube URL string, or Path to an already-saved file
        tmp_dir: directory to store output files
    """
    if source_type == "youtube":
        return _acquire_from_youtube(str(source_value), tmp_dir)
    elif source_type == "upload":
        return _acquire_from_upload(Path(source_value), tmp_dir)
    else:
        raise ValueError(f"Unknown source_type: {source_type!r}")


def _acquire_from_youtube(url: str, tmp_dir: Path) -> AcquireResult:
    ydl_opts = {
        "format": "bestaudio/best",
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ],
        "postprocessor_args": {
            "FFmpegExtractAudio": ["-ar", "44100", "-ac", "1"],
        },
        "outtmpl": str(tmp_dir / "audio.%(ext)s"),
        "quiet": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)

    if info is None:
        raise RuntimeError(f"yt_dlp returned no info for URL: {url}")

    title = info.get("title", "Unknown Title")
    artist = info.get("uploader", "Unknown Artist")
    duration = float(info.get("duration", 0.0))

    # Try to get the actual output path from yt_dlp's result
    requested = info.get("requested_downloads")
    if requested and len(requested) > 0:
        audio_path = Path(requested[0]["filepath"])
    else:
        audio_path = tmp_dir / "audio.wav"

    if not audio_path.exists():
        raise RuntimeError(f"Expected audio file not found: {audio_path}")

    return AcquireResult(
        audio_path=audio_path,
        title=title,
        artist=artist,
        duration_seconds=duration,
    )


def _acquire_from_upload(source_path: Path, tmp_dir: Path) -> AcquireResult:
    """
    Convert an uploaded file to 44100 Hz mono WAV if not already WAV.
    Title and artist will be set by the caller from request params or filename.
    """
    output_path = tmp_dir / "audio.wav"

    # Convert to 44100 Hz mono WAV using ffmpeg
    result = subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(source_path),
            "-ar", "44100",
            "-ac", "1",
            str(output_path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg conversion failed: {result.stderr}")

    # Extract duration from the converted file
    duration = _get_duration(output_path)

    title = source_path.stem
    artist = "Unknown Artist"
    return AcquireResult(
        audio_path=output_path,
        title=title,
        artist=artist,
        duration_seconds=duration,
    )


def _get_duration(audio_path: Path) -> float:
    """Use ffprobe to get duration of a WAV file."""
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr}")
    try:
        return float(result.stdout.strip())
    except (ValueError, AttributeError):
        return 0.0
