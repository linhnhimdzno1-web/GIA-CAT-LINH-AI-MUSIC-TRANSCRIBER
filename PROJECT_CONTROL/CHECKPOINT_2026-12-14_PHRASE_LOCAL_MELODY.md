# Checkpoint — 2026-12-14: phrase-local melodic path and diagnostic report clarity

## Repository state
- Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`
- Active branch: `feature/ai-remake-intelligence`; PR #8 remains Draft/open/unmerged against `development`.
- NARAKA MIDI MASTER is separate and was not touched.

## Phrase-local melodic path
- Code: `e8c9fc155d9665386bc282a92963d064bf853453` and `5364e4168e924e123d5e6a037867b9c05d6f844d`.
- Tests: `8748cbcfc57ff32a3c4555a5cf91b082da06f758` and `9dd86f854ff2059f1f86f370161fa2f61ebcb85b`.
- `select_melodic_line` now accepts a positive `phrase_gap` (default 1.25 s) and optimizes each phrase independently after a true silent gap. This prevents transition smoothness from carrying an inappropriate register preference across unrelated phrases.
- A note that is still sustaining bridges intervening onset groups, even when an earlier long note spans several subsequent attacks. No blind octave clamping or candidate deletion is involved.
- Python CI on `9dd86f8` passed Python 3.10/3.11 [run 49263989444](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49263989444).

## Full-song artifact inspection
- Full three-model run [49263980046](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49263980046) succeeded; artifact `16740790878` was downloaded and its MIDI/JSON sidecars inspected.
- Source duration 137.555 s; tempo 123.05 BPM; inference time 419.43 s; all three primary models and vocal/instrumental stem evidence contributed. No reference MIDI was used.
- Output: 836 exported notes across exactly two piano tracks (RH 573 / LH 263). RH pitch range 61–90, median gate 0.222 s, p90 0.268 s; LH range 36–64, median gate 0.430 s, p90 0.731 s. Same-pitch overlaps >10 ms: zero in both tracks. No exported note >2 s; 3 notes <=45 ms.
- Vocal evidence: 431 events. These are internal model-evidence alignments, not ground-truth accuracy. RMS activity coverage is coarse and is not proof of melody accuracy.
- Around 74–84 s, the exported RH contains many repeated/neighboring pitches (notably MIDI 73, 71 and 80) while vocal-led evidence in the sidecar is sparse. Do not make a blind correction from the vocal stem alone; inspect full-mix and all model provenance and compare the actual source phrase.
- MIDI ends around 134.67 s while source duration is 137.555 s. Inspect the source tail/fade before deciding whether missing events exist.
- The artifact has not been auditioned by the user or accepted as a final musical result.

## Windows build
- Windows workflow [49263962710](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49263962710) passed all three backend/resource checks, full Windows application build, packaged GUI/model-enabled smoke test, lightweight updater package and both artifact uploads.
- Portable application artifact `16741133753` is about 3.09 GB.
- Lightweight update artifact `16741940316` is about 50.2 MB; it replaces the EXE only and requires the existing `_internal` runtime/model folder. It is not a standalone install.
- The Windows build source SHA `5364e41` includes the phrase-local implementation; subsequent `9dd86f8` is test-only relative to that source.

## Diagnostic clarity fix — fresh validation pending
- Inspection found that the warning `Vai trò piano: ...` described role counts immediately after `assign_piano_roles`, before ensemble core-voice/support filtering. The analysis sidecar's `piano_role_counts` describes selected arrangement evidence after filtering. Both counts are legitimate but represent different pipeline stages; the warning omitted that distinction.
- Clarified the warning as `Phân vai nguồn trước khi lọc phần đệm` in code commit `9447956dbe305259049664e54d27ae769b1aff1f` and added a regression assertion in `cd3af24a2c920b3b2f40460b0327113c0ce40629`.
- Latest head at checkpoint creation: `cd3af24a2c920b3b2f40460b0327113c0ce40629`.
- Fresh workflows are running: Python CI [49275884930](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275884930), real-audio Ensemble [49275876251](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251), Windows build [49275843679](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679). These are not yet accepted as passing.
- Keep exactly two piano parts, preserve the MP3's full content, concise attacks, and subordinate LH. Do not merge PR #8 or declare musical acceptance without the fresh validation and human audition.
