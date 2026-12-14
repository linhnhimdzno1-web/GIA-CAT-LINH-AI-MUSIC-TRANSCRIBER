# Checkpoint — 2026-12-14: full-song revalidation after phrase-local melody work

## Source and validation
- Source/test head: `cd3af24a2c920b3b2f40460b0327113c0ce40629`; documentation head at time of writing: `37cd3e4e98154dd5b1e6ae4f9bfe1a053b635d8f`.
- Python CI on documentation head passed Python 3.10 and 3.11: [49276023399](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49276023399).
- Full-song real audio test succeeded: [49275876251](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251), artifact `16746366781`. All three model families ran on the 137.555 s MP3; 527.47 s inference; 2382 fused model events; no reference MIDI used.

## MIDI measurements
- Tempo 123.05 BPM; 841 exported note events; exactly 2 piano tracks: RH 573, LH 268.
- RH pitch range 61–90; median note gate 0.222 s; p90 0.268 s; peak polyphony 3; same-pitch overlaps >10 ms: zero.
- LH pitch range 36–64; median gate 0.430 s; p90 0.731 s; peak polyphony 4; same-pitch overlaps >10 ms: zero.
- Three notes <=45 ms; no note >2 s. MIDI note ends at 135.305 s vs source 137.555 s; source tail/fade needs inspection before changing output.
- Pedal evidence is sparse: two pedal-down events, median duration ~2.181 s. Do not add pedal blindly.
- Vocal ledger: 423 evidence events; 354 strict same/one-octave matches (83.69%); 369 pitch-class alignments (87.23%); 14/14 phrases retain evidence. These are internal alignment metrics, not accuracy against ground truth. 180/180 RMS activity coverage is a coarse activity diagnostic, not evidence of note correctness.

## Passage review
- Around 74–84 s, the right-hand output has repeated/neighboring pitches (notably MIDI 71/73 and later MIDI 80). Vocal-led evidence is sparse in the passage but spans source pitches MIDI 59, 64, 61, 63, 56, 66 and 68. Example register mapping: source MIDI 59→RH 71, MIDI 61→73, MIDI 56→68. These are plausible one-octave shifts but do not prove every generated note is correct.
- Do not suppress repeated notes or alter the passage using vocal stem alone. Compare full-mix evidence and model provenance, then source phrase.
- Continue exactly two piano tracks; melody remains the lead, LH must support rather than overwhelm. Keep attacks crisp.

## Diagnostic wording
- Role warning now explicitly says counts are measured before support filtering: `Phân vai nguồn trước khi lọc phần đệm`. Code `9447956`; regression test `cd3af24`.
- Latest Windows build [49275843679](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679) was still running its full application build when this checkpoint was written. Previous successful Windows build is documented in `PROJECT_CONTROL/STATUS.md`.
- No human audition of this artifact has been recorded. This is a technically validated sample, not a musically accepted final result.
- PR #8 remains Draft/open/unmerged against `development`; Naraka MIDI Master is untouched.
