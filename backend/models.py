"""Internal pipeline dataclasses and Pydantic API schemas."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel


# ============================================================================
# Internal Pipeline Dataclasses (not Pydantic — used only inside pipeline)
# ============================================================================


@dataclass
class WordTimestamp:
    """Whisper output: raw word with timing and confidence."""

    word: str  # raw text including punctuation
    start: float  # seconds
    end: float  # seconds
    confidence: float  # whisper per-word probability


@dataclass
class PitchedWord:
    """Word with assigned pitch (from CREPE)."""

    word: str
    start: float
    end: float
    pitch_hz: float | None
    pitch_semitone: int  # final quantized UltraStar semitone


@dataclass
class SentenceGroup:
    """Grouped words forming a sentence."""

    words: list[PitchedWord]
    break_type: Literal["hard", "soft", "none"]  # what follows this sentence


@dataclass
class AcquireResult:
    """Audio acquisition result with media paths."""

    audio_path: Path        # WAV for pipeline processing
    title: str
    artist: str
    duration_seconds: float
    video_path: Path | None = None   # MP4 original video
    mp3_path: Path | None = None     # MP3 for UltraStar playback
    cover_path: Path | None = None   # thumbnail image


# ============================================================================
# Pydantic API Schemas
# ============================================================================


class ProcessRequest(BaseModel):
    """Request to process a new song."""

    youtube_url: str
    title: str | None = None
    artist: str | None = None
    whisper_model: str = "openai/whisper-large-v3-turbo"


class JobResult(BaseModel):
    """Result data of a completed job."""

    download_url: str
    filename: str
    metadata: dict


class JobResponse(BaseModel):
    """Polymorphic job status response — all fields optional except job_id and status."""

    job_id: str
    status: str  # pending | running | done | failed
    stage_detail: str | None = None
    progress_pct: int | None = None
    result: JobResult | None = None
    error: str | None = None
    failed_stage: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
