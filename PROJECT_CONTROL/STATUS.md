# CURRENT DEVELOPMENT STATUS — 2026-12-11

- Active branch: `feature/ai-remake-intelligence`; current code commit for the progress-UI upgrade: `771c60beddd1021567280628d2759679387b7ca1`. The latest branch commit after it adds project-control documentation only.
- PR [#8](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/pull/8) remains Draft and unmerged against `development`. NARAKA MIDI MASTER is separate and untouched.
- **Progress UI implementation:** `TranscriptionProgress` structured events; truthful per-chunk callbacks from `audio_chunking.py`; determinate 0–100% weighted overall progress; 20-stage report table with model/chunk counts and cached/skipped/failed/cancelled statuses; current-run MIDI state is cleared before starting so an old on-disk MIDI is not displayed as a new result.
- **Compatibility:** retained the previous two-argument model-state callback while adding a separate structured event callback for the Qt Studio.
- **Automated verification:** Python CI run [48765614480](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48765614480) passed on the source commit in both Python 3.10 and 3.11: 221 tests passed in each environment and Ruff reported “All checks passed”.
- **Windows packaging:** Windows Ensemble Desktop Build [48765614471](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48765614471) was still installing the three model backends at the last check. Do not call the Windows package verified or provide a download until build, GUI smoke test and lightweight patch upload complete.
- **Real inference boundary:** Python unit/Qt tests do not prove complete three-model inference on the user's Xeon E3-1270 v3 / GTX 1660 Ti 6 GB / 16 GB RAM PC. Full packaged Windows inference remains unverified.
- **Quality benchmark:** see `PROJECT_CONTROL/DU_THIEN_TE_BENCHMARK.md`. The user-supplied Claude piano MIDI is recorded as an arrangement/style benchmark; the legacy GCL comparator is explicitly a single-YourMT3 output, not the newer strict ensemble. Do not present these as an apples-to-apples model benchmark.
- **Next engineering priority after progress UI:** improve pianist role selection and two-hand assignment. Legacy YourMT3 placed 1,298/1,576 notes on the right hand and reached 11-note peak polyphony; the Claude arrangement had 445/893 right-hand notes and peak polyphony 3. The new system must improve musical playability without hard-coding note counts or copying the competitor's notes.

No release-ready or professional-accuracy claim is made from these CI results alone.

---


- Active branch: `feature/ai-remake-intelligence`; verified application/source head: `4caea49885cce7e3cbbaec5d3519fcb2218a2eaa`.
- PR [#8](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/pull/8) remains open, Draft, and unmerged against `development`. NARAKA MIDI MASTER remains untouched.
- Python CI on the exact head passed: [push run 48548920099](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548920099) and [pull-request run 48548931454](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548931454). Python 3.10, Python 3.11 and Ruff jobs all succeeded.
- Windows Ensemble Desktop Build [48548920412](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548920412) passed on the exact head. The log confirms all three model backends were installed, specialist packages/resources were verified, the PyInstaller build completed, the packaged GUI remained alive during startup smoke testing, and the second-instance guard smoke-test step completed successfully.
- Current portable artifact: [GIA-CAT-LINH-AI-Music-Studio-Windows](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548920412/artifacts/16408602886), artifact ID `16408602886`, 3,087,863,288 bytes (~2.88 GiB / 3.09 GB decimal), expires 2027-03-10. SHA-256: `acbbe44979702598744e61e6d1b7568f2fdc81d6671475da0535793a6da85491`.
- Zither Articulation Intelligence remains an isolated diagnostic candidate only. The latest optimization analyzes a note-local audio crop instead of repeatedly scanning/converting the full recording. It does not split notes or run in the default Studio pipeline.
- **What is verified:** Python unit/lint CI and Windows packaging/startup/single-instance smoke tests. **What is not verified:** portable extraction on the user's PC, first-run YourMT3 checkpoint download/cache reuse on that PC, complete three-model inference on the user's minimum hardware, or musical quality against a trusted reference/listening review.
- Immediate next gates: user-side extract/launch check; first-run YourMT3 checkpoint and cache test; full-song ensemble conversion on the Xeon E3-1270 v3 / GTX 1660 Ti 6 GB / 16 GB RAM baseline; listen to the resulting MIDI and inspect note density, timing, crisp-but-natural gates, melody/bass balance, and false retriggers. Keep PR #8 Draft until these gates pass.
- No claim of release readiness or professional musical accuracy is made from CI alone.

Historical status snapshots are retained below for traceability; the block above is the current source of truth.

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


## First-run Windows checkpoint fix — 2026-12-10

- The reported YourMT3 `NoneType.write` failure matches the documented PyInstaller `--windowed` behavior: standard streams are `None`, while progress-bar code may still write to stderr. The desktop entry point now supplies safe null stdout/stderr before importing the ML stack, and the Hugging Face downloader explicitly disables Hub progress bars.
- This directly addresses the identified GUI-stream failure mode; the fix still requires a fresh portable build and a real first-run download test on Windows.
- The Transkun `resample(..., antialias=...)` TypeError is a separate unresolved runtime compatibility failure. The current UI only displays the exception summary, not its traceback, so no safe code-level correction is claimed yet. Next engineering gate is to capture the complete traceback from the packaged runtime and patch the exact incompatible call rather than guessing or silently skipping Transkun.
- Do not treat the previous artifact as repaired. Build a new artifact from the updated source and verify YourMT3 checkpoint download + Transkun inference before asking the user to retest.


## Lightweight patch delivery — 2026-12-10

- The existing Windows build is PyInstaller one-folder. A delta package is being added that replaces only the main Studio executable and preserves the existing `_internal` folder, including the large AI runtimes and bundled model resources.
- The patcher checks for the expected app folder, closes the Studio, backs up the old executable, installs the new executable, and rolls back if replacement fails.
- The current source now records full Python tracebacks for failed AI backends under `%LOCALAPPDATA%\\GIA CAT LINH\\logs` (Windows) instead of surfacing only one-line exception text. This is needed to identify the exact Transkun `antialias` call before making a safe compatibility change.
- YourMT3 GUI download-stream mitigation is included from commit `d440f20`.
- Do not claim Transkun fixed until the new packaged runtime is tested and the precise failing call is identified. Do not ask the user to download the full multi-gigabyte artifact again.


## TransKun resampling fix — 2026-12-10

- User-provided packaged-runtime traceback pinpointed `soxr.resample(..., axis=0)` in `_transkun_evidence`: installed soxr API rejects the unsupported `axis` keyword.
- Replaced the unsupported 2-D axis call with channel-wise `soxr.resample(channel, input_rate, output_rate)`, then reassembled channel-last audio. Mono and stereo are both supported; inconsistent channel output lengths raise an explicit error.
- Added unit coverage for mono and stereo channel handling and verifies the resampler is called without an `axis` argument.
- This is a targeted source-level correction. It is not yet claimed as Windows-runtime verified until CI, a new lightweight patch artifact, and a real packaged TransKun inference pass.


## Latest development update — 2026-12-11

- Branch head: `1c9879157ceccbe7ac109217a3e72eac9c5acefc`.
- Added anchor-aware two-hand routing in `src/gcl_transcriber/pianist.py`; supporting voices now use nearby melody/bass anchors and soft register costs instead of a fixed pitch-60 split. Explicit melody/bass roles remain authoritative.
- Added two regression tests. Validation is pending on the final branch head: Python CI/Ruff and Windows Ensemble build.
- Previous Windows build run `48765614471` was cancelled during full packaging after a newer source update superseded it; do not use its partial output.
- New final-head Windows workflow: `48767548732`; Python CI: `48767558454`. Both must pass before distributing an update.
- No claim of improved musical quality until a real three-model conversion has been listened to and reviewed.
