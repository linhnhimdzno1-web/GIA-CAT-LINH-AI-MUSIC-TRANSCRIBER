## 2026-12-12 — Chord-aware two-hand accompaniment experiment

- [x] Inspect the latest real MIDI and identify the remaining imbalance: RH 483 notes, LH 141 notes; vocal evidence retention 54.31% (internal evidence retention, not ground truth).
- [x] Keep the final MIDI at two piano tracks; merge inferred chord accompaniment into the left-hand track rather than exporting a third harmony track.
- [x] Enable chord analysis in the real-audio benchmark and desktop transcription worker.
- [ ] Inspect the fresh chord-enabled artifact and compare LH density, range, gates, polyphony and harmony stability.
- [ ] Listen for masking, repetitive arpeggios or incorrect chord changes; tighten chord confidence/voicing only if the actual audio supports it.
- [ ] Re-run Python 3.10/3.11 CI, full MP3 ensemble and Windows build from the same latest source head; inspect the packaged Windows artifact before asking the user to test.
- [ ] Preserve the original MP3's complete melodic content and keep attacks concise. Do not imitate missing phrases from the private pianist reference or add unsupported notes.

## 2026-12-12 — Real-output review and vocal evidence retention

- [x] Real three-model sample completed; reopened MIDI and detailed sidecar rather than relying on summary JSON.
- [x] Confirmed all three primary models and both Demucs stem passes contributed evidence.
- [x] Added vocal-stem evidence retention report: compare fused `vocal_lead` events one-to-one against exported melody notes, allowing octave-only voicing differences and reporting phrases with no retained event.
- [x] Added tests for octave matching, missing phrases, one-to-one matching and unavailable vocal evidence.
- [ ] Validate the new report with Python 3.10/3.11 CI and a fresh real-audio benchmark.
- [ ] Review phrase-level retention findings and manually inspect/listen to uncovered vocal passages; do not interpret model-evidence retention as ground-truth accuracy.
- [ ] Improve LH source-backed accompaniment density and shorten overlong bass gates without inventing notes. Current real candidate is 419 RH / 151 LH, while the private reference is 445 / 448; RH median gate is 0.268 s, LH median gate 0.479 s versus reference 0.269 / 0.245 s.
- [ ] Inspect why source-supported harmony/inner-voice evidence is filtered or routed away from LH. Preserve two-track output and keep melody untouched while experimenting with accompaniment.
- [ ] Build a fresh Windows package from the validated latest branch head. Previous successful Windows artifact was built from older commit `7abca384601cb0dfd90fb0db57a5aebd059fda9f`, before the new vocal-retention diagnostic.
- [ ] Only accept musical improvements after listening to the new MIDI and checking source phrase preservation; note counts and CI do not equal musical quality.

## 2026-12-12 — Source omission diagnostics and next quality gate

- [x] Add coarse sliding-RMS audio/MIDI activity coverage diagnostic; it reports source-active windows without overlapping MIDI activity and does not mutate the MIDI.
- [x] Add tests for uncovered windows, fully covered windows and invalid sample rates.
- [x] Integrate coverage into the committed Dữ thiên tề real-audio smoke report.
- [ ] Inspect the new three-model MIDI + JSON artifact from workflow [48844499634](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844499634); model inference is still running after dependency installation and unit tests passed.
- [ ] Finish Windows Ensemble build, packaged GUI smoke test and artifact uploads in [48844464207](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844464207).
- [ ] Re-run Python 3.10/3.11 CI: run [48844504565](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844504565) was cancelled before tests and lint.
- [ ] Build genuine vocal/phrase-level recall diagnostics using the existing Demucs vocal stem and evidence provenance. Coarse RMS coverage must never be described as vocal phrase accuracy.
- [ ] Keep MP3 content as the transcription authority; use any pianist MIDI only to assess playability/articulation, never to inherit omissions or exact note choices.
- [ ] Preserve all phrases/sections and output only two piano-hand tracks. Do not add notes to fill a gap unless evidence plus high-confidence musical context supports the inference; expose unresolved passages.
- [ ] Accept no quality claim until the new MIDI is heard and compared against the private reference.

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
- [ ] Re-check Python CI after Ruff import-order fix commit `0298d4f`.
- [ ] Confirm all three models contribute useful evidence on real-world audio.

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
- [ ] Verify MIDI round-trip serialization preserves pitch, start/end time, velocity, tempo and track structure.
- [ ] Prevent earlier note-mismatch regressions.
- [ ] Verify one final MIDI is produced from the fused result (not three competing model exports).
- [ ] Verify Piano Roll editing, playback/preview and export all operate on the same current edited MIDI.
- [ ] Verify long audio and edge cases do not freeze the GUI or corrupt output.

