# Checkpoint — 2026-12-14: rapid re-attack preservation validation

## Scope
- Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`
- Branch: `feature/ai-remake-intelligence`
- PR #8 remains Draft/open/unmerged against `development`.
- This is AI Music Transcriber only. Naraka MIDI Master is untouched.
- Latest branch head: `c90cb1ffa732cf41568bdf316a59e5b5976bcb65`.
- Production-code change for attack-aware rhythm alignment is in `0e89506e631ffc8999b140cde1177fcc64e2b6ee`; the later head `c90cb1f` adds regression tests only. The Windows build run was built from `0e89506`, so its application source matches the production code at current head; do not describe it as a build from the exact test-only head.

## Changes under test
- Preserve genuine very-fast same-pitch re-attacks when source/model provenance supports distinct attacks.
- Do not snap separate same-pitch attacks onto the same rhythm-grid point.
- Regression tests added for the rapid re-attack cases.
- Python CI run [49286389712](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286389712) passed on Python 3.11; run [49286385143](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385143) passed on Python 3.10.
- Full-song three-model + Demucs run [49286385186](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385186) succeeded on exact branch head `c90cb1f`. Artifact: [16752765433](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385186/artifacts/16752765433).

## Full-song artifact inspected
- Source: Dữ thiên tề / 与天齐, 137.555 s; source SHA-256 `d8065c9b3c13a3cdf63655e98b9ac6033cd622dfabe17dcd5389e1bdd9baca22`.
- All three full-mix model families ran: YourMT3 1,796 events, Basic Pitch 1,273, TransKun 524; vocal/instrumental stem passes also contributed. 2,425 fused events; 2,198 retained after reduction before piano arrangement.
- Exported MIDI: 836 notes across exactly two event-bearing piano tracks: RH 572, LH 264. Tempo 123.0469 BPM. MIDI SHA-256 `8615c155c23cf9f16a8bd4d950b3d27e97c6ab9975e2d07e8150867e08b9a732`.
- RH median gate 0.219 s, p90 0.268 s, 3.1% <=80 ms; 18 same-pitch onset pairs within 120 ms; zero same-pitch overlapping gates >10 ms.
- LH median gate 0.430 s, p90 0.731 s, 1.5% <=80 ms; 7 same-pitch onset pairs within 120 ms; zero same-pitch overlapping gates >10 ms.
- No note longer than 2 s; 5 notes <=45 ms. Peak polyphony 5 overall. Two pedal-down events, each about 2.18 s.
- Vocal evidence: 355/430 strict same/one-octave matches (82.56%); 370/430 pitch-class alignments within two octaves (86.05%); all 11 detected vocal-evidence phrases contain retained evidence. This is internal model-evidence alignment, not ground-truth pitch accuracy or proof of musical quality.
- Coarse RMS activity coverage is 180/180 windows. This only shows broad source activity overlap with MIDI, not phrase/melody correctness.

## Interpretation / unresolved quality work
- Re-attack preservation increased the RH rapid-onset pair count to 18 (from 13 in a prior run); this is expected to preserve attacks but may also retain false retriggers. Zero same-pitch gate overlaps is a useful structural check, not proof every repeated note is musically correct.
- The 74–84 s region still needs source-level musical review. Exported RH has a dense repeated-pitch cluster (notably MIDI 71/73 and later 80); the selected evidence is mixed between vocal-led and instrumental-support sources. Do not automatically delete these notes or force a register clamp based only on sparse vocal evidence.
- Keep exactly two piano parts, crisp attacks, melody foregrounded, LH restrained, and MP3 as content authority.
- No human audition/ground-truth comparison has been completed in this validation. Do not call this MIDI musically accepted or release-ready.

## Windows package
- Windows build run [49286374447](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286374447) succeeded from production-code commit `0e89506`, which is the same app source as current head; current head's final commit adds tests only.
- Packaged GUI startup and single-instance smoke test passed; portable artifact `16753567798` (~2.88 GiB) and lightweight updater `16751569541` (~47.9 MiB) uploaded.
- Lightweight updater is EXE-only and requires the existing `_internal` directory; it is not standalone.

## Next actions
1. Compare the dense 74–84 s melodic region against the original MP3/vocal and instrumental stems, note provenance and phrase contour before any arrangement change.
2. Audit LH chord/root support and dynamics; do not increase LH density merely to fill space.
3. Inspect the final ~2.9 s source tail and decide whether it is fade/reverb/silence or omitted musical content before adding notes.
4. Keep PR #8 Draft/unmerged until listening/reference acceptance.