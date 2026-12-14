# Musical Quality Audit & Breakthrough Roadmap

## 16. 2026-12-14 — Source-faithful MIDI default: keep chord hypotheses out of the default note stream

### Evidence from the prior full-song run

- The prior sidecar recorded 754 selected arrangement events (517 melody, 157 bass, 68 harmony, 12 inner voice) but the exported MIDI contained 841 notes.
- The run explicitly set `use_chords=True` and warned that inferred chord accompaniment was enabled. The 87-note net difference is consistent with the extra chroma-derived arpeggio events added by `arrange_as_piano`; these notes were not part of the selected source-evidence ledger.
- In the 74–84 s passage, repeated lead events have corroboration from multiple independent model families and/or separated-stem evidence. No re-attack cleanup threshold was changed; those events remain protected pending direct listening.
- The prior report's 100% coarse RMS-window coverage does not establish pitch or phrase accuracy. Likewise, the final note ending at 135.305 s does not justify adding notes into the remaining source tail without checking whether it is fade/reverb/silence.

### Change applied

- The desktop Studio now runs `transcribe_audio(..., use_chords=False)` by default.
- The full-song ensemble benchmark script uses the same setting so the measured MIDI reflects the app's default behavior.
- Key/chord hypotheses are still calculated and displayed in the analysis report. Only the automatic synthesis of those hypotheses into left-hand arpeggio notes is disabled by default.
- The lower-level API still supports explicit `use_chords=True` experiments. This is not deletion of the chord engine.
- Added a GUI-worker regression test asserting that inferred chord arpeggiation is disabled by default.

### Validation and acceptance

- PR CI on final code/script head `4c453f13876c745f86c19443b33f6aec8dd499e3`: run [49318087796](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49318087796), Python 3.10 + 3.11 + Ruff all passed.
- Fresh source-faithful full-song run: [49318074424](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49318074424), pending at this checkpoint. Inspect its MIDI and sidecar before claiming a musical improvement.
- Windows Ensemble build: [49318055078](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49318055078), pending at this checkpoint.
- Keep PR #8 Draft until the new artifact is inspected, the portable build is tested on the reference PC, and a human audition accepts the arrangement.

---


**Audit date:** 2026-12-10  
**Branch reviewed:** `feature/ai-remake-intelligence`  
**Reviewed head:** `053881944e9700ca2562c13289dd38dc40bca894`  
**Pull request:** #8 (Draft; base `development`)  
**Scope:** AI Music Transcriber only. This document does not apply to NARAKA MIDI MASTER.

## 1. Executive assessment

The project has moved beyond a minimal MP3-to-MIDI prototype. It now has a meaningful system architecture: three-model transcription evidence, a pianist-oriented reduction layer, explainable music-analysis modules, an editable desktop studio, MIDI round-trip validation, and experimental source/AI-remake analysis.

The biggest remaining risk is no longer the lack of another model. It is the lack of a repeatable, reference-backed evaluation loop that proves each engineering change improves the musical result.

**Current product claim:** an actively developed local-first pianist-minded transcription workbench.  
**Not yet a valid claim:** studio-grade transcription, production-ready Windows release, or consistently professional piano arrangement.

## 2. What has been built

### Audio and transcription
- Local audio import and normalization for common audio formats.
- A strict collaborative ensemble: YourMT3+, Basic Pitch and TransKun V2 analyze the same full mix; their note evidence is fused into one result.
- Conservative evidence reduction rather than blindly unioning every model event.
- Optional Demucs vocal/accompaniment separation. The full-mix models remain the primary path; Basic Pitch evidence from the separated vocal stem is supplemental and conservatively gated.
- Sequential model execution and memory-management measures intended to reduce pressure on the 6 GB VRAM reference GPU.
- MIDI save/reopen validation for event-bearing tracks and note pitch, velocity and timing.

### Music intelligence and arrangement
- Shared beat-grid, tempo and meter hypotheses, with conservative onset stabilization.
- Key/chord hypotheses, bass-supported inversion hints and confidence alternatives.
- Phrase and repeated-motif analysis.
- Candidate section-boundary and section-similarity analysis.
- Voice-leading diagnostics for crowded voicings, large leaps and parallel intervals.
- A Pianist Intelligence reduction layer that prioritizes salient events, supports density profiles, routes lower notes toward the left hand and keeps inferred accompaniment separate from source-derived evidence.
- An explicitly source-faithful arrangement target: preserve the song from intro to ending; do not invent fills, extra climax notes or an artificial outro.

