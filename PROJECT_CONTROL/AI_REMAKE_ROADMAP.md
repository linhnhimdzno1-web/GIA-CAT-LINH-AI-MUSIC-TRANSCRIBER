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
- [x] Make lead-melody contour evidence mandatory on both source and candidate before a remake can pass the identity gate.
- [x] Add a controlled multi-strength remake sweep using the same model/seed and select the highest-scoring candidate that passes all identity gates.
- [x] Make lead-melody contour evidence mandatory on both source and candidate before a remake can pass the identity gate.
- [x] Add a controlled multi-strength remake sweep using the same model/seed and select the highest-scoring candidate that passes all identity gates.
- [ ] Run ACE-Step on the Dữ thiên tề sample and compare original vs De-Echo vs AI cover.
- [ ] Integrate into the desktop Studio only after real-audio evidence demonstrates a measurable improvement.

## Current hardware decision

For the GTX 1660 Ti 6 GB, upstream ACE-Step guidance points to 2B Turbo with the 5Hz LM disabled. The LM is skipped for cover tasks in any case. Since upstream rates the 0.6B LM as weak at copying melody, the first experiment will be judged strictly on actual source-vs-cover lead contour and structure, not on model marketing or audio cleanliness.

The current adapter requires a separately running local ACE-Step API service. It does not download model weights, use a hosted API, alter the original audio, or feed a candidate to transcription without the quality gate.

## Latest engineering note

The quality gate compares normalized section positions and lead-melody interval contours. It now fails closed unless both source and candidate provide a usable melody contour; missing evidence cannot be treated as a successful remake. The key estimator also distinguishes uncertainty between major/minor modes at one tonic from ambiguity between different tonic pitch classes.

The adaptive experiment runner generates a controlled cover-strength sweep with the same model and seed, analyzes each candidate using a caller-supplied identical fingerprint function, records failures and scores in a JSON report, and selects only the highest-scoring candidate that passes every gate. If none pass, it returns no selected candidate. This is not yet connected to the desktop Studio and has not been validated on the real song because no local ACE-Step inference server is running here. A passing gate still requires listening review and MIDI-level validation.
