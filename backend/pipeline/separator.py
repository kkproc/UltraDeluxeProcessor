from pathlib import Path
import subprocess

import torch
from demucs.separate import main as demucs_main

from backend.config import settings


def separate(audio_path: Path, tmp_dir: Path) -> Path:
    """
    Run Demucs vocal separation on audio_path.
    Returns path to the separated vocals.wav file.
    """
    cmd = [
        "--two-stems", "vocals",
        "-n", settings.DEMUCS_MODEL,
        "-o", str(tmp_dir),
        str(audio_path),
    ]
    if not torch.cuda.is_available():
        cmd = ["--device", "cpu"] + cmd

    demucs_main(cmd)

    stem_name = audio_path.stem
    vocals_path = tmp_dir / settings.DEMUCS_MODEL / stem_name / "vocals.wav"

    if not vocals_path.exists():
        raise RuntimeError(
            f"Demucs did not produce expected output at {vocals_path}. "
            f"Check that the model '{settings.DEMUCS_MODEL}' is installed and the input audio is valid."
        )

    return vocals_path
