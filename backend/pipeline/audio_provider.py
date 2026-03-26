from pathlib import Path
import subprocess
from typing import Literal

import yt_dlp

from backend.models import AcquireResult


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
    # Download MP4 video + thumbnail
    # android_vr client: no JS runtime required, no PO token required
    # noplaylist: ignore playlist/radio params in URL, download the single video only
    ydl_opts = {
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "outtmpl": str(tmp_dir / "video.%(ext)s"),
        "writethumbnail": True,
        "quiet": True,
        "noplaylist": True,
        "extractor_args": {"youtube": {"player_client": ["android_vr"]}},
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
    except Exception as e:
        raise RuntimeError(f"yt-dlp failed to download {url!r}: {e}") from e

    if info is None:
        raise RuntimeError(f"yt_dlp returned no info for URL: {url}")

    title = info.get("title", "Unknown Title")
    artist = info.get("uploader", "Unknown Artist")
    duration = float(info.get("duration", 0.0))

    # Find the downloaded video file
    mp4_path = tmp_dir / "video.mp4"
    if not mp4_path.exists():
        # Try other extensions yt-dlp may have used
        for f in tmp_dir.iterdir():
            if f.stem == "video" and f.suffix in (".mp4", ".mkv", ".webm"):
                mp4_path = f
                break
    if not mp4_path.exists():
        raise RuntimeError(f"Expected video file not found in {tmp_dir}")

    # Find thumbnail (yt-dlp writes video.jpg, video.webp, etc.)
    cover_path: Path | None = None
    thumb_jpg = tmp_dir / "video.jpg"
    thumb_webp = tmp_dir / "video.webp"
    if thumb_webp.exists():
        # Convert webp to jpeg
        cover_path = tmp_dir / "video_cover.jpg"
        result = subprocess.run(
            ["ffmpeg", "-y", "-i", str(thumb_webp), str(cover_path)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            cover_path = None  # thumbnail conversion failed, continue without it
    elif thumb_jpg.exists():
        cover_path = thumb_jpg
    else:
        # Look for any thumbnail file
        for f in tmp_dir.iterdir():
            if f.stem == "video" and f.suffix in (".jpg", ".jpeg", ".png"):
                cover_path = f
                break

    # Extract mono WAV from MP4 for pipeline processing
    wav_path = tmp_dir / "audio.wav"
    result = subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4_path), "-ar", "44100", "-ac", "1", str(wav_path)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg WAV extraction failed: {result.stderr}")

    # Extract MP3 from MP4 for UltraStar playback
    mp3_path = tmp_dir / "audio.mp3"
    result = subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp4_path), "-b:a", "192k", str(mp3_path)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg MP3 extraction failed: {result.stderr}")

    return AcquireResult(
        audio_path=wav_path,
        title=title,
        artist=artist,
        duration_seconds=duration,
        video_path=mp4_path,
        mp3_path=mp3_path,
        cover_path=cover_path,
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
