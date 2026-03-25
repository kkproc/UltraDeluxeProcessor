import asyncio
import re
import shutil
import sys
import threading
from pathlib import Path

from backend.config import settings
from backend.job_store import job_store
from backend.models import ProcessRequest
from backend.pipeline.audio_provider import acquire_audio
from backend.pipeline.separator import separate
from backend.pipeline.transcriber import transcribe
from backend.pipeline.sentence_splitter import split
from backend.pipeline.pitch_analyzer import analyze
from backend.pipeline.pitch_quantizer import quantize
from backend.pipeline.ultrastar_converter import convert

_semaphore = threading.Semaphore(settings.MAX_CONCURRENT_JOBS)


def _sanitize_name(s: str) -> str:
    """Strip filesystem-unsafe characters, preserve Unicode letters/digits."""
    # Remove chars that are problematic on most filesystems
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s).strip()


async def run_pipeline(job_id: str, params: ProcessRequest, source_type: str) -> None:
    """
    Run the full UltraStar processing pipeline for a job.

    Stages and progress weights:
      downloading  0→15%
      separating   15→40%
      transcribing 40→65%
      analyzing    65→80%
      converting   80→100%
    """
    loop = asyncio.get_running_loop()

    # Acquire concurrency slot
    await loop.run_in_executor(None, _semaphore.acquire)

    try:
        tmp_dir = Path(settings.TMP_DIR) / job_id

        # --- Stage 1: Acquire audio ---
        job_store.update_status(job_id, "running", "downloading", progress_pct=0)
        try:
            # For uploads, the router saves the file to tmp_dir/"source_file" before
            # calling run_pipeline — this is the agreed convention between router and orchestrator.
            source_value = (
                params.youtube_url if source_type == "youtube" else tmp_dir / "source_file"
            )
            acquire_result = await loop.run_in_executor(
                None,
                lambda: acquire_audio(
                    source_type=source_type,
                    source_value=source_value,
                    tmp_dir=tmp_dir,
                )
            )
        except Exception as e:
            job_store.set_failed(job_id, str(e), "downloading")
            return

        job_store.update_status(job_id, "running", "downloading", progress_pct=15)
        title = params.title or acquire_result.title
        artist = params.artist or acquire_result.artist

        # --- Stage 2: Separate vocals ---
        job_store.update_status(job_id, "running", "separating", progress_pct=15)
        try:
            vocals_path = await loop.run_in_executor(
                None,
                lambda: _separate_with_fallback(acquire_result.audio_path, tmp_dir)
            )
        except Exception as e:
            job_store.set_failed(job_id, str(e), "separating")
            return

        job_store.update_status(job_id, "running", "separating", progress_pct=40)

        # --- Stage 3: Transcribe ---
        job_store.update_status(job_id, "running", "transcribing", progress_pct=40)
        try:
            word_timestamps = await loop.run_in_executor(
                None,
                lambda: transcribe(vocals_path, params.whisper_model)
            )
        except Exception as e:
            job_store.set_failed(job_id, str(e), "transcribing")
            return

        job_store.update_status(job_id, "running", "transcribing", progress_pct=65)

        # --- Stage 4: Sentence split + pitch analyze + quantize ---
        job_store.update_status(job_id, "running", "analyzing", progress_pct=65)
        try:
            sentences = await loop.run_in_executor(
                None,
                lambda: split(word_timestamps)
            )
            sentences = await loop.run_in_executor(
                None,
                lambda: analyze(vocals_path, sentences)
            )
            sentences = await loop.run_in_executor(
                None,
                lambda: quantize(sentences)
            )
        except Exception as e:
            job_store.set_failed(job_id, str(e), "analyzing")
            return

        job_store.update_status(job_id, "running", "analyzing", progress_pct=80)

        # --- Stage 5: Convert to UltraStar format ---
        job_store.update_status(job_id, "running", "converting", progress_pct=80)
        try:
            # Build output folder: output/{Artist} - {Title}/
            sanitized_artist = _sanitize_name(artist) or "Unknown"
            sanitized_title = _sanitize_name(title) or "Unknown"
            folder_name = f"{sanitized_artist} - {sanitized_title}"
            output_folder = Path(settings.OUTPUT_DIR) / folder_name
            output_folder.mkdir(parents=True, exist_ok=True)

            # Assemble filenames (all share the folder_name prefix)
            txt_name = f"{folder_name}.txt"
            mp3_name = f"{folder_name}.mp3"
            mp4_name = f"{folder_name}.mp4"
            cover_ext = acquire_result.cover_path.suffix if acquire_result.cover_path else ".jpg"
            cover_name = f"{folder_name} [CO]{cover_ext}"

            # Build metadata for converter (only include media files that exist)
            converter_metadata = {
                "title": title,
                "artist": artist,
            }
            if acquire_result.mp3_path is not None:
                converter_metadata["mp3_filename"] = mp3_name
            if acquire_result.video_path is not None:
                converter_metadata["video_filename"] = mp4_name
            if acquire_result.cover_path is not None:
                converter_metadata["cover_filename"] = cover_name

            ultrastar_txt = await loop.run_in_executor(
                None,
                lambda: convert(sentences, converter_metadata)
            )
        except Exception as e:
            job_store.set_failed(job_id, str(e), "converting")
            return

        # Write txt (outside the conversion try block)
        result_path = output_folder / txt_name
        result_path.write_text(ultrastar_txt, encoding="utf-8")

        # Copy media files — failures are non-fatal (job still succeeds without them)
        for src, dst in [
            (acquire_result.mp3_path, output_folder / mp3_name),
            (acquire_result.video_path, output_folder / mp4_name),
            (acquire_result.cover_path, output_folder / cover_name),
        ]:
            if src is not None and src.exists():
                try:
                    shutil.copy2(src, dst)
                except Exception as copy_err:
                    print(f"[orchestrator] warning: failed to copy {src} → {dst}: {copy_err}", file=sys.stderr)

        job_store.set_result(
            job_id,
            result_path,
            metadata={
                "title": title,
                "artist": artist,
                "filename": txt_name,
                "output_folder": str(output_folder),
            },
        )

        # Schedule cleanup after TTL
        loop.call_later(settings.CLEANUP_TTL_SECONDS, lambda: _cleanup(job_id, tmp_dir))

    finally:
        _semaphore.release()


