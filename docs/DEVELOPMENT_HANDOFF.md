# HANDOFF ADDENDUM — 2026-12-10 ARCHITECTURE CLEANUP

The duplicate Tkinter workbench has been removed. PySide6 is the only supported desktop UI. The Windows MCI preview transport now lives in `src/gcl_transcriber/playback.py`; the Qt Studio imports it directly and no longer depends on the legacy UI module.

The tagged release workflow was inconsistent with the current product: it installed only Basic Pitch although the Studio requires YourMT3+, Basic Pitch and TransKun. It now installs the full three-model set, verifies the specialist packages/resources, packages the Qt Studio, and checks startup plus the single-instance guard.

A previous Python 3.11 run reported 210 passing tests and one failure in the newly added pianist-selector test. The failure was an incorrect expected ordering in the test: the implementation sorts by onset then pitch. The assertion was corrected; do not claim the rerun passed until a completed green run is visible.

See `docs/ARCHITECTURE_RESET.md` for the current product boundary, audit findings, quarantine policy, target architecture and acceptance gates. Experimental ACE-Step remake and standalone vocal-analysis routes are not part of the default audio-to-MIDI Studio; keep them isolated and do not add their dependencies to the core build.

# CURRENT HANDOFF UPDATE — 2026-12-10 (End-to-end pianist selection pass)

- Project: GIA CAT LINH – AI MUSIC TRANSCRIBER only. NARAKA MIDI MASTER remains out of scope and untouched.
- Branch: `feature/ai-remake-intelligence`; PR #8 remains Draft against `development`.
- New implementation: strict-ensemble fused notes are first tagged as coherent melody, bass, harmony and inner-voice roles. The final pianist layer now protects the selected melody and bass paths, and admits at most one additional harmony/inner-voice note per onset only when at least two independent primary models corroborate it and both fusion confidence and salience clear explicit thresholds.
- Weak or uncorroborated inner notes remain in the evidence/analysis path but are not automatically promoted into the playable piano arrangement. This is intended to reduce accompaniment crowding without discarding the underlying model evidence.
- New regression test covers preservation of melody/bass, rejection of single-model inner-note evidence, and the per-onset support budget.
- Implementation commits: `bb3804d` (pianist selector), `e9e87e0` (strict-ensemble pipeline integration), `672cc20` (regression test).
- Validation at handoff time: Python CI run `48529712802` is still running on final code head `672cc203b50c3776f51998cd014dadebc227084f`. Windows Ensemble Build run `48529692115` is still running from `e9e87e08183b81703c6021e24bb33d015845ed1e`, which contains the application-code changes but predates only the final test-file commit. Do not claim either check passed until completed.
- This is one bounded musical-design improvement, not a claim of professional transcription quality. The next required proof is reference-backed evaluation and listening against the user's local Dữ thiên tề MP3 plus a trustworthy aligned reference MIDI. The repository currently contains the MP3 but no reference MIDI asset; do not upload private/copyrighted reference material publicly.
- Remaining system-level gates: validate the complete three-model inference and fusion on real audio; assess whether melody/bass paths preserve the actual song; benchmark note-level precision/recall/onset/offset/duration and density; test articulation on repeated notes and sustained passages; verify full Windows GUI import→analyze→edit→export→reopen on the Xeon E3-1270 v3 / GTX 1660 Ti 6GB / 16GB RAM baseline. CI and GUI startup alone are not musical-quality proof.

---

# CURRENT HANDOFF UPDATE — 2026-12-10 (Consolidated engine and Studio upgrade)

