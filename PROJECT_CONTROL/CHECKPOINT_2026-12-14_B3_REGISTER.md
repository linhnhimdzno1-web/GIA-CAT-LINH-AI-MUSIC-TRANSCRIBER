# Continuation checkpoint — 2026-12-14 (B3 vocal register refinement)

## Project boundaries
- Continue only GIA CAT LINH – AI MUSIC TRANSCRIBER.
- Branch: `feature/ai-remake-intelligence`; PR #8 remains open/draft against `development`. Do not merge without explicit instruction.
- Do not touch NARAKA MIDI MASTER.
- User's minimum hardware baseline: Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB DDR3, Windows 10.

## New commits
- `8c32f5f816dc5765f73a33a8be077531514d46ed`: melody register lower boundary changed from MIDI 72 (C5) to 71 (B4). This addresses a concrete observed phrase at ~77.2s: source vocal evidence B3 (MIDI 59) had been lifted to B5 (MIDI 83); with lower boundary 71 it is lifted to B4 (MIDI 71), one octave only. No timing, duration, pitch class or velocity changes.
- `5c95aa54eafdc3aba84c03a2facad5b5a34611ab`: regression test expanded to verify B3→B4 and C#4→C#5, while preserving support notes and already-high melody.

## Verified so far on this revision
- Python CI run [49245235351](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49245235351): Python 3.10 and 3.11 test and lint jobs passed on `5c95aa54eafdc3aba84c03a2facad5b5a34611ab`.
- Full-song three-model test [49245235318](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49245235318): model backend installation and unit tests passed; full MP3 transcription was still running at last check. Await artifact and inspect actual exported MIDI before accepting register change.
- Windows build [49245217320](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49245217320): all three backend installations, specialist package/Transkun resource checks, source-aware articulation checks and crisp note-gate checks passed; full Windows app build was still running at last check. Await packaged GUI/model smoke test and artifacts.

## Prior independently validated baseline (before B3 refinement)
- Full-song run [49143365413](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49143365413) succeeded. MIDI artifact `16689008170` was inspected locally: 137.555 s source, 556.27 s inference, 123.05 BPM, 835 exported events across exactly two event-bearing piano tracks (RH 581, LH 254). No exported note shorter than 20 ms; no note longer than 2 s.
- Vocal sidecar alignment to the system's own separated-vocal evidence: 328/440 strict same/one-octave matches (74.55%), 380/440 pitch-class alignments within two octaves (86.36%), 10/10 phrases broadly aligned. This is not ground-truth transcription accuracy.
- Previous Windows build [49143355626](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49143355626) passed package and GUI/model-enabled smoke tests. Portable app artifact `16688639092` (~3.09 GB); lightweight update artifact `16689596564` (~50.2 MB). These artifacts predate the B3 refinement.

## Next actions
1. Poll runs 49245235318 and 49245217320. Download and inspect only artifacts from the current revision.
2. Confirm the ~77.2s B3 phrase exports at B4, not B5, and verify adjacent melodic contour is not damaged.
3. Re-check exactly two piano parts, short-note distribution, rapid reattacks, LH range, phrase coverage and intro/outro preservation.
4. Do not infer sound quality from alignment/coverage metrics. No genuine listening has yet been performed here; don't label MIDI musically accepted or final until user auditions it.
5. Continue musical refinement only after the current validation cycle is complete; avoid commits during active same-branch workflows if they cancel/restart jobs.
