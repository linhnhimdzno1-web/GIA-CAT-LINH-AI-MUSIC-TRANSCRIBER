# AI Remake Intelligence — milestone note

- [x] Create an isolated experimental branch from the current development head.
- [x] Record Faithful Remake and Clean Vocal Remake profiles and source-preservation safeguards.
- [x] Add deterministic musical-fingerprint quality gates with unit tests.
- [x] Research ACE-Step 1.5 capabilities, API contract, model tiers and VRAM limits.
- [x] Add a provider adapter for the local ACE-Step cover API, with fixed-seed requests, task polling, output hashing and provenance sidecar.
- [x] Add an opt-in CLI entry point for creating a separate remake candidate.
- [x] Add mocked provider and CLI tests; verify source files are never overwritten.
- [x] Add section-boundary alignment and lead-melody interval-contour quality gates with adversarial tests.
- [ ] Complete CI for the provider adapter, CLI, strict melody gate and adaptive candidate ranking on Python 3.10 and 3.11.
- [x] Add a shared audio-to-fingerprint extractor for tempo, chroma/key, section boundaries, lead activity and phrase interval contour.
- [ ] Validate extractor stability on real source/remake audio and tune its thresholds.
- [x] Add a dry-vocal-stem fingerprint entry point that runs Basic Pitch on the stem and compares its melody against the aligned source mix.
- [x] Add a local Demucs vocal-separation adapter with 6 GB VRAM segmentation, CUDA OOM CPU retry, stem alignment checks and SHA-256 provenance.
- [ ] Benchmark separation quality against the existing dry-vocal reference on the target song; model output must be auditioned before adoption.
- [x] Make lead-melody contour evidence mandatory on both source and candidate before a remake can pass the identity gate.
- [x] Add a controlled multi-strength remake sweep using the same model/seed and select the highest-scoring candidate that passes all identity gates.
- [ ] Run ACE-Step on the Dữ thiên tề sample and compare original vs De-Echo vs AI cover.
- [ ] Integrate into the desktop Studio only after real-audio evidence demonstrates a measurable improvement.

## Current hardware decision

For the GTX 1660 Ti 6 GB, upstream ACE-Step guidance points to 2B Turbo with the 5Hz LM disabled. The LM is skipped for cover tasks in any case. Since upstream rates the 0.6B LM as weak at copying melody, the first experiment will be judged strictly on actual source-vs-cover lead contour and structure, not on model marketing or audio cleanliness.

The current adapter requires a separately running local ACE-Step API service. It does not download model weights, use a hosted API, alter the original audio, or feed a candidate to transcription without the quality gate.

## Latest engineering note

The quality gate compares normalized section positions and lead-melody interval contours. It now fails closed unless both source and candidate provide a usable melody contour; missing evidence cannot be treated as a successful remake. The key estimator also distinguishes uncertainty between major/minor modes at one tonic from ambiguity between different tonic pitch classes.

The new Demucs adapter runs a local two-stem vocal separation, uses 6-second segments for constrained GPU memory, retries on CPU after CUDA out-of-memory, validates both stem durations against the source, and records source/stem hashes and runtime settings. It is optional and does not overwrite the source. The [separation] extra installs Demucs. Real-song quality and GPU runtime still require a local benchmark.\n\nThe dry-vocal fingerprint entry point now loads the aligned source mix and a separate dry-vocal stem, transcribes the stem with the existing optional Basic Pitch backend, and feeds those notes into the same melody/structure fingerprint. It rejects materially misaligned stems and empty note output. This does not yet perform vocal separation; the separation provider remains a required next stage.

The adaptive experiment runner generates a controlled cover-strength sweep with the same model and seed, analyzes each candidate using a caller-supplied identical fingerprint function, records failures and scores in a JSON report, and selects only the highest-scoring candidate that passes every gate. If none pass, it returns no selected candidate. This is not yet connected to the desktop Studio and has not been validated on the real song because no local ACE-Step inference server is running here. A passing gate still requires listening review and MIDI-level validation.


