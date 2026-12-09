# GIA CAT LINH — AI Music Transcriber

A local-first Windows desktop application for turning recorded audio into a pianist-minded, editable piano MIDI arrangement.

**Status: strict three-model ensemble under active development.** The project has an audio-analysis pipeline, a musical reduction/arrangement layer, an optional Basic Pitch adapter, a desktop GUI, and automated Windows packaging. It is not yet a studio-grade transcription product; real-world quality must still be evaluated against varied reference recordings.

## Current capabilities

- Import MP3, WAV, FLAC, M4A, OGG and AIFF audio.
- Load and normalize audio locally.
- Track beat positions and estimate tempo; gently stabilize only note onsets already close to a stable sixteenth-note grid, leaving expressive and syncopated events alone.
- Estimate conservative chord regions across major, minor, diminished, augmented, suspended, and selected seventh-chord qualities.
- Extract simultaneous pitch candidates with a multi-peak spectral baseline.
- Optionally use Spotify Basic Pitch for general polyphonic note evidence.
- Optionally use Transkun V2 for piano-solo recordings, including onset/offset modeling and sustain-pedal events.
- Reduce detections by confidence and salience instead of blindly preserving every peak.
- Preserve detected polyphonic notes and route low-register notes to the left hand; optional inferred chord accompaniment is kept separate.
- Offer simple, balanced and performance density settings.
- Export MIDI, reopen it and verify event-bearing tracks plus note pitch, velocity and timing.
- Desktop GUI with a branded Windows icon, dark studio visual theme, analysis report, source-audio preview, MIDI preview, and shortcuts to open the output file/folder.
- Interactive Piano Roll editor: track selection, note creation, drag-to-move/pitch, duration-edge resizing, per-note velocity, delete, semitone transpose, undo/redo, and round-trip-verified save. Velocity slider gestures are grouped into one undo action.
- Portable `.gclproj` sessions: package the original audio, current MIDI (if available), and analysis settings into one project file; reopen the bundle without relying on original absolute paths.
- Manual update check for published GitHub Releases; downloaded packages are SHA-256 checked before installation, with a backup/rollback helper.

The built-in preview uses the Windows Media Control Interface. Audio format support depends on the Windows codecs installed on the computer; MIDI playback depends on the Windows MIDI synthesizer.

## Install and run

