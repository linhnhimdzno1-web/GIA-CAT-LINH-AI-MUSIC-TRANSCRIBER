# Checkpoint — 2026-12-14: validation closure

## Verified state
- Branch: `feature/ai-remake-intelligence`
- Current branch head before this documentation update: `8c5ec8c19e197ce3a515bac9c6dba428c4925eb8`
- Python CI on that exact head: [49278706980](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49278706980), both Python 3.10 and 3.11 test/lint jobs succeeded.
- Full-song ensemble run: [49275876251](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251), artifact `16746366781`. 137.555 s MP3, all three model families, 123.05 BPM, 841 notes on exactly two piano tracks (RH 573 / LH 268). Structural measurements and caveats are in the preceding full-song checkpoint.
- Windows package: [49275843679](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679), all build and smoke-test steps passed. Portable artifact `16748412771` (3,087,882,526 bytes); lightweight update `16746502684` (50,236,684 bytes).
- The Windows build source code is `9447956dbe305259049664e54d27ae769b1aff1f`; later commits through the current head are documentation only.

## Package distinction
- Portable archive is the full Windows application folder and includes the bundled runtime/models.
- Lightweight update is an in-place executable replacement. It needs the existing `_internal` folder; it is not standalone.
- Build/GUI smoke tests establish that the package starts in CI. They do not establish the user's local GPU speed or musical quality.

## Outstanding musical work
- Do not mark the generated MIDI as musically accepted without a human audition.
- Review 74–84 s from the source and all model provenance before changing the RH line; vocal-only evidence is sparse there.
- Inspect the final ~2.25 s source tail before extending notes; note-end gap may be fade/reverb/silence.
- Evaluate LH chord/root support and dynamics without increasing density or masking melody.
- Keep exactly two piano tracks, crisp distinct re-attacks, source-led content, restrained LH.
- PR #8 remains Draft/open/unmerged against `development`; do not merge unless explicitly requested.
- Naraka MIDI Master remains a separate untouched project.