### Desktop product
- Branded Windows desktop GUI, source audio and MIDI preview, analysis report and Piano Roll.
- Piano Roll editing: create, move, transpose and delete notes, adjust duration/velocity, undo/redo and verified save.
- Waveform timeline with seek/playhead synchronization.
- Portable `.gclproj` sessions.
- Release update checker, SHA-256 verification and staged update/rollback support.

### Experimental AI remake branch
- Shared audio fingerprinting for tempo, chroma/key, sections and lead-melody contour.
- Candidate identity gate that compares source and remake and rejects melody/structure drift.
- Local ACE-Step provider adapter and adaptive cover-strength sweep.
- This remains experimental and separate from the default transcription path. No live ACE-Step generation or real-song A/B/C evaluation is claimed by this audit.

## 3. Verification snapshot and limits

- Latest Python CI for reviewed head: run `48492292232`, completed successfully.
- The latest recorded test result is 163 passing tests on Python 3.10 and 3.11; Ruff passed.
- Windows Ensemble Desktop Build run `48491969291` was still in progress at audit time, at the PyInstaller packaging step. No artifact was present in that run at the time of inspection.
- The Windows build was started from parent commit `1a2dae7`; reviewed head `0538819` only changes import ordering in a test file, not application code.
- Unit tests and GUI startup smoke tests do not establish transcription quality on real music.
- No controlled listening test or note-level evaluation of the current three-model output against aligned reference MIDI has been completed as part of this audit.
- Demucs adapter tests are mocked; they do not prove real Demucs inference, separation quality or VRAM behavior on the reference PC.
- A passing remake fingerprint gate is necessary but not sufficient evidence that a generated candidate preserves the song.

## 4. Main technical risks

1. **No reliable quality feedback loop.** Without a stable benchmark corpus and metrics, model weights, thresholds and arrangement changes cannot be judged objectively.
2. **Fixed ensemble weighting may be miscalibrated.** YourMT3 is currently treated as the full-mix anchor, with fixed source weights. This is a useful starting point, not proof that the anchor or weights are best across genres.
3. **Source separation is only auxiliary.** The vocal stem currently adds conservative lead evidence; the complete ensemble is not yet independently comparing a vocal-focused pass and an accompaniment-focused pass.
4. **Strict ensemble failure behavior is safe but brittle.** Requiring all three models avoids silently pretending a partial result is the full ensemble, but the application must clearly identify which model failed and preserve diagnostics.
5. **Articulation needs explicit quality control.** A technically correct pitch sequence can still sound poor when note tails are too long, repeated notes overlap, attacks are late, or sustain-pedal behavior is confused with MIDI note duration.
6. **Musical analysis is mostly diagnostic.** Key, chord, phrase, section and voice-leading reports must be evaluated against real examples before they are allowed to rewrite detected notes automatically.
7. **Windows packaging and real-device inference remain release gates.** A successful Python CI run is not the same as a successful packaged end-to-end conversion on the minimum hardware.

## 5. New initiatives, in priority order

### P0 — Build a Musical Benchmark Harness (highest priority)

Create a small, versioned private/local benchmark set with diverse material:
- exposed piano or keyboard;
- vocal-led music with reverb/echo;
- dense accompaniment;
- fast rhythmic passages and repeated notes;
- at least one song with a trustworthy aligned reference MIDI per evaluation batch.

For each song, store audio hash, reference MIDI hash, alignment offset/scale, evaluated sections, model versions and analysis settings. Keep copyrighted/user audio out of the public repository unless explicitly authorized.

Evaluate each model independently and the fused result using:
- note precision, recall and F1 with pitch-aware onset matching;
- onset and offset error, note-duration error and velocity error;
- melody contour agreement and phrase coverage;
- beat/onset drift and section coverage;
- false-note density, duplicated notes and excessive polyphony;
- playable piano range and hand/voice-crossing diagnostics.

Add a regression report comparing the current baseline with every candidate change. Do not accept an algorithm change merely because its unit tests pass.

### P1 — Add a Note Evidence Ledger

Give every proposed MIDI note traceable evidence:
- originating model(s) and source stem;
- onset/duration/pitch estimates from each source;
- confidence and salience values;
- which evidence corroborated or disagreed;
- why the event was retained, merged, shortened or rejected.

Calibrate source reliability from the benchmark results rather than assuming fixed weights are universally correct. Keep model disagreement visible in the report/Piano Roll. Do not allow any one model to become unquestioned ground truth without benchmark evidence.

### P2 — Make separation adaptive and role-aware