Python 3.10–3.12 are supported.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
gcl-transcriber-gui
```

The built-in spectral analyzer works without a separate AI model. To enable Spotify Basic Pitch:

```powershell
pip install -e ".[ai]"
```

For piano-solo recordings, install the specialist Transkun V2 backend:

```powershell
pip install -e ".[piano]"
```

Transkun V2 uses its published piano transcription checkpoint and selects CUDA when the installed PyTorch build supports it; otherwise it runs on CPU. It is designed for piano performances, not full multi-instrument mixes.

For full-band recordings, install the YourMT3+ multitrack backend:

```powershell
pip install -e ".[multitrack]"
```

YourMT3+ analyzes a complete mix and returns multiple instrument tracks. Its first run downloads a model checkpoint of roughly 536 MB; it uses CUDA when available. The lightweight Windows build is for development and does not contain the full three-model runtime. The user-facing release candidate must be built with the Windows Ensemble Desktop Build workflow; do not distribute the lightweight build as the collaborative AI application.

## Agreed product workflow: one strict collaborative ensemble

The normal application workflow always runs **YourMT3+ + Basic Pitch + TransKun V2** on the same input audio and fuses their evidence into **one final MIDI**. Models run sequentially where possible to reduce VRAM pressure on 6 GB GPUs. The GUI does not offer separate model-selection modes.

All three models are required for a successful ensemble result. If any model is missing, errors, or returns no usable notes, the analysis reports the model-specific failure and does not silently fall back to a single model or the spectral baseline. The specialist adapters and spectral baseline remain internal development/test paths, not alternate user workflows.

YourMT3+ contributes full-mix, instrument-aware evidence; Basic Pitch contributes polyphonic note/onset evidence; TransKun V2 contributes piano-oriented note and sustain-pedal evidence. The fusion layer matches pitch, onset and duration, weights corroboration, and retains carefully gated specialist-only events. This architecture is not a guarantee of transcription quality: the musical result still requires listening tests and, ideally, aligned reference MIDI.

The multitrack extra pins Transformers to 4.45.2 for compatibility with the current YourMT3+ implementation.

A lightweight Windows desktop build is produced by **Windows Desktop Build**. The separate **Windows Ensemble Desktop Build** workflow builds a larger portable package containing Basic Pitch, Transkun V2, YourMT3+, and CUDA 12.4-enabled PyTorch for compatible NVIDIA GPUs (including GTX 16-series). The Ensemble artifact is substantially larger and is a portable application folder, not an installer or a single-file EXE. The release workflow publishes a ZIP plus a SHA-256 manifest when a `v*` tag is pushed. In the app, use **KIỂM TRA CẬP NHẬT** to check the latest published release. Updates are applied to the portable app folder after the app exits; keep the app folder intact and back up any custom files stored inside it.

## Pianist Intelligence principles

The arrangement layer is separate from the audio model. It receives note and chord evidence, then:

- Prioritizes confident, salient musical events.
- Offers three arrangement-density settings.
- Preserves the complete polyphonic note set returned by the selected transcription backend instead of collapsing simultaneous upper notes into one melody line.
- Keeps inferred chord accompaniment opt-in, because inferred backing must never silently overwrite the notes actually detected in the recording.
- Avoids pretending uncertain notes or harmony are known facts.

The intended product is a pianist-like reduction and arrangement, not a forced transcription of every sound in a mix.

## Current limitations

- The spectral backend is a lightweight multi-peak baseline. It can mistake harmonics for notes and is not reliable on dense orchestral or heavily produced mixes.
- Basic Pitch is a general polyphonic transcription model, not a piano arranger; its output still needs musical reduction and review.
- Chord recognition compares chroma profiles against a limited template library. It does not yet understand full harmonic function, inversions, borrowed chords, or complex extensions.
- The preview controls rely on Windows' built-in media/MIDI support; unsupported audio codecs may need the external default player.
- The Piano Roll supports note position/pitch, duration-edge resizing, per-note velocity, note creation/deletion, semitone transpose and undo/redo. It does not yet provide waveform/spectrogram alignment, multi-note selection or A/B comparison.
- Portable project bundles preserve source audio, current MIDI and analysis settings. Extracted working copies are stored in a sibling `<project>_files` folder; the project archive itself remains self-contained.
- No objective claim of transcription quality is made until benchmark audio with aligned MIDI references has been evaluated.

## Engineering roadmap

- [x] Independent repository, package layout and CI.
- [x] Audio loading and MIDI round-trip validation.
- [x] Confidence-aware Pianist Intelligence arrangement layer.
- [x] Multi-peak spectral note evidence and conservative chord estimation.
- [x] Optional Basic Pitch adapter.
- [x] Desktop GUI, analysis report and Windows packaging.
- [x] Source-audio and MIDI preview controls through Windows MCI.
- [x] Windows packaging workflow with GUI startup smoke test.
- [x] Release-based update checker, SHA-256 package verification and staged Windows updater.
- [ ] Benchmark suite with known audio/MIDI pairs and quantitative note metrics.\n- [x] Experimental three-model evidence fusion with graceful backend degradation and real-audio smoke workflow.
- [x] Add an optional dedicated piano transcription backend with onset/offset and pedal events.
- [x] Add conservative beat-aware onset stabilization that avoids hard quantization.
- [ ] Improve phrase and chord analysis, including inversion and harmonic-function modeling.
- [ ] Add source separation for dense multi-instrument audio.
- [x] Add a dedicated Piano Roll workspace with core MIDI note editing and undo/redo.
- [x] Add per-note velocity and duration-edge editing to the Piano Roll.
- [x] Add versioned portable project save/load with embedded audio, MIDI and analysis settings.
- [ ] Add waveform/spectrogram alignment, multi-note editing and A/B comparison.
- [ ] Validate packaged application on real user hardware and diverse music.

## Engineering principles

- Never overwrite source audio.
- Never report export success unless the MIDI can be reopened and validated.
- Keep model weights and user media out of Git.
- Keep transcription backends replaceable.
- Measure transcription quality against reference MIDI instead of relying on note count.
- Clearly distinguish model detections from inferred musical decisions.

## Licensing

Project license selection is pending. Basic Pitch and any future models/datasets have their own licenses; review them before redistribution or bundling.