- Project scope: GIA CAT LINH – AI MUSIC TRANSCRIBER only. Never modify NARAKA MIDI MASTER.
- Active branch: feature/ai-remake-intelligence; PR #8 remains Draft against development. Do not merge until the acceptance gates below pass.
- This update supersedes earlier implementation snapshots. The current batch integrates: (1) fusion agreement/timing confidence rather than fake fixed 0.96/0.98 probabilities, (2) overlap-aware long-audio chunking, (3) per-model cache/recovery, (4) melody/bass/harmony/inner-voice role tagging and role-based hand routing, (5) pitch-envelope-aware articulation that never extends note durations, (6) CUDA-OOM CPU retry for YourMT3/TransKun, (7) cooperative cancel and safer worker close, (8) silent single-instance guard, and (9) hardware VRAM visibility.
- Long-audio defaults when source duration exceeds 60s: YourMT3 32s chunks, Basic Pitch 45s, TransKun 24s; overlap 2.5s. Timestamps and pedal events are restored to the full-song timeline. The shared audio loader is used so chunked MP3 decoding uses the same bundled-FFmpeg fallback as normal audio loading.
- Per-model output cache is local to the user: %LOCALAPPDATA%\GIA CAT LINH\transcription_cache on Windows; GCL_TRANSCRIPTION_CACHE_DIR can override. Cache key covers source audio SHA-256, model package versions, checkpoint identity and cache schema. A completed backend is reused after another backend fails; only the missing/failed backend is rerun.
- YourMT3 first-run checkpoint is direct HTTPS through huggingface_hub, registry SHA-256 verified, no Git/Git LFS required. Windows cache: %LOCALAPPDATA%\GIA CAT LINH\mt3_checkpoints. Require internet and at least 1.25GB free disk space during first download/copy.
- The extra Studio window root cause remains confirmed: frozen Demucs must call demucs.separate.main(options) in-process, not sys.executable -m. The app now also uses QLockFile; a second instance exits silently. Windows smoke test launches a second copy to verify this.
- New/updated regression tests include test_audio_chunking.py, test_transcription_cache.py, test_yourmt3_checkpoint.py, test_yourmt3_loader_integration.py, expanded test_pianist.py, test_qt_app.py, and expanded test_transcription.py (including cache recovery and GPU OOM-to-CPU retries).
- Do not infer current green CI from the old 163 or 187 test results. The final current-head CI must pass Python 3.10, Python 3.11 and Ruff.
- Do not send old Windows artifacts. The final Windows package must be built from a commit containing this batch, pass packaged GUI startup and second-instance smoke test, then be checked for artifact upload.
- No actual full three-model inference/listening test on the user's private 163s track has been performed in this session. CI and app startup smoke tests are not musical quality validation. Require a local reference/listening test before claiming studio-grade results.
- Full details and acceptance gates are at docs/MUSICAL_QUALITY_AUDIT_AND_BREAKTHROUGH_ROADMAP.md; README includes the latest defaults and cache locations.

---

# CURRENT HANDOFF UPDATE — 2026-12-10 (Duplicate Studio window on Analyze)

- User clarified that each Analyze action was opening a second GIA CAT LINH Studio window, not a Cốc Cốc tab.
- Root cause confirmed: `DemucsVocalSeparator._command()` used `[sys.executable, '-m', 'demucs.separate', ...]`. In a PyInstaller build, `sys.executable` points to the Studio `.exe`, so the optional Demucs process launched another GUI instance.
- Fix on `feature/ai-remake-intelligence`: `DemucsVocalSeparator._run_demucs()` checks `sys.frozen`; frozen apps invoke upstream `demucs.separate.main(command[3:])` inside the existing transcription QThread. Source checkouts retain Python subprocess behavior. CUDA OOM detection + CPU retry are preserved for both execution modes.
- Added two frozen-mode regression tests: never invoke the subprocess runner; CUDA OOM retries in-process on CPU. Also exposed `ensure_yourmt3_checkpoint` at the transcription module boundary and updated existing YourMT3 unit tests to mock it explicitly (CI failure was caused by old fake mt3_infer modules not providing get_model_info; production package does provide it).
- Latest code commits: Demucs fix `f7c2c9a`; regression tests `645e679`; subsequent test isolation `e7a3c12`; final test mock adjustment `8bb5f89`. Branch head must be checked live.
- Windows build from commit `e7a3c12` includes the frozen Demucs fix and new YourMT3 HTTPS checkpoint bootstrap; the later `8bb5f89` change only adjusts tests and does not change the packaged source. A newer CI run is required for all final tests.
- Still need: green Python 3.10/3.11 CI, successful Windows package + artifact, then user-side test that Analyze does not spawn another Studio window and that YourMT3 checkpoint downloads/caches successfully. No claim that the current installed `.exe` is fixed until the user installs the new package.

---

# CURRENT HANDOFF UPDATE — 2026-12-10 (YourMT3 Windows checkpoint error)