Keep the full-mix ensemble as the control path. Detect when vocal dominance, echo, masking or low lead confidence justifies extra analysis. Only then run the more expensive separated-stem pass.

Use:
- vocal stem primarily for lead-melody evidence;
- accompaniment stem for bass, harmony and instrumental evidence;
- full mix as the alignment and identity reference.

Run specialist stem inference only where it is likely to add evidence. Fuse it with the same provenance-aware event system; never concatenate stem outputs blindly. Measure separation leakage and the added runtime/VRAM cost.

### P3 — Create a dedicated Articulation and Note-Length Engine

Treat pitch detection and note articulation as separate problems. Estimate note ends from model offsets, local energy/envelope changes, repeated-pitch attacks, phrase context and sustain-pedal evidence.

Rules:
- avoid unnecessarily long note tails;
- prevent same-pitch retriggers from merging into one sustained note;
- do not shorten every note to a fixed duration;
- preserve legato where the performance supports it;
- represent sustain pedal separately instead of baking all reverb into long MIDI notes;
- use rhythm-grid snapping only when the measured onset is already near a plausible grid point.

Add articulation profiles such as clean/staccato, balanced and legato, but make the default crisp and controlled rather than uniformly short.

### P4 — Make the default piano reduction intentionally sparse

The default arrangement should favor two clear musical roles:
- **Right hand:** lead melody, with only essential nearby harmony.
- **Left hand:** bass anchors and selective chord support.

Do not create dense inner voices by default. Add inner-voice material only when evidence is strong and it improves harmonic continuity. Use a per-bar density budget and melody-priority rules so accompaniment cannot mask the lead. Keep uncertain inferred notes distinguishable from notes supported by the audio.

### P5 — Add a visible quality and uncertainty report

At the end of each conversion, report:
- which models ran and whether each succeeded;
- whether source separation was used;
- confidence and disagreement by section;
- likely missed notes, false-note clusters and rhythm instability;
- excessive note length, overlap and density warnings;
- whether the MIDI passed structural round-trip checks;
- whether a reference-MIDI benchmark is available.

The report must distinguish measured facts from heuristic suggestions. A clean-looking score must not be presented as proof of a high-quality transcription.

### P6 — Complete a real Windows end-to-end release gate

On the minimum reference PC (Xeon E3-1270 v3-class CPU, 16 GB RAM, GTX 1660 Ti 6 GB VRAM):
1. install/unzip the portable package;
2. open the GUI and import a real MP3/WAV;
3. execute the complete three-model ensemble;
4. verify memory use, progress, failure messages and cancellation/recovery;
5. edit a note in Piano Roll;
6. export, reopen and compare the MIDI events;
7. listen to the source and exported MIDI;
8. capture a reproducible report and package hashes.

Run a separate benchmark on stronger hardware to verify that automatic scaling improves throughput without changing musical correctness.

### P7 — Keep AI Remake experimental until the baseline wins

The ACE-Step branch can become a useful optional rescue route for difficult source recordings, but it must not replace original-audio transcription by default. First prove that the candidate gate correctly rejects altered melodies and section drift on real songs. A generated recording is never ground truth for the original.

## 6. Recommended execution sequence

1. Freeze a known-good code baseline and finish the Windows package smoke test.
2. Build the benchmark harness and evaluate the current three models separately and fused.
3. Use the benchmark to recalibrate fusion and add the Note Evidence Ledger.
4. Improve articulation and the sparse two-role piano reduction.
5. Add adaptive stem analysis and visible uncertainty reporting.
6. Complete end-to-end Windows testing and only then consider merging/releasing.
7. Resume AI Remake experiments after the source-faithful pipeline has a measurable baseline.

## 7. Definition of “first credible release”

The first credible release is not defined by the number of AI models or features. It is defined by evidence that:
- the portable app opens and converts a real song on the minimum hardware;
- all three primary models contribute to one auditable result;
- MIDI export survives reopen/round-trip validation;
- reference-backed metrics are recorded and do not regress from the baseline;
- lead melody remains recognizable, accompaniment is restrained, and note lengths sound controlled in listening review;
- the application reports uncertainty and model failures honestly.

**Core principle:** build a system that can prove why each note exists, not merely a system that can produce more notes.


## 8. Implementation batch — 2026-12-10

The first consolidated implementation pass has now landed on `feature/ai-remake-intelligence`:

- [x] **Benchmark Lab:** added `gcl-musical-benchmark` and `scripts/run_musical_benchmark.py`. It runs isolated YourMT3 / Basic Pitch / TransKun comparisons and the fused ensemble against a local manifest of aligned reference MIDI files.
- [x] **Expanded objective metrics:** added note precision/recall/F1, onset/offset/duration/velocity errors, notes-per-second, median duration, long-note ratio, peak polyphony and heuristic upper-voice contour similarity.
- [x] **Reference-based weight calibration:** optional bounded recommendations from isolated-model F1 scores. The ensemble reads `%USERPROFILE%\\.gcl\\fusion_weights.json` or `GCL_FUSION_WEIGHTS_PATH`; defaults remain unchanged until a user supplies a validated local calibration.
- [x] **Note Evidence Ledger:** every fused event stores model/stem contributions, and the Studio writes a sibling `.analysis.json` sidecar with source/MIDI hashes, runtime package versions, exported MIDI events, reduction counts and quality diagnostics.
- [x] **Adaptive Demucs:** primary model evidence is evaluated first. Demucs is skipped when the full-mix lead evidence is already sufficiently corroborated, and is only attempted for a complete ensemble whose lead evidence remains weak. Basic Pitch separately evaluates vocal and accompaniment stems, then fuses lead and bass/harmony support conservatively.
- [x] **Articulation pass:** default crisp MIDI gate, repeated-same-pitch release handling, and separate balanced/legato modes in the arrangement API. The pass never extends model note durations.
- [x] **Sparse role-aware reduction:** conservative onset-cluster density cap that reserves a bass anchor and a plausible lead anchor. Inferred chord accompaniment is disabled by default; it remains opt-in.
- [x] **Studio visibility:** the GUI reports the generated evidence sidecar path.

### Batch verification still required

- New tests were added for density, articulation, provenance, quality sidecars, benchmark aggregation, calibration bounds and adaptive vocal gating.
- The earlier 163-test CI result predates this implementation batch. Do not treat it as validation of these new changes; the new branch CI must pass.
- The Windows portable build must complete from a commit containing this batch, and its packaged smoke test must pass.
- No actual three-model inference or listening benchmark on the user's Dữ thiên tề source has been run in this implementation pass. The benchmark needs local audio/reference files; do not upload private/copyrighted media to the public repository.
- Calibration suggestions must be evaluated on held-out songs. They must not be written into the active user config merely because a single song scored well.

**Immediate acceptance gate:** new CI green, portable Windows artifact present, and at least one local reference-backed A/B evaluation plus listening review before merge/release.


## 9. Windows checkpoint bootstrap fix — 2026-12-10

- [x] Replace the YourMT3 registry's Git-LFS clone requirement at the Studio boundary with a direct Hugging Face Hub HTTPS file download. The upstream mt3-infer package remains untouched; its normal loader sees the pre-populated expected checkpoint path and does not enter the Git-LFS branch.
- [x] Derive repository ID, repository type, filename, revision and destination from the installed mt3-infer model registry instead of hard-coding the checkpoint folder layout.
- [x] Verify the upstream-recorded SHA-256 before installing the checkpoint and copy through a temporary file followed by atomic replace.
- [x] Use a writable per-user model cache (%LOCALAPPDATA%\\GIA CAT LINH\\mt3_checkpoints on Windows) and respect an explicitly configured MT3_CHECKPOINT_DIR.
- [x] Add huggingface-hub to the multitrack extra and bundle it in the portable Windows PyInstaller package.
- [x] Add tests for Hub Space URL parsing, cache reuse, HTTP download, hash mismatch rejection and missing dependency diagnostics.
- [ ] Run CI and build the revised Windows portable package.
- [ ] Run the new Windows build on the user's machine and confirm first-run checkpoint download and full three-model transcription. Automated unit tests do not prove that the remote checkpoint is currently accessible from every network.

**Root cause from the user's screenshot:** mt3-infer configures the YourMT3 checkpoint source as a Hugging Face Space repository with source_type git_lfs. The upstream download helper runs git clone and git lfs pull; the user's Windows environment does not have Git/Git LFS available. This caused the strict ensemble to abort when YourMT3 could not initialize. The new bootstrap removes that local executable dependency.


## 10. Duplicate Studio window fix — 2026-12-10

