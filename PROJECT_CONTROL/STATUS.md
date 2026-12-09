# Current Project Status

Last checked: 2026-12-09  
Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`  
Working branch: `development`  
Latest known code commit: `f5eeb234d29b068b6b0a5f93383e469517058630`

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

- On commit `c2ed4fe`, Python CI run [48251894348](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48251894348) ran pytest successfully (**70 passed**) but Ruff failed on import ordering in `tests/test_diagnostics.py`.
- Fixed that import order in commit `0298d4f`. The associated Python CI run was cancelled by subsequent pushes before a fresh green result was recorded.
- The new reference evaluator commits (`0a5a0f3`, `165a55f`, `08ee644`, `7b5b06d`, `f5eeb23`) have **not yet been confirmed by a completed CI run**. Do not claim these tests pass until verified.
- Full-Mix Model Sample run [48251893935](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48251893935) succeeded on the previous source commit; it did not use the new COME MY WAY reference pair.
- Windows Ensemble Desktop Build run [48251762928](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48251762928) succeeded on source commit `0036136`. Startup smoke test only; full Windows inference/playback/edit/export remains unverified.
- Do not call the app release-ready. Verify CI and the complete Windows user workflow first.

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