- User provided screenshot from Windows Studio showing CheckpointDownloadError: Git or Git LFS not found while loading YourMT3. This originates in upstream mt3-infer: its YourMT3 registry entry uses source_type git_lfs for https://huggingface.co/spaces/mimbres/YourMT3; upstream downloader clones the Space and runs git lfs pull.
- Fix committed on feature/ai-remake-intelligence: new src/gcl_transcriber/yourmt3_checkpoint.py downloads the exact checkpoint file via huggingface_hub.hf_hub_download(repo_type=space), checks recorded SHA-256, writes atomically, and keeps the checkpoint in a writable per-user cache. The upstream model loader is then called normally; because its expected checkpoint file exists, it skips the Git-LFS clone.
- Windows cache default: %LOCALAPPDATA%\\GIA CAT LINH\\mt3_checkpoints; explicit MT3_CHECKPOINT_DIR is respected. Git and Git LFS are no longer required for this YourMT3 checkpoint path.
- huggingface-hub>=0.26,<1.0 added to the multitrack extra; Windows PyInstaller command now explicitly collects huggingface_hub.
- New tests cover Hub Space URL parsing, cache hit, HTTPS download arguments, SHA mismatch rejection and missing Hub dependency.
- The user's screenshot also mentions an extra browser tab/window on analysis. Source inspection of qt_app.py shows analysis creates a single background QThread; it imports no webbrowser, QDesktopServices, QProcess, subprocess, or QTabWidget and contains no deliberate browser-tab launch. The screenshot itself shows the existing Cốc Cốc browser behind the separate Qt Studio window. Do not claim the browser behavior is fixed; ask for the new tab's title/URL or a screenshot if it still occurs after the checkpoint patch, while confirming the app code contains no explicit browser launch path.
- Next: pass CI, ensure PyInstaller includes huggingface_hub, build the portable Windows package, then validate a first-run 536 MB checkpoint download, cached second run, and full three-model audio-to-MIDI inference on the user's PC. No real-audio quality claim until that succeeds.

---

# CURRENT HANDOFF UPDATE — 2026-12-10

This is the newest handoff section and supersedes older branch/status notes below.

- Project: **GIA CAT LINH – AI MUSIC TRANSCRIBER** only. Never modify NARAKA MIDI MASTER.
- Active implementation branch: `feature/ai-remake-intelligence`; PR #8 remains Draft against `development`. The default `development` branch has not been merged or replaced.
- A consolidated implementation pass added: reference MIDI benchmark CLI, extended note/density/articulation metrics, bounded reference-derived fusion calibration, per-note model provenance and `.analysis.json` output, adaptive Demucs gating, crisp articulation and conservative onset density control. Inferred chord accompaniment is now opt-in by default.
- Latest code verification must be checked after this batch. The previously recorded 163 passing tests predate these edits and do not validate them.
- Windows packaging must be checked for an artifact from a commit containing this batch. Do not send an older build as the current application.
- No real-audio three-model listening/benchmark on the user's current test song has been performed in this batch. CI, mocked tests and startup smoke tests do not establish musical output quality.
- The reference benchmark can run independent model diagnostics and the strict ensemble against a local JSON manifest. Keep copyrighted/user audio and reference MIDI local/private unless explicitly authorized.
- Fusion calibration is bounded and opt-in. Review diverse songs and held-out material before installing `%USERPROFILE%\\.gcl\\fusion_weights.json`; otherwise defaults stay in effect.
- See `docs/MUSICAL_QUALITY_AUDIT_AND_BREAKTHROUGH_ROADMAP.md` for the complete implementation and remaining acceptance gates.

---

# CURRENT HANDOFF UPDATE — 2026-12-09

This update supersedes any conflicting older status below.

