# GIA CAT LINH — AI Music Transcriber

A local-first Windows desktop application for turning recorded audio into a pianist-minded, editable piano MIDI arrangement.

**Status: strict three-model ensemble under active development.** The project has an audio-analysis pipeline, a musical reduction/arrangement layer, an optional Basic Pitch adapter, a desktop GUI, and automated Windows packaging. It is not yet a studio-grade transcription product; real-world quality must still be evaluated against varied reference recordings.

## Current capabilities

- Import MP3, WAV, FLAC, M4A, OGG and AIFF audio.
- Load and normalize audio locally.
- Track a shared beat grid, estimate tempo and rank 3/4, 4/4 and 6/8 meter hypotheses from beat-level accents; expose beat stability and alternatives, and gently stabilize only note onsets already close to a stable sixteenth-note grid.
- Estimate conservative chord regions across major, minor, diminished, augmented, suspended, and selected seventh-chord qualities; rank global key hypotheses and show chord alternatives, confidence margins and bass-supported inversion hints.
- Segment upper-voice note contours into phrase hypotheses and identify repeated interval/rhythm motifs, including transposed repetitions; these remain descriptive candidates and never rewrite source notes or force verse/chorus labels.
- Run YourMT3+, Basic Pitch and TransKun V2 as one strict collaborative ensemble on the same audio.
- Fuse all three model outputs into one piano-minded MIDI; no silent single-model or spectral fallback is allowed.
- Keep the multi-peak spectral analyzer and individual model adapters as internal development/test tools, not normal user workflows.
- Reduce detections by confidence and salience instead of blindly preserving every peak; overloaded onset clusters use a conservative density budget that reserves bass and a lead anchor.
- Preserve detected polyphonic notes and route low-register notes to the left hand; inferred chord accompaniment is opt-in and disabled by default for a faithful, sparse source reduction.
- Apply a crisp articulation pass that trims restrained acoustic tails and releases repeated same-pitch notes before their next attack without extending detected durations.
- Run Demucs adaptively only when the three full-mix models provide weak upper-voice evidence; Basic Pitch then analyzes both the vocal stem (lead evidence) and the accompaniment stem (bass/harmony evidence), while full-mix transcription remains the required control path.
- Export a local `.analysis.json` sidecar containing MIDI structure metrics, model-by-model note evidence, provenance, reduction counts and warnings.
- Offer simple, balanced and performance density settings.
- Export MIDI, reopen it and verify event-bearing tracks plus note pitch, velocity and timing.
- Desktop GUI with a branded Windows icon, dark studio visual theme, analysis report, source-audio preview, MIDI preview, and shortcuts to open the output file/folder.
- Interactive Piano Roll editor: track selection, note creation, drag-to-move/pitch, delete, semitone transpose, keyboard-based note-duration and velocity adjustments, undo/redo, and round-trip-verified save.
- Waveform-first source timeline: background waveform decoding, click-to-seek, and a shared playback playhead across the source waveform and Piano Roll for audio/MIDI preview.
- Portable `.gclproj` sessions: package the original audio, current MIDI (if available), and analysis settings into one project file; reopen the bundle without relying on original absolute paths.
- Manual update check for published GitHub Releases; downloaded packages are SHA-256 checked before installation, with a backup/rollback helper.



### Frozen Windows process isolation

The packaged Studio must never use `sys.executable -m demucs.separate` to launch Demucs: in a PyInstaller build, `sys.executable` is the Studio executable itself, so the analysis worker can open a second GIA CAT LINH window. The frozen build now calls Demucs' upstream `demucs.separate.main(options)` in-process on the existing transcription worker. Source checkouts retain the ordinary Python subprocess path. Regression tests cover the frozen in-process path and CUDA-OOM-to-CPU retry.

The built-in preview uses the Windows Media Control Interface. Audio format support depends on the Windows codecs installed on the computer; MIDI playback depends on the Windows MIDI synthesizer.


## Hardware baseline and automatic scaling

The reference minimum target is based on the development PC: **Intel Xeon E3-1270 v3-class CPU (4 cores / 8 threads), 16 GB RAM, NVIDIA GTX 1660 Ti with 6 GB VRAM**, on 64-bit Windows 10/11, with sufficient free disk space for the portable AI package and model caches. This is an engineering baseline, not an installer gate. CPU-only systems may open the app, but the required three-model ensemble can be extremely slow and may exceed practical memory limits.

