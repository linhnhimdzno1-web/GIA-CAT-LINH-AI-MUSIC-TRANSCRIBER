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
- [ ] Confirm all three models contribute useful evidence on real-world audio; current full-song sample is YourMT3+-only.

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
- [ ] Inspect the actual real-audio JSON report before calibrating thresholds.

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
- [ ] Rebuild on current source after meaningful code changes and inspect the exact artifact; last confirmed Windows build is on earlier source.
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

Latest verification (2026-12-15): Python CI passed on Python 3.10/3.11 (run 49484737509). The full-song sample workflow passed (run 49484737484), but it runs YourMT3+ alone and is not a three-model ensemble quality test. Its diagnostics flagged dense right-hand polyphony/retriggers and near-uniform velocity; listening review remains required.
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
