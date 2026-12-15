# Dữ thiên tề — Piano arrangement benchmark

Date: 2026-12-11
Purpose: a repeatable style/quality benchmark for GIA CAT LINH Piano Intelligence.

## Inputs and provenance

- Source audio: `[Vietsub + Pinyin] Dữ thiên tề - 与天齐 - Chỉ Tiêm Tiếu - 指尖笑.mp3`, duration 137.555 s as recorded in the legacy GitHub benchmark sidecar.
- Competitor-style reference: `Du_Thien_Te_Piano_hoanthien.mid`, supplied by the user in this conversation. The MIDI itself is not copied into the repository.
- Legacy GCL comparison: `Du_Thien_Te_YourMT3.mid` from GitHub Actions artifact `GIA-CAT-LINH-YourMT3-FullMix-MIDI`, workflow run 48251893935. Its sidecar explicitly says `backend_requested=yourmt3`, `backend=yourmt3_cpu`, so this is a **single-YourMT3 legacy output**, not the newer strict three-model ensemble.

The two MIDI files are different types of result: the Claude file is an explicit two-hand piano arrangement; the GCL artifact is a legacy single-model transcription arranged by the then-current pipeline. Do not claim this is a fully controlled head-to-head model benchmark. Use it to identify the gaps and set listening/structural targets, not as literal ground truth.

## Measured snapshot

| Metric | User-supplied Claude piano MIDI | Legacy GCL YourMT3-only MIDI |
|---|---:|---:|
| Tempo map | 122.50 BPM | 123.05 BPM |
| MIDI duration | 136.29 s | 133.13 s |
| Total notes | 893 | 1,576 |
| Right-hand notes | 445 | 1,298 |
| Left-hand notes | 448 | 278 |
| Right-hand peak polyphony | 3 | 11 |
| Left-hand peak polyphony | 4 | 5 |
| Right-hand mean velocity | 77.4 | 100.2 |
| Left-hand mean velocity | 55.5 | 100.4 |
| Right-hand pitch range | 59–85 | 56–92 |
| Left-hand pitch range | 42–64 | 26–54 |

The Claude file has a near-even hand split (445/448), while the legacy GCL output puts roughly 82% of its notes in the right-hand track. Its two hands also have nearly identical mean velocities, losing the dynamic contrast visible in the Claude arrangement.

Using each file's own tempo map and measuring distance to the nearest sixteenth-note grid point, 99.7% of the Claude MIDI onsets fall within 20 ms; 6.5% of the legacy GCL YourMT3-only MIDI onsets do. This is a diagnostic metric, not a demand to quantize expressive syncopations or rubato.

## Engineering diagnosis

The current pianist pipeline has two known weaknesses:
1. The Viterbi melody path can select too many distinct onset groups in dense audio, so a great deal of evidence is labelled `melody` and sent to the right hand.
2. Remaining non-bass notes are assigned to a hand mainly by a fixed pitch split around MIDI 60. That is too crude for piano accompaniments where the left hand can legitimately reach into the low-mid register (the reference left hand reaches MIDI 64).

Do not simply move every note below a higher pitch threshold into the left hand. Improve role inference using melodic continuity, harmonic/onset grouping, rhythmic recurrence, register comfort, and hand-crossing costs. Protect genuine melody, bass, grace notes and repeated attacks.

## Acceptance gates for the next piano-engine iteration

- Preserve the complete source timeline; do not trim the intro or invent an outro/climax.
- Keep melody and bass lines identifiable and source-supported.
- Assign inner/harmony notes by musical function and hand comfort, not a single pitch cutoff.
- Reduce false retriggers and overloaded simultaneous attacks; report peak polyphony per hand.
- Create useful right/left dynamic contrast without blindly forcing fixed velocity values.
- Keep note durations crisp but retain genuine legato, sustain and repeated-note releases.
- Evaluate tempo and onset-grid alignment while preserving syncopation and rubato.
- Compare note density, hand balance, register, polyphony, velocity, timing and phrase continuity against this reference, then audition the same audio/MIDI excerpts.
- Do **not** hard-code 893 notes, a 50/50 hand ratio, or exact pitch ranges. Musical fidelity and playability outrank matching a numeric target.
- Keep the three mandatory transcription backends contributing to the fused evidence; never hide a failed backend behind a single-model fallback.

The user rated a previous GCL result 6.5/10. A new piano-engine iteration should demonstrate a clear listening improvement on this exact source before it is described as better than the competitor.
