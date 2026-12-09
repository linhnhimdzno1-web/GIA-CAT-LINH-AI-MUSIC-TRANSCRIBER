# Product Research & UX Architecture — GIA CAT LINH AI MUSIC TRANSCRIBER

Updated: 2026-12-09  
Branch: `development`  
Decision owner: product/engineering

## Product thesis

Build a local-first, pianist-oriented audio-to-MIDI workstation. The product is not a generic note detector and not a DAW replacement. Its core promise is: **turn a full recording into a faithful, playable piano reduction, then let a musician inspect, correct, audition and export it without losing the source timeline.**

Default arrangement policy: preserve the complete source from intro through ending. Do not invent fills, climaxes or outro flourishes. Do not translate every drum, vocal consonant or transient into piano notes. Keep model evidence distinct from inferred accompaniment.

## Competitive product study (feature patterns, not borrowed branding)

Research reviewed on 2026-12-09. Vendor feature descriptions are not independent proof of transcription accuracy.

| Product | Useful product pattern | What GCL should learn |
|---|---|---|
| Spotify Basic Pitch | Lightweight open-source polyphonic audio-to-MIDI, pitch bends, fast local inference | Specialist evidence should be efficient and inspectable; do not mistake a single-instrument model for a complete full-mix solution. |
| Melodyne 5 Editor/Studio | Note-level pitch, timing and duration editing; polyphonic DNA; chord/key tools; inspectors; audio-to-MIDI | Treat detected notes as editable musical objects. Provide contextual note inspector, chord/key context and non-destructive corrections. |
| Klangio Piano2Notes / Transcription Studio | Upload/link/record entry points; dedicated piano mode; choice between literal transcription and arranged difficulty; MIDI/MusicXML/score outputs | Separate faithful transcription from optional arrangement. Make the first-run workflow obvious and provide a deliberate quality/difficulty choice. |
| Songscription | Multi-instrument mode, separate instrument tracks, piano split into left/right hands, piano roll and multiple exports | Make hand assignment and track identity visible; keep raw model output distinguishable from cleaned/arranged output. |
| AnthemScore | Audio-to-score workflow, arrangement levels, browser editing, PDF/MusicXML/MIDI | A result needs an edit-and-export workspace, not just an inference progress dialog. |
| DAW piano-roll conventions | Timeline ruler, bar/beat grid, track lanes, transport, selection tools, inspector and zoom | Use a real music-workstation information hierarchy and predictable editing gestures. |

### Sources

- Spotify Basic Pitch: https://basicpitch.spotify.com/about
- Celemony Melodyne editions and polyphonic note editing: https://www.celemony.com/en/melodyne/melodyne-5-editions
- Melodyne note editor quick start: https://helpcenter.celemony.com/M5/doc/melodyneEditor5/en/M5tour_QuickStart_editor
- Klangio product routing: https://klang.io/help/which-klangio-app/
- Klangio Piano2Notes workflow: https://piano2notes.klang.io/
- Songscription workflow/export FAQ: https://www.songscription.ai/faq
- AnthemScore Web: https://lunaverus.com/transcribe

## Product experience: target desktop layout

### 1. Home / project launcher
- Large **New Analysis** drop zone with supported audio formats and local-processing/privacy note.
- Recent projects with title, source duration, last opened, analysis state and output availability.
- One primary action; advanced settings remain collapsed until needed.
- No model selector: the required three-model ensemble is a fixed product contract.

### 2. Analysis workspace
- Top transport: play/pause, stop, time display, source duration, loop and zoom.
- Source lane: waveform overview, section markers, playback cursor and detected structural regions.
- AI ensemble panel: YourMT3+, Basic Pitch and TransKun V2 each show queued/running/succeeded/failed, elapsed time and note-evidence count. Any failure blocks a misleading “complete” result.
- Musical analysis: estimated tempo, meter/key confidence, section map and uncertainty warnings.
- User-facing progress should explain work, not expose raw stack traces. Detailed diagnostics remain expandable.