- [x] Root cause confirmed in `DemucsVocalSeparator._command()`: the frozen Windows build used `sys.executable -m demucs.separate`. Under PyInstaller, `sys.executable` is `GIA_CAT_LINH_AI_MUSIC_STUDIO.exe`, not `python.exe`, so analysis launched a second copy of the Studio.
- [x] Frozen builds now call the upstream Demucs CLI function `demucs.separate.main(options)` in-process from the existing transcription worker. Source checkouts continue to use the regular Python subprocess path.
- [x] Preserve CUDA OOM detection and CPU retry for both in-process exceptions and subprocess failures.
- [x] Add regression tests proving frozen execution never calls the subprocess runner and proving the in-process CUDA-to-CPU retry.
- [ ] Confirm Python CI on 3.10 and 3.11 after the new regression tests.
- [ ] Confirm a portable Windows package built from this fix passes the packaged GUI smoke test.
- [ ] User-side acceptance: clicking Analyze opens only the existing Studio window while Demucs runs; the three primary model steps and optional stem pass complete without a second GUI instance.

**Observed failure mechanism:** this duplicate window is independent of the Git-LFS checkpoint failure. The checkpoint fix addresses YourMT3 initialization; the in-process Demucs fix addresses the extra Studio process.

## 11. Consolidated end-to-end upgrade — 2026-12-10

### Implemented on feature/ai-remake-intelligence

- [x] Evidence scoring: stop treating fixed YourMT3/TransKun priors as calibrated probabilities. The fusion layer emits a documented agreement/timing index based on primary-source coverage and onset consistency. Bounded reference-derived model weights remain optional.
- [x] Long-audio inference: clips longer than 60 seconds are processed in overlapping chunks, then restored to the full-song timeline. Working chunk profiles: YourMT3 32s, Basic Pitch 45s, TransKun 24s, with 2.5s overlap. The chunker uses the shared audio loader and bundled-FFmpeg fallback, so supported formats follow the same decode path.
- [x] Overlap reconciliation: merge adjacent-chunk duplicate detections only when pitch, onset, overlap and chunk-window evidence support the same event; merge sustain-pedal intervals on the original timeline.
- [x] Smart Recovery: save each fully successful backend output locally, keyed by audio hash, package versions, model checkpoint identity and schema. A failed retry reuses the other successful model results. Corrupt, non-object, mismatched and old-schema entries become cache misses.
- [x] Piano Role Intelligence: tag source-supported events as melody, bass, harmony or inner voice using coherent melodic and bass paths; use those roles for two-hand routing without deleting the remaining polyphonic evidence.
- [x] Audio-aware articulation: use pitch-specific harmonic energy envelopes to estimate a note release only when a clear acoustic drop is present. Keep conservative acoustic-tail trimming as fallback and assert that articulation never extends a source note.
- [x] GPU resilience: retry the current YourMT3 or TransKun inference task on CPU only when a recognized CUDA out-of-memory condition occurs. Keep unrelated errors visible. Demucs retains the same CUDA-to-CPU fallback.
- [x] Cooperative cancellation: check between model tasks, chunk boundaries, source-separation stages and analysis/arrangement stages. A completed model result is retained in cache before cancellation can advance to the next task.
- [x] Studio lifecycle: expose a Cancel action, stop closing the main window while a worker is still executing, and automatically close after a cooperative safe stop when the user requested close.
- [x] Single-instance protection: a second frozen Studio executable exits without creating another window. Windows packaging smoke test now intentionally starts a second copy and verifies that it exits while the first instance remains open.
- [x] Checkpoint setup: keep Git/Git LFS out of the YourMT3 setup path; download over Hugging Face HTTPS, verify registry SHA-256, require 1.25GB free space for the initial copy/cache, and clean the temporary Hub cache after atomic installation.
- [x] Hardware visibility: include detected VRAM in the device summary when available.
- [x] Diagnostics: keep per-note provenance, .analysis.json export, role counts, model package versions and confidence semantics.

### Remaining release acceptance gates

- [ ] Green Python CI on both Python 3.10 and 3.11 plus Ruff for the final branch head.
- [ ] Successful Windows Ensemble Desktop Build from a commit containing all of the above, including packaged GUI startup and duplicate-instance smoke test.
- [ ] Confirm the artifact can be downloaded and extracted as a portable Windows folder.
- [ ] Test first-run YourMT3 HTTPS checkpoint download and verified cache reuse on the target Windows PC.
- [ ] Test a long MP3 through all three full-mix models, optional Demucs stems, cancellation/retry and final MIDI round-trip on the minimum GTX 1660 Ti / 16GB reference hardware.
- [ ] Compare at least one aligned reference MIDI and listen to the result. Unit tests do not demonstrate musical quality.

**No release-quality claim is made until the final current-head CI and Windows artifact are verified.** Do not send an older Windows build as a replacement.

## 12. Experimental idea — Zither-style repeated-note articulation (2026-12-10)

