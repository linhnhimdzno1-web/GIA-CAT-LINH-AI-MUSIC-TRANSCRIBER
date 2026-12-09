# Current Project Status

Last checked: 2026-12-09  
Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`  
Working branch: `development`  
Latest known source commit: `0298d4f2da1a1d584854ab2fb261adc7ccd1062d`

## Product boundary

This is the standalone **GIA CAT LINH – AI MUSIC TRANSCRIBER** project. It is not NARAKA MIDI MASTER. Never modify or merge the NARAKA project.

The required workflow remains: one MP3/WAV → YourMT3+ + Basic Pitch + TransKun V2 analyze the same audio → evidence fusion / Pianist Intelligence Engine → one editable MIDI with Piano Roll, playback and export. The three models run sequentially where practical. No silent single-model fallback or partial ensemble output.

## Implemented source

- Strict ensemble is the default transcription path.
- All three models receive the same audio path; a model failure or empty result fails the ensemble.
- The primary GUI exposes one Collaborative AI Ensemble workflow, not individual model choices.
- Structural MIDI diagnostics are integrated into the Report panel: per-track pitch register, note duration, velocity, density, peak polyphony, retrigger counts and heuristic warnings.
- Diagnostics are analysis-only; they do not automatically delete or rewrite notes.
- Relevant recent source commits include `1385a98` (diagnostics module), `fa0c771` (diagnostics tests), `7cb4ff8` (GUI report integration), and `0036136` (GUI cleanup).

## Latest validation state

- On commit `c2ed4fe`, Python CI run [48251894348](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48251894348) failed only at Ruff import ordering in `tests/test_diagnostics.py`; pytest itself passed **70 tests**.
- Fixed the import order in commit `0298d4f2da1a1d584854ab2fb261adc7ccd1062d`. A new CI run must be checked before marking this fix passed.
- Full-Mix Model Sample run [48251893935](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48251893935) completed successfully on the prior source commit.
- Windows Ensemble Desktop Build run [48251762928](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48251762928) succeeded on source commit `0036136`. This is the correct three-model workflow, but its startup smoke test does not verify real audio inference/playback/edit/export on the user's Windows PC.
- Do not call the app release-ready. Verify the latest CI and full Windows user workflow first.

## New reference pair received — COME MY WAY

The user confirmed that the uploaded file `COME_MY_WAY_–_SON_TUNG_M-TP_x_TYGA.mid` is the reference MIDI for `SON TUNG M-TP x TYGA - COME MY WAY - OFFICIAL MUSIC VIDEO.mp3`.

Measured locally (files remain in the current conversation/runtime; **neither copyrighted media file has been committed to this public repository**):

- Audio: stereo, 44.1 kHz, 234.661 seconds.
- Reference MIDI: 2 piano tracks, 980 and 981 notes; final note ends at 195.833 seconds.
- MIDI tempo map begins at 110 BPM but contains many irregular tempo changes from 157.091 seconds onward (including 165, 80, 55, 11, 22, 65 BPM etc.); time signatures also change near the end. Treat the late tempo metadata as suspect until verified.
- A preliminary chroma alignment scan found a best broad match around **21.0 seconds of audio lead-in**, with approximately 1.0 time scale. This is a provisional offset, not a final alignment result or accuracy score.
- With that provisional alignment, chroma similarity is strongest across much of the middle, then drops sharply in the final section (around reference-MIDI time 165 seconds onward). This may indicate an outro/arrangement mismatch or malformed MIDI timing; do not score the entire file blindly.
- The MIDI is a valid starting reference for a held-out benchmark, but first establish robust section alignment and inspect its tempo map. Full-mix audio may contain vocals/drums/instruments absent from the piano reference, so use piano-relevant evidence and tolerant note matching rather than expecting every audio event to appear in MIDI.
- Next: build/reuse an alignment-aware evaluator for onset, pitch, offset/duration and note precision/recall; run the three-model ensemble on this exact audio; compare only after alignment and clearly report uncertain regions. Do not upload the audio/MIDI to public GitHub without the user's explicit permission.

## Previous real-audio ensemble evidence

Earlier CI on the Dữ thiên tề sample (137.555 seconds) ran all three models: YourMT3 1,769 notes, Basic Pitch 1,254, TransKun 611; fused output 1,872 notes. Hosted Linux inference took 458.29 seconds. This proves pipeline execution, not musical accuracy. There is still no reference MIDI for that separate Dữ thiên tề sample.

## Hardware and packaging constraints

Target PC: Windows 11, GTX 1660 Ti 6 GB VRAM, Intel Xeon E3-1270 v3, 16 GB DDR3. Run models sequentially and release model memory where possible. The existing Ensemble Windows artifact is not proof of full local workflow correctness. Do not share a Basic Pitch-only build as the requested app.