- Current project: **GIA CAT LINH – AI MUSIC TRANSCRIBER**, branch `development`. Do not touch NARAKA MIDI MASTER.
- The user confirmed the new reference pair: `SON TUNG M-TP x TYGA - COME MY WAY - OFFICIAL MUSIC VIDEO.mp3` and `COME_MY_WAY_–_SON_TUNG_M-TP_x_TYGA.mid`. The MIDI is the reference for that MP3.
- Audio is 234.661 s; the reference has two piano tracks (980 and 981 notes) and ends at 195.833 s.
- Preliminary chroma scan suggested about 21 s of audio lead-in and a near-1.0 global time scale. This is provisional only; similarity weakens substantially after about reference-MIDI time 165 s.
- MIDI tempo metadata becomes irregular from about 157.091 s onward. Inspect the late section and do not assume a single global scale fixes local timing issues.
- First-pass evaluator now exists: `src/gcl_transcriber/reference_eval.py` and `scripts/evaluate_reference_midi.py`. It estimates global chroma alignment, maps reference notes onto the audio timeline, then performs one-to-one same-pitch/onset matching and reports precision/recall/F1 plus timing/duration/velocity errors.
- Evaluator tests are in `tests/test_reference_eval.py`. **They have not yet been confirmed by a completed CI run.** The previous CI on `c2ed4fe` passed 70 pytest tests but Ruff failed only on import order in `tests/test_diagnostics.py`; the import was fixed in `0298d4f`, but that CI run was cancelled after subsequent pushes.
- The MP3 and MIDI remain conversation/runtime files and must **not** be uploaded to public GitHub without explicit user permission.
- Next: verify current CI, run the three-model ensemble on the exact COME MY WAY MP3, use the alignment-aware evaluator, inspect local timing/arrangement mismatches, and only then calibrate fusion/arrangement.
- See `PROJECT_CONTROL/STATUS.md` and `PROJECT_CONTROL/ROADMAP.md` for current implementation and validation state.

---

# CURRENT HANDOFF UPDATE — 2026-12-09

This update supersedes any conflicting older status below.

- Current project: **GIA CAT LINH – AI MUSIC TRANSCRIBER**, branch `development`. Do not touch NARAKA MIDI MASTER.
- The user's new reference pair is confirmed: `SON TUNG M-TP x TYGA - COME MY WAY - OFFICIAL MUSIC VIDEO.mp3` and `COME_MY_WAY_–_SON_TUNG_M-TP_x_TYGA.mid`. The MIDI is the reference for that MP3.
- Audio is 234.661 s; MIDI has two piano tracks (980 and 981 notes) and ends at 195.833 s.
- Preliminary chroma scan suggests an audio lead-in of about 21.0 s at near-1.0 time scale. This is provisional only. Chroma match weakens substantially after about reference-MIDI time 165 s.
- MIDI tempo metadata becomes irregular from about 157.091 s onward, with numerous implausible tempo changes and late time-signature changes. Inspect/fix alignment handling before scoring the tail. Do not silently retime or rewrite the reference MIDI.
- Treat the reference as a piano arrangement against a full-mix music video. Vocal/drum/other-instrument events are not expected to map one-to-one to piano notes.
- The MP3 and MIDI remain conversation/runtime files and must **not** be uploaded to public GitHub without the user's explicit permission.
- Next technical priority: alignment-aware evaluator for onset, pitch, duration/offset and note-level precision/recall. Then run the three-model ensemble on the same MP3 and compare only after robust alignment.
- CI on commit `c2ed4fe`: pytest passed 70 tests, but Ruff failed only because imports in `tests/test_diagnostics.py` were out of order. Fixed in commit `0298d4f`; check its new CI run before claiming green.
- Project-control files have been refreshed: see `PROJECT_CONTROL/STATUS.md` and `PROJECT_CONTROL/ROADMAP.md`.

---

# GIA CAT LINH – AI MUSIC TRANSCRIBER
## Development handoff and agreed roadmap

> Purpose: persistent project memory for future ChatGPT sessions and contributors. Read this file before making project changes.

## 1. Project identity and scope

- Repository: https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER
- Active branch: `development`
- Product: a standalone Windows desktop application that converts MP3/WAV audio into a musically coherent, piano-minded MIDI.
- This project is separate from **NARAKA MIDI MASTER**. Never modify that other repository or merge the two applications.
- The user is a musician/end user, not a developer. Prefer a complete, tested, ready-to-run Windows package over instructions that require manual Python/package setup.
- User expects honest reporting: clearly distinguish implemented code, CI-tested code, packaged app, and musical quality. Never call a build complete or improved without evidence.

## 2. Non-negotiable product requirement: one collaborative three-model pipeline

The user's explicit decision is that **Basic Pitch + TransKun V2 + YourMT3+ must all analyze the same input audio and collaborate to create ONE final MIDI**.

Required user flow:

1. User selects one MP3 or WAV.
2. The application runs all three models against that same audio.
3. Run models sequentially where practical to control GPU memory use.
4. Reconcile model evidence into one shared note/event representation.
5. Apply the Pianist Intelligence Engine to shape a playable, musical piano arrangement.
6. Present one editable Piano Roll, allow preview/playback, and export one MIDI.

