# Continuation checkpoint — 2026-12-14 (B3 register: full-song validation)

## Project boundaries
- Continue only GIA CAT LINH – AI MUSIC TRANSCRIBER.
- Branch: `feature/ai-remake-intelligence`; PR #8 remains open/draft against `development`. Do not merge without explicit instruction.
- Do not touch NARAKA MIDI MASTER.
- Minimum supported user hardware baseline: Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB DDR3, Windows 10.

## Code revision
- Register refinement: `8c32f5f816dc5765f73a33a8be077531514d46ed`; melody register lower boundary changed from MIDI 72 to 71. Source B3 at ~77.2s now becomes B4 (71), not B5 (83).
- Regression test: `5c95aa54eafdc3aba84c03a2facad5b5a34611ab`; verifies B3→B4 and C#4→C#5 without shifting already-high melody or support.
- Documentation checkpoint before this one: `c1f3650704793e7f0a82d468e6e39db2762480dd).

## Verified results
- Python CI [49245235351](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49245235351): Python 3.10 and 3.11 tests and lint passed on `5c95aa54eafdc3aba84c03a2facad5b5a34611ab`.
- Full-song three-model transcription [49245235318](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49245235318) succeeded; artifact `16731799158` (`GIA-CAT-LINH-Ensemble-AI-Sample`) inspected locally.
- Audio: 137.555 s, 123.05 BPM, all three model families ran (YourMT3, Basic Pitch, Transkun V2); vocal/instrumental stem evidence also contributed. Exported 832 note events across exactly two event-bearing piano tracks: RH 573, LH 259.
- B3 source evidence at 77.1997 s (MIDI 59) exports as B4/MIDI 71 at 77.1990 s. Adjacent C#4 evidence exports as C#5/MIDI 73. The register change is present in the actual MIDI, not only in a unit test.
- RH pitch range 61–90, median gate 0.222 s, p90 0.268 s; LH pitch range 36–64, median gate 0.430 s, p90 0.731 s. RH median velocity 78, LH 56. No exported notes >2 s; 4 notes <=45 ms. The source ends at 137.555 s; last exported note ends at 134.672 s, consistent with an audio tail/fade but should be auditioned.
- Vocal-evidence diagnostic: 355/426 (83.33%) strict same/one-octave matches; 370/426 (86.85%) pitch-class alignments within two octaves; 11/11 evidence phrases have at least one broad alignment. These are internal model-evidence alignment measures, not ground-truth transcription accuracy.
- MIDI was parsed directly. Rapid same-pitch onset pairs under 120 ms: RH 14, LH 5. The separate report field `same_pitch_retriggers_within_120ms` counts attacks close to the preceding note's release, so its higher values (RH 165/LH 52) are not the same metric.
- Windows build [49245217320](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49245217320): all three backend installs, specialist model/Transkun resource checks, articulation and gate checks, full Windows app build, packaged GUI startup/model-enabled smoke test, and lightweight update packaging passed. The lightweight update artifact `16731514133` (50,235,401 bytes) was downloaded and inspected; it contains an EXE replacement plus rollback-capable script and README, and requires the existing `_internal` folder. It is not a clean standalone installer.
- At checkpoint time, uploading the portable application artifact was still in progress; do not call the Windows workflow fully complete until that upload and job conclude.

## Quality caveats and next steps
1. Do not call the MIDI musically accepted or final until the user auditions it; no genuine listening was performed in this environment.
2. Inspect the uploaded portable artifact when the workflow finishes; record its exact artifact ID/size and verify final workflow conclusion.
3. Next musical audit: phrase contour and note choices in the 76–83 s phrase, rapid repeated attacks, intro/outro continuity, and LH harmonic support. Do not increase density blindly or add tracks.
4. Keep the two-part arrangement (RH melody, LH bass/accompaniment), crisp attacks, subordinate LH, and MP3 as source-content authority. Reference MIDI remains optional pianist-playability guidance.
5. PR #8 remains draft/open; do not merge. Do not touch NARAKA MIDI MASTER.