## Phase 4 — Windows Ensemble package
- [x] Build using the **Windows Ensemble Desktop Build** workflow, not the lightweight Basic Pitch-only Windows build.
- [x] Verify model packages/checkpoints are present during the CI build.
- [ ] Verify startup, model preflight, audio loading, inference, Piano Roll, playback and export on Windows.
- [ ] Verify sequential model loading/release is suitable for the user's GTX 1660 Ti 6 GB GPU.
- [ ] Rebuild on current source after meaningful code changes and inspect the exact artifact.
- [ ] Only then label the build ready for user testing.

## Progress UX upgrade — 2026-12-11

User requirement: the desktop app must show a real processing report and a determinate 0–100% progress bar, not an indeterminate spinner with no explanation.

Implementation committed on `feature/ai-remake-intelligence`:
- Added structured `TranscriptionProgress` events with stage, state, weighted overall percent, detail and per-model chunk index/count.
- Added per-chunk progress callbacks to the long-audio runner; the UI is updated only after a chunk has actually completed. Opaque model inference remains honestly reported as “processing current chunk”; no fabricated in-chunk percentage is shown.
- Added a 20-row processing report: decode, rhythm, YourMT3+, Basic Pitch, TransKun V2, optional Demucs/stems, fusion, reduction, rhythm alignment, music theory, vocal guidance, piano roles, phrase/section analysis, voice-leading, piano arrangement, MIDI validation and final completion.
- Added explicit cached/skipped/failed/cancelled states and details; the current run clears the in-memory MIDI result at start so an old on-disk MIDI is not presented as this run's new output.
- Kept the original two-argument model-state callback compatible and introduced a separate structured event callback for the Studio.
- Added regression tests for per-chunk reporting and Qt display of real model progress.

**Validation gate:** GitHub Python CI (Python 3.10/3.11 + Ruff) and Windows Ensemble packaging/startup smoke test must pass on the final source head before a lightweight update is offered. A successful GUI startup test is not proof of full Windows model inference.

## Phase 5 — Professional desktop experience
- [x] Introduce first PySide6/Qt shell behind the existing inference service; preserve the current inference core.
- [ ] Implement integrated source waveform/timeline, transport and section navigation.
- [ ] Expand the first note-level Piano Roll into multi-lane track/hand editing with velocity/controller lanes, zoom, snap, multi-select and inspector.
- [ ] Show model lifecycle/progress/errors and note provenance/confidence without exposing raw stack traces by default.
- [ ] Add A/B playback of original audio vs current edited MIDI and guarantee preview/export use the same edit snapshot.
- [ ] Refresh GCL logo/avatar/icon and establish consistent typography, spacing, colors and keyboard shortcuts.
- [x] Add offscreen UI smoke test for Piano Roll note rendering.
- [ ] Add UI automation for project open, audio import, editing, undo/redo, save and export.

## Phase 6 — Real listening evaluation and release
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


## 2026-12-11 — Anchor-aware two-hand routing