The app detects CPU threads, system RAM and NVIDIA GPU/VRAM without importing PyTorch at startup. It reports capabilities without pretending a missing GPU can provide CUDA acceleration. Stronger hardware can scale up: more CPU threads, RAM and CUDA VRAM can improve throughput and allow larger working sets. Model inference stays sequential by default to protect 6 GB GPUs; parallel execution must be memory-budgeted and benchmarked before being enabled.

## Install and run

Python 3.10–3.12 are supported.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,ai,piano,multitrack]"
gcl-transcriber-gui
```

The full development install includes all three required model backends. The first time YourMT3 is used, its approximately 536 MB checkpoint is downloaded from the Hugging Face Space over HTTPS using huggingface_hub; Git and Git LFS are not required. The checkpoint is SHA-256 verified and stored in the per-user cache (%LOCALAPPDATA%\\GIA CAT LINH\\mt3_checkpoints on Windows). The first analysis therefore needs an internet connection and enough free disk space; later runs reuse the verified local file. The desktop release package is built with the **Windows Ensemble Desktop Build** workflow and bundles the required runtimes/checkpoints where licensing permits; users should not need to install Python packages manually.

YourMT3+ handles full-mix multitrack evidence, Basic Pitch contributes polyphonic pitch/onset evidence, and TransKun V2 contributes piano-oriented note and sustain-pedal evidence. The ensemble runs sequentially where possible to reduce VRAM pressure.

## Agreed product workflow: one strict collaborative ensemble

The normal application workflow always runs **YourMT3+ + Basic Pitch + TransKun V2** on the same input audio and fuses their evidence into **one final MIDI**. Models run sequentially where possible to reduce VRAM pressure on 6 GB GPUs. The GUI does not offer separate model-selection modes.

All three models are required for a successful ensemble result. If any model is missing, errors, or returns no usable notes, the analysis reports the model-specific failure and does not silently fall back to a single model or the spectral baseline. The specialist adapters and spectral baseline remain internal development/test paths, not alternate user workflows.

YourMT3+ contributes full-mix, instrument-aware evidence; Basic Pitch contributes polyphonic note/onset evidence; TransKun V2 contributes piano-oriented note and sustain-pedal evidence. When adaptive Demucs is triggered, Basic Pitch additionally evaluates the isolated vocal and accompaniment stems as distinct lead and bass/harmony evidence streams. The fusion layer matches pitch, onset and duration, weights corroboration, and retains carefully gated specialist-only events. This architecture is not a guarantee of transcription quality: the musical result still requires listening tests and, ideally, aligned reference MIDI.

The multitrack extra pins Transformers to 4.45.2 for compatibility with the current YourMT3+ implementation.

A lightweight Windows desktop build is produced by **Windows Desktop Build**. The separate **Windows Ensemble Desktop Build** workflow builds a larger portable package containing Basic Pitch, Transkun V2, YourMT3+, and CUDA 12.4-enabled PyTorch for compatible NVIDIA GPUs (including GTX 16-series). The Ensemble artifact is substantially larger and is a portable application folder, not an installer or a single-file EXE. The release workflow publishes a ZIP plus a SHA-256 manifest when a `v*` tag is pushed. In the app, use **KIỂM TRA CẬP NHẬT** to check the latest published release. Updates are applied to the portable app folder after the app exits; keep the app folder intact and back up any custom files stored inside it.

## Pianist Intelligence principles

The arrangement layer is separate from the audio model. It receives note and chord evidence, then:

- Prioritizes confident, salient musical events.
- Offers three arrangement-density settings.
- Preserves musically useful polyphonic evidence from the fused three-model ensemble instead of collapsing simultaneous upper notes into one melody line.
- Keeps inferred chord accompaniment opt-in, because inferred backing must never silently overwrite the notes actually detected in the recording.
- Avoids pretending uncertain notes or harmony are known facts.

The default product target is a **faithful-to-source piano reduction**, not a creative performance arrangement. Preserve the complete song structure from intro to ending; do not trim sections or invent showy fills, climaxes or extra outro notes. Translate the salient melody, bass and harmony into playable piano writing. Do not turn every drum, vocal or transient into piano notes. Keep any inferred supporting accompaniment conservative and distinguishable from source-derived notes.



## Musical quality audit and reference benchmark

Every new transcription writes a sibling `.analysis.json` file beside the MIDI. It records source-file hash, objective MIDI structure measurements, note-by-note model evidence and why each fused event was retained. These measurements help debug the conversion; they are not a calibrated musical-quality score.

For a reproducible multi-model comparison, create a private JSON manifest (keep copyrighted audio/MIDI outside the public repository):

```json
{
  "cases": [
    {
      "name": "song-a",
      "audio": "audio/song-a.wav",
      "reference": "midi/song-a.mid",
      "offset_seconds": 12.0,
      "time_scale": 1.0
    }
  ]
}
```

Run the same reference set through the three individual diagnostic backends and the strict ensemble:

```powershell
python scripts/run_musical_benchmark.py --manifest benchmark-manifest.json --output-dir benchmark-output --calibration-output "$env:USERPROFILE\\.gcl\\fusion_weights.json"
```

The benchmark reports note precision/recall/F1, onset/offset/duration/velocity errors, notes per second, long-note ratio, peak polyphony and a heuristic upper-voice contour similarity. It records a backend failure without hiding results from the other backends. With `--calibration-output`, it can derive bounded source weights from the three isolated-model F1 scores. The resulting file is read from `%USERPROFILE%\\.gcl\\fusion_weights.json` (or the path in `GCL_FUSION_WEIGHTS_PATH`) by the ensemble. Use several diverse reference songs and validate the fused result on held-out material before keeping a calibration. The contour metric is deliberately labeled heuristic; all outputs still require listening review and local-section inspection. The single-model diagnostic paths are for evaluation only; the Studio's normal workflow remains the strict three-model ensemble.

Recommended benchmark policy:
- Keep a fixed baseline and compare every fusion/articulation change against the same aligned reference set.
- Measure individual models and the ensemble separately; do not tune on only one song.
- Compare source-faithful sections only. If a reference arrangement cuts the intro or adds fills, document those differences instead of counting them as transcription errors.
- Keep user audio and reference MIDI in local/private storage unless explicit permission is given to publish them.

## Reference MIDI evaluation

A first-pass evaluator can estimate the reference lead-in/time scale from the original audio, then compare a predicted MIDI with the aligned piano reference. It reports note precision/recall/F1, onset/offset/duration errors and velocity error. A pianist arrangement may omit an intro or add flourishes not present in the source: compare only genuinely overlapping sections, and measure full-song structural coverage separately. Never treat creative changes in an arrangement reference as ground truth for the source.

```powershell
python scripts/evaluate_reference_midi.py --audio song.mp3 --reference reference.mid --predicted ensemble.mid
```

If alignment has already been established, pass `--offset` and `--scale` to use those values directly. Chroma alignment is a global estimate only; inspect local sections and arrangement differences before interpreting the metrics as musical quality. Keep user media out of Git unless the user explicitly authorizes sharing it.

## Current limitations

- The spectral backend is a lightweight multi-peak baseline. It can mistake harmonics for notes and is not reliable on dense orchestral or heavily produced mixes.
- Basic Pitch is a general polyphonic transcription model, not a piano arranger; its output still needs musical reduction and review.
- The first Music Theory layer compares CQT chroma against a bounded chord-template library, ranks Krumhansl-style global key hypotheses, uses detected low-register notes as bass evidence, and reports chord alternatives/confidence margins plus basic triad/seventh inversions. These are explainable hypotheses, not calibrated probabilities; harmonic function, borrowed/modal mixture, complex extensions, modulation tracking and section-level key changes remain future work.
- Phrase/Motif v1 groups upper-voice contour events, segments phrases using onset gaps and finds repeated transposition-invariant interval/rhythm shapes. Section Intelligence v1 estimates candidate boundaries from chroma/energy/note-density changes and groups similar sections. Both remain descriptive hypotheses; they do not relabel song form or modify MIDI notes. Boundary quality and motif precision still need genre-diverse reference evaluation.
- Pianist Voice Leading v1 inspects source-derived vertical events, aligns sorted chord voices across nearby changes while allowing voices to enter/leave, and reports large leaps, crowded/low-register clusters, wide voicings and parallel perfect intervals. Parallel fifths/octaves are informational rather than universal errors. These diagnostics do not alter or add MIDI notes; their usefulness still needs listening tests across genres. The first Rhythm Intelligence layer estimates a beat grid and ranks 3/4, 4/4 and 6/8 from beat-aligned accent patterns; meter is left unknown when the winner is weak or unstable. Its beat-stability value is derived from inter-beat interval consistency, not a calibrated probability. BPM is estimated from the median tracked beat interval; half/double-time ambiguity, swing, compound subdivision and changing meter are not yet resolved.
- The preview controls rely on Windows' built-in media/MIDI support; unsupported audio codecs may need the external default player.
- The Piano Roll supports note position/pitch, note creation/deletion, semitone transpose, keyboard-based duration/velocity adjustments and undo/redo. The waveform timeline now supports background rendering, click-to-seek and a shared audio/MIDI playhead; real playback/seek behavior still requires validation on the target Windows hardware. Spectrogram alignment, a visible velocity lane, mouse-based duration-edge resizing and A/B comparison remain planned.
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
- [x] First-pass reference MIDI evaluator with global chroma alignment and one-to-one pitch/onset note matching (validation against real reference pairs is still pending).
- [x] Strict three-model evidence fusion with no partial-result fallback and real-audio smoke workflow.
- [x] Add an optional dedicated piano transcription backend with onset/offset and pedal events.
- [x] Add conservative beat-aware onset stabilization that avoids hard quantization.
- [x] Add an explainable Music Theory v1 module for global key hypotheses, chord alternatives/confidence margins, and bass-informed basic inversions; integrate its chord evidence into piano arrangement and surface its report in the Studio.
- [x] Add Rhythm Intelligence v1 for shared beat tracking, beat stability, and cautious 3/4, 4/4 and 6/8 meter hypotheses; use its beat grid for onset stabilization and surface its report in the Studio.
- [ ] Add half/double-time resolution, swing/subdivision detection, changing-meter tracking and section-specific tempo maps.
- [x] Add phrase/motif hypotheses from transposition-invariant interval and coarse rhythm patterns; surface them in the Studio report.
- [x] Add first-pass whole-song section segmentation from chroma, energy and note-density changes, plus conservative recurrence groups; surface section ranges in the Studio report.
- [x] Add evidence-aware Piano Voice Leading diagnostics for chord spacing, bass clusters, wide hand spans, voice motion and style-dependent parallel perfect intervals; surface warnings in the Studio report.
- [x] Add Vocal Intelligence v1 for weak detected melody notes using observed tessitura, phrase-contour continuity, stepwise motion, confident key and chord support; apply only high-margin corrections to matched weak output notes and retain an audit trail.
- [ ] Add harmonic-function/Roman-numeral analysis, borrowed chords, complex extensions and section-level modulation tracking.
- [ ] Add source separation for dense multi-instrument audio.
- [x] Add a dedicated Piano Roll workspace with core MIDI note editing and undo/redo.
- [x] Add keyboard-based per-note velocity and duration adjustments to the Piano Roll.
- [ ] Add a visible velocity lane and mouse-based duration-edge resizing.
- [x] Add versioned portable project save/load with embedded audio, MIDI and analysis settings.
- [x] Add waveform display, click-to-seek and synchronized audio/MIDI/Piano Roll playhead (automated tests added; target-device playback validation pending).
- [ ] Add spectrogram alignment.
- [ ] Add a visible velocity lane, mouse-based duration resizing, multi-note editing and A/B comparison.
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


## Qt AI Music Studio (new desktop workspace)

The PySide6 Studio is the single supported desktop interface. The duplicate Tkinter workbench has been removed; audio/MIDI preview transport lives in a UI-independent Windows playback module.

Install the desktop dependencies and launch from a source checkout:

```powershell
python -m pip install -e ".[desktop]"
python run_gui.py
```

The Qt workspace provides local audio import, strict three-model ensemble analysis on a background thread, a note-level Piano Roll with drag editing, verified MIDI snapshots, original-audio/MIDI preview on Windows, project bundles and MIDI export. It is an actively developed first Studio iteration; do not treat its UI smoke test as proof of full model inference or musical accuracy.


### Vocal Intelligence v1

The vocal-guidance layer uses conservative singing-line priors to review uncertain detected melody notes: observed tessitura, phrase contour between reliable anchors, stepwise motion, and confident key/chord support. It only considers a weak note event already detected by the models; it does **not** invent notes inside silent gaps, which may be singer breaths or phrase breaks. High-scoring alternatives replace only the matching weak note in the final piano arrangement, and the report preserves both the original pitch and the applied pitch. A suggestion is applied only when it matches an existing output note; no simultaneous duplicate review track is added. The GUI report lists source pitch, suggested pitch, heuristic score and musical reasons. It does not infer singer gender/type, lyrics, or claim to detect a human vocal stem. These are heuristic corrections, not calibrated probabilities; the analysis report records every applied substitution and its evidence.


Vocal Intelligence reports now distinguish passing/neighbor gestures preserved by melodic role from notes protected by a confident chord overlapping the note duration. This makes conservative non-corrections inspectable rather than silently hiding them.


## Consolidated Pianist Intelligence upgrade — 2026-12-10

The current development branch adds the following end-to-end reliability and musical-structure improvements:

- **Evidence confidence:** fused note confidence is now explicitly an agreement/timing index derived from the fraction of primary models supporting an event and their onset consistency. YourMT3 and TransKun do not expose calibrated per-note probabilities in this adapter, so their note priors are not misrepresented as 0.96/0.98 probabilities. Reference-derived source weights remain optional and bounded.
- **Long-audio handling:** clips longer than 60 seconds run sequential overlap chunks with timestamps restored to the original timeline and duplicate events removed only in shared windows. Default segment lengths are 32 seconds (YourMT3), 45 seconds (Basic Pitch) and 24 seconds (TransKun), with 2.5 seconds of overlap. These are conservative working profiles for the 6 GB reference GPU, not a guarantee that every song or driver will fit in VRAM.
- **Per-model recovery cache:** fully successful model results are stored locally, keyed by the source-audio SHA-256, package versions, model checkpoint identity and cache schema. If one backend fails, successful backends are reused on retry. Cache path on Windows: `%LOCALAPPDATA%\\GIA CAT LINH\\transcription_cache`; override with `GCL_TRANSCRIPTION_CACHE_DIR`. Corrupt, incomplete, mismatched or old-schema entries are ignored.
- **Piano Role Intelligence:** source-supported notes receive melody, bass, harmony or inner-voice role hints before hand routing. All retained source notes remain available; role inference does not silently delete the other voices. The two-hand arrangement prioritizes the melodic path on the right and the bass path on the left.
- **Audio-aware articulation:** a pitch-specific spectral-energy envelope can refine note release when a clear acoustic drop is present. Otherwise the conservative articulation profile is used. The articulation pass is constrained never to extend a detected note.
- **GPU recovery:** YourMT3 and TransKun retry the current inference task on CPU only after a recognized CUDA out-of-memory error. Other exceptions are reported instead of being mislabeled as VRAM problems. Demucs also retains its CUDA-to-CPU retry.
- **Studio safety:** a Cancel control requests a cooperative stop between model/chunk/analysis stages. Completed model outputs are kept in the recovery cache. Closing during inference requests a safe stop rather than forcibly terminating a running QThread. A per-user Qt lock makes a second Studio process exit without creating another main window.
- **YourMT3 first-run setup:** the checkpoint is downloaded over Hugging Face HTTPS, checksum-verified and cached under `%LOCALAPPDATA%\\GIA CAT LINH\\mt3_checkpoints`. Git/Git LFS are not required. The initial download requires internet and at least 1.25 GB free disk space on the checkpoint drive; later runs reuse the verified checkpoint.
- **MIDI audit report:** every successful export writes a sibling `.analysis.json` report with source/output hashes, model versions, note provenance, piano-role counts, reduction diagnostics and warnings.

The cache and model outputs are local to the user. No user audio or reference MIDI is written to the public repository.

### Important validation limits

Python unit tests and PyInstaller GUI startup smoke tests validate software behavior and packaging, not musical accuracy. The branch still requires the current Windows build to pass, the packaged app to be exercised on the minimum reference PC, and a listening/reference-MIDI review across more than one song. Fusion confidence is an agreement index, not a calibrated probability, and piano roles/articulation remain conservative heuristics pending benchmark calibration.
