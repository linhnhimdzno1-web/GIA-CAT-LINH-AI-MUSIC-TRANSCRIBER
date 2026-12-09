# GIA CAT LINH — Product Blueprint

## Product promise
A local-first Windows music workbench that turns a full recording into a coherent, editable piano performance — not a raw pile of detected pitches.

## Product architecture

1. **Listen** — import audio, inspect waveform, preserve the complete source timeline.
2. **Understand** — run YourMT3+, Basic Pitch and TransKun V2 as independent evidence sources; analyze tempo, meter, key, harmony, phrases, motifs and sections.
3. **Interpret** — separate source evidence from inferred musical decisions. Track melody and bass as independent continuity paths; admit inner chord tones only when the audio event and local harmony support them.
4. **Arrange** — create a playable piano reduction with controlled density, natural note lengths, voice-leading and restrained dynamics. Never invent notes to fill silence.
5. **Review** — compare source audio and MIDI, inspect the report, edit in the Piano Roll and undo/redo safely.
6. **Deliver** — round-trip-verify MIDI and preserve the project/session.

## Design direction

- Identity: **Gia Cat Linh Muse**, a restrained musical-intelligence emblem; deep midnight blue, warm piano-gold and jade accents.
- Workspace hierarchy: source and AI status on the left; waveform and Piano Roll in the center; selected-note inspector and arrangement policy on the right; analysis report remains visible below.
- Interaction principle: one obvious primary action, clear model status, no hidden model fallback, no decorative controls without behavior.
- Privacy: audio and model inference remain local; never commit user recordings or model checkpoints.
- Accessibility: readable contrast, keyboard editing, clear progress/error states and useful tooltips.

## Quality gates

- All three required models must run successfully; no silent partial ensemble.
- MIDI must reopen and pass note-level round-trip validation before success is reported.
- Report source-note retention, inferred-note count, duration coverage, pitch range, polyphony and repeated-note anomalies.
- Test on full songs and aligned reference MIDI; score only genuinely overlapping sections and report whole-song coverage separately.
- Never treat a lower note count as proof of better musicality. Listen for phrase continuity, rhythmic coherence, voice separation, harmony and playable hand spans.

## Roadmap

### P0 — Trustworthy musical output
- [x] First continuity-aware melody/bass reduction prototype.
- [x] Distinguish source chord evidence from optional generated accompaniment.
- [x] Use source chord evidence to validate already-detected inner voices even when synthetic accompaniment is off.
- [x] Recover a chord-supported arpeggiated source-accompaniment contour and preserve melody / bass / accompaniment / inner roles as separate MIDI tracks.
- [ ] Phrase-local multi-voice tracking with rests and re-entry (current role-aware paths are a conservative first pass, not a complete polyphonic tracker).
- [ ] Beat/subdivision-aware timing repair that preserves expressive timing.
- [ ] Density/polyphony and same-pitch retrigger diagnostics as quality warnings.
- [ ] Full-ensemble listening evaluation on Dữ thiên tề and reference-pair tests.

### P1 — Studio experience
- [x] Refined visual identity, app avatar and dark studio visual system.
- [x] Expose simple / balanced / performance density and optional generated chord backing in the UI; persist both choices in .gclproj sessions.
- [ ] Dedicated transport strip with A/B source-vs-MIDI audition.
- [ ] Velocity lane, note-edge resizing, zoom and bar/beat ruler.
- [ ] Clear arrangement modes: Faithful, Balanced and Performance — each with explainable changes.
- [ ] Section navigation and report drill-down.

### P2 — Production readiness
- [ ] Verify PyInstaller bundles every visual asset and all model resources.
- [ ] Windows smoke test and packaged launch on the baseline GTX 1660 Ti / 16 GB PC.
- [ ] Diverse benchmark set, reproducible quality reports and release checklist.
- [ ] Crash-safe project recovery and update rollback validation.

## Non-negotiable boundaries
- This repository is separate from NARAKA MIDI MASTER.
- No test build is called complete until CI, package smoke test and actual listening evaluation pass.
- No claims of professional-grade transcription without benchmark evidence.

## External product patterns reviewed

These are design references, not claims that GIA CAT LINH already matches their capabilities:

- [Klangio Transcription](https://kangl.io/transcription-plugin/): a low-friction drag-in / preview / drag-out workflow, multi-instrument output and deliberately unquantized MIDI. Adopt the short path from source audio to editable result; retain our own pianist-focused reduction and explainable report.
- [Spotify Basic Pitch](https://github.com/spotify/basic-pitch): lightweight polyphonic transcription with pitch-bend output, while its own guidance notes that it works best on one instrument at a time. Treat it as one evidence specialist in the ensemble, not as a complete full-mix arrangement oracle.
- [Celemony Melodyne](https://www.celemony.com/en/melodyne/what-is-melodyne): note-level editing across pitch, timing, length, dynamics and musical relationships. Adopt the precision-first editing philosophy and distinguish note movement from note-length changes.
- [Hit'n'Mix RipX DAW](https://hitnmix.com/ripx-daw/): note-level access to mixed audio and source-layer separation. Treat separation as an evidence aid for difficult passages, never as unquestioned ground truth.

The product should combine these principles with a distinct goal: one coherent, playable piano reduction from a complete recording, with source-derived voices and inferred arrangement kept separate.