**Status: research / gated experiment only. Not enabled in the default arrangement.**

The user suggested that passages with audible echo or a lingering, plucked-string-like decay might sometimes be better represented by several re-articulations of the same pitch, similar to repeated đàn tranh plucks. This is musically plausible in selected passages, but echo/reverb alone is not evidence of repeated physical attacks.

### Proposed decision logic

- Separate the concepts of a new attack, a sustained source tone, acoustic decay/reverb and a true echo repeat. Do not convert every echo reflection into a MIDI note-on.
- Require attack evidence (for example, a fresh broadband/transient rise or renewed pitch-specific energy) before generating a repeated note.
- Check consistency with the beat/phrase and nearby notes; avoid a fixed-rate tremolo pattern unless the source actually supports it.
- Preserve the original note as a sustain when the signal decays smoothly without a fresh attack.
- Keep the feature opt-in/experimental until listening and reference-backed tests demonstrate improvement. When confidence is low, retain the existing articulation unchanged.
- Repeated notes must have non-overlapping same-pitch MIDI gates, sensible velocity variation, and no artificial density increase that masks the melody.

### Evaluation before adoption

Create paired renders (baseline vs. experimental) on exposed plucked-string passages, reverberant piano, vocal echo and sustained legato examples. Compare onset precision, false repeated-note rate, note density, phrase readability and blind listening preference. A change is accepted only if it improves the intended plucked-string impression without damaging sustained notes or creating machine-gun repetition.

**Decision:** keep as a candidate articulation module named *Zither Articulation Intelligence*; do not activate it by default and do not treat echo as a trigger by itself.

### Prototype implementation note — 2026-12-10

- Added an isolated experimental helper, `detect_plucked_reattack_candidates`, which requires both a pitch-harmonic energy rebound and a broadband spectral-flux peak, and applies a conservative level gate relative to the initial attack.
- It returns timestamped candidates with heuristic confidence only. It does **not** split notes, alter the default MIDI, or run automatically in the Studio.
- Regression fixtures cover a strong same-pitch re-attack, smooth sustain and a weak reflection. CI must pass before treating the prototype as validated; real recordings and strong-echo false-positive evaluation remain open.



## 13. Latest verification checkpoint — 2026-12-10 (20:11 +07)

- [x] Current source head `4caea49885cce7e3cbbaec5d3519fcb2218a2eaa` passed Python CI on both Python 3.10 and 3.11, including Ruff: runs [48548920099](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548920099) and [48548931454](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548931454).
- [x] Windows Ensemble Desktop Build [48548920412](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548920412) passed on the same head. The workflow installed the three backends, verified specialist resources, packaged the Studio, completed startup/second-instance smoke checks, and uploaded the portable folder.
- [x] New artifact ID `16408602886`, SHA-256 `acbbe44979702598744e61e6d1b7568f2fdc81d6671475da0535793a6da85491`, expires 2027-03-10. This supersedes older Windows artifacts for this source head.
- [x] The experimental Zither detector was optimized to crop note-local audio before FFT rather than convert/scan the full recording for every note. It remains diagnostic-only.
- [ ] Extract and launch the artifact on the user's Windows PC; verify first-run YourMT3 HTTPS checkpoint download and second-run cache reuse.
- [ ] Complete one full-song three-model conversion on the minimum target PC and retain its MIDI plus `.analysis.json` report.
- [ ] Perform listening review and, where a trustworthy reference exists, section-aware reference evaluation. Check whether the two main piano voices preserve melody and bass without accompaniment crowding; check crisp but natural note releases and reject echo-only false re-attacks.
- [ ] Run paired listening tests before enabling Zither Articulation Intelligence in the default path.
- [ ] Keep PR #8 Draft and unmerged until the real-PC conversion and musical acceptance gates pass.

**Interpretation:** CI and packaging are green; musical quality and real-hardware end-to-end behavior remain open. Do not describe this build as release-ready solely because the workflow passed.


## 2026-12-12 — Quality-first reset after real-audio listening failure

