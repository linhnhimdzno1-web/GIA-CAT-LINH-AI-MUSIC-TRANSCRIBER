# Project Roadmap — GIA CAT LINH AI MUSIC TRANSCRIBER

This is a staged plan, not a claim that every stage is complete. Mark a task complete only after code and test evidence exist.

## Phase 0 — Scope and continuity
- [x] Confirm this is a standalone MP3/WAV-to-MIDI application.
- [x] Record that NARAKA MIDI MASTER is a separate project and must not be touched.
- [x] Save architecture and handoff notes in GitHub.
- [x] Establish this persistent project-control folder.
- [x] Keep persistent project-control files and development handoff notes.
- [x] Record competitor product study and target UX architecture in `docs/PRODUCT_RESEARCH_AND_UX_ARCHITECTURE.md`.

## Phase 1 — Strict three-model inference
- [x] Make the normal transcription default the collaborative ensemble.
- [x] Run YourMT3+, Basic Pitch, and TransKun V2 sequentially on the same input path.
- [x] Reject partial ensemble output if a model errors or returns no usable notes.
- [x] Report model-specific failures and successful model note counts.
- [x] Remove individual model selection from the primary GUI workflow.
- [x] Verify strict-ensemble inference in an earlier CI run on 2026-12-09.
- [x] Python CI passes on Python 3.10 and 3.11 for commit `d7316e1` (run 49484737509).
- [x] Confirm all three model adapters emit note evidence on the same real-world audio: YourMT3+ 1,769, Basic Pitch 1,254, TransKun 611; Ensemble run 49486914208. This verifies execution/evidence contribution, not transcription accuracy.
- [ ] Calibrate per-note confidence against aligned reference data; YourMT3 and TransKun MIDI adapters now use neutral 0.50 priors because neither exports calibrated per-note probabilities.

## Phase 2 — Evidence fusion and pianist intelligence
- [x] Revisit the old consensus gate that prevented TransKun-only evidence from contributing.
- [x] Add source-specific gates for carefully selected specialist-only events.
- [x] Implement reusable structural MIDI diagnostics for per-track register, duration, velocity, density, peak polyphony, repeated-note attacks and heuristic warnings.
- [x] Display those diagnostics and warnings in the desktop Report panel after MIDI export.
- [x] Implement a first-pass chroma-based global alignment estimator and one-to-one pitch/onset MIDI evaluator, with a CLI JSON report.
- [ ] Validate the evaluator in CI and against the COME MY WAY pair; inspect local weak/outro sections before treating metrics as meaningful.
- [ ] Evaluate the pianist reference only over overlapping/faithful sections; treat its omitted intro and added ending flourishes as arrangement differences, not source ground truth.
- [ ] Measure source-structure coverage separately so alignment cannot hide missing intro or ending sections.
- [ ] Make faithful-to-source piano reduction the default: preserve full intro/ending and source structure; do not invent showy fills, climaxes or extra outro notes.
- [ ] Keep source-derived notes distinct from conservative inferred accompaniment; no creative embellishment by default.
- [ ] Calibrate false-positive suppression without deleting valid melody, bass or accompaniment notes.
- [ ] Improve musical structure, melody/harmony separation, piano voicing, hand assignment, note duration, velocity and sustain handling.
- [ ] Keep note-level uncertainty/confidence visible in diagnostics.
- [ ] Add regression tests for dense mixes, piano solo, quiet notes, chords, repeated notes and timing disagreement.
- [x] Inspect the real-audio Ensemble JSON report before calibrating thresholds: 1,838 fused detections, 1,690 exported notes, right-hand peak polyphony 11, 497 close same-pitch retriggers, and near-uniform velocity distributions.
- [ ] Diagnose dense right-hand overlaps/retriggers and recover expressive velocity from model evidence or audio dynamics without destroying repeated-note articulation.

## Phase 3 — MIDI integrity and editing workflow
- [x] Verify MIDI round-trip serialization preserves pitch, start/end time, velocity and event-bearing track identity; tempo map and time-signature checks pass in Python CI on commit `d7316e1`.
- [x] Preserve existing destination on failed validation and prevent earlier note-mismatch regressions.
- [ ] Verify one final MIDI is produced from the fused result (not three competing model exports).
- [ ] Verify Piano Roll editing, playback/preview and export all operate on the same current edited MIDI end-to-end.
- [ ] Verify long audio and edge cases do not freeze the GUI or corrupt output.