- [x] Replace the global pitch-60 split for supporting notes with a local hand-assignment pass.
- [x] Preserve explicit melody-to-right-hand and bass-to-left-hand roles, even when the source register crosses conventional boundaries.
- [x] Route harmony/inner-voice notes using nearby melody and bass anchors plus soft ergonomic register costs; no pitches, timings, velocities or source notes are rewritten or discarded.
- [x] Add regression tests for anchor-aware routing and explicit-role preservation.
- [x] Final-head Python CI/Ruff passed on source commit `afce912bd37e702e5bbcc8d586783a87c61a1c6f` (run [48768163712](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48768163712)); Python 3.10 and 3.11 jobs succeeded.
- [ ] Windows Ensemble package smoke test remains pending in run [48768163709](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48768163709); do not distribute until build, GUI smoke test and lightweight patch upload pass.
- [ ] Listen to a real three-model conversion and compare right/left-hand balance against the current piano reference. The unit tests prove routing invariants, not musical quality.

The routing change is intentionally conservative: it changes only which piano hand receives each already-detected note. It does not generate accompaniment or claim a quality score improvement without listening/reference evidence.


## 2026-12-11 — Adaptive fast-note grouping

- [x] Add tempo/density-aware onset grouping to melody and bass path selection; shorten the grouping window in fast passages to avoid collapsing separate attacks.
- [x] Add tests that distinguish fast sequential notes from chordal onset spread.
- [ ] Confirm Python 3.10/3.11 CI and Ruff pass on test commit `851ac607f72bcc5ee17d24e2bbaa3ae92329068c`.
- [ ] Inspect the regenerated Dữ thiên tề MIDI and sidecar for melody-note recall, phrase continuity, note density and two-hand balance.
- [ ] Compare listening result with the user's reference and retain the change only if it improves the actual piano performance without introducing chord leakage.



## 2026-12-11 — Reference-led piano quality evaluation

- [x] Recover and inspect the user's supplied piano reference MIDI locally; keep the source file out of the public repository.
- [x] Compare the adaptive ensemble candidate's two-hand note counts, register, gate durations, velocity profile and polyphony against the reference.
- [x] Confirm Python 3.10/3.11 CI and Ruff pass on source head `745095b08beedd73645f9e35811bf9491a01e20e` (run [48787861619](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48787861619)).
- [ ] Finish current full-mix ensemble validation [48787861577](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48787861577) and Windows build/GUI smoke test [48787861624](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48787861624).
- [ ] Reduce right-hand over-detection and restore left-hand harmonic support without adding extra exported tracks.
- [ ] Bring note gates and dynamics closer to playable piano articulation; retain short attacks only where the rhythm/audio supports them.
- [ ] Re-run the reference comparison and only retain changes that improve musical structure, not merely summary statistics.

**Measured gap (reference → current candidate):** RH notes 445 → 711; LH notes 448 → 307; median pitch RH/LH 78/54 → 66/42; median gate RH/LH 0.269/0.245 s → 0.124/0.109 s; median velocity RH/LH 78/58 → 97/98. Treat these as calibration targets, not fixed requirements for every song.


## 2026-12-11 — Reference-led hand balance and rhythmic note gates

- [x] Shift soft unanchored hand priors toward reference-informed RH/LH centers (76/54), without a hard register split or global octave shift.
- [x] Add conservative confidence-gated note-gate recovery for labelled melody/bass voices, bounded by the next same-voice attack and tempo.
- [x] Add unit tests for middle-register routing, quarter-note gate recovery, fast attacks and unlabelled-note preservation.
- [ ] Pass Python 3.10/3.11 CI and Ruff on commit `1efdc329eada12628a75aa4df3731442603fa668`.
- [ ] Inspect the real three-model Dữ thiên tề MIDI and compare two-hand balance, note gates and musical phrasing against the user's local reference.
- [ ] Complete the current Windows Ensemble build and verify its portable artifact; the prior run's GUI smoke test passed but the portable folder upload was cancelled.
- [ ] Retain these changes only if the real-audio result improves the arrangement without making it artificially legato or overfilling the accompaniment.

These are targeted hypotheses derived from measured reference gaps, not a claimed score increase. Audio-aware release detection remains downstream of gate recovery and can shorten notes where the source supports an earlier release.


## 2026-12-11 — Hand-specific pianist dynamics calibration