- User reported that the latest MIDI still sounds chaotic. The latest ensemble artifact (767 notes) confirms the output is structurally dense: 484 RH notes with peak polyphony 5 and 283 LH notes with peak polyphony 4. These metrics do not prove musical accuracy.
- Root cause addressed in this experiment: the desktop worker forced inferred chord accompaniment on, and ensemble mode allowed up to three extra corroborated harmony tones per onset. This made the left hand much denser than the previous non-chord sample (283 vs 141 LH notes).
- New baseline: desktop worker and real-audio benchmark disable inferred chord accompaniment by default; ensemble arrangement keeps the coherent melody and bass paths but adds zero extra harmony/inner-voice support notes. All raw model evidence and theory/chord analysis remain available in the analysis report; chord accompaniment can be reintroduced only after a separate listening test.
- This is a deliberate reduction-first experiment, not a claim that the MIDI is now good. Next acceptance checks: compare exported note counts and polyphony, inspect phrase continuity and song-end coverage, then listen to the new artifact before enabling any richer arrangement.


## 14. Continuation checkpoint — 2026-12-14 (rapid re-attack full-song validation)

**Current scope:** `feature/ai-remake-intelligence`, Draft PR #8 against `development`. This is AI Music Transcriber only; NARAKA MIDI MASTER is explicitly out of scope.

### Verified source and build state

- Latest recorded branch head: `c90cb1ffa732cf41568bdf316a59e5b5976bcb65`. Production implementation is `0e89506e631ffc8999b140cde1177fcc64e2b6ee`; the final head adds regression tests only.
- Attack-aware rhythm alignment preserves source/model-supported rapid same-pitch re-attacks and avoids snapping distinct attacks onto one grid point.
- Python CI passed on Python 3.10 (run [49286385143](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385143)) and Python 3.11 (run [49286389712](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286389712)).
- Full-song three-model + Demucs workflow succeeded on the exact test head: run [49286385186](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385186), artifact [16752765433](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385186/artifacts/16752765433).
- Windows Ensemble package run [49286374447](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286374447) succeeded from production commit `0e89506`, which has the same application code as the test-only final head. Portable package artifact [16753567798](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286374447/artifacts/16753567798) is approximately 2.88 GiB. It is a portable folder package, not a standalone single-file EXE.

### Latest measured full-song candidate

- Source: Dữ thiên tề / 与天齐, 137.555 s. All three primary model families ran on the full mix; Demucs vocal/instrumental evidence also contributed.
- Export: 836 notes on exactly two piano tracks (RH 572, LH 264), tempo 123.0469 BPM.
- Median note gate: RH 0.219 s, LH 0.430 s. Same-pitch overlapping gates greater than 10 ms: zero in both hands. Five notes are at or below 45 ms; no note exceeds 2 s.
- Rapid same-pitch onset pairs within 120 ms increased to 18 in RH (13 in the previous candidate) and 7 in LH. This may preserve real attacks but may also retain false retriggers; it is not a musical-quality score.
- No human audition or aligned ground-truth evaluation has accepted this MIDI. Model-evidence agreement and coarse activity coverage must not be presented as transcription accuracy.

### Next engineering batch — source-level quality, not more note generation

- [ ] Inspect 74–84 s against the original MP3 and the available vocal/instrumental stem evidence. Trace each dense RH repeated-pitch event to model family, stem, attack evidence and phrase contour before changing thresholds.
- [ ] Reduce false retriggers only when independent attack evidence is absent; preserve genuine repeated notes and do not globally raise minimum note duration.
- [ ] Audit LH roots/chord support, note gates and dynamics. Keep LH subordinate; do not add inferred notes merely to increase its note count.
- [ ] Inspect the final 2.9 s of the source. Determine whether the gap is musical content, fade, reverb or silence before changing song-end coverage.
- [ ] Produce a paired baseline/candidate report with note-level provenance and section-local metrics; keep the two-track MIDI invariant.
- [ ] Re-run Python CI, full-song three-model inference and Windows Ensemble packaging from one exact source head after any production-code change.
- [ ] Keep PR #8 Draft/unmerged until the actual MIDI is auditioned and the Windows package is verified on the reference PC.

**Acceptance rule:** no threshold change is accepted solely because it lowers note count, improves a structural metric or passes unit tests. The melody must remain source-faithful, attacks crisp but credible, and the left hand restrained. Keep the complete MP3 structure authoritative; do not invent fills, climax notes or outro material.


## 15. Superseding checkpoint — 2026-12-14 (phrase-local and diagnostic validation)

This section supersedes earlier Dec 14 sample counts and artifact references where they conflict. The current recorded documentation head is `8c5ec8c19e197ce3a515bac9c6dba428c4925eb8`; the latest application-code payload used by the Windows build is `9447956dbe305259049664e54d27ae769b1aff1f`. Later commits on the documented head are documentation/test-only as recorded in PROJECT_CONTROL/STATUS.md.

### Verified software and artifact state