## Phase 4 — Windows Ensemble package
- [x] Build using the **Windows Ensemble Desktop Build** workflow, not the lightweight Basic Pitch-only Windows build.
- [x] Verify model packages/checkpoints are present during the CI build.
- [ ] Verify startup, model preflight, audio loading, inference, Piano Roll, playback and export on Windows.
- [ ] Verify sequential model loading/release is suitable for the user's GTX 1660 Ti 6 GB GPU.
- [x] Build and inspect the Windows Ensemble artifact after the TransKun confidence change: run 49486739183 on source commit df5b36d; package/model-preflight/GUI-startup smoke passed; artifact is about 3.09 GB.
- [ ] Rebuild after the YourMT3 confidence-prior change once CI completes; verify full inference on the user's PC.
- [ ] Only then label the build ready for user testing.

## Phase 5 — Professional desktop experience
- [x] Introduce first PySide6/Qt shell behind the existing inference service; preserve the current inference core.
- [ ] Implement integrated source waveform/timeline, transport and section navigation.
- [ ] Expand the first note-level Piano Roll into multi-lane track/hand editing with velocity/controller lanes, zoom, snap, multi-select and inspector.
- [ ] Show model lifecycle/progress/errors and note provenance/confidence without exposing raw stack traces by default.
- [ ] Add A/B playback of original audio vs current edited MIDI and guarantee preview/export use the same edit snapshot.
- [ ] Refresh GCL logo/avatar/icon and establish consistent typography, spacing, colors and keyboard shortcuts.
- [x] Add offscreen UI smoke test for Piano Roll note rendering.
- [x] Implement initial Piano Roll drag editing, note insertion/deletion, keyboard duration/velocity/pitch edits, and undo/redo.
- [x] Confirm drag undo/redo regression test in CI; Python CI passed on commit `d7316e1`.
- [ ] Add UI automation for project open, audio import, editing, undo/redo, save and export.

## Phase 6 — Real listening evaluation and release

Latest verification (2026-12-15): Python CI passed on Python 3.10/3.11 (run 49486914226). The strict three-model real-audio Ensemble workflow passed (run 49486914208): all three backends emitted note evidence on the same 137.555-second MP3 and the pipeline exported one fused MIDI. Diagnostics flagged peak right-hand polyphony 11, 497 close same-pitch retriggers and near-uniform velocity; these are warning signals, not accuracy scores. Windows Ensemble packaging and GUI startup smoke passed (run 49486739183), but full Windows inference/edit/playback/export is not yet verified. A follow-up confidence-prior correction for YourMT3 is committed; its CI is pending.
- [ ] Run the three-model ensemble on COME MY WAY and compare against the supplied reference MIDI after alignment.
- [ ] Listen to aligned excerpts and identify false positives, omissions, timing drift and poor hand assignment.
- [ ] Keep the Dữ thiên tề sample as a separate no-reference listening test.
- [ ] Fix musical defects based on reference metrics and listening tests.
- [ ] Produce a clear release note and a single recommended Windows package.
- [ ] Preserve the last known-good build and document rollback steps.

## Acceptance criteria
A release candidate is acceptable only when:
1. All three required models actually process the same source audio successfully.
2. Fusion produces one coherent MIDI, with diagnostics proving each model ran.
3. No silent single-model or spectral fallback occurs in the user workflow.
4. Alignment-aware reference evaluation and MIDI validation pass.
5. GUI workflow and Windows package checks pass.
6. The package is the Ensemble build and is verified, not merely a successful lightweight build.
7. Musical quality is honestly described as evaluated or not yet evaluated; CI success alone is not proof of transcription quality.

## Reference-data privacy
The COME MY WAY MP3 and MIDI are user-provided reference material. They remain outside the public repository unless the user explicitly authorizes uploading them. Store only non-sensitive benchmark findings and evaluator code in GitHub.


## Engineering update — 2026-12-15

- [x] Add bounded Audio-Guided Dynamics using source-relative onset-window energy; preserve note pitch/timing and avoid fabricating contrast in near-uniform audio.
- [x] Add regression tests for bounded dynamic contour, uniform-energy no-op, and invalid inputs.
- [x] Fix missing dataclasses.replace import discovered by Python CI and the first real-audio sample run (ebe34fc).
- [ ] Confirm Python CI on Python 3.10 and 3.11 for ebe34fc.
- [ ] Confirm full-mix inference and Windows Ensemble package on ebe34fc.
- [ ] Re-run the strict three-model Ensemble real-audio workflow on the dynamics-enabled code; current earlier Ensemble pass predates this feature.
- [ ] Compare new velocity distributions and listen to aligned excerpts; do not infer quality from wider velocity range alone.
- [ ] If source-energy correlation is weak or misleading on dense mixes, reduce the blend or disable the feature by default rather than amplifying mix-level dynamics blindly.

