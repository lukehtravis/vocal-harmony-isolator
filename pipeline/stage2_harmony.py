"""Stage 2 — Lead vs. backing harmony separation.

STATUS: PLANNED (Phase B — not yet implemented).

Splits the isolated vocal stem from Stage 1 into a lead vocal and a
backing-harmony layer. The primary tool is the LALAL.AI REST API; a manual
SpectraLayers export is the fallback.

This module is intentionally a stub. The ``run_harmony_split`` signature is
final, so Phase B can fill in the implementation without any change to the
pipeline orchestration in ``main.py``.
"""
from __future__ import annotations

import logging
from pathlib import Path

# Flag the orchestrator can check. Flip to True when Phase B lands.
IMPLEMENTED = False


def run_harmony_split(
    vocals_path: Path,
    run_dir: Path,
    tool: str,
    logger: logging.Logger,
) -> dict[str, Path]:
    """Split a vocal stem into lead and backing layers.

    Args:
        vocals_path: The isolated vocal stem from Stage 1 (``01_vocals.wav``).
        run_dir: Run output directory. Results will land here as
            ``02_lead.wav`` and ``02_backing.wav``.
        tool: ``"lalal"`` (LALAL.AI API) or ``"manual"`` (SpectraLayers).
        logger: The pipeline logger.

    Returns:
        ``{"lead": Path, "backing": Path}``.
    """
    raise NotImplementedError(
        "Stage 2 (lead/backing split) is planned for Phase B. "
        "Use --skip-stage2 for now."
    )
