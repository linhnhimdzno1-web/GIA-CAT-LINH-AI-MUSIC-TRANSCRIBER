# AI Remake Intelligence — milestone note

- [x] Create an isolated experimental branch from the current development head.
- [x] Record Faithful Remake and Clean Vocal Remake profiles and source-preservation safeguards.
- [x] Add deterministic musical-fingerprint quality gates with unit tests.
- [x] Research ACE-Step 1.5 capabilities, API contract, model tiers and VRAM limits.
- [x] Add a provider adapter for the local ACE-Step cover API, with fixed-seed requests, task polling, output hashing and provenance sidecar.
- [x] Add an opt-in CLI entry point for creating a separate remake candidate.
- [x] Add mocked provider and CLI tests; verify source files are never overwritten.
- [x] Add section-boundary alignment and lead-melody interval-contour quality gates with adversarial tests.
- [ ] Complete CI for the provider adapter, CLI and expanded quality gates on Python 3.10 and 3.11.
- [x] Add a shared audio-to-fingerprint extractor for tempo, chroma/key, section boundaries, lead activity and phrase interval contour.
- [ ] Validate extractor stability on real source/remake audio and tune its thresholds.
- [ ] Run ACE-Step on the Dữ thiên tề sample and compare original vs De-Echo vs AI cover.
- [ ] Integrate into the desktop Studio only after real-audio evidence demonstrates a measurable improvement.

## Current hardware decision

For the GTX 1660 Ti 6 GB, upstream ACE-Step guidance points to 2B Turbo with the 5Hz LM disabled. The LM is skipped for cover tasks in any case. Since upstream rates the 0.6B LM as weak at copying melody, the first experiment will be judged strictly on actual source-vs-cover lead contour and structure, not on model marketing or audio cleanliness.

The current adapter requires a separately running local ACE-Step API service. It does not download model weights, use a hosted API, alter the original audio, or feed a candidate to transcription without the quality gate.

## Latest engineering note

The quality gate now compares normalized section positions rather than merely counting sections. When lead-melody interval contours are supplied by the analyzer, it computes normalized edit similarity, penalizing changed intervals and inserted/deleted notes. If the source contour exists but the candidate contour is missing, the candidate is rejected instead of being silently treated as faithful.

This is a gate contract only: automatic melody-contour extraction and end-to-end audio feature wiring remain outstanding. A passing gate still requires listening review and MIDI-level validation.
