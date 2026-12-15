# Current Project Status

Last checked: 2026-12-15
Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`
Working branch: `development`
Latest source commit at this check: `d7316e1da481e6130eb7f76ccd4b9a65b619c20e`

## Product boundary

This is the standalone **GIA CAT LINH – AI MUSIC TRANSCRIBER** project. It is not NARAKA MIDI MASTER. Never modify or merge the NARAKA project.

Required workflow: one MP3/WAV → YourMT3+ + Basic Pitch + TransKun V2 analyze the same audio → evidence fusion / Pianist Intelligence Engine → one editable MIDI with Piano Roll, playback and export. Run the three models sequentially where practical. No silent single-model fallback or partial ensemble output.

## Musical target

- Faithful-to-source piano reduction; preserve the complete source timeline, including intro and ending.
- Do not invent fills, climax notes, or outro flourishes.
- Prioritize salient melody, bass and harmony; do not turn every transient, drum or vocal into piano notes.
- Treat a supplied pianist MIDI as a partial arrangement reference, not complete ground truth when its intro/ending differs.
- Report source coverage separately from note accuracy.

## Implemented inference and analysis

- Strict three-model ensemble is the normal transcription path. All three receive the same audio path; a failure or empty output from any required backend fails the run rather than silently returning partial output.
- Model execution is sequential with memory release between heavy backends.
- Evidence fusion combines pitch/onset-aligned model evidence and source-specific specialist-only gates.
- Structural MIDI diagnostics and a reference-MIDI evaluator/CLI are present.
- Real-audio evaluator calibration and listening-based quality review remain incomplete. CI success does not prove musical quality.

## Current Qt Studio capabilities

- Audio import and background waveform loading; waveform timeline and seeking.
- Sequential ensemble inference in a worker thread with per-model running/success/failure labels.
- Piano Roll with multi-track filtering, note selection, drag-to-move/pitch, double-click insertion, delete, pitch/velocity/duration keyboard editing, and undo/redo.
- Note inspector, structural report, original-audio preview, MIDI preview, session save/open and MIDI export.
- Offscreen UI tests for rendering, editing shortcuts, undo/redo, waveform seeking and playhead display.

## MIDI serialization integrity

- Round-trip validation checks note pitch/start/end/velocity, event-bearing track count, track names/programs, tempo map and time-signature identity.
- Export validates a temporary file before replacing the destination.
- Tempo/time-signature regression fixture corrected in commit `d7316e1da481e6130eb7f76ccd4b9a65b619c20e`.

## Verified CI and sample status

- **Python CI passed** on Python 3.10 and 3.11 for commit `d7316e1da481e6130eb7f76ccd4b9a65b619c20e`: [run 49484737509](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49484737509).
- **Full-Mix Model Sample passed** for the same commit: [run 49484737484](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49484737484). Important: this workflow runs **YourMT3+ only**. It is a full-song inference smoke sample, not evidence that all three models contributed to one MIDI.
- The sample diagnostics reported 137.555 seconds of audio, 1,756 detected notes, 1,615 exported notes, 2 piano tracks, median note duration 0.122 seconds, and warnings about dense right-hand polyphony/retriggers and near-uniform velocity. These are diagnostic heuristics, not accuracy scores. The output still needs listening review.
- Latest confirmed Windows Ensemble Desktop Build was run 49476682698 on earlier source commit `9286f8a`; it passed packaging/smoke checks, but does not validate current-source full inference or musical quality. Rebuild after meaningful source changes.
- No release-ready claim. Full Windows inference, playback, editing, project reopen and export still require end-to-end validation on a real Windows machine.
- Graphify could not be installed/run in the previous attempt because of network/DNS failure. No graph was generated; continue code-level inspection until network access permits Graphify.

## Next priorities

1. Inspect ensemble confidence calibration and ensure model-specific evidence is not mistaken for calibrated probability.
2. Add regression tests for repeated same-pitch notes, close onsets, source-order invariance, false positives and timing disagreement.
3. Fix/verify transport consistency: audio and MIDI playback source, seek/stop/end-of-track behavior, and playhead synchronization.
4. Validate reference evaluation against the user-provided COME MY WAY pair without publishing private audio/MIDI.
5. Listen to the Dữ thiên tề no-reference sample; tune fusion and piano reduction based on actual musical defects.
6. Rebuild and smoke-test the Windows Ensemble package after meaningful source changes; verify full inference on the user's baseline PC (Xeon E3-1270 v3, 16 GB DDR3, GTX 1660 Ti 6 GB) and scale upward on stronger hardware.

## Release gate

Do not label the product complete until all three models contribute successfully, one coherent MIDI is produced, MIDI integrity tests pass, real-audio quality has been listened to and evaluated, and the packaged Windows workflow (import → inference → edit → A/B preview → save/reopen → export) has been verified.