### 3. Piano editor (primary workspace)
- Centre: large piano roll with bar/beat ruler, pitch keyboard, note lanes, velocity lane and playhead.
- Left: track/hand list (Melody, Right Hand, Left Hand, optional source-derived layers); mute/solo/visibility.
- Right inspector: selected note pitch, start, duration, velocity, confidence/source evidence, hand assignment and edit controls.
- Bottom: waveform/minimap, velocity/controller lanes and transport.
- Essential editing: select/multi-select, move, resize, transpose, quantize with strength, velocity, duplicate, delete, undo/redo, snap/grid, zoom and keyboard shortcuts.
- Audition edited MIDI against original audio; edits must update the exact MIDI that playback and export use.
- Source-derived evidence and inferred accompaniment must have separate visual identities and toggles.

### 4. Report and export
- Report separates model execution, source-structure coverage, note statistics, uncertainty and MIDI integrity.
- Show false-positive/omission warnings as review suggestions, not automatic destructive fixes.
- One clear **Export MIDI** action; preserve the project/song name. Never silently export three model files.
- Project bundle saves source reference, current MIDI, edits, settings and analysis metadata.

## Visual identity

- Brand: **GIA CAT LINH**; descriptor: **AI MUSIC TRANSCRIBER**; signature: **Gia Cát Linh**.
- Direction: midnight navy studio surface, restrained teal for active analysis, warm champagne/gold for musical highlights, high-contrast readable note colors. Avoid neon overload, gradients everywhere, decorative clutter and oversized hero text.
- App mark: compact monogram **GCL** integrated with a piano key / waveform motif. Must remain legible at 16–32 px and in monochrome. Keep the generated icon, splash/launcher avatar and in-app logo consistent.
- Typography: Segoe UI / system sans for controls; tabular numerals for time/tempo; clear hierarchy and consistent spacing.
- Status colors must be semantic: neutral idle, teal active, green verified, amber review, red failure.

## Architecture decisions

1. **Keep the inference core independent from the GUI.** UI talks to application services; model adapters, fusion, pianist reduction, MIDI integrity and project persistence remain testable Python modules.
2. **Migrate the presentation layer incrementally from Tkinter to PySide6/Qt.** The current Tkinter shell is functional but too limited for a scalable DAW-like editor. Preserve existing core modules and add a Qt shell/editor behind the same service boundary. Do not rewrite the working inference pipeline during the UI migration.
3. Use a background job controller with cancellation, progress events, structured errors and explicit model lifecycle/memory release. GUI thread must never run inference.
4. Introduce a canonical project/session model: source asset identity, analysis run, model evidence, fused notes, arrangement decisions, user edits, export snapshot and validation report.
5. Preserve provenance per note where available: source model(s), confidence, salience, inferred-vs-detected classification and edit history.
6. Make all edits non-destructive and undoable. Save/export through a verified snapshot; failed validation must not overwrite the last valid file.
7. Benchmark with multiple audio classes: solo piano, piano in pop mix, dense full mix, quiet passages, repeated notes, sustain pedal, tempo changes and long intro/outro. Report note accuracy and structural coverage separately.

## Non-goals / guardrails

- Not a full DAW, audio mixer, notation engraving suite or stem editor in the first release.
- No fake “AI confidence” score without calibrated meaning.
- No global time warp that hides missing sections.
- No model fallback or partial success disguised as full ensemble success.
- No public redistribution of copyrighted reference recordings or arrangements. Store synthetic fixtures, derived metrics, hashes and evaluation instructions in the public repository; keep source media private unless distribution rights are confirmed.

## Delivery gates

- Gate A: green Windows Python CI (tests + lint).
- Gate B: deterministic fusion, MIDI round-trip and evaluator tests.
- Gate C: real-audio ensemble run with all three model diagnostics; listening review on overlapping reference sections.
- Gate D: Qt workspace and Piano Roll usability tests; edited playback/export consistency.
- Gate E: packaged Windows app smoke + end-to-end audio → inference → edit → playback → export on a clean Windows environment.
- Gate F: release notes, checksum, rollback path and one recommended artifact.

A successful build is not a musical-quality claim. A successful transcription is not a release claim until the complete user workflow passes.
