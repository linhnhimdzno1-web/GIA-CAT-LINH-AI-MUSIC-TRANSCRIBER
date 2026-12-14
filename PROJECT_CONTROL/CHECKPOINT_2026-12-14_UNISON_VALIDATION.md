# Continuation checkpoint — 2026-12-14 (10ms unison collision fix validated)

## Scope and branch
- Project: GIA CAT LINH – AI MUSIC TRANSCRIBER only.
- Active branch: `feature/ai-remake-intelligence`; PR #8 remains Draft/open/unmerged against `development`.
- The separate NARAKA MIDI MASTER project was not touched.
- Latest branch head at checkpoint: `379f39517802dac417ab3b6f797f645bcc338c3f`. This is a documentation-only commit on top of the validated code/test revision `7fa58e599c7ced2bf81c7bb6ac19b60b8418037c`.

## Validation completed
- Python CI run [49143381974](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49143381974): Python 3.10 and 3.11 test/lint jobs passed on the latest test revision.
- Full-song three-model run [49143365413](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49143365413) passed; artifact [16689008170](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49143365413).
- Windows build [49143355626](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49143355626) passed on code revision `fc7d72e857609fed9d9f42aa2fa3a222402f413e`. Backend installation, specialist model/resource checks, source-aware articulation checks, full Windows packaging, packaged GUI startup/model-enabled smoke test, lightweight updater packaging and artifact uploads all passed.
- Windows artifacts:
  - Portable app: `GIA-CAT-LINH-AI-Music-Studio-Windows`, artifact ID `16688639092`, about 3.09 GB.
  - Lightweight update: `GIA-CAT-LINH-LIGHTWEIGHT-UPDATE`, artifact ID `16689596564`, about 50.2 MB.
  - Both are from run [49143355626](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49143355626), not a proof of local GPU speed.

## Actual MIDI artifact inspection
Downloaded and reopened `GIA-CAT-LINH-Ensemble-AI-Sample` locally:
- Source MP3 duration: 137.555 s; inference time: 556.27 s; tempo: 123.05 BPM.
- All three primary models ran: YourMT3, Basic Pitch and Transkun V2; Demucs-derived vocal/instrumental evidence also contributed.
- Export: 835 MIDI events, exactly two event-bearing piano tracks:
  - RH melody: 581 notes, pitch range 61–90, median gate 0.222 s, p90 0.268 s.
  - LH source/bass/harmony: 254 notes, pitch range 36–64, median gate 0.430 s, p90 0.731 s.
- Actual MIDI parse found no exported notes shorter than 20 ms. RH: 9 notes <50 ms; LH: 4 notes <50 ms. No >2 s notes. The prior 2.2 ms collision fragment was not observed in this artifact.
- Same-pitch retriggers within 120 ms: RH 16, LH 5 (diagnostic counts; not every rapid reattack is an error).
- Vocal evidence: 440 events; 328 strict same/one-octave matches (74.55%); 380 pitch-class alignments within two octaves (86.36%). All 10/10 detected phrases had broad pitch-class alignment. This is alignment to the system's own vocal-stem evidence, NOT ground-truth transcription accuracy.
- Coarse RMS activity coverage: 180/180 windows; this only means each active source window overlaps some MIDI event and does not prove melody/phrase correctness.
- Output SHA-256: `6fef672426cd14b38baf28d5f7e03e24e323afd7b547c8d0ed2d1710feb36da7`.
- The sidecar's `piano_role_counts` describe upstream selected roles, not exported track counts; do not confuse these with the two final piano parts.
- The track label remains `Piano - Left Hand / Source`; consider renaming only if the code/report semantics justify it.

## What this proves / does not prove
- The 10ms post-register same-pitch overlap merge and regression coverage for 20ms/40ms reattacks passed CI and full-song export inspection. The collision fix is structurally validated.
- Windows packaging and GUI startup passed.
- None of these metrics proves the arrangement sounds musical or that every vocal note is pitch-correct. The sample has not been genuinely auditioned in this environment. Do not call it final or send it as a musically accepted deliverable solely on these checks.

## Next work
1. Continue source-aware musical review: inspect the 77.2s phrase's two-octave register shift, isolated high RH notes, and LH support against model provenance and phrase contour. Do not blindly octave-clamp or raise density.
2. Audit rapid RH repeated attacks and classify real re-articulations vs false model splits before changing thresholds.
3. Review chord inference and LH harmonic support; keep LH subordinate to RH.
4. Preserve full original MP3 content, intro and outro; exactly two piano parts; concise attacks; no third/fourth parts.
5. Maintain compatibility with the user's minimum baseline (Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB DDR3, Windows 10); CI packaging does not establish local inference performance.
6. Do not merge PR #8 without explicit user instruction and actual musical review.
