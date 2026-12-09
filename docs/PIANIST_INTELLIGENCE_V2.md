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

The first practical experiment is **Unblend 1.0.2 + Mel-Band RoFormer Kim**, which separates synchronized `vocals` and `other/instrumental` stems. Unblend requires Python 3.11+ and PyTorch 2.13+/TorchAudio 2.11+, whereas the legacy app runtime is pinned to an older PyTorch family. Therefore this first adapter runs as a separate worker process/environment; do not install it into the main application environment. The model registry declares this checkpoint MIT; other Unblend model weights are not all licensed for redistribution.

This two-stem split is deliberate: remove the vocal source before asking music models to recognize the instrumental arrangement. The next step is to transcribe vocals and instrumental stems independently, preserving each stem's provenance. The evaluation script `scripts/smoke_transcribe_dettato_stems.py` runs Dettato separately on both outputs, exports separate MIDI files, and creates a source-labelled combined MIDI. Do not claim a piano stem from this model: it only outputs vocals/other.

For the reference GTX 1660 Ti (Turing, compute capability 7.5), the Windows worker uses an isolated Python 3.12 environment with PyTorch 2.13.0 + CUDA 12.6 and TorchAudio 2.11.0. PyTorch 2.13 publishes CUDA 12.6 wheels and includes Turing support; the CUDA 12.6 Windows driver floor is 560.76, below the user-provided 560.94 driver. The first local GPU run must still confirm CUDA availability and peak VRAM. The install helper is `scripts/install_unblend_worker_windows.ps1`; its environment lives under `.unblend-worker` and must never overwrite the main Studio Python environment. The CPU-only GitHub Actions worker is used for reproducible separation testing, not as a target-PC speed benchmark.

A multi-instrument stem separator may be evaluated later, but only after each checkpoint license is verified. Do not assume every separated stem is correct. Retain the original mix and measure mixture consistency; that metric alone cannot prove correct source assignment. When separation damages a source, retain original-mix evidence for that role.

### Stage C — Match each recognizer to the correct source

The models stop voting equally on the same mixture:
- **TransKun V2** is evaluated on the separated piano stem, not blindly on the full mix.
- **YourMT3+ / Dettato** are evaluated as full-mix or non-piano-stem multi-instrument recognizers.
- **Basic Pitch** is a corroborating polyphonic recognizer on an appropriate isolated source, not a third vote on the unseparated mix.
- The vocal melody is tracked from the vocal stem with a vocal/melody-specific path. If the signal is too uncertain, keep the event unresolved; do not fabricate a lyric melody.

Each event must retain provenance: source stem, model, model score (if actually exposed), onset/offset evidence, and whether it is detected or inferred. No fabricated fixed confidence values.

### Stage D — Build the piano reduction from roles, not a bag of notes

The analysis layer may inspect separate evidence streams: right-hand lead melody, left-hand bass, inner harmony, arpeggiated accompaniment and optional stylistic support. The primary piano export, however, is intentionally limited to two voices: (1) a coherent right-hand melody and (2) a coherent left-hand bass line. Inner-harmony and accompaniment evidence is not automatically rendered as extra tracks. This is the active user-approved default after listening review found the previous backing tracks too dense and masking the melody.

The arranger focuses on continuity, register, manageable hand movement, rhythm, articulation and dynamics. It does not turn every instrument or transient into a piano note.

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
2. Run Unblend vocal separation; verify both stems have valid full-song duration and inspect mixture-reconstruction diagnostics.
3. Run Dettato independently on the vocals and instrumental stems. Keep track names and stem provenance.
4. Inspect note density, register, duration distribution, repeated attacks, polyphony, track roles, velocity spread and whole-song coverage.
5. Render V1 and source-aware MIDI candidates to the same piano sound and perform an A/B listening comparison against the source.
6. Only after the source-aware candidate demonstrates a real listening improvement do we integrate it as a production engine. Do not change the GUI or remove the current Piano Roll / report while the audio engine is being replaced.

## Hardware and licensing constraints

- The reference machine is GTX 1660 Ti 6 GB, 16 GB RAM and Xeon E3-1270 v3. Heavy models must run sequentially and release VRAM between stages.
- Dettato's author reports the 20M-parameter transcription/repair/grouper/drum chain below 4 GB on an RTX 5060 8 GB in a benchmark; this is not a guarantee for the older GTX 1660 Ti. Test real peak VRAM before packaging.
- Do not adopt `aria-amt` weights from p2midi as the bundled default: its own repository notice identifies the weights as CC-BY-NC-SA-4.0 (non-commercial), and the community BS-Roformer model has its own terms.
- Treat Demucs `htdemucs_6s` as a research-only separator candidate until its weights have an explicit usable license. The Demucs source code is MIT, but its maintainer stated that pretrained weights are not covered by MIT and are provided for scientific purposes only; the upstream README also warns that the six-stem piano source is not working well. Do not bundle these weights or assume the piano stem is accurate.
- Tsumugi is an important research reference for per-stem transcription and audio-feedback MIDI refinement, but its current setup pins PyTorch 2.13 / torchaudio 2.11, recommends 12 GB+ NVIDIA VRAM, and its optional SheetSage2 beat weights are CC-BY-NC 4.0. It is not the first runtime target for the 6 GB reference PC.