## Follow-up — lint correction and revalidation (2026-12-15)

- [x] Diagnose Python CI failure on c9bf07b: 138 tests passed; Ruff then found five lint issues in the new dynamics code/import order.
- [x] Remove redundant int() wrappers around round() results and sort imports in transcription.py and test_pianist.py.
- [x] Commit the three source/test fixes: 7fa2b49, 8e99a19, e932203.
- [ ] Require a fresh, uninterrupted Python CI run on the final development branch head; earlier CI attempts were cancelled by subsequent commits.
- [ ] Verify the strict three-model real-audio run triggered on 8e99a19 and inspect its artifact/diagnostics.
- [ ] Verify the Windows Ensemble package upload and smoke test; the earlier run was still uploading at last check.
- [ ] Compare audio-guided velocity diagnostics against the pre-dynamics baseline and listen before accepting the feature as beneficial.

## Verification update — 2026-12-15 (Playable piano reduction)

- [x] Fix test import spacing flagged by Ruff; final source/test head is `e8ca0d37c3e00d731642f5cf5ae7926aa3792984`.
- [x] Python CI passes on Python 3.10 and 3.11: 140 tests per runtime and Ruff clean (run 49551082014).
- [x] Strict three-model real-audio Ensemble passes on the same head (run 49551082079); all three model adapters emitted note evidence and one fused MIDI was exported.
- [x] Full-Mix Model Sample passes on the same head (run 49551081992).
- [x] Inspect the strict Ensemble artifact: 1,136 exported notes; RH 956 notes, 6.95 notes/s, peak polyphony 6; LH 178 notes, 1.294 notes/s, peak polyphony 3. RH close same-pitch retriggers 289 (80 near-zero gaps); LH 69 (29 near-zero gaps).
- [x] Compare against previous strict ensemble baseline: 1,690 exported notes, RH density 9.96/s, peak polyphony 11, 496 RH close retriggers. New reducer decreases density/overlap pressure, but this does not prove better musical accuracy.
- [ ] Listen to the current Dữ thiên tề MIDI and compare phrase-by-phrase with source audio; no reference MIDI exists for this song.
- [ ] Diagnose RH 289 and LH 69 close same-pitch retriggers. Separate genuine repeated attacks from model fragmentation before changing note merging.
- [ ] Improve lead-vs-accompaniment role classification; the RH track remains dense at 6.95 notes/s and is not yet demonstrably a coherent vocal melody.
- [ ] Rebuild Windows Ensemble Desktop package on e8ca0d37 or a later validated head; current confirmed Windows package is still on b1b1d53.
- [ ] Validate the full Windows workflow on the user's baseline PC: import → three-model inference → Piano Roll edit → A/B preview → save/reopen → export.
- [ ] Evaluate against the user-provided COME MY WAY reference pair once its exact audio/MIDI files are available to the evaluation environment; keep those private and out of the public repository.
- [ ] Keep release status blocked until listening/reference evaluation demonstrates musical quality. CI green is not a release-quality claim.


## Development update — 2026-12-17 (Preserve multitrack instrument identity)

- [x] Extend note evidence with optional MIDI source program and source instrument name.
- [x] Capture YourMT3 and TransKun source instrument identity; leave Basic Pitch identity unknown rather than fabricate it.
- [x] Preserve instrument identity through cross-model consensus, duplicate reduction and onset stabilization.
- [x] Add regression tests for fusion and duplicate-reduction provenance union.
- [ ] Confirm final Python CI (run 49871574847), strict Ensemble real-audio test (49871574963), and Full-Mix test (49871574883); all are pending at the time of this update.
- [ ] Confirm Windows Ensemble build (run 49871556939) for runtime source commit ec498955.
- [ ] Add final-piano diagnostics grouped by original instrument/program before changing role-selection behavior.
- [ ] Use those diagnostics to develop melody/bass/accompaniment role selection based on measured evidence, not GM program assumptions alone.
- [ ] Listen to the new output and compare against aligned reference material before claiming musical improvement.