Do NOT:
- Offer three separate model choices or three separate MIDI outputs as the primary workflow.
- Silently fall back to a single model, spectral transcription, or a partial ensemble if any required model fails.
- Claim that merely running three models guarantees a better musical result.
- send the user an old Basic Pitch-only build as if it contains the ensemble.

If one model fails or returns no usable note evidence, fail the strict ensemble job with a clear Vietnamese diagnostic naming that model. Do not silently produce a partial result. Model availability should be checked before starting the analysis.

## 3. Model roles and fusion design

Treat each model as a distinct evidence source, not as three competing output modes:

- **YourMT3+**: primary multitrack / instrument-aware structural and pitch evidence.
- **Basic Pitch**: polyphonic onset, pitch, duration and salience evidence; useful independent corroboration.
- **TransKun V2**: piano-oriented note evidence and complementary onset/pitch support.

Fusion must:
- Use all three model outputs in the same final decision process.
- Match notes using pitch, onset tolerance, overlap/duration and confidence; do not compare pitch alone.
- Estimate final onset, offset/duration, velocity and confidence from calibrated evidence.
- Preserve musically plausible notes when models disagree; avoid naive majority voting and naive union.
- Permit strong single-model events when musically justified, but mark/report lower-confidence events rather than treating all solo detections as equally certain.
- Ensure TransKun can materially contribute. Review the existing cap on TransKun confidence/salience (previously capped at 0.72) because the prior solo threshold made TransKun-only evidence unable to pass independently.
- Keep model-specific calibration explicit and covered by unit tests.
- Return one fused note/event set and one MIDI, not separate model MIDI exports.

## 4. Pianist Intelligence Engine

The goal is not mechanical note-for-note reproduction of every sound in a full mix. Prioritize a convincing piano performance:

- Identify melody, bass, harmony, accompaniment and structural sections.
- Make musically sensible left-hand/right-hand assignments and piano voicings.
- Preserve the song's phrasing, rhythm, tempo, accents, dynamics and expressive nuances.
- Avoid chaotic over-transcription, random notes, excessive density and timing drift.
- Keep meaningful musical material while simplifying non-piano details where necessary.
- Make arrangement choices explainable in the analysis/report panel.

## 5. User-facing application requirements

- Professional, coherent desktop UI; the previous UI was judged poor and needs a thoughtful redesign.
- One obvious workflow for the three-model collaborative engine; no separate model radio choices in the normal user workflow.
- Show model preflight status and per-model progress/status while analysis runs.
- Show clear failure messages and do not silently downgrade the engine.
- Editable Piano Roll.
- Playback/preview of the result.
- Export one final MIDI.
- Provide an analysis/report panel including per-model evidence counts, fused note count, confidence/uncertainty and warnings.
- Keep user experience simple; do not ask the user to install or configure model dependencies manually.

## 6. Hardware and packaging constraints

Known target Windows PC:
- NVIDIA GeForce GTX 1660 Ti, 6 GB VRAM
- Intel Xeon E3-1270 v3
- 16 GB DDR3 RAM
- Windows 11

Run the three models sequentially and release model memory between runs where possible. Avoid loading all three large model weights into VRAM simultaneously.

The deliverable should be a complete Windows package containing the required runtime dependencies and model assets, subject to each model's licensing and redistribution terms. Do not describe a package as self-contained until the actual artifact has been inspected and verified.

Important workflow distinction:
- `Windows Desktop Build` previously installed only `.[ai]` and produced a Basic Pitch-oriented artifact. It is **not** the user's requested three-model desktop build.
- The intended full package workflow is `windows-ensemble-build.yml`, which is designed to package `.[ai,piano,multitrack]` and the ensemble dependencies. Verify its current configuration before relying on it.
- Only share a new Windows artifact after the ensemble workflow succeeds on the current code and the resulting package is verified to include all three model runtimes/assets.

## 7. Current known project/test status (as of 2026-12-09)

Last verified branch head in the previous session:
- Branch: `development`
- Commit: `e070f50c3537c910c45613f4f0f8622a40792ee2`
- Commit message: `Handle NumPy scalar values in sample diagnostics`

The next session must re-check the live branch head and current files before editing; this record may become stale.

