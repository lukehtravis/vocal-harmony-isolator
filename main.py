"""Vocal Harmony Pipeline — CLI entrypoint.

Examples:
    python main.py run input.mp3
    python main.py run input.mp3 --skip-stage2
    python main.py run input.mp3 --format wav --open-output

Run ``python main.py run --help`` to see every option.

Current status: Phase A — input normalization and Stage 1 (Demucs instrument
separation) are implemented. Stages 2 and 3 are stubbed; the pipeline runs
them, reports that they are not yet implemented, and continues.
"""
from __future__ import annotations

import time
from enum import Enum
from pathlib import Path
from typing import Optional

import typer

import config
from pipeline import __version__, stage1_demucs, stage2_harmony, stage3_notation
from pipeline.utils import (
    PipelineError,
    format_duration,
    iso_now,
    make_run_dir,
    normalize_input_to_wav,
    open_in_file_browser,
    setup_logging,
    write_manifest,
)

app = typer.Typer(
    help="Separate vocal harmonies from a song and transcribe them to notation.",
    add_completion=False,
)


class Stage2Tool(str, Enum):
    """Tool selection for Stage 2 (lead/backing split)."""
    lalal = "lalal"
    manual = "manual"


class Stage3Tool(str, Enum):
    """Tool selection for Stage 3 (notation transcription)."""
    nutifai = "nutifai"
    songscription = "songscription"


class OutputFormat(str, Enum):
    """Audio format for final deliverables."""
    wav = "wav"
    flac = "flac"


@app.callback()
def _main() -> None:
    """Vocal Harmony Pipeline — separate and transcribe vocal harmonies."""
    # An empty callback keeps `run` as an explicit subcommand even though it
    # is currently the only command.


