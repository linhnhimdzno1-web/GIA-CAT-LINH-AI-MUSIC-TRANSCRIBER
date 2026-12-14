# Checkpoint — 2026-12-14: nested same-pitch overlap audit + fresh full-song Ensemble result

## Repository / branch
- Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`
- Active branch: `feature/ai-remake-intelligence`
- PR #8 remains Draft/open/unmerged against `development`.
- NARAKA MIDI MASTER is a separate project and was not touched.

## Code and test milestone
- `0905ecb8f39da4c813319d5585d32b953ede4170`: corrected `_same_pitch_overlap_count` to use an active-end min-heap per pitch, counting every overlapping earlier gate, including nested cases. The previous adjacent-only comparison could miss a long note overlapping multiple shorter notes.
- `4a43276d92f4e3f501a1ed58f3588b4d8ca2d7a7`: added nested-overlap regression test; expects two overlapping pairs and a diagnostic warning.
- Python CI run [49260323890](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260323890) passed Python 3.10 and 3.11 on the latest test commit. Duplicate run [49260310243](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260310243) also passed both versions.

## Fresh full-song artifact — latest test commit
- Ensemble run [49260310284](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260310284) succeeded on commit `4a43276...`; artifact `16736774706` was downloaded and its MIDI + JSON sidecars inspected.
- Source duration: 137.555 s; tempo: 123.05 BPM; all three primary models ran (YourMT3, Basic Pitch, Transkun V2), with Demucs vocal/instrumental stem evidence. No reference MIDI was used.
- Export: 831 notes, exactly two tracks (RH 572 / LH 259). RH pitch range 61–90, median gate 0.222 s, p90 0.268 s, peak polyphony 4. LH range 36–64, median gate 0.430 s, p90 0.731 s, peak polyphony 4. No same-pitch gate overlap above 10 ms. MIDI ends at 134.672 s.
- Vocal-led evidence: 353/431 strict same/one-octave matches (81.90%); pitch-class alignment within two octaves 370/431 (85.85%). 10/11 phrases have strict retained evidence and all 11/11 have broader pitch-class alignment. This is internal evidence alignment, not ground-truth transcription accuracy.
- Duplicate older-source run [49260294854](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260294854) also succeeded on `0905ecb...`; artifact `16738366972` inspected: 836 notes (RH 580 / LH 256), 361/434 strict vocal matches (83.18%), 376/434 broad pitch-class matches (86.64%). This is a prior code revision and must not be confused with the latest artifact.

## Windows package gate
- Windows build run [49260294991](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260294991), on code commit `0905ecb...`, passed backend/resource checks and the specialist articulation/gate checks, and was still building the full Windows application at checkpoint time. Do not call the package complete until GUI/model-enabled smoke test and artifact uploads finish.
- The Windows workflow watches source/app paths; latest `4a43276...` is a test-only commit, so the source payload being built is the same as `0905ecb...`.
- Any lightweight update artifact is EXE-only and requires the existing `_internal` folder; it is not a standalone installer.

## Quality caveats and next steps
- Structural counts and model-evidence retention do not establish musical quality. The MIDI has not been auditioned in this environment; do not declare it musically accepted or final.
- Preserve exactly two piano parts, full source-led phrases, crisp repeated attacks, short lead gates, and subordinate LH accompaniment.
- Next musical investigation: phrase contour and octave consistency (especially around 76–83 s), left-hand chord/root support and dynamics, pedal logic (only two pedal-down events were found in the recent sidecar), and source tail/fade. Do not blindly clamp the LH or add notes to inflate retention.
- After the Windows workflow completes, update this checkpoint with its final status and artifact IDs. Keep PR #8 Draft/open; do not merge without human audition/approval.