Previously inspected source behavior:
- `src/gcl_transcriber/transcription.py` contains runners for Basic Pitch, TransKun and YourMT3+, plus an ensemble consensus function.
- Existing ensemble runner executes YourMT3+, Basic Pitch and TransKun sequentially.
- Existing ensemble runner catches individual model failures and can continue with partial outputs. This conflicts with the strict all-three requirement.
- Existing `auto` backend may fall back to an individual backend or spectral transcription. This conflicts with the strict all-three requirement.
- Existing GUI exposes separate Auto / Ensemble / Basic Pitch / TransKun / YourMT3 / spectral options. This conflicts with the desired single collaborative workflow.
- Existing consensus weights were YourMT3=1.0, Basic Pitch=0.85, TransKun=0.70; TransKun confidence/salience was capped at 0.72. Revisit these with evidence and tests rather than blindly changing constants.
- The GUI default was previously `auto`; the desired default workflow is strict ensemble only.
- The previous README described optional model installs and fallback behavior. Update it to match the actual product only after implementation.

Previously successful CI evidence on commit `e070f50...`:
- Python CI: success.
- Full-Mix YourMT3+ sample: success; output `Du_Thien_Te_YourMT3.mid`.
- Ensemble AI real-audio smoke test: success; output `Du_Thien_Te_Ensemble.mid`.
- The ensemble smoke test reported YourMT3 1756, Basic Pitch 1254, TransKun 611 pre-fusion events and 1756 post-fusion events. This proves inference/pipeline execution in CI, **not** musical accuracy or perceived quality.
- The ensemble output had two tracks: piano right hand/melody (1302 notes) and piano left hand/accompaniment (283 notes). Do not treat these raw counts as a quality score.
- A Windows desktop build from an older commit existed, but it predates later compatibility fixes; do not distribute it as the current verified package.
- A later Basic Pitch-only Windows artifact was mistakenly shared. The user correctly rejected it because it did not implement the agreed three-model collaboration. Do not repeat this mistake.

Test audio committed on `development`:
- `[Vietsub + Pinyin] Dữ thiên tề - 与天齐 - Chỉ Tiêm Tiếu - 指尖笑.mp3`
- Approx. 2.2 MB and 138 seconds.
- Earlier user-provided reference: https://www.youtube.com/watch?v=HZaShvbm8Q0
- There is no reference MIDI for this test song, so do not claim objective transcription accuracy without creating/obtaining a valid reference.

Historical validation bug to keep in mind:
- Earlier export validation reported: `MIDI round-trip validation failed: note mismatch in track 2`.
- Example mismatch: expected pitch=49, start=93.1352, end=93.5643, velocity=49; actual pitch=45, start=93.1352, end=93.3923, velocity=76.
- Keep round-trip validation strict and fix the underlying note serialization/mapping; never silently ignore a mismatch just because a file was emitted.

## 8. Required implementation sequence

1. Re-read live `development` HEAD and inspect current `transcription.py`, `gui.py`, `pyproject.toml`, tests and Windows workflows.
2. Implement strict three-model preflight and execution. All three must receive the same source audio; run sequentially; release model memory even if a model errors.
3. Remove user-facing individual model choices and all silent single-model/spectral fallbacks. Keep any specialist helpers internal only if useful for tests/development.
4. Redesign fusion so all three sources materially participate, with calibrated confidence and sensible disagreement handling.
5. Add tests proving:
   - each runner receives the same input file;
   - all three runners are invoked;
   - a model error fails the job and identifies the failed model;
   - an empty model result fails rather than silently degrading;
   - one fused note/event collection is produced;
   - TransKun evidence can affect consensus;
   - memory cleanup runs on both success and failure;
   - MIDI export/import round-trip preserves notes, timing, duration and velocity.
6. Improve the Pianist Intelligence Engine and validate musical output with listening tests and, when available, reference MIDI / objective metrics.
7. Update GUI, reports, README and user-facing error messages to reflect the strict ensemble architecture.
8. Run Python CI and real-audio ensemble tests on the updated commit.
9. Run the **Windows Ensemble Desktop Build**, not the Basic Pitch-only Windows Desktop Build.
10. Inspect workflow logs and artifact contents; verify the app starts and all three models are present/usable. Only then tell the user it is ready to test and share the exact artifact.

## 9. Communication / handoff rules for future sessions

