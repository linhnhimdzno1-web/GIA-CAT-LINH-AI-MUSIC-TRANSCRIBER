# Project Roadmap — GIA CAT LINH AI MUSIC TRANSCRIBER

This is a staged plan, not a claim that every stage is complete. Mark a task complete only after code and test evidence exist.

## Phase 0 — Scope and continuity
- [x] Confirm this is a standalone MP3/WAV-to-MIDI application.
- [x] Record that NARAKA MIDI MASTER is a separate project and must not be touched.
- [x] Save architecture and handoff notes in GitHub.
- [x] Establish this persistent project-control folder.
- [ ] Keep this roadmap and status file synchronized with each meaningful development session.

## Phase 1 — Strict three-model inference
- [x] Make the normal transcription default the collaborative ensemble.
- [x] Run YourMT3+, Basic Pitch, and TransKun V2 sequentially on the same input path.
- [x] Reject partial ensemble output if a model errors or returns no usable notes.
- [x] Report model-specific failures and successful model note counts.
- [x] Remove individual model selection from the primary GUI workflow.
- [x] Verify the complete strict-ensemble path with current CI (Python 3.10/3.11 + real-audio Ensemble run passed on 2026-12-09).
- [ ] Confirm all three models contribute useful evidence on the committed real-world test audio.

## Phase 2 — Evidence fusion and pianist intelligence
- [x] Revisit the old consensus gate that prevented TransKun-only evidence from contributing.
- [x] Add source-specific gates for carefully selected specialist-only events.
- [ ] Evaluate pitch/onset/duration matching against listening tests and aligned reference MIDI where available.
- [ ] Calibrate false-positive suppression without deleting valid melody, bass, or accompaniment notes.
- [ ] Improve musical structure, melody/harmony separation, piano voicing, hand assignment, note duration, velocity, and sustain handling.
- [ ] Keep note-level uncertainty/confidence visible in diagnostics rather than pretending every note is certain.
- [x] Implement reusable structural MIDI diagnostics for per-track register, duration, velocity, density, peak polyphony, repeated-note attacks, and heuristic warnings.
- [x] Display those diagnostics and warnings in the desktop Report panel after MIDI export.
- [ ] Pass CI for the new diagnostics tests and inspect the real-audio JSON report before calibrating any transcription thresholds.
- [ ] Add regression tests for dense mixes, piano solo, quiet notes, chords, repeated notes, and timing disagreement.

## Phase 3 — MIDI integrity and editing workflow
- [ ] Verify MIDI round-trip serialization preserves pitch, start/end time, velocity, tempo, and track structure.
- [ ] Prevent earlier note-mismatch regressions.
- [ ] Verify one final MIDI is produced from the fused result (not three competing model exports).
- [ ] Verify Piano Roll editing, playback/preview, and export all operate on the same current edited MIDI.
- [ ] Verify long audio and edge cases do not freeze the GUI or corrupt output.

## Phase 4 — Windows Ensemble package
- [x] Build using the **Windows Ensemble Desktop Build** workflow, not the lightweight Basic Pitch-only Windows build (successful artifact; source matches current application source, although artifact commit predates docs/tests-only commits).
- [x] Verify the package includes all three runtimes and required model assets/checkpoints where licensing permits (workflow dependency/checkpoint verification passed).
- [ ] Verify startup, model preflight, audio loading, inference, Piano Roll, playback, and export on Windows (startup smoke test passed; full user workflow remains unverified).
- [ ] Verify sequential model loading/release is suitable for the user's GTX 1660 Ti 6 GB GPU.
- [x] Record package artifact name, size, run URL, and commit SHA in PROJECT_CONTROL/STATUS.md; confirm model download/offline behavior separately.
- [ ] Only then label the build ready for user testing.

## Phase 5 — Real listening evaluation and release
- [ ] Test the committed sample audio: "[Vietsub + Pinyin] Dữ thiên tề - 与天齐 - Chỉ Tiêm Tiếu - 指尖笑.mp3".
- [ ] Compare model evidence, fused note count, duration, pitch range, and MIDI playback by ear.
- [ ] Fix musical defects based on actual listening and regression tests.
- [ ] Produce a clear release note and a single recommended Windows package.
- [ ] Preserve the last known-good build and document rollback steps.

## Acceptance criteria
A release candidate is acceptable only when:
1. All three required models actually process the same source audio successfully.
2. Fusion produces one coherent MIDI, with diagnostics proving each model ran.
3. No silent single-model or spectral fallback occurs in the user workflow.
4. MIDI validation, GUI workflow, and Windows package checks pass.
5. The package is the Ensemble build and is verified, not merely a successful lightweight build.
6. Musical quality is honestly described as evaluated or not yet evaluated; CI success alone is not proof of transcription quality.