def _separate_with_fallback(audio_path: Path, tmp_dir: Path) -> Path:
    """
    Run Demucs separation, retrying on CUDA OOM with CPU fallback.
    """
    import torch

    try:
        return separate(audio_path, tmp_dir)
    except torch.cuda.OutOfMemoryError as oom:
        # GPU OOM — log it and retry on CPU
        import sys
        print(f"[orchestrator] CUDA OOM during separation ({oom}), retrying on CPU", file=sys.stderr)
        torch.cuda.empty_cache()
        return _separate_cpu_forced(audio_path, tmp_dir)


def _separate_cpu_forced(audio_path: Path, tmp_dir: Path) -> Path:
    """Run Demucs on CPU explicitly."""
    from demucs.separate import main as demucs_main
    cmd = [
        "--device", "cpu",
        "--two-stems", "vocals",
        "-n", settings.DEMUCS_MODEL,
        "-o", str(tmp_dir),
        str(audio_path),
    ]
    demucs_main(cmd)
    stem_name = audio_path.stem
    vocals_path = tmp_dir / settings.DEMUCS_MODEL / stem_name / "vocals.wav"
    if not vocals_path.exists():
        raise RuntimeError(f"Demucs CPU fallback did not produce expected output at {vocals_path}")
    return vocals_path


def _cleanup(job_id: str, tmp_dir: Path) -> None:
    """Remove temporary files for a completed job."""
    import shutil
    try:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
    except Exception as e:
        import sys
        print(f"[orchestrator] cleanup failed for job {job_id}: {e}", file=sys.stderr)
