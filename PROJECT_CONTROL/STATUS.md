# Current Project Status

Last checked: 2026-12-15
Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`
Working branch: `development`
Latest source commit: `5d9d80778b12bbf347ba909d7238b6292857fe9c`

## Product boundary

This is the standalone **GIA CAT LINH – AI MUSIC TRANSCRIBER** project. It is not NARAKA MIDI MASTER. Never modify or merge the NARAKA project.

Required workflow: one MP3/WAV → YourMT3+ + Basic Pitch + TransKun V2 analyze the same audio → evidence fusion / Pianist Intelligence Engine → one editable MIDI with Piano Roll, playback and export. Run the three models sequentially where practical. No silent single-model fallback or partial ensemble output.

## Musical target

Default to faithful-to-source piano reduction:
- Preserve the complete source timeline, including intro and ending.
- Do not invent fills, climax notes, or outro flourishes.
- Prioritize salient melody, bass and harmony; do not turn every transient, drum or vocal into piano notes.
- Use a supplied pianist MIDI as a partial arrangement reference, not as complete ground truth when its intro/ending differs.
- Report source coverage separately from note accuracy.

## Implemented inference and analysis

- Strict three-model ensemble is the normal transcription path. All three receive the same audio path; a failure or empty output from any required backend fails the run rather than silently returning a partial result.
- Model execution is sequential with memory release between heavy backends, appropriate to constrained GPU memory.
- Evidence fusion combines pitch/onset-aligned model evidence and calibrated specialist-only gates.
- Structural MIDI diagnostics and the reference-MIDI evaluator/CLI are present.
- Real-audio evaluator calibration and listening-based quality review are still incomplete. CI success does not prove musical quality.

## Current Qt Studio capabilities

The PySide6 Studio implementation now includes:
- Audio import and background waveform loading.
- Source waveform/timeline seeking.
- Sequential ensemble inference in a worker thread with per-model running/success/failure labels.
- Piano Roll with multi-track filtering, note selection, drag-to-move/pitch, double-click note insertion, delete, pitch/velocity/duration keyboard editing, and undo/redo for keyboard and other snapshot-based edits.
- Note inspector, structural report, original-audio preview, MIDI preview, session save/open and MIDI export.
- Offscreen UI tests for rendering, editing shortcuts, undo/redo, waveform seeking and playhead display.

### Newly fixed in this session

- Fixed a Piano Roll drag-history defect: the old code captured the undo snapshot after the note had already moved, so undo could not restore the pre-drag state.
- Drag now records the full MIDI instrument snapshot on mouse press and pushes that pre-edit snapshot only if a drag actually changes a note.
- Added a regression test covering drag → undo → redo.
- Commit: `544db413ca03746419ab643d9982dfaf08f5ec1a` (fix)
- Commit: `5d9d80778b12bbf347ba909d7238b6292857fe9c` (regression test)

## MIDI serialization integrity

- Verified round-trip note identity, pitch, velocity, start/end tolerance, event-bearing track count, track name and program.
- Added tempo-map validation (tempo event count, event time and BPM) and time-signature identity validation.
- Export uses a temporary file and only replaces the destination after read-back validation succeeds.
- Added regression tests for tempo changes, time-signature preservation and metadata mismatch rejection.
- Latest relevant commits: `b557f28`, `5b078a1`, `ddf9f21`.
- The newest drag regression CI is pending; do not claim the latest changes are green until CI finishes.

## CI / package state as of this check

- Python CI for commit `5d9d807`: run [49475404469](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49475404469), pending.
- Full-Mix Model Sample for commit `5d9d807`: run [49475404425](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49475404425), queued.
- The Windows Ensemble build workflow only triggers on selected source/build paths; the latest test-only commit did not trigger it. The last source commit with a Windows build run was `5b078a1`, run [49474968313](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49474968313), which was still in progress at the last observed API response. Recheck before relying on it.
- No release-ready claim. Full Windows inference, playback, editing, project reopen and export still require end-to-end validation on a real Windows machine.
- Graphify could not be installed/run in the previous attempt because of network/DNS failure. Do not claim a graph was generated; continue code-level inspection until network access permits Graphify.

## Next priorities

1. Confirm Python CI and Full-Mix sample outcomes; inspect failures rather than repeatedly committing guesses.
2. Verify drag undo/redo test and add UI tests for adding/deleting notes, project save/open, and export snapshot consistency.
3. Fix transport consistency: clearly distinguish audio and MIDI playback sources, synchronize playhead correctly, and test seek/stop/end-of-track behavior.
4. Validate reference evaluation against the user-provided COME MY WAY pair without publishing private audio/MIDI.
5. Listen to the Dữ thiên tề no-reference sample and the aligned COME MY WAY excerpts; tune fusion and piano reduction based on actual musical defects.
6. Rebuild and smoke-test the Windows Ensemble package after meaningful source changes; then verify full inference on the user's baseline PC (Xeon E3-1270 v3, 16 GB DDR3, GTX 1660 Ti 6 GB) and scale upward on stronger hardware.

## Release gate

Do not label the product complete until all three models contribute successfully, one coherent MIDI is produced, MIDI integrity tests pass, real-audio quality has been listened to and evaluated, and the packaged Windows workflow (import → inference → edit → A/B preview → save/reopen → export) has been verified.
