# CURRENT VERIFIED STATUS — 2026-12-10

- Active branch: `feature/ai-remake-intelligence`; PR #8 remains open, Draft, unmerged. NARAKA MIDI MASTER is untouched.
- Latest-head Python CI on commit `fad2362`: run [48540255582](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48540255582) succeeded; both Python 3.10 and 3.11 jobs passed. A duplicate CI run [48540248141](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48540248141) remains in progress and is not needed to establish the green result.
- New articulation change: rapid same-pitch retriggers now force the previous note-off before the next note-on, even when the old note cannot retain the preferred 45 ms minimum gate. Regression test added. Source commit `3204264`; test commit `ffb982e`.
- Latest-head Windows Ensemble Desktop Build [48540209031](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48540209031) is still in progress on source commit `3204264`; no latest-head portable artifact is verified yet. The current docs-only branch head is `011aa25`; it follows the application source commit `3204264` and records the new research/status documentation.
- Previous Windows build [48532745645](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48532745645) succeeded on older commit `c80262e`, with all three model backends, packaged GUI startup/single-instance smoke test, and uploaded 3.09 GB portable artifact. It is not the latest build.
- New user idea recorded in the roadmap: experimental Zither Articulation Intelligence for evidence-backed repeated-note plucks; not enabled by default and echo alone must never trigger it.
- Quality report provides structural measurements only. No claim of professional musical quality until real three-model inference and listening/reference evaluation are completed.
- Next gates: latest-head Python CI + Ruff, latest-head Windows package/smoke/artifact, then full real-audio conversion and musical review on the Xeon E3-1270 v3 / GTX 1660 Ti / 16 GB RAM baseline.
- Keep PR #8 Draft and do not merge/release before these gates pass.

---

# Current Project Status

