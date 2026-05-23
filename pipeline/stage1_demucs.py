"""Stage 1 — Instrument separation with Demucs.

Wraps Meta's open-source Demucs model (``htdemucs_ft`` by default) to split a
song into an isolated vocal stem and an instrumental ("no_vocals") stem.

Demucs is invoked as a subprocess so its heavy ML dependencies (torch, etc.)
never need to be importable by this module.
"""
from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from pathlib import Path

from config import NEAR_SILENT_DBFS
from pipeline.utils import PipelineError, measure_dbfs


def run_demucs(
    audio_path: Path,
    run_dir: Path,
    model: str,
    logger: logging.Logger,
) -> dict[str, Path]:
    """Separate ``audio_path`` into vocal and instrumental stems.

    Args:
        audio_path: Audio to process (typically the normalized 00_original.wav).
        run_dir: Run output directory. Results land here as ``01_vocals.wav``
            and ``01_no_vocals.wav``.
        model: Demucs model name, e.g. ``"htdemucs_ft"``.
        logger: The pipeline logger.

    Returns:
        ``{"vocals": Path, "no_vocals": Path}``.

    Raises:
        PipelineError: If Demucs is not installed, runs out of memory, or
            fails to produce the expected output files.
    """
    logger.info(f"[Stage 1] Separating instruments with Demucs ({model})...")

    # Demucs writes to {tmp_dir}/{model}/{track_stem}/{stem}.wav
    tmp_dir = run_dir / "_demucs_tmp"
    cmd = [
        sys.executable, "-m", "demucs",
        "--two-stems=vocals",
        "-n", model,
        "-o", str(tmp_dir),
        str(audio_path),
    ]
    logger.debug(f"  Command: {' '.join(cmd)}")

    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        if result.stderr:
            logger.debug(f"  Demucs output:\n{result.stderr.strip()}")
    except FileNotFoundError as exc:
        raise PipelineError(
            "Demucs is not installed. Run `pip install -r requirements.txt`."
        ) from exc
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "")
        lowered = stderr.lower()
        if "out of memory" in lowered or "killed" in lowered:
            hint = (
                " Demucs ran out of memory — it needs roughly 4 GB free. "
                "Try closing other apps or processing a shorter clip."
            )
        else:
            hint = f" See {run_dir / 'pipeline.log'} for the full error."
        logger.error(f"  Demucs failed.\n{stderr.strip()}")
        raise PipelineError(f"Demucs separation failed.{hint}") from exc

    # Locate the files Demucs produced.
    produced = tmp_dir / model / audio_path.stem
    src_vocals = produced / "vocals.wav"
    src_no_vocals = produced / "no_vocals.wav"
    if not src_vocals.exists() or not src_no_vocals.exists():
        raise PipelineError(
            f"Demucs finished but expected output was not found in {produced}. "
            f"See {run_dir / 'pipeline.log'} for details."
        )

    # Move the stems into the run directory under the pipeline naming scheme.
    dst_vocals = run_dir / "01_vocals.wav"
    dst_no_vocals = run_dir / "01_no_vocals.wav"
    shutil.move(str(src_vocals), str(dst_vocals))
    shutil.move(str(src_no_vocals), str(dst_no_vocals))
    shutil.rmtree(tmp_dir, ignore_errors=True)

    logger.info(f"  Vocal stem   -> {dst_vocals.name}")
    logger.info(f"  Instrumental -> {dst_no_vocals.name}")

    # Warn if the vocal stem is effectively silent — a likely sign that the
    # input had no vocals (e.g. an instrumental track).
    try:
        level = measure_dbfs(dst_vocals)
        logger.debug(f"  Vocal stem RMS level: {level:.1f} dBFS")
        if level < NEAR_SILENT_DBFS:
            logger.warning(
                f"Vocal stem is near-silent ({level:.1f} dBFS). "
                f"The input may contain no vocals."
            )
    except Exception as exc:  # measurement is advisory, never fatal
        logger.debug(f"  Could not measure vocal stem level: {exc}")

    return {"vocals": dst_vocals, "no_vocals": dst_no_vocals}