- Python CI on documentation head `8c5ec8c` passed Python 3.10 and 3.11 with Ruff: [run 49278706980](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49278706980).
- Full-song three-model run [49275876251](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251), artifact [16746366781](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251/artifacts/16746366781): 137.555 s source, 123.05 BPM, 2,382 fused events, 841 exported notes on exactly two piano tracks (RH 573 / LH 268). RH median/p90 gate 0.222/0.268 s; LH 0.430/0.731 s; peak polyphony RH 3 / LH 4; no same-pitch overlaps >10 ms; no note >2 s.
- Internal vocal-evidence ledger: 423 events, 354 strict same/one-octave alignments (83.69%), 369 broad pitch-class alignments (87.23%), 14/14 detected evidence phrases retained something. These are model-evidence alignment diagnostics, not ground-truth accuracy. RMS coverage is only coarse activity coverage.
- MIDI note ends at 135.305 s, leaving about 2.25 s before the 137.555 s source end. Determine whether this is fade/reverb/silence before considering any tail notes.
- Windows Ensemble Build [49275843679](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679) passed backend/resource checks, full build, packaged GUI/model-enabled smoke test, updater and portable uploads. Portable artifact [16748412771](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679/artifacts/16748412771) is ~2.88 GiB. Lightweight updater [16746502684](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679/artifacts/16746502684) is ~47.9 MiB and is an EXE-only in-place patch requiring the existing `_internal` folder; it is not a standalone install.
- PR #8 remains Draft/open/unmerged against `development`. No human audition has accepted the MIDI as musically final. NARAKA MIDI MASTER remains out of scope.

### Next source-audit batch (do not change thresholds before evidence review)

1. Audit the 74–84 s RH sequence event by event. For each repeated/neighboring pitch, inspect exact onset, gate, model-family provenance, stem provenance, attack evidence, local contour and neighboring phrase. Do not treat several stem passes from Basic Pitch as independent model votes.
2. Separate three cases: (a) true same-pitch re-attack, (b) a different melodic note or chord tone that happens to repeat a pitch, and (c) echo/harmonic leakage. Only case (c), when unsupported by independent source evidence, is eligible for removal. Preserve genuine fast attacks; never apply a global minimum-note-duration increase.
3. Audit LH root motion and chord-tone support against the full model ledger and music-theory/chord analysis. Keep occasional hand crossing when evidence supports it; do not clamp the whole LH to a fixed register or add notes merely to fill accompaniment.
4. Inspect the final 2.25 s of source waveform/activity and the last source-supported note. Classify the remainder as musical event, fade, reverb or silence before changing song-end coverage.
5. Produce a paired baseline/candidate comparison with section-local metrics and per-note provenance. Include note count, gate distributions, repeat attacks, overlap collisions, phrase contour and LH/RH balance; label all model-derived measures as diagnostics, not accuracy.
6. Only after the source audit identifies a reproducible defect, make the smallest isolated code change and add a regression fixture for that exact failure. Re-run Python 3.10/3.11 + Ruff, full three-model + Demucs workflow, and Windows Ensemble packaging from one exact application-code head.
7. Keep PR #8 Draft until a human listens to the MIDI and the portable build is tested on the reference PC.

**Quality gate:** the MP3 remains the authority for content. The Claude MIDI is a playability/style comparator, not a replacement for source phrases. Do not invent fills, climax notes or outro material. Preserve exactly two piano-hand tracks, clean but credible articulation, and subordinate accompaniment.

## 16. Bass re-attack evidence audit — 2026-12-14

The latest source-faithful sample artifact (run 49318074424, artifact 16774100326) exposed a specific weakness in the articulation policy: some same-pitch bass events independently corroborated by YourMT3 and Transkun were merged into a longer gate when the mixed-audio transient detector did not report a sufficiently strong attack. The correction preserves bass boundaries only when at least two distinct primary model families agree and the onset spacing is at least 100 ms. Basic Pitch full-mix and stem-specific passes remain one family.

Regression coverage includes a corroborated bass re-attack with no clean transient and a negative case where Basic Pitch plus its instrumental stem view must not count as two independent models. Existing uncorroborated-fragment coalescing remains in place.

This change is a targeted hypothesis, not a claim of improved musical accuracy. Await Python CI, full three-model transcription, Windows packaging, and inspection of the new MIDI/ledger. Separately, the same artifact shows that the current vocal-retention metric is mostly octave-shift tolerant (19 same-register, 340 one-octave, 17 two-octave matches among 376 pitch-class-aligned events); this register policy needs a source/reference audit before modification.