## Vocal-analysis pipeline integration — 2026-12-10

- [x] Connect the Demucs separator directly to the dry-vocal fingerprint function in a reusable orchestration module.
- [x] Add `gcl-analyze-vocals` CLI with configurable model, device and segment length.
- [x] Save a machine-readable analysis report alongside the separated stems.
- [x] Add orchestration and JSON-serialization tests.
- [ ] Confirm the new pipeline tests and Ruff pass on Python 3.10 and 3.11 in GitHub Actions.
- [ ] Install the optional `separation` and `ai` extras on the target Windows PC and run a real audio file.
- [ ] Benchmark the 1660 Ti CUDA path, CPU fallback, stem alignment and listening quality.
- [ ] Connect the proven pipeline to the desktop Studio worker thread and progress/report UI.
- [x] The existing core transcription path is designed around YourMT3 + TransKun + Basic Pitch contributing to one ensemble result.
- [x] Feed an optional Demucs vocal stem into the ensemble as additional confidence-aware lead evidence; the three required models continue to analyze the untouched full mix.
- [x] Add regression tests for strong/weak vocal-only notes and for preserving full-mix model inputs.
- [ ] Confirm the vocal-ensemble integration tests and Ruff pass on Python 3.10 and 3.11.
- [ ] Run the integrated pipeline on the real Dữ thiên tề MP3, inspect stems, and audition the exported MIDI.

### Run the new analysis pipeline

Install the project and optional dependencies:

```powershell
python -m pip install -e ".[separation,ai]"
gcl-analyze-vocals "path\to\song.mp3" --output-dir "gcl-analysis" --device auto
```

The command writes vocal/accompaniment stems and `analysis-report.json`. It is an analysis milestone, not yet the finished MP3-to-pianist-MIDI workflow. Do not claim a real song has been processed until the command has been run against actual audio and the stems/MIDI have been auditioned.


## Packaging repair and next validation — 2026-12-10

- [x] Repair the malformed newline in `pyproject.toml` that caused TOMLDecodeError during editable installation.
- [x] Register `gcl-analyze-vocals` as a separate console entry point.
- [x] Remove temporary Ruff import-order suppressions and correct the import blocks.
- [x] Remove a duplicated test import in the vocal-pipeline test module.
- [ ] Confirm CI on Python 3.10 and 3.11 after the packaging repair.
- [ ] Verify that a clean Windows install creates the `gcl-analyze-vocals` command.
- [ ] Run Demucs on the actual Dữ thiên tề audio and inspect the vocal/accompaniment stems.
- [ ] Integrate the validated vocal stem as auxiliary melody evidence in the desktop worker; preserve full-mix ensemble evidence for bass and harmony.
- [ ] Produce and audition a real MIDI export before calling the end-to-end workflow complete.

The CLI and unit tests are not a substitute for a real Windows audio run. The current GitHub CI validates mocked separator behavior and package/test integrity; it does not validate GPU inference quality, audio stem leakage, or the resulting MIDI's musicality.


## Full-mix + vocal evidence integration — 2026-12-10

The desktop transcription path now attempts optional Demucs separation before loading the three mandatory transcription models. YourMT3+, Basic Pitch, and TransKun still receive the original full-mix file. If Demucs is unavailable or separation fails, the three-model workflow continues and the result report includes a warning. When a vocal stem is available, Basic Pitch analyzes it as a fourth, auxiliary lead-evidence stream. The fusion gives this stream a lower weight and allows a solo vocal detection only when confidence/salience are strong and the pitch is within the configured lead register; weak events and low-register leakage are rejected. This implementation is committed on the experimental branch; CI and real-song listening validation remain pending. The desktop worker already forwards model-stage progress, so vocal separation and vocal-lead stages appear through the existing progress signal without changing the GUI layout.
