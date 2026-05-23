"""Stage 3 — Notation transcription.

STATUS: PLANNED (Phase C — not yet implemented).

Transcribes each vocal stem to musical notation, exporting both PDF and
MusicXML. The primary tool is the NutifAI REST API; Songscription is the
fallback.

This module is intentionally a stub. The ``run_transcription`` signature is
final, so Phase C can fill in the implementation without any change to the
pipeline orchestration in ``main.py``.
"""
from __future__ import annotations

import logging
from pathlib import Path

# Flag the orchestrator can check. Flip to True when Phase C lands.
IMPLEMENTED = False


def run_transcription(
    stems: dict[str, Path],
    run_dir: Path,
    tool: str,
    logger: logging.Logger,
) -> dict[str, Path]:
    """Transcribe vocal stems to notation (PDF + MusicXML).

    Args:
        stems: Mapping of layer name -> audio Path, e.g.
            ``{"lead": Path(...), "backing": Path(...)}``.
        run_dir: Run output directory. Notation files land here as
            ``03_<layer>.pdf`` and ``03_<layer>.musicxml``.
        tool: ``"nutifai"`` or ``"songscription"``.
        logger: The pipeline logger.

    Returns:
        Mapping of output label -> Path for each generated notation file.
    """
    raise NotImplementedError(
        "Stage 3 (notation transcription) is planned for Phase C. "
        "Use --skip-stage3 for now."
    )
