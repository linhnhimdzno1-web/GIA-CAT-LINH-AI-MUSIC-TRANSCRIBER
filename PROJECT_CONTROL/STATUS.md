# Current Project Status

Last checked: 2026-12-09  
Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`  
Working branch: `development`  
Branch HEAD at last check: `57ed56dcd5bc9702984c8f9c5f887e16aca825af`

## Current state

### Implemented in source
- Strict ensemble is the default transcription path.
- The ensemble calls YourMT3+, Basic Pitch, and TransKun V2 sequentially using the same audio path.
- If any model throws an error or returns no usable notes, the ensemble fails rather than exporting a partial result.
- Successful model note counts and fused note count are included in diagnostics.
- Primary GUI presents one Collaborative AI Ensemble workflow, not individual model choices.
- Session settings force the ensemble backend.
- Consensus gates were adjusted so specialist-only detections can be considered under source-specific thresholds.
- README and tests were updated to document and enforce the strict ensemble contract.

### Verified results — 2026-12-09

### Latest source / CI
- Branch HEAD: `57ed56dcd5bc9702984c8f9c5f887e16aca825af`.
- Python CI: **success** on Python 3.10 and 3.11, including pytest and Ruff.
  https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48249165897
- Ensemble AI Real Audio Test: **success**. All three model dependencies installed, unit tests passed, strict Ensemble inference ran on the committed MP3, and MIDI + JSON diagnostics uploaded.
  https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48249165990
- Full-Mix Model Sample: **success**.
  https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48249166265

### Real-audio ensemble diagnostics
- Input: committed Dữ thiên tề MP3, 137.555 seconds.
- Backend: `ensemble_yourmt3_basic_pitch_transkun`.
- All three models completed on the same audio: YourMT3 1,769 notes; Basic Pitch 1,254; TransKun 611.
- Fusion output: 1,872 notes; exported MIDI has 2 piano tracks and 1,691 MIDI note events after arrangement/serialization.
- Processing time: 458.29 seconds in the hosted Linux CI environment; this is not a Windows/GTX 1660 Ti benchmark.
- Track split in this sample: right-hand/melody 1,383 notes (MIDI pitches 56–92); left-hand/accompaniment 308 notes (pitches 26–54).
- No aligned reference MIDI exists. These numbers prove pipeline execution and output structure, **not musical accuracy or listenability**.
- Sample artifact: `GIA-CAT-LINH-Ensemble-AI-Sample`, 7,639 bytes ZIP, artifact ID `16257584428`.

### Windows Ensemble package
- Windows Ensemble Desktop Build: **success**, including dependency/checkpoint verification, PyInstaller build, packaged GUI startup smoke test, and artifact upload.
  https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48248163811
- Artifact: `GIA-CAT-LINH-Ensemble-Windows`, 2,844,842,498 bytes ZIP, artifact ID `16258865135`.
- The Windows build was created at commit `a3fb85f93aba0a36387b00054b7c5a2d15ab2c73`. GitHub compare confirms the 8 commits from that build to current HEAD modify only tests, workflow filters, README, and PROJECT_CONTROL documentation; no `src/**`, `pyproject.toml`, `run_gui.py`, or assets changed. The built application source therefore matches current application source, but the artifact metadata is not from current HEAD.
- Startup smoke test only proves the packaged GUI stays open; it does not yet prove real audio inference, playback, editing, or export on the user's Windows PC.

### Known quality limitations / next work
1. Inspect the ensemble MIDI by listening and improve false-positive suppression, note durations, dynamics, and pianist-like voice assignment. Do not tune from note counts alone.
2. Add stronger musical diagnostics: per-hand pitch/duration/velocity distributions, note density, overlapping/retrigger statistics, and warnings for suspicious ranges/dynamics.
3. Evaluate against aligned reference MIDI if one becomes available; otherwise clearly label listening review as subjective.
4. Verify MIDI round-trip, Piano Roll edit, playback, and export together on Windows.
5. Rebuild on current HEAD after the next meaningful source change; do not imply the old artifact was built from current HEAD.
6. Do not call the app release-ready until all acceptance criteria in ROADMAP.md are met.

## Hardware and test constraints
- Target Windows PC: GTX 1660 Ti 6 GB VRAM, 16 GB RAM, Intel Xeon E3-1270 v3.
- Run model inference sequentially to reduce VRAM usage.
- Test audio committed to this repository: `[Vietsub + Pinyin] Dữ thiên tề - 与天齐 - Chỉ Tiêm Tiếu - 指尖笑.mp3`.
- There is no aligned reference MIDI for that song, so do not invent accuracy percentages or claim objective transcription quality.
