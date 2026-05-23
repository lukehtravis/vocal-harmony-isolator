"""Central configuration for the Vocal Harmony Pipeline.

Settings are loaded from a ``.env`` file at the project root (see
``.env.example``) with sensible fallbacks. Stage 1 (Demucs) needs no API
keys, so a missing ``.env`` file is not an error.

Import the values you need directly, e.g. ``from config import DEMUCS_MODEL``.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# --- Paths -------------------------------------------------------------------
# The project root is the directory that contains this file.
PROJECT_ROOT = Path(__file__).resolve().parent

# Load environment variables from .env at the project root, if present.
load_dotenv(PROJECT_ROOT / ".env")


def _resolve_dir(raw: str) -> Path:
    """Resolve a possibly-relative directory against the project root."""
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


# --- Supported formats -------------------------------------------------------
SUPPORTED_INPUT_FORMATS = {".mp3", ".wav", ".flac", ".m4a"}
SUPPORTED_OUTPUT_FORMATS = {"wav", "flac"}

# --- Stage 1: Demucs ---------------------------------------------------------
# htdemucs_ft is the fine-tuned variant — best separation quality.
DEMUCS_MODEL = os.getenv("DEMUCS_MODEL", "htdemucs_ft")

# --- Output ------------------------------------------------------------------
OUTPUT_BASE_DIR = _resolve_dir(os.getenv("OUTPUT_BASE_DIR", "output"))

DEFAULT_OUTPUT_FORMAT = os.getenv("DEFAULT_OUTPUT_FORMAT", "flac").lower()
if DEFAULT_OUTPUT_FORMAT not in SUPPORTED_OUTPUT_FORMATS:
    DEFAULT_OUTPUT_FORMAT = "flac"

# --- API keys (consumed by later stages) ------------------------------------
# Map of service name -> key. Values are None until a real .env is provided.
API_KEYS: dict[str, str | None] = {
    "lalal": os.getenv("LALAL_API_KEY"),
    "nutifai": os.getenv("NUTIFAI_API_KEY"),
    "songscription": os.getenv("SONGSCRIPTION_API_KEY"),
}

_ENV_VAR_NAMES = {
    "lalal": "LALAL_API_KEY",
    "nutifai": "NUTIFAI_API_KEY",
    "songscription": "SONGSCRIPTION_API_KEY",
}

# --- Tuning ------------------------------------------------------------------
# A vocal stem whose RMS level falls below this (in dBFS) is treated as
# effectively silent — a sign the input probably had no vocals.
NEAR_SILENT_DBFS = -50.0


def require_api_key(service: str) -> str:
    """Return the API key for ``service`` or raise a clear error if it is unset.

    Args:
        service: One of ``"lalal"``, ``"nutifai"``, ``"songscription"``.

    Raises:
        RuntimeError: If no key is configured for the service.
    """
    key = API_KEYS.get(service)
    if not key:
        env_name = _ENV_VAR_NAMES.get(service, f"{service.upper()}_API_KEY")
        raise RuntimeError(
            f"Missing API key for '{service}'. Add {env_name} to your .env "
            f"file (copy .env.example to .env to get started)."
        )
    return key
