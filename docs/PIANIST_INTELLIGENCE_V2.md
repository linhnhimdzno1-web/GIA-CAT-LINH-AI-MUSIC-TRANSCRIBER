# Pianist Intelligence V2 — Architecture Reset

**Status:** active research branch, not a release claim.  
**Branch:** `feature/pianist-v2-source-aware`

## Why V1 is being retired as the primary strategy

The V1 ensemble sends the exact same full-mix audio file to YourMT3+, Basic Pitch and TransKun, then flattens their detections into one pool and matches notes by pitch/onset. This does not give the models different acoustic jobs.

There is also a confidence-provenance problem in the current adapters:
- YourMT3+ events are assigned a fixed confidence/salience of 0.96.
- TransKun events are assigned a fixed confidence/salience of 0.98.
- Basic Pitch has an amplitude-derived value, but it is not calibrated to the other two models.

The consensus weights therefore are not a calibrated probability model. Requiring the three models to agree on a full mix cannot reliably distinguish a singer from a synth, a piano overtone from a bass harmonic, or an accompaniment attack from a melody note. More threshold tuning cannot repair this architectural limitation.

## New pipeline

### Stage A — Independent transcription challenger

Run **Dettato 2.0.1** on the original mix as an independent baseline. Dettato is a four-stage chain: note transcriber, evidence repairer, track grouper and drum model. Its published benchmark reports better aggregate scores than the cited YourMT3+ baseline on the author's selected public benchmark sets. This is a useful challenger, not proof that it wins on our Chinese-pop test song.

Dettato is deliberately evaluated before it is allowed to feed the final arranger. The first deliverable is a side-by-side MIDI, JSON diagnostics, runtime and model/track summary from the exact committed Dữ thiên tề MP3.

### Stage B — Source-aware separation

The next production experiment is a source-separation layer that produces synchronized stems such as:
- vocals,
- bass,
- piano,
- guitar,
- drums,
- other.

The separation engine must be evaluated on this recording. Do not assume every separated stem is correct. Retain the original mix and measure whether the stems can reconstruct it closely enough; when separation damages a source, fall back to the original signal for that role.

### Stage C — Match each recognizer to the correct source

The models stop voting equally on the same mixture:
- **TransKun V2** is evaluated on the separated piano stem, not blindly on the full mix.
- **YourMT3+ / Dettato** are evaluated as full-mix or non-piano-stem multi-instrument recognizers.
- **Basic Pitch** is a corroborating polyphonic recognizer on an appropriate isolated source, not a third vote on the unseparated mix.
- The vocal melody is tracked from the vocal stem with a vocal/melody-specific path. If the signal is too uncertain, keep the event unresolved; do not fabricate a lyric melody.

Each event must retain provenance: source stem, model, model score (if actually exposed), onset/offset evidence, and whether it is detected or inferred. No fabricated fixed confidence values.

### Stage D — Build the piano reduction from roles, not a bag of notes

The arrangement receives separate evidence streams:
1. right-hand lead melody,
2. left-hand bass,
3. inner harmony / chord tones,
4. arpeggiated accompaniment,
5. optional stylistic/inferred support.

Source-derived events and inferred notes remain separate. The arranger optimizes voice leading, hand span, register, phrase continuity, rhythm, articulation and dynamics. It does not turn every instrument or transient into a piano note.

### Stage E — Audio-feedback correction

Render the candidate MIDI through a known piano SoundFont / synthesizer. Compare the render against the best available piano/accompaniment stems and the original mix using multiple evidence views:
- onset and rhythmic alignment,
- log-frequency / chroma agreement,
- multi-resolution spectral distance,
- phrase continuity,
- note register and voice-leading constraints.

A proposed note correction is accepted only when it improves the audio evidence without breaking musical constraints. Quantization is local and evidence-gated; rubato, swing, triplets and genuine repeated notes must survive.

This borrows the principle of audio-feedback MIDI refinement used by current research pipelines, but the final algorithm must be independently measured on our own recordings.

## First evaluation gates

1. Run Dettato and V1 on exactly the same committed MP3.
2. Inspect note density, register, duration distribution, repeated attacks, polyphony, track roles, velocity spread and whole-song coverage.
3. Render both MIDI files to audio and perform a blind A/B listening comparison against the source.
4. Only after the challenger proves better on this song do we integrate it as a production source.
5. Then test source separation + specialist per-stem transcription. Do not change the GUI or remove the current Piano Roll / report while the audio engine is being replaced.

## Hardware and licensing constraints

- The reference machine is GTX 1660 Ti 6 GB, 16 GB RAM and Xeon E3-1270 v3. Heavy models must run sequentially and release VRAM between stages.
- Dettato's author reports the 20M-parameter transcription/repair/grouper/drum chain below 4 GB on an RTX 5060 8 GB in a benchmark; this is not a guarantee for the older GTX 1660 Ti. Test real peak VRAM before packaging.
- Do not adopt `aria-amt` weights from p2midi as the bundled default: its own repository notice identifies the weights as CC-BY-NC-SA-4.0 (non-commercial), and the community BS-Roformer model has its own terms.
- Treat Demucs `htdemucs_6s` as a research-only separator candidate until its weights have an explicit usable license. The Demucs source code is MIT, but its maintainer stated that pretrained weights are not covered by MIT and are provided for scientific purposes only; the upstream README also warns that the six-stem piano source is not working well. Do not bundle these weights or assume the piano stem is accurate.
- Tsumugi is an important research reference for per-stem transcription and audio-feedback MIDI refinement, but its current setup pins PyTorch 2.13 / torchaudio 2.11, recommends 12 GB+ NVIDIA VRAM, and its optional SheetSage2 beat weights are CC-BY-NC 4.0. It is not the first runtime target for the 6 GB reference PC.

## Research references

- Dettato: https://github.com/kobimusic/dettato
- Tsumugi: https://github.com/anime-song/tsumugi
- p2midi / BS-Roformer piano isolation research: https://github.com/madebycm/p2midi
- Muse's documented Demucs 6-stem → TransKun piano path: https://github.com/mqtik/muse

## Non-goals

- Do not preserve the V1 rule that all three legacy engines must run on the same full mix before a file is considered successful.
- Do not inflate note count to make the result look more complete.
- Do not assign hand/track roles by pitch threshold alone.
- Do not call a MIDI "high quality" based only on file export success, CI, note count or a heuristic structure score.
