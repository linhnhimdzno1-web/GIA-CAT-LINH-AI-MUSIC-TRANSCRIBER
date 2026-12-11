# CURRENT DEVELOPMENT STATUS — 2026-12-11

- Active branch: `feature/ai-remake-intelligence`; current source head: `afce912bd37e702e5bbcc8d586783a87c61a1c6f` (two-hand routing lint fix).
- PR [#8](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/pull/8) remains Draft and unmerged against `development`. NARAKA MIDI MASTER is a separate project and remains untouched.
- **Anchor-aware two-hand routing:** supporting harmony/inner notes are assigned relative to nearby melody/bass anchors and soft ergonomic register costs; explicit melody/bass roles remain authoritative. Routing changes hand ownership only; it does not rewrite pitch, onset, offset, velocity or remove evidence.
- **Python CI on exact source head passed:** [run 48768163712](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48768163712). Python 3.10 and 3.11 jobs both completed successfully; tests and Ruff lint passed in both jobs.
- **Windows Ensemble build on exact source head:** [run 48768163709](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48768163709) is still running. At the latest check, the job was installing all three AI backends; model-resource verification, PyInstaller build, packaged GUI smoke test, lightweight patch packaging and artifact uploads had not yet completed. Do not distribute an artifact from this run until all required steps pass.
- **Musical-quality boundary:** two-hand unit tests validate routing invariants only. They do not prove better transcription quality. The old comparison remains a single-YourMT3 output versus a separately arranged pianist reference, not an apples-to-apples ensemble evaluation.
- **Next quality gate:** after Windows packaging, run the current strict three-model pipeline on the Dữ thiên tề test track, inspect each model's contribution and fused note distribution, then listen for melody/bass balance, false positives, timing drift and crisp-but-natural articulation. The user's earlier feedback remains the target: prioritize tracks/hands 1 and 2; avoid dense extra voices and overlong note gates; preserve the source intro and ending rather than inventing a climax.
- **Hardware target:** Intel Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB RAM. Model inference on this baseline remains unverified.
- No release-ready or professional-accuracy claim is made from CI or packaging alone.

---

Historical status snapshots are retained below for traceability.


## Latest unvalidated change — 2026-12-11

- Added adaptive onset grouping to melody and bass path selection. The grouping window now contracts in fast passages based on local inter-onset spacing, instead of merging every event within a fixed 85–110 ms window. The intent is to preserve fast sequential melody/bass notes while still grouping small chordal onset spreads.
- Regression coverage added for fast sequential notes and simultaneous chord tones.
- Source commit: `8ab96d9eb6451daacbb9343225228e83d31ac151`; test commit: `851ac607f72bcc5ee17d24e2bbaa3ae92329068c`.
- Validation is pending: Python CI [48786323177](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48786323177), real three-model MP3 test [48786318638](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48786318638), Windows Ensemble build [48786311571](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48786311571). Do not claim quality improvement until the real-audio result is inspected and listened to.
