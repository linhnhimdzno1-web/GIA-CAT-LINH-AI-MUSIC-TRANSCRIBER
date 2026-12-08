# GIA CAT LINH — AI Music Transcriber

An independent, local-first Windows application for analyzing recorded music and reconstructing editable MIDI.

**Status: research / early development.** This repository is the engineering foundation, not a finished transcription product. Full-song polyphonic transcription is a difficult research problem; quality will be measured rather than advertised as perfect.

## Product goals
- Import MP3, WAV, FLAC and other formats supported by the local decoder.
- Analyze tempo, onsets, pitch evidence and musical structure.
- Offer a fast melody-focused mode and a deeper multi-instrument workflow.
- Reconstruct editable multi-track MIDI with tempo and note timing.
- Expose confidence and uncertainty instead of silently inventing notes.
- Run locally where practical, with optional GPU acceleration and CPU fallback.
- Provide waveform/spectrogram, piano roll and A/B playback review.

## Planned architecture
1. Audio I/O: decoding, channel handling, resampling and safe temporary files.
2. Analysis: time-frequency features, onset/beat estimation and pitch evidence.
3. Source separation: optional model-backed stems; weights are downloaded separately.
4. Transcription backends: replaceable adapters for models such as Basic Pitch and multi-pitch Transformer systems.
5. Music intelligence: note cleanup, track grouping, rhythm and harmonic context.
6. MIDI reconstruction: deterministic event ordering, tempo map and round-trip validation.
7. Review UI: waveform, spectrogram, piano roll, confidence overlays and A/B playback.

## Development setup
Python 3.11 is the initial target.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
pytest
```

Install FFmpeg and add it to PATH if required by your audio decoder.

## Engineering principles
- Never overwrite source audio.
- Never report export success unless the MIDI can be reopened and validated.
- Keep model weights and user media out of Git.
- Keep transcription backends replaceable.
- Benchmark against known MIDI references and report measurable quality metrics.
- Distinguish measured detections from inferred or uncertain notes.

## Roadmap
- [x] Establish independent repository and Python project layout.
- [x] Add testable audio-loading and MIDI-validation foundations.
- [ ] Add benchmark fixtures and transcription-quality reports.
- [ ] Integrate and evaluate a melody transcription backend.
- [ ] Evaluate source-separation and multi-instrument backends.
- [ ] Build the desktop GUI and Windows packaging pipeline.


## Pianist Intelligence Engine (first deterministic layer)

The first music-intelligence module is `gcl_transcriber.pianist`. It is intentionally
separate from audio transcription models: backends provide note/chord evidence,
then this layer prioritizes musical material and creates a playable piano sketch.

- Confidence- and salience-aware note reduction with near-duplicate suppression.
- Three density levels: simple, balanced and performance.
- Two-hand piano output: melody track plus optional left-hand chord/bass patterns.
- Explicitly does **not** invent accompaniment when chord evidence is absent.
- Deterministic unit tests cover reduction, voicing, and melody-only behavior.

This is an early arrangement engine, not yet an audio-to-MIDI solution. Chord evidence
currently comes from an upstream analyzer; automatic audio chord recognition,
phrase-aware voicing, expressive timing, GUI review and real-song benchmarks remain
planned. The YouTube reference selected during development is a target listening test,
but the audio itself must be supplied locally before objective evaluation.

## Licensing
Project license selection is pending. Third-party models and weights may have separate licenses; review before bundling or redistribution.