Last checked: 2026-12-09  
Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`  
Working branch: `development`  
Latest Qt Studio source commits: `d028b4ca`, `b34b8c05`, `ed097314`, `6e7dfc9e`, `6e4d0f47`, `60e11940`
Latest product research commit: `f532456d64d889495fab34995c5aa09bb2cdd706`

## Product boundary

This is the standalone **GIA CAT LINH – AI MUSIC TRANSCRIBER** project. It is not NARAKA MIDI MASTER. Never modify or merge the NARAKA project.

Required workflow: one MP3/WAV → YourMT3+ + Basic Pitch + TransKun V2 analyze the same audio → evidence fusion / Pianist Intelligence Engine → one editable MIDI with Piano Roll, playback and export. Run the three models sequentially where practical. No silent single-model fallback or partial ensemble output.

## Updated musical target — faithful piano transcription first

The user clarified that the COME MY WAY pianist MIDI is an arrangement, not a complete ground-truth transcription of the music-video MP3: the pianist omitted part of the long intro and added notes/flourishes near the ending to create a climax. Do not teach the system to reproduce those edits as if they were present in the source.

The default product target is now **faithful-to-source piano reduction**, not creative pianist embellishment:
- Preserve the source song's full structure and timeline, including intro and ending.
- Do not cut sections or add invented climaxes, fills, or showy notes.
- Translate salient melody, bass and harmony into a playable piano arrangement; do not convert every drum/vocal/transient into piano notes.
- Add only the minimum supporting notes needed for a coherent, playable piano texture, and keep such inferred accompaniment conservative/identifiable.
- Use the supplied pianist MIDI as a partial/arranged reference: compare the genuinely overlapping sections, but do not penalize a faithful source intro for not matching a reference that intentionally omits it, nor treat pianist-added outro notes as source truth.
- Report coverage/missing sections separately from note accuracy. Do not globally force-align away a missing intro or a changed ending.

The 21-second lead-in estimate and weak tail chroma match are consistent with this explanation and must not be interpreted as evidence that the source should be trimmed or creatively rewritten.

## Implemented source

- Strict three-model ensemble is the default transcription path; all models receive the same audio path.
- A model failure or empty result fails the ensemble.
- The primary GUI exposes one Collaborative AI Ensemble workflow, not individual model choices.
- Structural MIDI diagnostics are integrated into the Report panel: per-track register, duration, velocity, density, peak polyphony, retriggers and heuristic warnings. These diagnostics do not rewrite notes.
- Added `src/gcl_transcriber/reference_eval.py`: chroma-based global audio/reference alignment and one-to-one same-pitch/onset MIDI note matching with precision, recall, F1, onset/offset/duration error and velocity error.
- Added `scripts/evaluate_reference_midi.py` to run the evaluator and emit a JSON report. Automatic alignment is explicitly approximate; the CLI supports manually supplied offset/scale.
- Added `tests/test_reference_eval.py` for offset-aware note matching and invalid alignment handling.
- Alignment scoring penalizes reference frames outside the audio overlap so a short matching excerpt cannot win simply by having higher local similarity.

## Latest validation state

- Python CI on `ccba526` failed in `tests/test_reference_eval.py`: MIDI tick quantization made the onset/offset MAE 0.04091 s rather than exactly 0.04000 s. The implementation was not shown to be wrong; the fixture tolerance was unrealistically strict.
- Adjusted the test to accept a 2 ms serialization tolerance in commit `1216ba872a25ea9f7ccf963b238a9af7b7fb27e1`. Fresh Python CI run [48255516277](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48255516277) is in progress. Do not claim green until it completes.
- Product/UX research and an incremental Qt migration architecture were recorded in `docs/PRODUCT_RESEARCH_AND_UX_ARCHITECTURE.md` (commit `f532456d64d889495fab34995c5aa09bb2cdd706`).
- The new reference evaluator and its real-audio use remain unvalidated. The global chroma alignment is approximate and is not a substitute for section-level alignment or listening review.
- Full-Mix Model Sample run [48251893935](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48251893935) succeeded on the previous source commit; it did not use the new COME MY WAY reference pair.
- Windows Ensemble Desktop Build run [48251762928](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48251762928) succeeded on source commit `0036136`. Startup smoke test only; full Windows inference/playback/edit/export remains unverified.
- Do not call the app release-ready. Verify CI and the complete Windows user workflow first.

## Qt Studio implementation — first iteration

- Added `src/gcl_transcriber/qt_app.py`: PySide6 Studio shell with dark professional layout, audio import, fixed three-model ensemble worker on QThread, piano-roll note display and drag move/pitch editing, note inspector, original audio/MIDI preview through Windows MCI, project save/open, verified MIDI edit snapshots and MIDI export.
- Added `run_studio.py`, PySide6 desktop/dev dependencies, Qt Piano Roll smoke test and Windows PyInstaller packaging for the new Studio executable. Legacy Tkinter entry point remains in source.
- Important limitations: model cards are currently static placeholders rather than live per-model progress; waveform/section map, note resizing, hand/track lane separation, undo/redo, A/B transport synchronization and full Windows end-to-end testing are not yet implemented. This is a first functional shell, not a release-ready DAW/editor.
- Latest Python CI run [48257143503](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48257143503) is running on Qt code and includes an offscreen Piano Roll smoke test. Latest Windows build [48257136502](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48257136502) is building the Qt packaged app; inspect results before claiming success.

## Current product/UX audit

- The current GUI is still a Tkinter shell. It has audio selection, fixed ensemble, report, playback buttons and a separate custom Piano Roll, but it is not yet a polished integrated music workstation.
- The repository already has an icon-generation script (`scripts/build_icon.py`), but its generated PNG/ICO is build-time output and the visual identity needs a deliberate compact GCL mark.
- Approved direction: add a professional Qt/PySide6 presentation layer incrementally while preserving the tested Python inference core; do not rewrite model code during the UI migration.
- Detailed competitor feature study, target layout, brand direction, architecture boundaries and release gates: `docs/PRODUCT_RESEARCH_AND_UX_ARCHITECTURE.md`.

## New reference pair received — COME MY WAY

The user confirmed that `COME_MY_WAY_–_SON_TUNG_M-TP_x_TYGA.mid` is the reference MIDI for `SON TUNG M-TP x TYGA - COME MY WAY - OFFICIAL MUSIC VIDEO.mp3`.

Measured locally:

- Audio: stereo, 44.1 kHz, 234.661 seconds.
- Reference MIDI: two piano tracks, 980 and 981 notes; final note ends at 195.833 seconds.
- MIDI tempo map begins at 110 BPM but contains many irregular changes from 157.091 seconds onward (including 165, 80, 55, 11, 22 and 65 BPM); late time signatures also change. The tempo metadata is suspicious and must be inspected before scoring the tail.
- A preliminary chroma scan suggested an audio lead-in of about **21 seconds** and a global time scale near **1.0**. This is provisional; it is not an accuracy score.
- Similarity was strongest through much of the middle and dropped sharply after roughly reference-MIDI time 165 seconds. The final section may be an outro/arrangement mismatch or a local timing issue.
- This is a piano reference against a full-mix music video. Vocals, drums and other instruments need not map one-to-one to piano notes.
- The MP3 and MIDI remain in the conversation/runtime and **have not been uploaded to public GitHub**. Do not commit them without explicit permission.
- Next: run the three-model ensemble on this exact MP3, estimate alignment, inspect weak sections, and evaluate only the aligned piano-relevant events.

## Previous real-audio ensemble evidence

The separate Dữ thiên tề sample (137.555 seconds) previously ran all three models in hosted CI: YourMT3 1,769 notes, Basic Pitch 1,254, TransKun 611; fused output 1,872 notes. Runtime was 458.29 seconds in hosted Linux CI. This proves pipeline execution, not musical accuracy. There is no reference MIDI for that separate song.

## Hardware and packaging constraints

Target PC: Windows 11, GTX 1660 Ti 6 GB VRAM, Intel Xeon E3-1270 v3, 16 GB DDR3. Run models sequentially and release model memory where possible. Do not share a Basic Pitch-only build as the requested application.