- [x] Add independent RH/LH velocity-quantile shaping to counter the models' compressed/high velocity output while preserving within-hand ordering.
- [x] Add metrical accent shaping after hand dynamics.
- [x] Python CI and Ruff passed on source head `c9dfbbb2ab883cf891d6577fd3e00d001e3e2ba6` ([run 48796259815](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48796259815)).
- [ ] Inspect the real three-model MIDI and sidecar from [run 48796253238](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48796253238); compare RH/LH dynamics and listening quality against the private reference.
- [ ] Complete Windows Ensemble build, packaged GUI smoke test and portable artifact upload in [run 48796253037](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48796253037).
- [ ] Keep or revise the velocity mapping only after listening/reference evaluation; do not treat matching summary quantiles as proof of expressive musicality.


## 2026-12-11 — Ensemble-specific octave-aware pianist voicing

- [x] Add a dedicated octave-only register fitting helper for explicit melody/bass anchors; preserve pitch class, timing, duration and velocity.
- [x] Make reference register fitting opt-in and enable it only in the required YourMT3 + Basic Pitch + TransKun ensemble path. Other backends preserve original pitch behavior.
- [x] Add tests for octave lift, non-role preservation, range limits and default-off compatibility.
- [x] Python 3.10 + 3.11 test suites and Ruff passed on `251fb9738030d641cdb51062a733c42f678505d0`: [run 48800013367](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800013367).
- [ ] Inspect the real MP3 ensemble MIDI from [run 48800003521](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003521); compare hand register, density, articulation and dynamics against the private reference and listen before accepting.
- [ ] Complete Windows portable build, packaged GUI smoke test, lightweight update and full application uploads in [run 48800003483](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003483).
- [ ] If the register pass helps but the RH/LH density remains unbalanced, next investigate stricter melody confidence gates and routing of corroborated mid-register support into the left hand. Do not simply increase note count or invent harmony.


## 2026-12-11 — Real ensemble artifact review and next quality experiment

**Run:** [48800003521](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003521)  
**Code head:** `251fb9738030d641cdb51062a733c42f678505d0`  
**Artifact:** `GIA-CAT-LINH-Ensemble-AI-Sample`, ID `16530007551`

### Measured outcome

- [x] All three full-mix model runs completed: YourMT3 1,796 events, Basic Pitch 1,273, TransKun 524; fused evidence 1,901 events.
- [x] MIDI export contains exactly two tracks: right hand/melody and left hand/source.
- [x] Reopened MIDI metrics were measured independently from the actual binary file.
- [ ] Octave fitting is **not accepted as a quality win**. Median pitch is now RH/LH 75/47 versus private-reference 73/54, but the hand balance and articulation remain materially different.
- [ ] Actual comparison: RH/LH notes 708/288 vs 445/448; median durations 0.151/0.152 s vs 0.269/0.245 s; close same-pitch retriggers 225/134 vs 85/1; sub-80 ms note ratios 11.9%/13.2% vs 0%/0%. The private reference is a style benchmark, not a universal fixed template.
- [ ] Workflow summary currently reports 1,018 exported events but the saved/reopened MIDI contains 996. Correct the count semantics and make sidecar metrics describe the serialized file.
- [ ] Add the detailed `.analysis.json` evidence ledger to the Actions artifact; current workflow uploads only MIDI + the compact diagnostic JSON.

### Next engineering batch — preserve attacks, rebalance the two hands

