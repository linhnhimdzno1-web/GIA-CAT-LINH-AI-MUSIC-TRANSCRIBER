# CURRENT DEVELOPMENT STATUS — 2026-12-11

- Active branch: `feature/ai-remake-intelligence`; current source head before this status update: `745095b08beedd73645f9e35811bf9491a01e20e`.
- PR [#8](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/pull/8) remains unmerged against `development`. NARAKA MIDI MASTER is a separate project and remains untouched.
- **Adaptive fast-note grouping:** melody and bass path grouping now contracts in dense passages while preserving a 45 ms floor (see current source; tests cover fast sequential notes and chordal onset spread). The first implementation run on commit `851ac607f72bcc5ee17d24e2bbaa3ae92329068c` passed the full unit suite and the real three-model audio workflow [48786318638](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48786318638). It generated a two-track, 1,018-note MIDI and a valid diagnostics sidecar; all three models ran on the full mix.
- **Python CI on current source head passed:** [run 48787861619](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48787861619); Python 3.10 and 3.11 both passed tests and Ruff.
- **Reference comparison found major musical gaps:** the user's local reference MIDI has 445 right-hand notes and 448 left-hand notes; the adaptive candidate has 711 right-hand and 307 left-hand notes. Reference median pitches are 78 (RH) and 54 (LH), versus 66 and 42 in the candidate. Reference median note durations are about 0.269 s (RH) and 0.245 s (LH), versus 0.124 s and 0.109 s. Median velocities are 78/58 in the reference versus 97/98 in the candidate. These are style/arrangement diagnostics, not proof of note-level accuracy. Do not label the candidate a quality breakthrough.
- **Latest real-audio validation:** [run 48787861577](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48787861577) is still running on the lint-clean source head. **Latest Windows Ensemble build:** [run 48787861624](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48787861624) is still building; model-resource verification passed, but packaged GUI smoke test and artifact upload are pending. Do not distribute until the build and smoke test pass.
- **Next quality pass:** use the reference findings to reduce false RH events, improve LH harmonic support within the existing two-track layout, correct octave/register balance conservatively, shape separate RH/LH dynamics, and infer note gates from rhythmic context without turning everything into staccato or legato. Validate on the real MP3 and compare to the local reference before claiming improvement.
- The reference MIDI is user-provided and remains outside the public repository. The hardware baseline remains Intel Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB RAM; inference performance on this machine is not yet verified.
- No release-ready or professional-accuracy claim is made from CI or packaging alone.

---

Historical status snapshots are retained below for traceability.


## Latest unvalidated change — 2026-12-11

- Added adaptive onset grouping to melody and bass path selection. The grouping window now contracts in fast passages based on local inter-onset spacing, instead of merging every event within a fixed 85–110 ms window. The intent is to preserve fast sequential melody/bass notes while still grouping small chordal onset spreads.
- Regression coverage added for fast sequential notes and simultaneous chord tones.
- Source commit: `8ab96d9eb6451daacbb9343225228e83d31ac151`; test commit: `851ac607f72bcc5ee17d24e2bbaa3ae92329068c`.
- Validation is pending: Python CI [48786323177](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48786323177), real three-model MP3 test [48786318638](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48786318638), Windows Ensemble build [48786311571](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48786311571). Do not claim quality improvement until the real-audio result is inspected and listened to.