- Start by reading this file and checking the current GitHub branch head. Do not assume this snapshot is still current.
- Continue from the actual source state. Do not redo completed work or claim planned work is already implemented.
- Keep changes within this repository and branch unless explicitly asked otherwise.
- Clearly report: what changed, commit SHA, tests that actually passed, what remains unverified, and whether a Windows package is truly ready.
- The user has repeatedly received incomplete or wrong builds; trust must be earned through verification, not optimistic claims.


# LATEST HANDOFF — 2026-12-10 20:11 +07

- Verified branch head: `4caea49885cce7e3cbbaec5d3519fcb2218a2eaa`.
- Python CI passed on Python 3.10 and 3.11, with Ruff: runs [48548920099](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548920099) and [48548931454](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548931454).
- Windows Ensemble Desktop Build [48548920412](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48548920412) succeeded. All three backend packages/resources were verified, the desktop executable was built, startup and second-instance smoke-test step passed, and artifact `16408602886` was uploaded (SHA-256 `acbbe44979702598744e61e6d1b7568f2fdc81d6671475da0535793a6da85491`; expires 2027-03-10).
- The Zither Articulation Intelligence helper is still experimental/diagnostic only. It requires a harmonic rebound plus broadband transient evidence; it does not edit notes or run automatically.
- Do not confuse packaging proof with musical proof. No new full-song, three-model reference-backed listening benchmark has been completed in this checkpoint.
- Next: user-side extract/startup and first-run checkpoint/cache verification; then full conversion on the user's Xeon E3-1270 v3 / GTX 1660 Ti 6 GB / 16 GB RAM baseline, save MIDI + diagnostics, listen and revise the melody/bass reduction. Preserve natural sustain; make notes crisp only where the audio supports a release; do not convert reverb/echo into repeated attacks without fresh transient evidence.
- PR #8 remains Draft and unmerged. NARAKA MIDI MASTER remains untouched.


## First-run Windows checkpoint fix — 2026-12-10

- The reported YourMT3 `NoneType.write` failure matches the documented PyInstaller `--windowed` behavior: standard streams are `None`, while progress-bar code may still write to stderr. The desktop entry point now supplies safe null stdout/stderr before importing the ML stack, and the Hugging Face downloader explicitly disables Hub progress bars.
- This directly addresses the identified GUI-stream failure mode; the fix still requires a fresh portable build and a real first-run download test on Windows.
- The Transkun `resample(..., antialias=...)` TypeError is a separate unresolved runtime compatibility failure. The current UI only displays the exception summary, not its traceback, so no safe code-level correction is claimed yet. Next engineering gate is to capture the complete traceback from the packaged runtime and patch the exact incompatible call rather than guessing or silently skipping Transkun.
- Do not treat the previous artifact as repaired. Build a new artifact from the updated source and verify YourMT3 checkpoint download + Transkun inference before asking the user to retest.


# Lightweight patch implementation — 2026-12-10

- Windows workflow now packages a delta ZIP containing only the rebuilt main executable, a guarded `APPLY_UPDATE.bat`, and instructions. It does not include or overwrite the large `_internal` AI dependency folder.
- Applying the patch keeps the previous executable as `.bak`; on a failed replacement it attempts rollback.
- Backend failures now write full tracebacks to `%LOCALAPPDATA%\\GIA CAT LINH\\logs\\<backend>_latest.log` on Windows. This will expose the exact Transkun source line behind the `antialias` TypeError.
- YourMT3 first-run checkpoint GUI stream mitigation is already in source. The Transkun compatibility issue remains open pending full traceback; do not silently skip that model or claim it fixed.
- User should retain the existing ~3 GB portable folder. The intended update download is the small delta ZIP only.


## TransKun resampling fix — 2026-12-10

- User-provided packaged-runtime traceback pinpointed `soxr.resample(..., axis=0)` in `_transkun_evidence`: installed soxr API rejects the unsupported `axis` keyword.
- Replaced the unsupported 2-D axis call with channel-wise `soxr.resample(channel, input_rate, output_rate)`, then reassembled channel-last audio. Mono and stereo are both supported; inconsistent channel output lengths raise an explicit error.
- Added unit coverage for mono and stereo channel handling and verifies the resampler is called without an `axis` argument.
- This is a targeted source-level correction. It is not yet claimed as Windows-runtime verified until CI, a new lightweight patch artifact, and a real packaged TransKun inference pass.