1. Add a conservative same-pitch fragment evaluator. Use the existing note-local harmonic-energy plus spectral-flux re-attack detector to decide whether adjacent short events indicate fresh physical attacks. Merge only when evidence supports one sustained source note; keep distinct attacks when both signals support a real retrigger. Echo/reverb alone is not a trigger.
2. Add a corroborated mid-register support allocator for the left hand. Require independent model evidence, local phrase/bass-anchor compatibility and ergonomic voice-leading; do not simply shift every pitch above a threshold.
3. Reduce right-hand false events using melodic continuity, independent model/stem support and phrase-level salience, while protecting genuine ornaments and repeated melody notes.
4. Revisit ensemble octave fitting. Replace universal single-reference octave correction with an adaptive phrase/source-register decision, or disable it when evidence is ambiguous.
5. Preserve the default two-track export. Chord inference/third track remains opt-in.
6. Correct post-serialization event counts and upload the full note provenance sidecar. Add regression tests for repeated attacks, smooth sustain, weak echo, event count and two-hand routing.
7. Rerun Python CI/Ruff, the committed MP3 ensemble benchmark and the Windows Ensemble build before evaluating the new MIDI. Keep the private reference local; publish only aggregate non-sensitive measurements.

### Windows gate

- Windows Ensemble run [48800003483](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003483) has passed dependency installation and model-resource verification; PyInstaller packaging is in progress.
- Do not provide a package until GUI launch/second-instance smoke test and both artifact uploads pass. A successful package is still not proof of full transcription quality on the Xeon E3-1270 v3 / GTX 1660 Ti / 16 GB target PC.

**Decision:** keep PR #8 Draft and unmerged. The current MIDI is a useful measurable experiment, not the first release-quality conversion.


## 2026-12-11 — Claude benchmark / stem-guided piano reconstruction (active)

### Benchmark anchor

The user supplied and confirmed a Claude-generated piano MIDI for Dữ thiên tề. Its current measurements are 445 right-hand notes and 448 left-hand notes, with median gates of approximately 269 ms and 245 ms respectively. Use it as a human-listening benchmark, not as a universal note-count template and not as public training data.

### Root causes identified in GCL's previous candidate

1. The melody Viterbi selector was forced to choose an upper-register candidate at nearly every onset group, including many single-model full-mix detections.
2. The Demucs gate used the ratio of all raw upper-register notes and could mistake dense accompaniment for reliable lead evidence.
3. The bass-line selector stopped at MIDI 55, even though the benchmark's left hand reaches MIDI 64; middle-register accompaniment was then classified as harmony and often discarded or routed to RH.
4. The sparse pianist layer admitted only one support note per onset, under-recovering source-supported accompaniment.
5. Rhythm-aware note gates were retained too short unless severely undersized; the following crisp pass shortened the remaining gates again.

### Current implementation experiment

- Switch the Demucs gate to cross-model pitch/onset agreement. Trigger separation when aligned lead events are mostly single-model detections.
- Include Demucs in the real-audio GitHub Actions environment, not just the Windows package.
- When a vocal stem exists, use its note evidence (plus multi-model agreement) to constrain the RH melodic path.
- When an instrumental stem exists, allow supported LH notes through MIDI 64, route stem-supported middle-register notes to the left hand, and admit up to two corroborated support notes per onset.
- Recover only materially short, valid melody/bass note gates, never beyond the next attack.
- Keep the default result to two piano-hand tracks; inferred harmony remains opt-in.

### Acceptance gate

Do not declare success from unit tests or structural statistics. Require:
1. Python CI green including Ruff on the exact final commit.
2. A new full-song ensemble artifact with Demucs actually run and its model/stem provenance present in the sidecar.
3. A/B inspection against the Claude benchmark: RH/LH balance, phrase gaps, note lengths, repeated attacks, pitch contour and density.
4. Listening confirmation that melody is no longer machine-gunned, the left hand has a credible part, and attacks remain clean without clipping sustained notes.
5. Windows Ensemble package and target-PC smoke test.

If the stem-aware experiment does not improve the actual rendered MIDI, revert the corresponding musical changes rather than masking the defect with arbitrary note-count limits.


## 2026-12-11 — Listening benchmark and attack-aware fragment handling

### Evidence from the first Demucs-enabled piano candidate

The user-supplied Claude MIDI is the current song-specific benchmark and remains private. Measurements from the Claude MIDI and GCL candidate were performed on the reopened MIDI files:

