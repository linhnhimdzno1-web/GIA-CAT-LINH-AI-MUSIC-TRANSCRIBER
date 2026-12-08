# GIA CAT LINH — AI Music Transcriber

A local-first Windows desktop application for turning recorded audio into an editable piano MIDI arrangement.

**Status: active development / engineering preview.** The project now has a working signal-analysis baseline, a Pianist Intelligence arrangement layer, an optional Basic Pitch polyphonic model adapter, a starter desktop GUI, and Windows build automation. It is not yet a finished commercial-quality transcription system.

## Current capabilities

- Import MP3, WAV, FLAC, M4A, OGG and AIFF audio.
- Load and normalize audio locally.
- Estimate tempo and conservative major/minor chord regions.
- Extract simultaneous pitch candidates with a multi-peak spectral baseline.
- Optionally use Spotify Basic Pitch for polyphonic note evidence.
- Reduce detections by confidence and salience rather than blindly preserving every peak.
- Arrange evidence into right-hand melody and optional left-hand accompaniment.
- Export MIDI, reopen it and verify event-bearing tracks plus note pitch, velocity and timing.
- Start a Windows desktop GUI with backend, density and accompaniment controls.

## Install and run

Python 3.10–3.12 are supported. The Windows portable build uses Python 3.10 so Basic Pitch can use its lighter ONNX runtime instead of pulling in TensorFlow.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
gcl-transcriber-gui
```

The built-in spectral analyzer works without a separate AI model. To enable Spotify Basic Pitch:

```powershell
pip install basic-pitch
```

Basic Pitch supports Windows and Python 3.11 and selects an available inference runtime. Its model weights/runtime are not bundled in the default installation. In the GUI, choose **Tự động (ưu tiên AI)** to use Basic Pitch when installed and fall back to spectral analysis otherwise, or explicitly select either backend.

A Windows desktop build is produced by the GitHub Actions workflow **Windows Desktop Build** on the `development` branch. The workflow artifact is a portable application folder, not an installer.

## Pianist Intelligence principles

The arrangement layer is separate from the audio model. It receives note and chord evidence, then:

- Prioritizes confident, salient musical events.
- Offers simple, balanced and performance density levels.
- Creates separate right-hand melody and left-hand accompaniment tracks.
- Adds accompaniment only when chord evidence is sufficiently confident.
- Avoids pretending uncertain notes or harmony are known facts.

The intended product is a pianist-like reduction and arrangement, not a forced transcription of every sound in a mix.

## Current limitations

- The spectral backend is a lightweight multi-peak baseline. It can mistake harmonics for notes and is not reliable on dense orchestral or heavily produced mixes.
- Basic Pitch is a general polyphonic transcription model, not a piano arranger; its output still needs musical reduction and review.
- Chord recognition currently compares chroma profiles against major/minor templates. It does not yet understand full harmonic function or complex extensions.
- The GUI is an initial analysis/export interface. Waveform, spectrogram, piano-roll editing, playback, undo/redo and A/B comparison are still under development.
- No objective claim of quality is made until benchmark audio with aligned MIDI references has been evaluated.

## Engineering roadmap

- [x] Independent repository, package layout and CI.
- [x] Audio loading and MIDI round-trip validation.
- [x] Confidence-aware Pianist Intelligence arrangement layer.
- [x] Multi-peak spectral note evidence and conservative chord estimation.
- [x] Optional Basic Pitch adapter.
- [x] Initial desktop GUI and Windows packaging workflow.
- [ ] Benchmark suite with known audio/MIDI pairs and quantitative note metrics.
- [ ] Improve onset, beat, phrase and chord analysis.
- [ ] Add source separation for dense multi-instrument audio.
- [ ] Add a dedicated musical review workspace, MIDI event editing, playback, undo/redo and audio overview (designed independently from NARAKA MIDI MASTER).
- [ ] Validate packaged Windows application on real Windows hardware.

## Engineering principles

- Never overwrite source audio.
- Never report export success unless the MIDI can be reopened and validated.
- Keep model weights and user media out of Git.
- Keep transcription backends replaceable.
- Measure transcription quality against reference MIDI instead of relying on note count.
- Clearly distinguish model detections from inferred musical decisions.

## Licensing

Project license selection is pending. Basic Pitch and any future models/datasets have their own licenses; review them before redistribution or bundling.