## Research references

- Dettato: https://github.com/kobimusic/dettato
- Unblend stem + per-stem Dettato experiments: `scripts/smoke_separate_vocals_unblend.py`, `scripts/smoke_transcribe_dettato_stems.py`, `.github/workflows/unblend-vocal-separation.yml`
- Unblend / Mel-Band RoFormer Kim: https://github.com/Ryan5453/unblend
- PyTorch 2.13 release compatibility: https://github.com/pytorch/pytorch/blob/main/RELEASE.md
- Tsumugi: https://github.com/anime-song/tsumugi
- p2midi / BS-Roformer piano isolation research: https://github.com/madebycm/p2midi
- Muse's documented Demucs 6-stem → TransKun piano path: https://github.com/mqtik/muse

## Non-goals

- Do not preserve the V1 rule that all three legacy engines must run on the same full mix before a file is considered successful.
- Do not inflate note count to make the result look more complete.
- Do not assign hand/track roles by pitch threshold alone.
- Do not call a MIDI "high quality" based only on file export success, CI, note count or a heuristic structure score.

## First source-aware listening milestone and pianist reduction

The committed Dữ thiên tề experiment completed end-to-end on 2026-12-09:
- Unblend produced synchronized 44.1 kHz vocal and instrumental stems, each 137.555 seconds.
- Dettato processed the vocal and instrumental stems independently. The resulting report contained 493 vocal-track notes, 583 synth-lead notes, 270 piano notes, 314 electric-piano notes, 227 guitar notes, 214 bass notes, and two separately inferred drum tracks.
- The two drum tracks are not two independent performances. The new pianist reducer ignores drum tracks entirely instead of accidentally turning both drum predictions into piano notes.
- The first combined source-aware MIDI contained 3,188 notes. User listening assessment: 6.5/10. This is a useful baseline, not a quality guarantee.

The **Pianist Arrangement Engine** is implemented in `src/gcl_transcriber/pianist_arrangement.py`, with its CLI in `scripts/build_pianist_arrangement.py`. Following the user's listening feedback, the primary piano export is deliberately reduced to **two tracks only**:
1. Vocal-stem lead contour → right-hand melody.
2. Dedicated instrumental bass contour → left-hand bass; low-register keyboard notes are only a fallback when no bass stem is available.

Piano/electric-piano/guitar/synth accompaniment is retained only as source-analysis evidence and omitted from the primary piano export whenever a dedicated bass stem exists. Low-register keyboard notes may substitute only when the bass stem is absent. Reliable chord hypotheses now gently guide note selection (especially bass-root choice), but they never create notes or backing tracks. The two parts are contour-selected independently, preserve source onset/offset timing, and keep genuine repeated attacks. Drum tracks remain excluded. MIDI velocity is only a mild within-track salience cue, never presented as model confidence.

The latest source-aware refinement also uses bass-note evidence during chord analysis, but this is now for analysis/reporting only. Tempo is estimated from the source audio, not from Dettato's default MIDI tempo.

**Tempo correction:** Dettato's combined MIDI container used a default 120 BPM. A full-mix beat-tracking pass on this sample found a stable pulse of approximately 123.05 BPM (median beat interval about 0.488 seconds). The new build writes this measured tempo into the pianist MIDI metadata while preserving note times in seconds. Tempo is estimated from the audio, not copied from the transcription MIDI.

The Unblend workflow now runs this arrangement stage after stem transcription and includes the pianist MIDI plus JSON report in its artifact. The first artifact from this updated workflow must still pass CI and be listened to before we call it a release candidate. The arrangement is a conservative first piano reduction: it is not yet the final expressive performance engine, and the vocal track may need melodic contour repair, phrase-aware articulation, chord voicing and audio-feedback refinement.


## Pianist Expression v1

The source-aware arrangement now applies tempo-aware crisp articulation to both hands. Right-hand notes are capped at 0.78 beat and left-hand notes at 0.86 beat, with an 18 ms release gap before the next attack. Naturally short detected notes remain untouched; only overlong note-offs are shortened, while pitch and note-onset are preserved. The report records the number of shortened notes and the total duration removed. A separate dynamics pass adds a restrained attack lift (+2 baseline, +6 downbeat and +3 secondary-beat accents, with phrase re-entry support). The goal is a firm, detached piano response without turning every note into a mechanical staccato.