| Metric | Claude | GCL before attack-aware correction |
|---|---:|---:|
| Right-hand notes | 445 | 579 |
| Left-hand notes | 448 | 521 |
| Median RH gate | 269 ms | 144 ms |
| Median LH gate | 245 ms | 129 ms |
| Rapid same-pitch repeats RH / LH | 85 / 1 | 149 / 233 |
| RH / LH median pitch | 73 / 54 | 74 / 47 |

The first Demucs-enabled result improved balance relative to the previous GCL output, but repeated-note fragmentation and the low left-hand register remained unacceptable. Stem note counts alone are not the goal.

### Attack-aware correction

- [x] Add local pitch-harmonic + spectral-flux attack detector as the only evidence that can preserve a short same-pitch boundary during coalescing.
- [x] Adapt the initial attack baseline window so fast repeated attacks are not absorbed into the original attack envelope.
- [x] Integrate evidence-gated merging for same-pitch fragments separated by at most 120 ms; preserve a genuine new attack, preserve distinct role paths, and preserve model provenance.
- [x] Add regression tests for smooth sustain, strong repeated pluck, role separation and integration into the default articulation pass.
- [x] Python CI passes 248 tests on Python 3.10 and 3.11, with Ruff clean.
- [ ] Inspect the latest full-song artifact generated after attack-aware integration; compare actual same-pitch repeat counts and gate durations to the Claude MIDI.
- [ ] Reject/relax coalescing if the audio A/B proves that real repeated notes are being deleted.
- [ ] Improve left-hand register/voicing only after the attack-aware MIDI is reviewed; do not shift the entire bass voice by a fixed octave without evidence.
- [ ] Complete the latest Windows Ensemble package and packaged startup/single-instance smoke test.
- [ ] Keep PR #8 Draft and unmerged until the actual MIDI and Windows artifact pass acceptance review.

**Important:** the user's reference MIDI is a private benchmark. Do not upload the reference audio or MIDI to the public repository; record only aggregate measurements and reproducible test logic.


## 2026-12-11 — Repeated-note evidence and role-local MIDI release (active experiment)

### Source-fidelity rules

1. Treat YourMT3, TransKun and Basic Pitch as the three independent model families.
2. A Basic Pitch run on a Demucs vocal/instrumental stem is another view of the same backend, not an extra model vote.
3. A same-pitch note-on survives only when its physical attack is supported by the audio transient detector and sufficient source evidence. Tight echoes, harmonic rebounds and another instrument's coincident transient must not automatically create piano retriggers.
4. Note-off/release decisions are role-local. A right-hand melody event and left-hand bass event at the same MIDI pitch are independent voices and must not trim each other's gates.
5. Do not infer piano key release from the natural decay of a plucked/string-like source in a full mix. Use rhythmic/phrase structure to place a clean MIDI gate, while retaining acoustic attack evidence.
6. Keep the output as two default piano-hand tracks. Do not create inferred harmony or a third track to compensate for uncertain source evidence.

### Current implementation/validation

- The independent-family mapping, stem-aware lead/bass gates, stricter re-attack checks and rhythm-led gates are implemented on `feature/reattack-evidence-audit`.
- The voice-local release correction is implemented on `feature/role-aware-note-release`; test coverage checks overlapping same-pitch melody and bass notes remain independent.
- Python CI and full MP3 benchmark must pass on the exact role-aware branch head. Inspect both the exported MIDI and `.analysis.json`; compare note counts, gates, source-attack gaps, hand balance, phrase contour and stem provenance with the supplied private Claude benchmark.
- Windows build must be generated from this exact source head and pass packaged GUI startup and single-instance checks.
- Only after those checks should the validated commit be fast-forwarded into the PR #8 feature branch. Do not merge PR #8 into `development` or call the app release-ready solely from CI success.


## Phase 2A — Source-faithful phrase coverage (priority from 2026-12-12)

The MP3 is the authority for musical content. Claude is a style/playability comparator only; its omission of vocal phrases must not be reproduced.

