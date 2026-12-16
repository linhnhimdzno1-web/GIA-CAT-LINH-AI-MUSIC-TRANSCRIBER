# Current Project Status

Last checked: 2026-12-15
Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`
Working branch: `development`
Latest source commit at this check: `5170b69a54b98bb9e4c58a50de78fa64916e0fc1` (followed by test-only commit `4b9607030025fd214dc2ed0d65647f027c1ceb53`)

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

- **Python CI passed** on Python 3.10 and 3.11 for commit `30760f2647d8f9ad818dc9b97125e3fd9e4a5fd8`: [run 49486914226](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49486914226).
- **Three-model Ensemble AI Real Audio Test passed** for the same commit: [run 49486914208](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49486914208). The workflow installed all three backends, ran unit tests, transcribed the committed 137.555-second MP3 with `--backend ensemble`, and uploaded MIDI plus JSON diagnostics.
- Real-audio ensemble counts: YourMT3+ 1,769 notes, Basic Pitch 1,254, TransKun 611; 1,838 fused detections, 1,690 exported notes, 2 piano tracks. This verifies all three model adapters produced note evidence on the same input; it does **not** establish that the output is musically accurate.
- Ensemble diagnostics: right-hand peak polyphony 11; same-pitch retriggers within 120 ms: 497; velocity p10/median/p90 82/98/103 (right hand) and 85/98/103 (left hand). Warnings also note inferred vocal guidance adjusted 8 notes. These are structural heuristics, not accuracy metrics; listen review and reference-based evaluation remain incomplete.
- Sample inference took 447.9 seconds in the GitHub CPU runner. This is not a timing estimate for the user's GTX 1660 Ti PC. The Windows Ensemble Desktop Build passed package/model-preflight/GUI-startup smoke checks on source commit `df5b36dd99eb882fe0b181fb927ea5f44a04888e`: [run 49486739183](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49486739183). Its uploaded portable folder is about 3.09 GB. It does not prove full inference or GUI editing/export on the user's Windows machine.
- The previous YourMT3+-only full-song run remains a separate diagnostic baseline: [run 49486914248](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49486914248). Do not confuse it with the three-model ensemble run.
- Confidence audit found both TransKun and YourMT3 MIDI adapters lack calibrated per-note probability values. TransKun was changed to neutral confidence/salience 0.50 in commits `df5b36d` and tested in `30760f2`; YourMT3 was changed from a fabricated 0.96 to neutral 0.50 in `5170b69`, with an adapter regression assertion in `4b96070`. CI for the latter commits is currently running and is not yet counted as passed.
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


## Latest development update — 2026-12-15 (Audio-Guided Dynamics)

- Branch head ebe34fc613b8f16d753aeddbb28b55c03c8d0cf1: introduced a conservative source-energy dynamics contour and integrated it after note fusion / vocal guidance. The adjustment is bounded, keeps pitch and timing unchanged, and leaves velocities untouched when the audio-energy spread is too small.
- Regression found on commit ca216cd27096dc08a1b78df46926d13d182b3c10: apply_audio_guided_dynamics used dataclasses.replace without importing it. Python CI, ensemble unit-test workflow, and YourMT3+ full-mix sample failed at this NameError; the failure was not a model/backend regression.
- Fixed by importing replace in pianist.py, commit ebe34fc613b8f16d753aeddbb28b55c03c8d0cf1. Validation is running again on this exact head: Python CI (3.10/3.11), Full-Mix Model Sample, and Windows Ensemble Desktop Build. Do not mark them passed until completed.
- The prior strict Ensemble real-audio workflow on 959175c0 passed with all three model backends, but it predates the dynamics integration. A fresh strict Ensemble run on ebe34fc is still needed after the current CI cycle.
- Graphify remains skipped because the previous environment attempt failed on DNS/network; no graph output is claimed.

## Current engineering interpretation

Audio-guided velocity is a cautious proxy based on short-window source RMS around each detected onset, normalized against within-song percentiles. It is not source-separated loudness and cannot identify which instrument caused the energy. Keep the blend/maximum adjustment conservative; do not use it as proof of expressive accuracy. Require synthetic regression tests plus real-audio diagnostics/listening before increasing its influence.

## Follow-up engineering update — 2026-12-15 (lint and CI recovery)

- Branch source fixes: `7fa2b49c12ee0b7a918a0aa1a04b51144fc732af` (dynamics integer conversions), `8e99a19568ed962760ee7da748f8a695bb867a21` (transcription import order), `e93220332c19cc5aa6bdb9eb472e1abd062a89a2` (test import order).
- On commit `c9bf07b`, Python 3.11 executed all 138 tests successfully, then Ruff failed with five style findings: three redundant `int(round(...))` conversions and two import-order findings. Python 3.10 job was cancelled before tests; do not describe that run as a test failure.
- All five lint findings were corrected in the three commits above. Because each successive push cancelled one or more concurrent CI jobs, a fresh full Python CI run on the final branch head is required.
- Full-Mix Model Sample passed on `c9bf07b` (run `49538475583`), but that workflow is YourMT3+ full-mix diagnostic and is not proof of strict three-model ensemble quality.
- Strict Ensemble AI Real Audio Test was triggered on `8e99a19568ed962760ee7da748f8a695bb867a21` (run `49541684025`) and was still running at last check.
- Windows Ensemble Desktop Build on `ebe34fc` was still uploading its portable artifact at last check; a newer build was triggered on `7fa2b49` and requires confirmation.
- No claim is made that Audio-Guided Dynamics improves musical accuracy. It remains a bounded source-energy proxy until new diagnostics and listening evaluation support it.
- Graphify remains skipped due to the earlier DNS/network failure; no dependency graph is claimed.

## Verified update — 2026-12-15 (Playable piano reduction and CI recovery)

- Current source/test head: `e8ca0d37c3e00d731642f5cf5ae7926aa3792984`.
- Python CI passed on both Python 3.10 and 3.11: 140 tests passed on each runtime; Ruff reported all checks passed. Run: [49551082014](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49551082014).
- Strict three-model real-audio Ensemble passed on the same head: [run 49551082079](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49551082079). YourMT3 1,756 notes, Basic Pitch 1,254, TransKun 611; 1,825 fused detections and 1,136 exported notes. This confirms execution and evidence counts, not accuracy.
- Full-Mix Model Sample passed on the same head: [run 49551081992](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49551081992).
- Strict Ensemble artifact `16884948208` was downloaded and inspected. Dữ thiên tề: 137.555 s; 1,136 exported notes; 2 tracks; right hand 956 notes (6.95/s, peak polyphony 6, 289 same-pitch retriggers within 120 ms, 80 near-zero gaps); left hand 178 notes (1.294/s, peak polyphony 3, 69 retriggers, 29 near-zero gaps). Median note durations 0.129 s RH / 0.155 s LH. MIDI has no reference file, so these are structural diagnostics only.
- Compared with the previous strict-ensemble baseline on commit b1b1d53 (1,690 exported notes, RH peak polyphony 11, RH density 9.96/s, 496 RH retriggers), the playable-voice reduction substantially reduces note density and overlap pressure. This is not proof that the melody or harmony is more accurate; the current RH remains dense and retrigger warnings remain.
- The generated MIDI has no overlapping same-pitch notes inside either exported track, but repeated attacks close together remain common. Do not merge them automatically without distinguishing true repeated notes from model fragmentation.
- The two Python CI jobs each completed 140 tests and Ruff clean. Six warnings on Python 3.11 / three on Python 3.10 are librosa short-window FFT warnings in short-clip tests, not test failures.
- The latest Windows Ensemble Desktop Build success still targets earlier source commit b1b1d53 (run 49545262176). A Windows package rebuild against e8ca0d37 has not yet been verified.
- Graphify remains skipped because the previous attempt was blocked by DNS/network; no graph was generated.
- No claim is made that the current MIDI is release quality. Listening evaluation and a trusted reference comparison remain release blockers.


## Verified source change — 2026-12-17 (Multitrack instrument provenance)

- Development branch source/test head: `7b3cf4d51b85c25df87073a32ff870716ea60d79`.
- `NoteEvidence` now carries optional source MIDI program numbers and source instrument names in addition to model provenance.
- YourMT3 and TransKun adapters preserve the decoded PrettyMIDI instrument program/name on every note; Basic Pitch remains explicitly unknown rather than receiving invented identity.
- Ensemble consensus unions the contributing instrument identities; note deduplication unions provenance instead of discarding it; onset stabilization carries it forward.
- Regression tests cover consensus provenance and duplicate-note provenance union.
- Commits: `78c85780` (NoteEvidence and reduction), `ec498955` (adapter/fusion propagation), `5ab4373d` and `7b3cf4d5` (tests).
- Validation on this new head is **pending**: Python CI run 49871574847; Ensemble AI Real Audio Test 49871574963; Full-Mix sample 49871574883. Earlier intermediate CI attempts were cancelled by subsequent pushes and are not counted.
- Windows Ensemble Desktop Build run 49871556939 is building source commit `ec498955`, which contains the complete runtime changes; test-only commit `7b3cf4d5` follows it.
- This change restores evidence needed for future role-aware arrangement; it does not yet change which instrument is selected as melody/bass, and it is not a claim of better MIDI quality.
- Graphify remains skipped because the previous setup attempt was blocked by DNS/network; no graph has been generated.
