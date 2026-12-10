# GCL AI Remake Intelligence — Experimental Architecture

Status: experimental design plus first quality-gate implementation. This is not yet an audio-generation model or an end-to-end remake pipeline.

## Goal

Create a second, optional route for difficult recordings:

Original MP3/WAV → source analysis → constrained AI remake candidate → musical identity gate → vocal isolation / de-echo → vocal lead extraction → Pianist Intelligence Engine.

The existing original-audio and De-Echo workflows remain intact as control paths. The remake branch must never silently replace them.

## Two remake profiles

- **Faithful Remake (default):** preserve key, lead melody, tempo, section order, phrase timing and song duration as closely as possible. Do not add fills, change lyrics, reharmonize, or invent a new vocal performance.
- **Clean Vocal Remake (experimental):** permit modest production/arrangement changes to expose the lead voice, while retaining the same song identity and musical structure.

The output is a candidate, not ground truth. A generator can hallucinate or alter notes; downstream transcription must still compare it with the source.

## Stages and contracts

1. **Source fingerprint:** derive duration, tempo hypotheses, key/chroma profile, section boundaries, vocal activity and (later) melody contour from the original.
2. **Remake provider adapter:** a replaceable interface for a local or remote audio-generation model. Provider-specific model weights, credentials and licensing stay outside the core package.
3. **Candidate analysis:** compute the same fingerprint using the same analysis configuration.
4. **Musical identity gate:** reject candidates with excessive duration/tempo drift, harmonic identity mismatch, section-count change, key change, or insufficient lead-vocal activity.
5. **Vocal isolation:** run the existing source-separation and De-Echo path on accepted candidates. Keep original stems as a control.
6. **Lead-vocal validation:** compare candidate lead contour against source-derived melody evidence; flag uncertain or invented notes rather than treating the remake as truth.
7. **Pianist conversion:** pass accepted lead evidence and independently preserved bass/harmony evidence to the existing Pianist Intelligence Engine.

## First implementation

The new remake module introduces model-agnostic MusicFingerprint, assess_remake, and RemakeAssessment. It is a deterministic gate over analysis features; it does not synthesize or modify audio. Unit tests cover faithful acceptance, tempo/key drift, section changes, clean-vocal tolerance and edge cases.

## Non-negotiable safeguards

- Never overwrite or discard the original audio or original-audio transcription path.
- Never accept a remake solely because it sounds cleaner.
- Compare source and candidate with the same analysis method and settings.
- Keep source and remake stems, fingerprints, model/version metadata and QC reasons separately.
- Do not train the transcriber on AI-invented notes as if they were source truth.
- If the identity gate fails, fall back to the original De-Echo workflow and report why.
- Do not commit user audio or generated audio to the public repository without explicit permission.

## Acceptance metrics

Track melody pitch-class/contour agreement, onset/tempo drift, section coverage, harmonic similarity, vocal activity, vocal isolation leakage and downstream MIDI note precision/recall where a reference exists. Listening review remains mandatory; a passing fingerprint gate is necessary but not sufficient.

## Next engineering steps

- Implement provider-neutral generation interface and provenance manifest.
- Select a legally usable, locally runnable model/provider after benchmarking melody/structure preservation, licensing, VRAM and Windows packaging.
- Add source-vs-remake contour comparison and section-aware alignment.
- Run a three-way A/B/C experiment on the Dữ thiên tề sample: original, current dry vocal, and accepted remake vocal.
- Only integrate into the Studio after the experimental path can produce a reproducible report and artifact bundle.