- [ ] Build source phrase intervals from vocal activity and source-audio segmentation, including intro/outro and instrumental responses.
- [ ] Align lead-note events to those source intervals and report phrase coverage as complete / partial / uncertain / missing.
- [ ] Detect clear source-vocal phrases with no corresponding MIDI lead activity; surface them as omissions instead of silently accepting a sparse MIDI.
- [ ] When pitch evidence is uncertain, use contour continuity, key/chord context and neighboring phrases to suggest conservative inferred notes; retain confidence/provenance labels.
- [ ] Preserve source-derived melody independently of chord inference and piano hand assignment.
- [ ] Arrange the preserved content into playable RH/LH piano parts only after source coverage is measured.
- [ ] Compare Claude over overlapping source sections for articulation, phrasing, dynamics and playability; never copy its omissions or note sequence.
- [ ] Add regression tests in which a candidate MIDI omits a known source phrase and verify that the coverage report flags it.
- [ ] Release gate: no detected source phrase may disappear without an explicit uncertainty/missing warning.



## Phase 2A implementation note — coarse source activity coverage

- [x] Add a conservative sliding-window RMS activity coverage diagnostic against exported MIDI note activity.
- [x] Include the diagnostic in the real-audio benchmark JSON and add synthetic regression tests.
- [ ] Validate on the full original MP3 and inspect uncovered intervals. This diagnostic is only a coarse audio-activity omission alarm, not a vocal/phrase recognizer.
- [ ] Upgrade to source-vocal phrase intervals and align melodic contours before claiming phrase-level completeness.
- [ ] Keep inferred note recovery opt-in and provenance-labelled; never auto-fill all uncovered windows.


## 2026-12-15 — Continuation after Graphify policy change

- [x] Remove Graphify as a hard development gate when network/DNS prevents installation; continue with manual source/dependency inspection and available CI. Reintroduce Graphify only after DNS/network recovers; never fabricate graph output.
- [x] Audit current pianist repeated-note logic: independent YourMT3/TransKun/Basic Pitch family agreement can preserve a same-pitch re-attack; bass minimum spacing is 100 ms and melody 55 ms (subject to onset tolerance). Basic Pitch stem passes do not multiply independent votes.
- [x] Verify latest PR-head Python CI: run [49322917503](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322917503) passed on 47d63a6.
- [x] Verify full-song three-model workflow and Windows Ensemble packaging both succeeded on production-code commit c217ddac: [ensemble run](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322655134), [Windows build](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322655025). Artifacts: MIDI/diagnostics 16773864128; portable app 16775851382; EXE-only updater 16775780600 (requires existing _internal folder).
- [ ] Re-run full-song ensemble and Windows build from exact latest PR head after the later test-only commits; inspect MIDI and sidecar.
- [ ] Human listening/reference review remains mandatory before claiming musical quality or handing off a final MIDI.
- [ ] Keep PR #8 Draft and unmerged until exact-head validation, packaged app verification and musical acceptance are complete.
## 2026-12-15 — Actual MIDI artifact audit

- [x] Download and parse the three-model full-song artifact (run 49322655134, artifact 16773864128), including MIDI and both JSON reports.
- [x] Record structural diagnostics: 740 notes / 2 tracks / 123.05 BPM; RH 578 notes, pitch 56–90, median gate 0.222s; LH 162 notes, pitch 42–64, median gate 0.368s. RH has 20 same-pitch onset pairs within 120ms; LH has 3; no same-pitch overlap >10ms.
- [x] Correct interpretation of the reported 100% source-activity coverage: coarse activity-vs-any-note only, not melody accuracy; run used no reference MIDI.
- [ ] Audit RH/LH role routing against source provenance. Current candidate is RH-heavy and register-elevated relative to an earlier two-track candidate (V3 report); use this only as a diagnostic comparison, not a ground-truth target.
- [ ] Investigate LH sparse note count and long gates, RH upper-register events, and the 20 rapid same-pitch RH pairs. Do not blanket-transpose or suppress notes without source evidence.
- [ ] Obtain human audition/reference review before accepting musical quality; keep PR #8 Draft/unmerged.