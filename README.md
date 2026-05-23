# Vocal Harmony Isolator

A local command-line tool that takes a song and separates its vocal
harmonies — splitting voices into isolated audio files and, eventually,
exporting musical notation for each.

## Pipeline

The tool runs in three stages:

| Stage | Goal | Tool | Status |
| :---- | :--- | :--- | :----- |
| 1 | Strip instruments from the mix | Demucs (`htdemucs_ft`) | Implemented |
| 2 | Split lead vs. backing harmonies | LALAL.AI API / SpectraLayers | Planned (Phase B) |
| 3 | Transcribe each layer to notation | NutifAI / Songscription | Planned (Phase C) |

This repository currently covers **Phase A**: input normalization and Stage 1
(instrument separation). Stages 2 and 3 are stubbed — the pipeline runs them,
reports that they are not yet implemented, and continues.

## Requirements

- **Python 3.11+**
- **ffmpeg** — required to decode MP3/M4A input (`brew install ffmpeg` on macOS).
- ~4 GB of free RAM for Demucs. A GPU (Apple Silicon / CUDA) makes Stage 1
  much faster but is not required.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env        # API keys are only needed for Stages 2 and 3
```

The first Demucs run downloads model weights (~300 MB), cached afterward.

## Usage

```bash
python main.py run input.mp3
python main.py run input.mp3 --skip-stage1     # already have a vocal stem
python main.py run input.mp3 --format wav      # WAV instead of FLAC
python main.py run input.mp3 --open-output     # open the results folder
python main.py run --help                      # all options
```

### Options

| Flag | Description |
| :--- | :---------- |
| `--skip-stage1` | Skip Demucs instrument separation |
| `--skip-stage2` | Skip the lead/backing split |
| `--skip-stage3` | Skip notation transcription |
| `--stage2-tool [lalal\|manual]` | Force a Stage 2 tool |
| `--stage3-tool [nutifai\|songscription]` | Force a Stage 3 tool |
| `--output-dir PATH` | Override the base output directory |
| `--format [wav\|flac]` | Audio format for final deliverables |
| `--open-output` | Open the results folder when finished |
| `--verbose` | Detailed (debug) logging |

## Output

Each run creates a timestamped folder under `output/`:

```
output/{timestamp}_{song_name}/
  00_original.wav      Normalized (lossless WAV) copy of the input
  01_vocals.wav        Isolated vocal stem        (Stage 1)
  01_no_vocals.wav     Instrumental stem          (Stage 1)
  02_lead.wav          Lead vocal                 (Stage 2 — planned)
  02_backing.wav       Backing harmonies          (Stage 2 — planned)
  03_*.pdf / .musicxml Notation per layer         (Stage 3 — planned)
  manifest.json        Run inputs, options, stage states, outputs
  pipeline.log         Structured (JSON) run log
```

## Project layout

```
main.py               CLI entrypoint (Typer)
config.py             Environment variables, paths, defaults
pipeline/
  stage1_demucs.py    Stage 1 — instrument separation
  stage2_harmony.py   Stage 2 — lead/backing split (stub)
  stage3_notation.py  Stage 3 — transcription (stub)
  utils.py            Shared helpers (logging, manifest, audio I/O)
output/               Generated runs land here (git-ignored)
```

## Roadmap

- **Phase A — Scaffold & Stage 1.** Done.
- **Phase B — Stage 2.** LALAL.AI client for the lead/backing split.
- **Phase C — Stage 3.** NutifAI client for notation, Songscription fallback.
- **Phase D — Polish.** End-to-end testing across genres, packaging.