@app.command()
def run(
    input_file: Path = typer.Argument(
        ...,
        exists=True,
        dir_okay=False,
        readable=True,
        help="Path to the input song (MP3, WAV, FLAC, or M4A).",
    ),
    skip_stage1: bool = typer.Option(
        False, "--skip-stage1",
        help="Skip Demucs — use if you already have a clean vocal stem.",
    ),
    skip_stage2: bool = typer.Option(
        False, "--skip-stage2",
        help="Skip the lead/backing split.",
    ),
    skip_stage3: bool = typer.Option(
        False, "--skip-stage3",
        help="Skip notation transcription (audio only, no notation).",
    ),
    stage2_tool: Stage2Tool = typer.Option(
        Stage2Tool.lalal, "--stage2-tool",
        help="Force a specific Stage 2 tool.",
    ),
    stage3_tool: Stage3Tool = typer.Option(
        Stage3Tool.nutifai, "--stage3-tool",
        help="Force a specific Stage 3 tool.",
    ),
    output_dir: Optional[Path] = typer.Option(
        None, "--output-dir",
        help="Override the base output directory.",
    ),
    output_format: OutputFormat = typer.Option(
        OutputFormat(config.DEFAULT_OUTPUT_FORMAT), "--format",
        help="Audio format for final deliverables.",
    ),
    open_output: bool = typer.Option(
        False, "--open-output",
        help="Open the output folder when finished.",
    ),
    verbose: bool = typer.Option(
        False, "--verbose",
        help="Enable detailed (debug) logging.",
    ),
) -> None:
    """Run the harmony pipeline on INPUT_FILE."""
    # --- Validate input ------------------------------------------------------
    suffix = input_file.suffix.lower()
    if suffix not in config.SUPPORTED_INPUT_FORMATS:
        supported = ", ".join(sorted(config.SUPPORTED_INPUT_FORMATS))
        typer.echo(
            f"Unsupported input format '{suffix or input_file.name}'. "
            f"Supported formats: {supported}.",
            err=True,
        )
        raise typer.Exit(code=1)

    # --- Set up the run directory & logging ----------------------------------
    base_dir = output_dir if output_dir is not None else config.OUTPUT_BASE_DIR
    run_dir = make_run_dir(base_dir, input_file.stem)
    log_file = run_dir / "pipeline.log"
    logger = setup_logging(log_file, verbose=verbose)

    started = time.time()
    logger.info(f"Vocal Harmony Pipeline v{__version__}")
    logger.info(f"Input:  {input_file}")
    logger.info(f"Output: {run_dir}")
    logger.info("")

    # --- Initialize the run manifest -----------------------------------------
    manifest: dict = {
        "version": __version__,
        "input_file": str(input_file.resolve()),
        "run_dir": str(run_dir),
        "started_at": iso_now(),
        "options": {
            "skip_stage1": skip_stage1,
            "skip_stage2": skip_stage2,
            "skip_stage3": skip_stage3,
            "stage2_tool": stage2_tool.value,
            "stage3_tool": stage3_tool.value,
            "output_format": output_format.value,
        },
        "stages": {},
        "outputs": {},
        "status": "running",
    }
    write_manifest(run_dir, manifest)

    try:
        # --- Normalize input -> 00_original.wav ------------------------------
        original = run_dir / "00_original.wav"
        normalize_input_to_wav(input_file, original, logger)
        manifest["outputs"]["original"] = str(original)
        write_manifest(run_dir, manifest)

        # --- Stage 1: instrument separation ----------------------------------
        if skip_stage1:
            logger.info("[Stage 1] Skipped (--skip-stage1).")
            manifest["stages"]["stage1"] = "skipped"
        else:
            stems = stage1_demucs.run_demucs(
                original, run_dir, config.DEMUCS_MODEL, logger
            )
            manifest["stages"]["stage1"] = "completed"
            manifest["outputs"]["vocals"] = str(stems["vocals"])
            manifest["outputs"]["no_vocals"] = str(stems["no_vocals"])
        write_manifest(run_dir, manifest)

        # --- Stage 2: lead/backing split (stub) ------------------------------
        if skip_stage2:
            logger.info("[Stage 2] Skipped (--skip-stage2).")
            manifest["stages"]["stage2"] = "skipped"
        else:
            try:
                stage2_harmony.run_harmony_split(
                    run_dir / "01_vocals.wav", run_dir,
                    stage2_tool.value, logger,
                )
                manifest["stages"]["stage2"] = "completed"
            except NotImplementedError as exc:
                logger.warning(f"[Stage 2] {exc}")
                manifest["stages"]["stage2"] = "not_implemented"
        write_manifest(run_dir, manifest)

        # --- Stage 3: notation transcription (stub) --------------------------
        if skip_stage3:
            logger.info("[Stage 3] Skipped (--skip-stage3).")
            manifest["stages"]["stage3"] = "skipped"
        else:
            try:
                stage3_notation.run_transcription(
                    {}, run_dir, stage3_tool.value, logger
                )
                manifest["stages"]["stage3"] = "completed"
            except NotImplementedError as exc:
                logger.warning(f"[Stage 3] {exc}")
                manifest["stages"]["stage3"] = "not_implemented"
        write_manifest(run_dir, manifest)

    except PipelineError as exc:
        # Expected, user-actionable failure — print cleanly, no traceback.
        logger.error(str(exc))
        manifest["status"] = "failed"
        manifest["error"] = str(exc)
        manifest["finished_at"] = iso_now()
        write_manifest(run_dir, manifest)
        raise typer.Exit(code=1)
    except Exception as exc:  # unexpected — log the full traceback
        logger.exception(f"Unexpected error: {exc}")
        manifest["status"] = "failed"
        manifest["error"] = repr(exc)
        manifest["finished_at"] = iso_now()
        write_manifest(run_dir, manifest)
        raise typer.Exit(code=1)

    # --- Finish --------------------------------------------------------------
    elapsed = time.time() - started
    manifest["status"] = "completed"
    manifest["finished_at"] = iso_now()
    manifest["elapsed_seconds"] = round(elapsed, 1)
    write_manifest(run_dir, manifest)

    logger.info("")
    logger.info(f"Done in {format_duration(elapsed)}.")
    logger.info(f"Results: {run_dir}")

    if open_output:
        open_in_file_browser(run_dir)


if __name__ == "__main__":
    app()
