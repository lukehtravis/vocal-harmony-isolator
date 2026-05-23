"""Shared helpers for the Vocal Harmony Pipeline.

This module is kept dependency-light at import time: heavyweight audio
libraries (pydub, soundfile, numpy) are imported lazily inside the functions
that use them, so ``python main.py --help`` works without the full stack
installed.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class PipelineError(Exception):
    """An expected, user-facing failure.

    ``main.py`` catches these and prints the message cleanly (no traceback).
    Use this for problems the user can act on (missing dependency, corrupt
    input, API failure) rather than programming bugs.
    """


# --- Time --------------------------------------------------------------------

def iso_now() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


def format_duration(seconds: float) -> str:
    """Format an elapsed duration like ``3m 12s`` or ``45s``."""
    minutes, secs = divmod(int(round(seconds)), 60)
    return f"{minutes}m {secs}s" if minutes else f"{secs}s"


# --- Logging -----------------------------------------------------------------

class _JsonFormatter(logging.Formatter):
    """Formats each log record as one JSON object per line.

    Structured logs are easy to grep locally and drop straight into a cloud
    log aggregator later (see the productization notes in the spec).
    """

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "stage": getattr(record, "stage", "pipeline"),
            "message": record.getMessage(),
        }
        data = getattr(record, "data", None)
        if data:
            entry["data"] = data
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


class _ConsoleFormatter(logging.Formatter):
    """Human-readable console output; flags WARNING/ERROR levels."""

    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        if record.levelno >= logging.ERROR:
            return f"ERROR: {message}"
        if record.levelno >= logging.WARNING:
            return f"WARNING: {message}"
        return message


def setup_logging(log_file: Path, verbose: bool = False) -> logging.Logger:
    """Configure and return the pipeline logger.

    Writes structured JSON lines to ``log_file`` (always at DEBUG level) and
    human-readable output to the console (INFO, or DEBUG when ``verbose``).
    """
    logger = logging.getLogger("harmony")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()  # avoid duplicate handlers if called twice

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console.setFormatter(_ConsoleFormatter())
    logger.addHandler(console)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(_JsonFormatter())
    logger.addHandler(file_handler)

    return logger


# --- Run directory -----------------------------------------------------------

def slugify(name: str) -> str:
    """Make a filesystem-safe slug from a song or file name."""
    slug = re.sub(r"[^\w\s-]", "", name).strip().lower()
    slug = re.sub(r"[\s_-]+", "-", slug)
    return slug or "song"


def make_run_dir(base_dir: Path, song_name: str) -> Path:
    """Create and return ``base_dir/{timestamp}_{song_name}/`` for this run."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = base_dir / f"{timestamp}_{slugify(song_name)}"
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


# --- Job manifest ------------------------------------------------------------
# Each run writes a manifest.json describing inputs, options, stage states and
# outputs. This job/result pattern keeps the CLI trivially convertible to an
# async job queue later (see the spec's productization notes).

def manifest_path(run_dir: Path) -> Path:
    """Return the path to the run manifest."""
    return run_dir / "manifest.json"


def write_manifest(run_dir: Path, manifest: dict) -> None:
    """Atomically write ``manifest`` to manifest.json in ``run_dir``."""
    target = manifest_path(run_dir)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    tmp.replace(target)


def read_manifest(run_dir: Path) -> dict:
    """Read and return the run manifest, or ``{}`` if none exists."""
    target = manifest_path(run_dir)
    if not target.exists():
        return {}
    return json.loads(target.read_text(encoding="utf-8"))


# --- Audio helpers -----------------------------------------------------------

def normalize_input_to_wav(
    input_path: Path, dest: Path, logger: logging.Logger
) -> Path:
    """Decode a supported input file to a standard WAV container at ``dest``.

    Produces ``00_original.wav`` — a lossless copy of the input. For lossy
    inputs (MP3/M4A) this avoids a second lossy round-trip in later stages.
    The audio content itself is not altered (no resampling, no gain changes).
    """
    try:
        from pydub import AudioSegment
    except ImportError as exc:
        raise PipelineError(
            "pydub is required to read audio. Install dependencies with "
            "`pip install -r requirements.txt`."
        ) from exc

    try:
        audio = AudioSegment.from_file(input_path)
    except Exception as exc:  # pydub surfaces a variety of decode errors
        raise PipelineError(
            f"Could not decode '{input_path.name}'. The file may be corrupt "
            f"or in an unsupported format, or ffmpeg may not be installed."
        ) from exc

    audio.export(dest, format="wav")
    logger.info(
        f"  Normalized input -> {dest.name} "
        f"({audio.frame_rate} Hz, {audio.channels} ch, "
        f"{len(audio) / 1000:.1f}s)"
    )
    return dest


def measure_dbfs(audio_path: Path) -> float:
    """Return the RMS level of an audio file in dBFS (0.0 == full scale).

    Returns ``-inf`` for a fully silent file.
    """
    import numpy as np
    import soundfile as sf

    data, _ = sf.read(str(audio_path))
    if data.size == 0:
        return float("-inf")
    rms = float(np.sqrt(np.mean(np.square(data.astype("float64")))))
    if rms <= 0.0:
        return float("-inf")
    return float(20.0 * np.log10(rms))


def open_in_file_browser(path: Path) -> None:
    """Open a folder in the OS file browser (best-effort, never raises)."""
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", str(path)], check=False)
        elif sys.platform.startswith("win"):
            subprocess.run(["explorer", str(path)], check=False)
        else:
            subprocess.run(["xdg-open", str(path)], check=False)
    except Exception:
        pass  # opening the folder is a convenience, never a failure