## User listening feedback — focused two-track piano

The user tested the four-track pianist preview and reported that only tracks 1 and 2 should be developed; tracks 3 and 4 were unnecessary and too dense, masking the melody. The primary export policy is therefore now:
- Track 1: coherent right-hand vocal melody only.
- Track 2: coherent left-hand bass only, with low-register keyboard support where it forms a bass contour.
- Do not export the accompaniment or inferred-harmony tracks. Keep their detections only in analysis diagnostics if needed.
- Preserve source pitch and note-onset; shorten excessive note tails using hand-specific beat gates, with a small release gap and firmer attack accents. Naturally short notes must not be lengthened.

The updated engine has regression coverage for two-track output, accompaniment isolation, low-key fallback, harmony-guided bass selection, melody continuity, same-hand overlap release, tempo-aware duration caps and preservation of naturally short notes. The new hosted CI result and full audio artifact must still pass before treating this as a release.

## Pianist V3 experiment — two polyphonic hand tracks

The latest listening review still describes the crisp two-track result as only
"acceptable". The main limitation is now understood to be structural: V2 made
each hand monophonic, so it could not express a real piano texture even when the
instrumental transcription contained useful piano/e-piano notes.

The new experimental branch `feature/pianist-v3-polyphonic-two-hand` keeps the
two-track export policy but changes what a track can contain:

- Right hand: the vocal-derived melody remains the lead anchor. At most one
  source-detected, chord-supported inner tone may reinforce a melody attack.
- Left hand: the dedicated bass contour remains the foundation. A restrained
  lower-register accompaniment event may join it when the source transcription
  and chord evidence support the note.
- Arpeggiated support: one coherent contour may be selected from piano,
  electric-piano, keyboard or guitar events. It is not copied wholesale.
- Chord evidence guides selection only. It does not synthesize new pitches;
  `inferred_harmony_notes` remains zero.
- Polyphonic articulation is pitch-aware. A new chord tone must not truncate a
  different pitch that is already sustaining. Same-pitch reattacks can still
  force a release.

The primary melody and bass continue to receive their separate overlap cleanup
and tempo-aware gates. Source-backed inner notes and accompaniment are gated
independently, then merged into the same two MIDI hand tracks. The new regression
test checks that inner voicing and a light arpeggiated line are retained without
creating additional tracks.

This is an experiment, not a release claim. The full song must be re-transcribed,
rendered and listened to before judging whether the richer texture is musically
better; a higher note count or passing CI is not sufficient.

## Vocal Lead Clarity — Lead Singer / Backing / De-Reverb experiment

Listening feedback identified that the vocal stem still contains audible doubling,
backing-vocal layers and reverberant tails. A vocal/instrumental split is not
enough when the wanted source is the principal singer only.

The experimental branch `feature/vocal-lead-dereverb` adds a second, source-aware
vocal stage after Unblend has isolated vocals from the full mix:

1. Run **BS-RoFormer Karaoke by anvuew** on the vocal-only stem. Its target stem
   is the lead singer; the complement is saved separately as
   `backing_vocals_echo_residual.wav`. This residual may contain harmonies,
   doubled vocals, echoes and model leakage; it is not labelled as pure reverb.
2. Run the **less-aggressive MelBand RoFormer de-reverb** model only on the
   selected lead. Save the dry/clean result as `lead_vocal.wav` and preserve
   the pre-de-reverb lead plus any returned reverb residual for comparison.
3. Feed `lead_vocal.wav`, not the full vocal bus, to Dettato for melody
   transcription. Keep the instrumental stem separate for bass and harmony.

The pipeline never deletes the original Unblend vocal stem. If the de-reverb
stage fails, the script preserves the extracted lead and reports that it fell
back to the pre-de-reverb version; it does not silently call that output dry.

The first full-song result still requires listening review. Aggressive echo
removal can damage consonants, breaths and note onsets, so both raw lead and
de-reverbed lead remain available. The secondary vocal output is a residual
component, not proof of a pure echo stem.

Audio Separator is MIT-licensed software, but individual UVR/RoFormer model
weights can have separate terms. Models are downloaded at first use and are
not bundled into this repository's application package; verify the selected
weight terms before redistributing any downloaded checkpoint.

References:
- Audio Separator: https://github.com/nomadkaraoke/python-audio-separator
- Lead/backing vocal separation method overview and validation: https://mvsep.com/en/algorithms
- Karaoke model catalogue: https://github.com/nomadkaraoke/python-audio-separator/blob/main/audio_separator/models.json
