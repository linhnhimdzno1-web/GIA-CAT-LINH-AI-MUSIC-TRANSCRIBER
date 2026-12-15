# Architecture Reset — GIA CAT LINH AI Music Transcriber

Date: 2026-12-10
Status: active audit; not a release approval

## Product boundary

This repository has one primary job: turn MP3/WAV into a faithful, playable piano MIDI, with a professional Windows Studio for review and editing. It is not a general AI song-generation/remake suite. Experimental audio-generation features must not become required dependencies of the transcription app.

The NARAKA MIDI MASTER project is separate and must never be changed from this repository.

## Audit findings

1. Two desktop UI implementations existed. The supported launcher and PyInstaller entry points already target PySide6, while the Tkinter workbench was only described as a legacy fallback. The Qt Studio imported a Windows playback helper from that legacy UI module, creating an unnecessary dependency between the supported UI and retired code.
2. The tagged release workflow installed only Basic Pitch, while the current Studio build workflow installed YourMT3+, Basic Pitch, TransKun and Demucs. A tagged release could therefore produce an application inconsistent with the documented three-model product.
3. The main transcription orchestrator (transcription.py) and Qt UI (qt_app.py) are very large modules. Keep their current behavior stable while splitting them behind explicit interfaces; do not perform a risky all-at-once rewrite.
4. Optional ACE-Step remake/generation and standalone vocal-analysis routes are separate from the core audio-to-MIDI workflow. They must not be imported, installed, initialized, or required by the default Studio path. Keep them quarantined until there is a separately approved product requirement; remove them from the main application surface if they continue to create maintenance or packaging risk.
5. Current confidence/fusion scores are engineering heuristics, not calibrated probabilities. UI copy and quality reports must not imply statistical certainty without reference-based calibration.
6. A committed MP3 and diagnostics exist, but a trustworthy aligned reference MIDI is not committed. A successful unit suite or GUI smoke test is not proof of musical transcription quality.

## Changes already made in this reset pass

- Removed the duplicate Tkinter workbench (src/gcl_transcriber/gui.py).
- Moved its Windows MCI preview transport into src/gcl_transcriber/playback.py, a UI-independent module.
- Changed the Qt Studio to import the playback module directly.
- Corrected the regression test's expected note ordering: the selector sorts by onset then pitch, so the prior test expectation was inconsistent with the function contract.
- Aligned the tagged Windows release workflow with the full three-model Studio dependencies and packaging path, instead of shipping a Basic-Pitch-only build.
- Kept PR #8 Draft and unmerged.

## Target architecture

### 1. Audio input and canonical representation
- One decoder/resampler contract for WAV/MP3.
- Explicit sample rate, channel policy, duration and clipping metadata.
- Chunk boundaries and timestamp restoration tested independently.

### 2. Three required model adapters
- YourMT3+, Basic Pitch and TransKun each receive the same canonical source timeline.
- Each adapter returns normalized note evidence plus provenance, model version, timing, and warnings.
- A model failure is explicit. Never silently replace a failed required model with a different algorithm and label the result a three-model ensemble.
- Optional Demucs separation may add vocal/accompaniment evidence, but never replaces the full-mix control path.

### 3. Evidence fusion
- Keep raw model outputs immutable.
- Normalize timing and duplicate matching once in a single fusion service.
- Distinguish agreement, disagreement, model absence and low confidence.
- Preserve provenance in the sidecar report.
- Do not call heuristic agreement a calibrated probability.

### 4. Music understanding and pianist arrangement
- Analyze tempo, beat, key/harmony, phrases and sections as supporting evidence.
- Protect the lead melody and bass line.
- Add harmony only when evidence supports it and the texture remains playable.
- Preserve rests, phrase endings and real note sustains.
- Prefer sparse, intentional writing over maximum note recall.
- Do not invent notes to fill silence.

### 5. MIDI validation and export
- One canonical internal note/event representation.
- Validate pitch, start/end, velocity, track identity and round-trip fidelity.
- Separate source evidence from arranged output.
- Export a quality report with warnings and explicit non-calibrated heuristic labels.

### 6. Windows Studio
- PySide6 is the only supported UI.
- Keep UI state/editing independent from inference.
- One playback transport module shared by UI and tests.
- Test import → analyze → review/edit → preview → export → reopen.
- Package the exact same required backend set for portable releases and CI builds.

## Removal / quarantine policy

Remove from the core runtime:
- Duplicate UI implementations.
- Duplicate or contradictory packaging paths.
- Experimental audio-generation dependencies that are not needed for transcription.
- Unused launchers, duplicate scripts and stale documentation after verifying references.

Quarantine rather than silently delete:
- ACE-Step remake generation.
- Standalone vocal-analysis CLI not used by the transcription pipeline.
- Experimental model/provider adapters not used by the default Studio.

Retain in the core only when tests demonstrate a direct role:
- Three required model adapters and their checkpoint/runtime support.
- Audio chunking, cancellation, cache and hardware detection.
- Demucs auxiliary evidence path.
- Music theory, phrase/section analysis, vocal guidance and voice-leading where they demonstrably improve the final MIDI.
- Piano Roll, verified export, project save/reopen and diagnostics.

## Acceptance gates

A release is not complete until all gates pass on the same commit:

1. Python 3.10 and 3.11 tests and Ruff.
2. Windows full-ensemble dependency verification and portable build.
3. Packaged GUI startup, single-instance guard, and import/export smoke tests.
4. Real-audio run using all three required models, with per-model timing/provenance recorded.
5. Reference-backed note evaluation where an aligned MIDI is available; otherwise report that limitation.
6. Listening review for melody clarity, bass coherence, accompaniment density, articulation and phrase structure.
7. Repeat the workflow on the user's minimum baseline: Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB RAM. A stronger machine may accelerate processing but must not change musical output nondeterministically.

## Next engineering sequence

1. Stabilize the cleanup pass and get green CI.
2. Extract model adapters and fusion behind small typed contracts without changing output behavior.
3. Split the transcription orchestrator into input, inference, fusion, arrangement, validation and export services.
4. Split the Qt UI into main window, editor, transport and report components.
5. Remove or quarantine non-core remake routes and redundant entry points after import/reference checks.
6. Add repeatable real-audio and reference-based quality gates.
7. Rebuild the Windows release from the same canonical packaging definition used by CI.
