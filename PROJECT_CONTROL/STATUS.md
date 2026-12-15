## Continuation handoff — 2026-12-14 (bass re-attack evidence audit)

- Downloaded and inspected the source-faithful full-song artifact from run [49318074424](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49318074424), artifact `16774100326`. It contains the MIDI and the full 3.4 MB note-evidence ledger.
- Baseline output: 711 MIDI notes across two hands (574 RH, 137 LH); 754 selected source-evidence events. This is a diagnostic comparison, not a transcription-accuracy score.
- The ledger-to-MIDI audit found repeated bass events that had corroboration from two independent primary model families (for example YourMT3 + Transkun) but were coalesced when the mixed-audio transient detector did not find a strong enough attack. Some selected same-pitch bass events were absorbed into a longer exported gate. This conflicts with the project's crisp/re-articulated accompaniment goal.
- Code change: `src/gcl_transcriber/pianist.py` now preserves a bass re-attack when at least two independent primary model families agree and the onset spacing is at least 100 ms. Melody keeps its existing 55 ms rule. Basic Pitch stem views remain one model family and cannot inflate independent votes.
- Regression tests: one positive test for corroborated bass re-attack without a clean transient; one negative test proving Basic Pitch full/stem views do not count as independent models. Existing no-provenance false-fragment test still expects coalescing.
- Commits: code `c217ddac2b3a9592878cbed50a6283918952172c`; tests `6acdb4eb94ee93f8dcf775c92862a3a4683ca1b7`.
- Validation in progress: Python CI run [49322721028](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322721028); full three-model audio run [49322655134](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322655134); Windows Ensemble build [49322655025](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322655025). Do not claim these passed until their final conclusions and artifacts are checked.
- Separate audit finding: current vocal-retention diagnostic reports 361/438 matched events (82.42%), but only 19 same-register matches; 340 are one-octave shifts and 17 are two-octave pitch-class alignments. This is not ground-truth accuracy. Audit the octave-fitting policy against the source/reference before changing it.
- PR #8 remains Draft/open/unmerged against `development`. Do not call the new MIDI final before inspecting its new artifact and obtaining a human listening check. NARAKA MIDI MASTER remains untouched.

---

## Continuation handoff — 2026-12-14 (source-faithful default update)

- Latest application behavior change: Studio now calls the ensemble with `use_chords=False`. Music-theory chord/key analysis still runs and remains available in the report; the default MIDI no longer synthesizes chroma-only chord hypotheses into a regular left-hand arpeggio. The API keeps `use_chords=True` available for an explicit experimental arrangement.
- The full-song sample benchmark was aligned to the same source-faithful default. The previous artifact [16746366781](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251/artifacts/16746366781) had 754 selected source-evidence events versus 841 exported notes and explicitly warned that inferred chord accompaniment was enabled. This is a structural comparison, not a ground-truth accuracy score.
- In the 74–84 s passage, repeated lead attacks carry independent model-family/stem corroboration in the ledger; no repeated-note threshold was changed. Do not delete those attacks without audio evidence.
- Code commits: Studio default `802b2df97f25ded9190fc25eeebc362f47a53699`; regression test `f83001a9c5707d6d2ad5f63cb8518f6dfd1dd3a6`; benchmark default `4c453f13876c745f86c19443b33f6aec8dd499e3`.
- Final-head PR CI [49318087796](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49318087796) passed Python 3.10, Python 3.11 and Ruff. Full-song source-faithful run [49318074424](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49318074424) and Windows Ensemble build [49318055078](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49318055078) were still running at this handoff.
- PR #8 remains Draft/open/unmerged against `development`. Do not merge or call the MIDI musically final before the new artifact is inspected and a human listens. NARAKA MIDI MASTER remains untouched.

---

## Continuation handoff — 2026-12-14 (source-audit phase)

- Latest quality roadmap superseding older Dec 14 counts/artifact references: [docs/MUSICAL_QUALITY_AUDIT_AND_BREAKTHROUGH_ROADMAP.md](../docs/MUSICAL_QUALITY_AUDIT_AND_BREAKTHROUGH_ROADMAP.md), documentation commit `72db649c4495a8022ae49b7706cdfe34d64c9339`.
- Reconciled latest verified checkpoint: documentation head recorded as `8c5ec8c19e197ce3a515bac9c6dba428c4925eb8`; app-code payload `9447956dbe305259049664e54d27ae769b1aff1f`; Python CI [49278706980](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49278706980) green on Python 3.10/3.11 + Ruff.
- Latest inspected full-song artifact [16746366781](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251/artifacts/16746366781): 841 notes, RH 573 / LH 268, exactly two piano tracks, 123.05 BPM. Model-ledger alignment and RMS activity are diagnostics only, not ground truth.
- Verified portable Windows app [16748412771](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679/artifacts/16748412771), ~2.88 GiB. EXE-only updater [16746502684](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679/artifacts/16746502684) requires existing `_internal`; do not call it a standalone installer.
- Next task is evidence-first audit of RH 74–84 s, LH root/chord support and final 2.25 s source tail. Do not adjust thresholds or add/remove notes before tracing model/stem provenance and listening/source evidence.
- No human audition has accepted the MIDI. Keep PR #8 Draft/open/unmerged; NARAKA MIDI MASTER untouched.

---

## Latest verification closure — 2026-12-14 (Python CI + Windows package)

- Branch head: `8c5ec8c19e197ce3a515bac9c6dba428c4925eb8`. Python CI on this exact head completed successfully: [run 49278706980](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49278706980); Python 3.10 and 3.11 test/lint jobs passed.
- Windows package workflow [run 49275843679](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679) completed successfully on application-code commit `9447956dbe305259049664e54d27ae769b1aff1f`. All three AI backend/resource checks, source-aware articulation checks, full Windows build, packaged GUI/model-enabled smoke test, lightweight updater packaging and both artifact uploads passed.
- Current artifacts: portable Windows app `16748412771` (3,087,882,526 bytes; ~2.88 GiB) and lightweight update `16746502684` (50,236,684 bytes; ~47.9 MiB). The portable package is the full folder archive. The lightweight update is an EXE-only in-place patch; it requires the existing `_internal` runtime/model folder and is not a clean standalone install.
- The Windows build used the same application code as the latest full-song artifact; commits after `9447956` only update project documentation. Python CI is green on the current docs head.
- PR #8 remains Draft/open/unmerged against `development`. Do not merge automatically. Musical acceptance remains pending a human audition; successful CI and packaged GUI startup prove test/build integrity, not that the MIDI sounds professional.
- Next quality task: inspect evidence provenance and phrase contour in the 74–84 s passage, then source tail/fade and left-hand harmonic support. Do not alter note selection without evidence; retain exactly two piano tracks, crisp attacks, and a subordinate LH.

---

## Latest full-song revalidation — 2026-12-14

- Diagnostic wording/test commit `9447956dbe305259049664e54d27ae769b1aff1f` / `cd3af24a2c920b3b2f40460b0327113c0ce40629` was revalidated by Python CI on current documentation head `37cd3e4e98154dd5b1e6ae4f9bfe1a053b635d8f`: [run 49276023399](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49276023399), Python 3.10 and 3.11 both passed.
- Full-song three-model run [49275876251](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251) succeeded on source/test head `cd3af24`; artifact `16746366781` was downloaded and inspected. 137.555 s source; 527.47 s inference; 123.05 BPM; 2382 fused events; exactly 2 piano tracks and 841 exported notes (RH 573 / LH 268). RH median gate 0.222 s, p90 0.268 s, peak polyphony 3; LH median gate 0.430 s, p90 0.731 s, peak polyphony 4. Both tracks have zero same-pitch gate overlaps >10 ms; no note >2 s; 3 notes <=45 ms.
- The phrase-local output's vocal evidence ledger records 423 events, 354 strict same/one-octave matches (83.69%), 369 broad pitch-class alignments (87.23%), and all 14 evidence phrases have at least one retained event. These are internal model-evidence retention/alignment diagnostics, not ground-truth transcription accuracy. Source activity coverage 180/180 is only a coarse RMS activity check.
- Compared with the previous inspected sample, the current output has 841 events (up from 836); it remains exactly two tracks. In the 74–84 s review passage, RH output includes repeated pitches around MIDI 71/73 and later 80, while vocal evidence remains sparse but now spans several source pitches (MIDI 59, 64, 61, 63, 56, 66, 68). Some source vocal anchors are mapped up one octave (e.g. MIDI 59→71; 61→73; 56→68), consistent with the selected RH register. This does not establish that every intervening RH event is correct; avoid changing the line from vocal evidence alone.
- MIDI ends at 135.305 s, leaving about 2.25 s of the 137.555 s source unrepresented by note ends. Inspect whether this is fade/reverb/silence before adding notes. Pedal remains sparse: 2 down events, each about 2.18 s.
- Windows workflow [49275843679](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679) is still building the full packaged application as of this status update. Do not call the latest Windows build green until it completes. Prior successful Windows package from the preceding source state remains documented above.
- Do not mark this MIDI musically accepted without a human audition. Next quality pass: inspect full-mix evidence and note provenance around 74–84 s; check source fade/tail; evaluate whether LH notes support harmonic roots rather than merely filling RMS-active windows. Keep two hands only and preserve crisp attacks.

---

## Current validation update — 2026-12-14 (phrase-local melody path + diagnostic clarity)

- Added phrase-local melodic path selection in `src/gcl_transcriber/pianist.py`: a genuine silent gap longer than the configurable `phrase_gap` starts a new melodic path, so Viterbi-style transition smoothness cannot pull one phrase toward the previous phrase's register. Sustained notes still bridge intervening onset groups; no octave clamp or candidate deletion was introduced. Code commits: `e8c9fc155d9665386bc282a92963d064bf853453`, `5364e4168e924e123d5e6a037867b9c05d6f844d`; regression tests: `8748cbcfc57ff32a3c4555a5cf91b082da06f758`, `9dd86f854ff2059f1f86f370161fa2f61ebcb85b`.
- On source/test head `9dd86f8`, Python CI [49263989444](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49263989444) passed Python 3.10 and 3.11; full-song three-model test [49263980046](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49263980046) passed; Windows build [49263962710](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49263962710) passed the complete build, packaged GUI/model-enabled smoke test, updater packaging and both artifact uploads. This Windows source payload is commit `5364e41`, which contains the current application code; later commit `9dd86f8` adds tests only.
- Inspected the full-song sample artifact `16740790878`: 137.555 s source, 123.05 BPM, 2 piano tracks, 836 exported notes (573 RH / 263 LH), 2437 fused model events. RH median gate 0.222 s / p90 0.268 s; LH median 0.430 s / p90 0.731 s. No same-pitch gate overlaps >10 ms, no notes >2 s, 3 notes <=45 ms. Vocal evidence ledger has 431 events; these are model-derived diagnostics, not ground truth. The MIDI has not been human-auditioned and is not accepted as final.
- Artifact sidecar confirms the phrase-local change's output still preserves two hands, but the 76–83 s melody sequence remains a review area: the output contains many repeated/neighboring pitches while vocal-led source evidence is sparse in that span. Do not alter it using vocal evidence alone; compare all model provenance and the source phrase before tuning.
- Found a report-label ambiguity: the human-readable piano-role warning showed the role counts before the ensemble's core-voice/support filtering, while `piano_role_counts` in the analysis sidecar showed selected arrangement evidence. Corrected the warning to say `Phân vai nguồn trước khi lọc phần đệm`; code commit `9447956dbe305259049664e54d27ae769b1aff1f`, regression assertion commit `cd3af24a2c920b3b2f40460b0327113c0ce40629`.
- Fresh validation for the report clarification/current branch head `cd3af24` is running: Python CI [49275884930](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275884930), real-audio ensemble [49275876251](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275876251), and Windows build [49275843679](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49275843679). Do not mark these latest changes green until all finish.
- Windows artifacts from the successful preceding build: portable app `16741133753` (~3.09 GB) and lightweight update `16741940316` (~50.2 MB). The lightweight update is an EXE-only in-place patch requiring the existing `_internal` runtime/model folder; it is not standalone.
- PR #8 remains Draft/open/unmerged against `development`. NARAKA MIDI MASTER remains untouched. Next quality work: compare the fresh phrase-local sample around 76–83 s, inspect phrase transitions and LH root/chord support, and inspect the 2.9 s source tail gap before changing note generation. Preserve exactly two piano tracks, crisp re-attacks, and subordinate LH.

---

## Current validation update — 2026-12-14 (nested overlap regression and fresh full-song run)

- Fixed nested same-pitch overlap diagnostics in `0905ecb8f39da4c813319d5585d32b953ede4170`: the active-end min-heap now counts all overlapping prior gates, not only adjacent notes. Added nested-overlap regression in `4a43276d92f4e3f501a1ed58f3588b4d8ca2d7a7`.
- Python CI run [49260323890](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260323890) passed Python 3.10 and 3.11 on the latest test commit.
- Latest full-song Ensemble run [49260310284](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260310284) succeeded; artifact `16736774706` inspected locally. Source 137.555 s, tempo 123.05 BPM, three primary models + Demucs vocal/instrumental evidence, no reference MIDI. Export: 831 notes, exactly two tracks (RH 572 / LH 259); RH median gate 0.222 s / p90 0.268 s, LH median 0.430 s / p90 0.731 s; peak polyphony 4 per hand; zero same-pitch overlaps >10 ms. Last MIDI event ends at 134.672 s.
- Vocal-led evidence: 353/431 strict same/one-octave matches (81.90%); 370/431 pitch-class alignments within two octaves (85.85%). 10/11 phrases have strict retained evidence; all 11/11 have broad pitch-class alignment. These are model-evidence diagnostics, not ground-truth accuracy.
- Duplicate older-code run [49260294854](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260294854), artifact `16738366972`, also succeeded but is from prior code `0905ecb...`; do not confuse it with the latest artifact.
- Windows build [49260294991](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49260294991) passed AI backend/resource and articulation/gate checks, and was still building the full application at the time of this update. Await packaged GUI smoke test and uploads before marking Windows delivery green.
- Detailed checkpoint: `PROJECT_CONTROL/CHECKPOINT_2026-12-14_NESTED_OVERLAP_ENSEMBLE.md`.
- Musical quality remains unaccepted pending human audition. Next: inspect phrase contour/octave around 76–83 s, LH chord/root support and dynamics, sparse pedal behavior, and source tail/fade. Preserve exactly two piano parts, crisp repeated attacks, source-led phrases, and subordinate LH. PR #8 remains Draft/open/unmerged; NARAKA MIDI MASTER remains untouched.

---

## Continuation checkpoint — 2026-12-12 (vocal-support prioritization and crisp bass gates)

- Real-audio artifact from run [48959765370](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48959765370), artifact `16611126749`, was inspected locally. It produced 797 MIDI note events on exactly two piano tracks: RH 541 / LH 256. RH median gate 0.224 s; LH median 0.430 s. This is a structural result only, not a listening-quality score.
- The artifact's diagnostic found 434 fused vocal-led events; strict one-to-one retention 304/434 (70.05%), pitch-class alignment allowing up to two octaves 351/434 (80.88%), with 10/11 evidence phrases covered by that broader diagnostic. This is not ground-truth transcription accuracy.
- The selected evidence ledger contains 743 events. Inspection showed some high-confidence vocal-led support candidates could lose the single sparse support slot to stronger non-vocal inner-voice detections. A small evidence-backed change now prioritizes vocal-provenance support candidates *within the existing one-note support budget*, without relaxing independent-model or confidence/salience gates. This keeps density bounded and does not add a third track.
- The same MIDI audit found 8 left-hand source notes longer than 1.0 s (3 longer than 1.5 s), while the RH was already compact. In crisp mode, explicit bass anchors now have a two-beat maximum gate to avoid long model sustains. Melody gates are unchanged.
- Code and regression tests committed together as `a6014334c0275c564cdb360e580155c9cd8ffb3c`: test that corroborated vocal evidence wins the sparse support slot and test that a long bass gate is capped.
- The prior real-audio run on `6f32ffab...` and Windows build on `e6a557e...` were still in progress when this checkpoint was written. The new code commit triggers fresh validation; no MIDI or desktop package should be accepted until those checks complete.
- Next review: compare new artifact's vocal phrase coverage, RH/LH note counts, bass duration tail, two-track integrity and polyphony. Do not chase retention by indiscriminately adding notes.
- PR #8 remains draft/open against `development`; do not merge before audio validation and Windows GUI smoke test. NARAKA MIDI MASTER remains untouched.

---

## Continuation checkpoint — 2026-12-12 (register-aware vocal audit and full articulation regression)

- New full-path regression test: `4c907ad07cdc6fd6d3d98cfae218684f976584f5` verifies three source-supported same-pitch vocal attacks survive `refine_note_articulation(mode="crisp")`, including separate note-offs before the next onset.
- Audit correction: the prior strict vocal-retention metric accepts same pitch or +/-12 semitones, while the Ensemble arrangement intentionally fits low vocal anchors into the right-hand register and can move a note by 24 semitones. The earlier two "uncovered" phrases at 77.2 s and 80.967 s were therefore false gaps under that strict metric.
- Added a separate one-to-one pitch-class alignment diagnostic allowing up to +/-24 semitones, while preserving the original strict metric unchanged. Commits: `47553b57418c6769d868c0be1fa0313441f21a51`, `e6a557e0ef2f34a5f61b018c4e19a5cdc4710dee`, `6f32ffab0dd31b66adce6aa8e7f1628bd97532fc`.
- Re-analysis of artifact [16609365784](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48955838653): strict matches remain 300/429 = 69.93%; allowing up to two octaves gives 352/429 = 82.05%, comprising 9 same-register, 286 one-octave and 57 two-octave matches. All 13/13 vocal-evidence phrases have at least one pitch-class-aligned output event under this broader diagnostic. This remains model-evidence alignment, not ground-truth pitch accuracy or proof every syllable is correct.
- Latest Python CI on commit `6f32ffab...`: both Python 3.10 and 3.11 test and Ruff jobs passed [run 48959777405](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48959777405).
- Fresh real-audio run [48959773581](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48959773581) is running the full three-model MP3 test with the revised diagnostic. Fresh Windows build [48959765309](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48959765309) is rebuilding all three model backends and the desktop app with the revised report.
- Do not increase note density merely to raise a retention percentage. Next algorithm work should examine the remaining 77 events not pitch-class-aligned within two octaves and distinguish pre-arrangement selection/filtering from true exported-note omissions. Preserve the two-track arrangement, concise attacks and subdued LH accompaniment.
- PR #8 remains draft/open against `development`; do not merge before the new audio artifact and Windows smoke test complete. NARAKA MIDI MASTER remains untouched.

---

## Continuation checkpoint — 2026-12-12 (preserve vocal re-articulations; measured real-audio result)

- Latest code change: `c766cf26117820802a897b9d9b433b046df69e8a` prevents vocal-evidence melody events from being merged by the same-pitch coalescer when the mixed-audio transient detector misses a clear re-attack. Regression test added in `cc211b11fbf76f7af3caea5d8530936e3a95828c`; checkpoint updated in `8b7f4218cb7b27d4e36fa46e785c404ddda11838`.
- Fresh three-model real-audio run [48955838653](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48955838653) succeeded and produced artifact [16609365784](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48955838653). Inspected the actual MIDI and sidecar: 817 exported notes, exactly 2 tracks (541 RH / 276 LH); RH median gate 0.224 s (p90 0.270 s), LH median gate 0.430 s (p90 0.731 s); peak polyphony 3 RH / 4 LH; no notes longer than 2 s. RH/LH dynamics remain separated (median velocities 78 / 56).
- Vocal evidence retention: 300/429 = 69.93%, across 11/13 evidence phrases. Prior inspected build had 238/436 = 54.59%, across 11/12 evidence phrases. This is an internal one-to-one match from the ensemble's own vocal_lead evidence to exported melody, NOT ground-truth vocal transcription accuracy. Two short evidence phrases at 77.2–77.346 s and 80.967–81.557 s had no retained matches. There are 129 unmatched vocal-evidence events; investigate phrase-level and note-level causes rather than blindly increasing note density.
- All three models ran on the full mix, plus vocal/instrumental stems. Coarse RMS source-activity coverage is 180/180 windows; it is explicitly not proof of melody accuracy.
- Windows build [48955835167](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48955835167) succeeded: all three AI backends and Transkun resources verified, packaged GUI startup and single-instance smoke test passed, portable folder artifact [16610130417] uploaded (3.09 GB), and lightweight update artifact [16609875394] uploaded (about 48 MiB). The portable artifact download endpoint failed in the current tool session due its size; lightweight patch was downloaded and inspected. It contains only the new EXE plus a rollback-capable updater; it must be applied beside the existing `_internal` folder and does not replace AI runtimes/models. Do not present it as a clean full install.
- Python CI 3.10 passed. The original Python 3.11 job was cancelled; its targeted rerun is currently running as job [150584205204](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48955840631). Do not mark full CI green until it completes.
- Quality caveat: MIDI diagnostics show only 3 notes at or below 45 ms and no >2 s notes, but metrics do not establish musicality. The artifact has not been listened to in this environment. Do not call it a final musical release or send an intermediate MIDI as accepted.
- Next work: finish Python 3.11 CI; investigate the two evidence-empty phrases and 129 unmatched vocal events; verify that source-supported repeated attacks survive the complete arrangement/articulation/export path; compare the next real-audio artifact without increasing LH density disproportionately. Preserve two piano tracks, concise attacks, full MP3 content and subordinate LH accompaniment.
- PR #8 remains draft/open against `development`; do not merge until the musical and package gates pass. NARAKA MIDI MASTER remains untouched.

---

## Continuation checkpoint — 2026-12-12 (restore measured two-hand harmony support)

- Latest real-audio ensemble artifact from run [48951839238](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48951839238), source commit `fda24410ef962869d4969e9e6de1cd372a1ec11e`: 585 exported notes, exactly 2 tracks (450 RH / 135 LH). RH median gate 0.268 s; LH median gate 0.525 s; peak polyphony 3 in each. Coarse RMS activity coverage 180/180 windows, but this is not phrase or transcription accuracy.
- Crucial finding: the desktop worker and benchmark explicitly called `transcribe_audio(..., use_chords=False)`, despite the earlier successful chord-aware experiment. Therefore the latest artifact did not exercise the chord-aware LH arrangement and was too sparse in the left hand. Do not hand this sample to the user as the final piano arrangement.
- Earlier chord-enabled real-audio experiment (recorded above) produced 763 notes, 489 RH / 274 LH, still exactly 2 tracks; its LH median gate was 0.430 s and peak polyphony 4. It was a denser structural result, not yet proven musically superior. The new pass restores this measured option in the default Studio and benchmark, keeping inferred chord tones folded into the existing LH track and confidence-gated by the chord analyzer. No third track is added.
- New commits: `36266053a02ac8e4212d3addf411809d86440923` enables chord support in the desktop worker; `1861d26cee2360bc3f501604f11bd7f1aa04369d` enables it in the real-audio benchmark; `f59a8ca8a91add0e228407049d10785a7bbf47b5` adds a regression test that the Studio worker uses the ensemble and enables harmony support.
- Next gates: run full unit/CI, fresh real MP3 ensemble benchmark and fresh Windows build from the new head. Inspect the new artifact's RH/LH balance, note durations, onset density, polyphony, source evidence and MIDI round-trip. Reject any chord output that masks the melody or introduces implausible harmony. User wants crisp, short attacks, full original MP3 content and only two hands/tracks.
- Previous Windows build and GUI smoke test passed at source commit `fda24410...`; that package is now superseded by the latest harmony-default code and must not be handed over as current.
- PR #8 remains draft/open against `development`; do not merge until the new sample and package pass. NARAKA MIDI MASTER remains untouched.

---

## Continuation checkpoint — 2026-12-12 (chord-aware two-hand arrangement experiment)

- Active branch: `feature/ai-remake-intelligence`; PR #8 remains open/unmerged against `development`. The separate NARAKA MIDI MASTER repository remains untouched.
- Latest reviewed artifact from commit `f008989a0bd4e814752a1d3e55490a280311304f`: 624 exported notes, exactly 2 tracks, 483 RH / 141 LH. Vocal-lead evidence retention was 233/429 = 54.31% across 11/12 evidence phrases. This diagnostic measures retention of the ensemble's own evidence, not ground-truth transcription accuracy.
- Compared with the preceding inspected artifact (417 RH / 148 LH; vocal evidence retention 42.13%), the phrase-supported vocal candidate gate increased melody retention. It did not solve LH accompaniment.
- New experiment commits: `85aee81` folds inferred chord accompaniment into the existing LH track rather than creating a third track; `d1ae48e` and `d6bff2` update arrangement tests for the two-track invariant; `ee07c48` enables chord analysis in the real-audio benchmark; `f236b20` enables chord-aware accompaniment by default in the desktop worker.
- The real-audio smoke test now runs with `use_chords=True`. Chord-derived broken-pattern support is merged into the left-hand part; the exported MIDI remains exactly two tracks. The user-facing app uses the same default. This is an experiment, not yet a confirmed musical improvement: chroma chord estimates can be wrong and must be judged by the fresh artifact and listening.
- Current validation: Python CI, the real MP3 ensemble run and the Windows desktop build are running for the latest source head `f236b2014fead55ff8bc3306044d55433034e9a5`. Relevant runs: [Python CI](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48940054629), [Windows build](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48940048905). The real-audio run [48939997919](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48939997919) is validating the chord-enabled sample from the preceding code head `d6bff2f`; it may be superseded by a new run for `f236b20`.
- Next quality gate: inspect the chord-enabled MIDI artifact; compare LH note count, register, gate lengths, polyphony and source evidence; reject any accompaniment that masks the melody or invents implausible harmonic movement. Preserve the full MP3 song content, concise attacks, two tracks and original melody.
- Do not call this release-ready or a musical breakthrough until the fresh MIDI has been listened to and checked against the user's source/arrangement preferences. A successful CI or Windows package proves build/test status, not musical quality.
- Hardware baseline for later local checks: Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB DDR3. Cloud CI does not prove local inference speed.

---

## Continuation checkpoint — 2026-12-12 (real MIDI inspected; vocal evidence retention added)

- Active branch: `feature/ai-remake-intelligence`; PR #8 remains open/unmerged against `development`. NARAKA MIDI MASTER remains untouched.
- Real three-model MP3 run [48844499634](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844499634) completed successfully and uploaded artifact [16556546819](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844499634). I downloaded and reopened the actual MIDI and inspected its JSON/evidence sidecar.
- Actual output: 570 notes, exactly 2 piano tracks, 419 RH / 151 LH; RH median pitch 76 and median gate 0.268 s; LH median pitch 49 and median gate 0.479 s. Reference MIDI benchmark (private, remains outside GitHub): 445 RH / 448 LH; pitch medians 73 / 54; median gates 0.269 / 0.245 s. RH count/gate length are near the reference structurally, but LH is severely underfilled and its gates are too long. This is not an accepted musical-quality breakthrough.
- The ensemble ran all three primary models on full mix and Demucs-derived vocal/instrumental streams. Vocal-lead evidence contributed 602 raw model events; the pipeline applied 3 of 4 vocal-guidance suggestions. These counts are model evidence, not ground truth.
- Coarse RMS coverage reported 177/180 active windows (98.33%), with uncovered windows clustered around 48.0–51.0 s. This only compares any MIDI note against full-mix activity; it cannot prove melody/vocal phrase accuracy and may be affected by percussion/instrumental energy.
- Windows build [48844464207](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844464207) succeeded, including packaged GUI smoke test and upload of the full portable app (artifact [16557189149]) and lightweight update (artifact [16555509483]). It was built from source commit `7abca384601cb0dfd90fb0db57a5aebd059fda9f`, before the later source-coverage smoke integration and the new vocal-retention diagnostics. Do not treat it as the latest package.
- New implementation on current branch: `src/gcl_transcriber/vocal_coverage.py` compares fused evidence explicitly carrying `vocal_lead` provenance against the exported melody track. It uses one-to-one onset/overlap matching and accepts octave-only voicing changes; it reports uncovered evidence phrases but never adds notes. The report explicitly states that it measures retention of the ensemble's own evidence, not ground-truth vocal transcription accuracy.
- Added tests for octave-only matching, missing vocal phrase reporting, unavailable vocal evidence and one-to-one matching. Integrated the report into `quality_report.py` and added workflow path filters. Commits: module `dcfe54c18ea6ece0b8c29ef56c141b295372be29`; tests `528c2f35759ed8899aa384015dc5e3c94d3c4cfa`; sidecar integration `057b9a454bb5d3965d97db6bacc888fd71ebfc34`; workflow trigger `7a992024c92d6d59c32c53074f76666778a18941`; sidecar test `e4d516d8bc8b7c202fb8ed3648a734344326a1e1`.
- Validation of this new diagnostic is pending. Run Python 3.10/3.11 CI, the real MP3 ensemble benchmark and a fresh Windows build from the new source head. Then inspect vocal evidence retention and identify the uncovered vocal phrases before tuning accompaniment density/articulation.
- Keep two piano tracks. Preserve the MP3's complete song content; the Claude piano MIDI remains a private playability/articulation benchmark only. Do not copy its omissions or fabricate notes to meet its note count.
- Hardware baseline for later local performance checks: Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB DDR3. Cloud build success does not prove local inference speed.

---

## Continuation checkpoint — 2026-12-12 (source coverage diagnostics)

- Active branch: `feature/ai-remake-intelligence`; PR #8 remains open/unmerged against `development`. The separate NARAKA MIDI MASTER repository is not part of this work.
- Latest feature commits: source activity coverage module `7abca384601cb0dfd90fb0db57a5aebd059fda9f`; tests `d7aca42515883cc00fa01cbc9baef93dba3f8fba`; real-audio smoke integration `8669ca8c977d122d6265a29e2a024ed0b824fd23`; workflow trigger update `f968135454317d5ed1891c9591edc25fd8997bba`.
- Added a coarse sliding-RMS source-activity omission alarm. It flags active source-audio windows without any overlapping MIDI event. It is deliberately **not** vocal-specific, phrase-specific, or a transcription-accuracy score, and it never generates notes or edits MIDI.
- Added three unit tests for uncovered activity, fully covered activity, and invalid sample rate. The current real-audio workflow [48844499634](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844499634) passed dependency installation and the full unit-test step; its three-model transcription step is still running. No new MIDI artifact or listening-quality result is available yet.
- The Windows Ensemble workflow [48844464207](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844464207) passed all-three-backend installation, TransKun resource verification, and pianist articulation-module verification. Full Windows build is still running; packaged GUI smoke test and artifact uploads have not yet run.
- Python CI run [48844504565](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48844504565) was cancelled during Python setup before tests/lint; it is not a pass. Re-trigger CI after the active benchmark/build settle.
- Musical source policy remains: original MP3 is the authority for every phrase; the Claude piano MIDI is only an optional performance/articulation reference. Do not imitate its omissions or exact note choices. Preserve intro, vocal/melodic phrases, instrumental replies, transitions, repeats, climax and outro; expose uncertain sections rather than silently deleting or fabricating notes.
- Next: inspect the newly generated MIDI and JSON from run 48844499634, including the coarse coverage alarm; then implement and validate true vocal/phrase-level recall using the existing Demucs vocal stem path and note-evidence provenance. Keep the final arrangement to two piano hands/tracks, with concise attacks but musically appropriate durations. No quality breakthrough or release-ready claim until the MIDI is listened to and compared with the user's private reference.
- Hardware baseline for future local performance checks: Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB DDR3. Cloud CI does not prove performance on this machine.

---

## Latest quality pass — 2026-12-11 (validation pending)

- Source commit `e29b95cdd35af1b70e60b3ec371eda46ddfeb802`: shifted unanchored support-note hand priors from generic centers 69/48 to reference-informed centers 76/54. This is a soft cost, not a hard pitch split or octave transposition.
- Test commit `1efdc329eada12628a75aa4df3731442603fa668`: added regression coverage for middle-register hand routing and rhythm-aware gate recovery.
- Added a conservative rhythm-aware gate preparation pass for labelled melody/bass notes. It extends only high-confidence undersized gates toward 88% of the next same-voice onset, with a beat-relative cap; the existing audio-aware articulation pass still runs afterwards and can shorten notes.
- Current validation: Python CI push run [48791910347](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48791910347), PR CI [48791919416](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48791919416), and real three-model MP3 run [48791910360](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48791910360) are in progress.
- Windows Ensemble build [48791866715](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48791866715) is building the source commit containing the new routing/gate changes. The previous Windows run was cancelled during artifact upload; its completed build and GUI smoke test steps had passed, but the portable application artifact was not fully uploaded.
- Do not call this a musical-quality improvement until the real MP3 output is inspected and compared with the local reference. Do not distribute an old or incomplete Windows package.

# CURRENT DEVELOPMENT STATUS — 2026-12-11

- Active branch: `feature/ai-remake-intelligence`; current source head before this status update: `745095b08beedd73645f9e35811bf9491a01e20e`.
- PR [#8](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/pull/8) remains unmerged against `development`. NARAKA MIDI MASTER is a separate project and remains untouched.
- **Adaptive fast-note grouping:** melody and bass path grouping now contracts in dense passages while preserving a 25 ms floor (see current source; tests cover fast sequential notes and chordal onset spread). The first implementation run on commit `851ac607f72bcc5ee17d24e2bbaa3ae92329068c` passed the full unit suite and the real three-model audio workflow [48786318638](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48786318638). It generated a two-track, 1,018-note MIDI and a valid diagnostics sidecar; all three models ran on the full mix.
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


## Latest continuation checkpoint — 2026-12-11 20:55 +07

- Current source head: `c9dfbbb2ab883cf891d6577fd3e00d001e3e2ba6` on `feature/ai-remake-intelligence`.
- Python CI passed on this exact commit: [run 48796259815](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48796259815). The duplicate push CI [run 48796253099](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48796253099) also passed.
- The latest real three-model MP3 workflow [run 48796253238](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48796253238) passed dependency installation and the full unit-test step; the committed MP3 transcription step is still running. No new MIDI quality claim is made until its MIDI and diagnostics are inspected.
- The latest Windows Ensemble build [run 48796253037](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48796253037) is installing all three model backends. Build, packaged GUI smoke test and both artifact uploads remain pending.
- New pianist dynamics pass maps compressed model velocity quantiles independently for RH and LH, then adds restrained metrical accents. This is reference-informed calibration, not yet accepted as an improvement: validate the regenerated MIDI's actual dynamic contour and listening quality before retaining it.
- The earlier Windows build [run 48791866715](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48791866715) built successfully and passed packaged GUI startup smoke test, but the portable-folder upload was cancelled. Its package is not a release artifact.
- PR #8 remains open and unmerged. Do not touch the separate NARAKA MIDI MASTER repository.


## 2026-12-11 — Ensemble register-fit experiment (validation running)

- Latest source head: `251fb9738030d641cdb51062a733c42f678505d0` on `feature/ai-remake-intelligence`.
- Added opt-in octave-only register fitting for ensemble output: explicit melody anchors below MIDI 72 may be lifted one octave when the result is within MIDI 88; explicit bass anchors below MIDI 42 may be lifted one octave only when the result enters MIDI 42–64. Pitch class, onset, duration and velocity are preserved. Ambiguous/support notes are not octave-shifted.
- Crucial compatibility guard: `fit_reference_register` defaults to false. Only the three-model ensemble path enables it; specialist/TransKun-only paths retain their original pitches. Regression tests cover both opt-in behavior and unchanged default behavior.
- Python CI passed on the exact latest source commit in Python 3.10 and 3.11, including Ruff: [run 48800013367](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800013367).
- Real MP3 validation on the exact latest commit passed dependency installation and all unit tests; the three-model transcription is running: [run 48800003521](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003521). Do not judge the register experiment until the resulting MIDI and diagnostics are downloaded and compared.
- Windows build on the exact latest source commit is installing the full model stack: [run 48800003483](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003483). Build, packaged GUI smoke test and artifact uploads remain pending.
- Baseline from the previous candidate (before octave-fit): 705 RH / 305 LH notes, RH median pitch 66, LH median pitch 42, RH/LH median velocity 80/60. Private reference: 445 RH / 448 LH notes, median pitch 73/54, median velocity 78/58. These comparisons motivate register fitting but do not prove that octave correction is musically correct; listening and the new artifact comparison are still required.
- An earlier test run exposed that global octave fitting broke non-ensemble regression expectations. The option was then made explicitly opt-in and scoped to ensemble output; the latest full Python CI passed after that correction.
- PR #8 remains unmerged. NARAKA MIDI MASTER remains untouched.


## Real three-model MIDI inspection — 2026-12-11

- [x] Real-audio workflow [48800003521](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003521) completed successfully on code commit `251fb9738030d641cdb51062a733c42f678505d0`; all three full-mix backends ran and the MIDI/JSON artifact was uploaded (artifact [16530007551](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003521)).
- [x] Opened the actual MIDI file locally and re-measured its note events; did not rely only on the workflow JSON.
- [ ] Do **not** accept the octave-fit experiment as a quality improvement yet. It moved the median registers toward the private reference (candidate RH/LH 75/47; reference 73/54), but the right hand is still substantially over-dense and the left hand under-filled.
- [ ] Reference comparison (private reference remains local): candidate RH/LH counts 708/288 versus 445/448; median gate lengths 0.1518/0.1518 s versus 0.2694/0.2449 s; same-pitch retriggers within 120 ms 225/134 versus 85/1. Candidate has 11.9%/13.2% sub-80 ms gates versus 0%/0% in the reference. These are diagnostics, not a music-quality score.
- [ ] Fix output accounting: workflow JSON says `exported_notes=1018`, while reopening the serialized MIDI yields 996 actual events. Determine and report pre-serialization versus post-round-trip counts explicitly; use the reopened MIDI for the final sidecar metrics.
- [ ] Upload the detailed `.analysis.json` evidence ledger alongside the MIDI and summary JSON in the real-audio workflow; it was created by the pipeline but omitted from the current artifact upload.
- [ ] Investigate short same-pitch fragments with attack-aware evidence. Never merge repeated notes blindly: preserve a re-attack only when pitch-specific energy and transient evidence support a fresh physical attack; do not treat echo/reverb as a new note-on.
- [ ] Improve hand balance without adding a third default track: selectively recover corroborated middle-register accompaniment for LH, and suppress false RH events without deleting real melody.
- [ ] Re-evaluate the global ensemble octave-fit prior. It is opt-in at the arranger API but currently enabled for every ensemble song; avoid locking all songs to a single private reference's octave arrangement without an audio-/phrase-based register decision.
- [ ] Windows Ensemble run [48800003483](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48800003483) has installed all model dependencies and verified TransKun resources; PyInstaller build is still running. No Windows package is approved or downloadable until packaged GUI smoke tests and artifact uploads finish.
- PR #8 remains Draft/open/unmerged. The private reference MIDI has not been uploaded to GitHub. NARAKA MIDI MASTER remains untouched.


## Claude piano benchmark and source-aware correction — 2026-12-11

The user confirmed that the uploaded `Du_Thien_Te_Piano_hoanthien(1).mid` is the piano MIDI produced by Claude. Treat it as the current listening-quality benchmark for the Dữ thiên tề sample. Keep the actual MIDI private; do not upload it to the public repository.

### Measured comparison

- Claude benchmark: 445 RH notes / 448 LH notes; median note lengths 0.269 s / 0.245 s; pitch medians 73 / 54; peak polyphony 3 / 4.
- Latest GCL real-audio artifact before this correction: 708 RH / 288 LH notes; median note lengths 0.152 s / 0.152 s; same-pitch re-attacks inside 120 ms: 225 RH / 134 LH.
- The GCL sidecar shows 609 notes tagged as melody and only 284 as bass. Most upper-register candidates were accepted from single-model full-mix evidence. The previous Demucs gate counted raw notes in the lead register, so a dense mix could incorrectly skip source separation even when the three models did not agree on the same attacks.
- These metrics locate structural errors; they do not replace listening or prove that a note-for-note match is musically correct.

### Implemented on `feature/serialized-midi-audit`

- Changed the Demucs decision gate to calculate agreement on aligned pitch/onset events across YourMT3, Basic Pitch and TransKun, rather than count all notes in MIDI 55–88.
- The real-audio workflow now installs the optional Demucs separation dependencies, so vocal and instrumental stems can be tested in the actual benchmark run.
- Vocal-stem evidence constrains lead-line selection: isolated full-mix upper peaks are no longer automatically promoted to melody when stem evidence exists.
- Instrumental-stem evidence allows left-hand foundation notes up through MIDI 64, directly routes supported middle-register accompaniment to LH, and can admit two corroborated support tones at one onset.
- Rhythm-aware gate recovery now extends only clearly under-length, non-tiny lead/bass notes, capped before the next attack. It does not blindly merge repeated pitches.
- Fixed Ruff import-order issues in the round-trip serialization tests.

### Validation state

- [ ] Run the final Python 3.10/3.11 + Ruff CI for the new commit.
- [ ] Re-run the real Dữ thiên tề audio with Demucs enabled, inspect the MIDI and full evidence sidecar, and compare against the Claude benchmark.
- [ ] Verify that the new two-hand split recovers source-supported middle-register left-hand activity without adding a third default track.
- [ ] Listen to paired excerpts before calling the change a musical improvement.
- [ ] Build the Windows Ensemble package from the validated source head.
- Keep PR #8 Draft/unmerged until these gates pass. NARAKA MIDI MASTER remains untouched.


## 2026-12-11 — Claude benchmark and attack-aware articulation

### Private benchmark comparison (metrics only; reference file stays private)

The user supplied a Claude-generated Dữ thiên tề piano MIDI. The exact MIDI remains outside the public repository.

- Claude: 445 RH / 448 LH notes; median gate 269 ms / 245 ms; pitch median 73 / 54; RH/LH rapid same-pitch repeats (gap 0–120 ms): 85 / 1.
- GCL stem-aware output before attack-aware coalescing (real-audio run 48810551653, artifact 16535903269): 579 RH / 521 LH; median gate 144 ms / 129 ms; pitch median 74 / 47; rapid same-pitch repeats: 149 / 233.
- Compared with the earlier GCL candidate (708 RH / 288 LH), Demucs evidence and stem-aware routing improved the two-hand balance. It did not yet solve fragmented/rapid same-pitch notes or low left-hand register.
- The stem-aware artifact confirms the three primary models ran on the full mix and both Demucs-derived streams contributed notes: vocal_lead 606, instrumental_support 1047. These are raw evidence counts, not final piano-note counts.

### Attack-aware same-pitch fragment correction (current code)

- Added `_coalesce_unconfirmed_rearticulations` to merge adjacent same-pitch fragments only when a pitch-harmonic energy rise and broadband spectral-flux peak do not support a fresh attack.
- A fresh attack is retained as a separate MIDI note. Events without audio evidence are not merged when no audio is provided.
- The attack detector now adapts its initial-attack baseline window to the requested minimum re-attack spacing. This avoids including a 60–120 ms re-attack in the initial peak sample.
- Integrated the coalescer into the existing audio-aware articulation pass. It preserves role boundaries and model provenance.
- Added regression tests for smooth sustain (merge), fresh re-attack (preserve), different piano roles (do not merge), and the integrated articulation path.
- Exact current code commit at this checkpoint: `28ba1dedc869c6b7bf3295e9c9edf5522f7f5d70`; Python CI passed 248 tests on Python 3.10 and 3.11, with Ruff clean.
- New real-audio run 114 on the same source is still processing; no claim is made that the new coalescer improves the song until its reopened MIDI is inspected.
- Current PR head includes the Windows build verification step for the new articulation module. Windows package smoke test and latest real-audio result remain pending.

### Next acceptance decision

Check the new artifact against the private Claude benchmark for:
1. rapid same-pitch repeats in each hand;
2. actual gate-duration distribution and minimum note duration;
3. RH/LH counts and pitch distributions;
4. phrase continuity and false-attack preservation;
5. no extra third track and round-trip MIDI consistency.

Do not accept the experiment merely because test coverage or model count increased. Keep PR #8 Draft/unmerged until the new MIDI and latest Windows package have been inspected. NARAKA MIDI MASTER remains untouched.


## 2026-12-11 — Independent model families, role-local release, and benchmark rerun

### Current experiment branch

- Branch: `feature/role-aware-note-release`
- Latest code commit: `563d57ebaef15bd81c6093a416ff2ead08bffe94`
- Latest test commit: `96cd20fb4d899b3ec0aae8be82802a8b8173a9a8`
- The separate branch `feature/reattack-evidence-audit` contains the same three-model family and rhythm-gate work, before the additional role-local release correction.

### Changes in this pass

- Stem outputs are mapped back to the backend family that produced them. YourMT3, TransKun and Basic Pitch count as three independent model families; Basic Pitch full-mix, vocal stem and instrumental stem are one family, not three votes.
- The melody selector and bass selector now require cross-family support or a high-quality event from the corresponding separated stem. Weak single-model upper peaks and weak low-register leakage are no longer promoted automatically.
- Same-pitch re-articulation now requires a fresh harmonic attack and spectral-flux peak plus independent model-family support (or an exceptionally strong event). A stem is not treated as an independent second model vote.
- Rhythm-aware note-off targets are benchmark-informed: melody gates are kept connected to the next phrase attack; left-hand gates can sustain to the next bass attack with a short release gap. Tiny events are not lengthened.
- Full-mix pitch-energy decay is no longer treated as a reliable MIDI key-release signal in the default piano arrangement. The audio remains available for attack/re-attack analysis.
- Note-off collision handling is now role-local. Same-pitch RH/melody and LH/bass events are no longer clipped against one another merely because they share a MIDI pitch.
- Added regression coverage for source-family accounting, strong/weak stem evidence, real vs unconfirmed repeated attacks, reference-shaped note gates, weak bass leakage, and overlapping same-pitch notes in different piano roles.

### Verified baseline and open acceptance

- The earlier GCL artifact from commit `cd3c73e` had 579 RH / 521 LH notes. Its LH median gate was about 0.129 s and it showed 233 same-pitch next attacks inside 120 ms. The supplied Claude MIDI had 445 RH / 448 LH notes, median gates about 0.269 s / 0.245 s, and only 1 such LH re-attack.
- These are structural diagnostics, not a musical-quality score. The updated model-family and role-local release changes must be evaluated on the actual new MIDI before any improvement claim.
- Python CI for `feature/reattack-evidence-audit` passed both Python 3.10 and 3.11, with 257 tests and Ruff clean at the validated head `b3a754f1e7382bd3cc54ab7b182e34d8b8c38483`.
- Python CI for this role-local branch: run [48827345235](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48827345235); Python 3.11 passed, Python 3.10 was still running at the last status check.
- Real-audio benchmark for this branch: run [48827345560](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48827345560); all dependencies and unit tests passed, full-song MP3 inference was still running.
- Windows Ensemble package for this branch: run [48827336602](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48827336602); full backend installation was still running. Do not send the older Windows artifact as a build of this source head.
- Keep PR #8 Draft/open/unmerged until the new MIDI is inspected against the Claude benchmark and the current Windows package passes startup/second-instance smoke tests. Keep NARAKA MIDI MASTER untouched.


## 2026-12-12 — Source fidelity outranks competitor similarity

User clarification: Claude's piano arrangement sounds natural but omits many vocal/melodic phrases from the original song. Do not clone Claude's notes, note count, omissions, voicing, or hand split. Claude is only an optional style/playability reference. The original MP3 is the content authority.

### New acceptance priorities

- Preserve the full source timeline: intro, every vocal/melodic phrase, instrumental responses, transitions, repeated sections, bridge/climax and outro.
- Evaluate coverage by source phrase and section, not total MIDI note count. Report each phrase as represented, partial, uncertain or missing.
- A model disagreement may lower confidence; it must not silently erase an entire source phrase. Use vocal activity, local melodic contour, harmonic context and neighboring phrases to recover ambiguous notes conservatively, and label inferred events.
- Keep source-derived melody separate from inferred accompaniment and from piano voicing. First preserve the song's content; then arrange it naturally for two hands.
- Compare Claude only on articulation, phrase shaping, dynamics and playability over shared source sections. Missing Claude sections are not ground truth.

### Validation note

The previous real-audio run [48791910360](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48791910360) failed during unit tests (230 passed, one failed); inference and artifact upload were skipped. The failing test asserted a particular track for a middle-register source note. Correct invariant: every source note survives exactly once across the two hands; do not force a single hand for overlapping-register notes. No new MIDI was produced by that run.

Next gate: validate note-preservation and phrase-coverage reporting before further density/style tuning. Do not call CI success a musical improvement.


## 2026-12-12 — First source-activity omission alarm implemented

- Added `gcl_transcriber.source_coverage.summarize_source_activity_coverage`: sliding RMS windows compare active source-audio intervals with any overlapping exported MIDI note.
- The real-audio benchmark now decodes the original MP3 and writes `source_activity_coverage` into its JSON report. The ensemble workflow watches the new module and tests.
- This is explicitly a coarse omission alarm only. It cannot distinguish vocal from instrumental/percussion energy and does not claim phrase-level melody accuracy. It must never auto-fill notes or change MIDI.
- Added synthetic tests for uncovered active-audio intervals, complete coverage, and invalid sample-rate rejection.
- Latest run at time of update: Python CI run 48844504565 is running on the current branch head; real-audio benchmark run 48844499634 is in progress (dependencies/setup phase). No fresh MIDI artifact or musical-quality result is available yet. Windows package run 48844464207 is also still in progress.
- Previous stable Python CI run 48843877097 passed on the immediately preceding docs/test state; it does not validate the newly added source-coverage module. Wait for the current-head run before claiming validation.


## 2026-12-12 — One-note source-supported accompaniment experiment

- Latest inspected real-audio artifact from commit `bf2e0e403771df1d03d6699a0911065a35502617`: 509 reopened MIDI notes across two tracks (394 RH / 115 LH). RH median gate 0.268 s; LH median gate 0.723 s. The output is structurally valid but has not passed listening acceptance; the sparse core-voice-only result is not considered musically successful.
- Root cause of the overly bare accompaniment policy: the ensemble path explicitly called `select_pianist_core_voices(..., max_support_notes_per_onset=0)`, which withheld every corroborated harmony/inner-voice source event. The arranger therefore had only the selected melody and bass paths, with chord inference disabled.
- Changed the experiment to permit at most one support note per onset. The selector still requires independent model-family corroboration or a strong instrumental-stem event, plus confidence/salience thresholds. This is source-evidence recovery, not chord generation; output remains two tracks.
- Next gate: rerun Python CI, the full three-model MP3 benchmark and Windows build on the same commit; inspect reopened MIDI and phrase evidence. Compare support-note count, LH balance, polyphony, same-pitch attacks and actual listening. Revert or tighten the experiment if it recreates clutter. No musical-quality claim until listened to.
- PR #8 remains Draft/open/unmerged. The separate Naraka MIDI Master repository remains untouched.


## 2026-12-12 — Preserve vocal syllabic re-attacks (validation pending)

- Inspection of the latest chord-enabled real-audio artifact (run [48953892339](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48953892339), artifact [16608117995](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48953892339)) confirmed exactly two piano tracks and 721 reopened MIDI notes (456 RH / 265 LH). Structural note counts are not a musical-quality score.
- The detailed evidence ledger measured 436 vocal-stem evidence events and 238 one-to-one matches in the exported melody (54.59%). This is internal evidence retention, not ground-truth vocal accuracy. It also showed 359 selected arrangement events carrying vocal evidence before articulation/export.
- Root cause investigation found _coalesce_unconfirmed_rearticulations can merge same-pitch, temporally connected vocal melody events when the mixed-audio transient detector does not see a sufficiently clear re-attack. For sung syllables, that can erase distinct source onsets even when the vocal stem supplied separate events.
- Implemented a narrow correction: vocal-evidence clusters in the melody role bypass same-pitch coalescing. They remain separate source events; the existing role-local articulation pass still releases overlaps before the next onset to keep attacks crisp. Non-vocal instrumental/bass coalescing remains unchanged.
- Added a regression test with three overlapping same-pitch vocal syllable events on a smooth synthetic tone; all three source onsets must survive coalescing.
- Code commit: `c766cf26117820802a897b9d9b433b046df69e8a`; regression-test commit: `cc211b11fbf76f7af3caea5d8530936e3a95828c`.
- [ ] Run Python CI, real MP3 ensemble benchmark and Windows build on the new head. Inspect the reopened MIDI and compare vocal evidence retention, phrase continuity, note gates, hand balance and polyphony before accepting the change.
- Python CI on the prior chord-enabled code passed Python 3.10 and 3.11 with Ruff. The Windows Ensemble build is still in progress; do not hand off a package from the older code head.
- PR #8 remains Draft/open/unmerged. The original MP3 remains the content authority; the Claude MIDI is only a style/playability reference. Keep the separate NARAKA MIDI MASTER repository untouched.

## 2026-12-13 — Preserve cross-model melody re-attacks

- Inspected the latest Ensemble artifact from run [48961094200](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/48961094200): 817 reopened notes across exactly two piano tracks (542 RH / 275 LH).
- The two-beat left-hand bass gate is verified in the exported MIDI: longest LH note is 0.975 s at 123.05 BPM; no LH note exceeds 1 second.
- The audit also exposed two RH melody gates longer than 1 second. Their source ledger showed overlapping same-pitch melody events merged by the audio-gated coalescer when a soft onset was not detected in the full mix, despite independent model support.
- Targeted correction: for melody only, preserve a same-pitch boundary when at least two independent primary model families corroborate the following onset and the start spacing is at least 55 ms. Bass keeps its stricter audio-attack requirement to avoid turning resonance into repeated bass notes.
- Added a regression test using a smooth tone with no transient: cross-model melody attacks must remain separate and the crisp pass must release the first gate before the next onset.
- Python 3.10/3.11 CI and Ruff passed on the prior code head; rerun all checks, the full three-model MP3 benchmark and the Windows build for this correction before acceptance.
- Windows Ensemble build and lightweight updater passed smoke checks on the prior code head. The updater replaces only the EXE and preserves `_internal`; the full portable package remains available as a separate artifact.
- PR #8 remains Draft/open/unmerged. Do not hand off an intermediate MIDI as the final result. NARAKA MIDI MASTER remains untouched.

## 2026-12-13 — Align automatic updater with the Windows executable

- Packaging audit found that `updater.APP_EXE` expected `GIA_CAT_LINH_AI_MUSIC_TRANSCRIBER.exe`, while both Windows build and release workflows produce `GIA_CAT_LINH_AI_MUSIC_STUDIO.exe`.
- This mismatch would make automatic update extraction fail even when the release ZIP and SHA-256 manifest were valid.
- Corrected the updater's expected executable name and added regression tests that lock it to the PyInstaller Studio name and verify extraction from the release archive layout.
- This is independent of the lightweight in-place updater, which already targets the correct Studio EXE and preserves the existing `_internal` model/runtime folder.
- Re-run Python CI, Ensemble real-audio inference and Windows packaging on the combined head before considering this checkpoint accepted.


## 2026-12-13 — Full Ensemble audit and crisp melody-gate correction

### Verified baseline from run 48961094200 (commit a6014334)

- Python CI passed on Python 3.10 and 3.11, including Ruff.
- The full three-model audio run passed; all YourMT3, Basic Pitch and TransKun backends executed, alongside vocal/instrumental stem evidence.
- The Windows Ensemble build passed backend/resource checks, PyInstaller packaging, packaged-GUI smoke test and lightweight updater packaging.
- Reopened sample MIDI: 817 note events, exactly two piano tracks (542 RH / 275 LH). The exported LH bass gate ceiling measured 0.975238 s at 123.05 BPM.
- Vocal evidence retention measured 299/428 (69.86%) under strict same/one-octave matching and 349/428 (81.54%) under pitch-class alignment up to two octaves. Previous comparable artifact measured 69.77% and 81.59%, respectively. This is effectively flat; do not describe the recent vocal-support priority change as a measurable melody-coverage breakthrough.
- Two RH melody outliers remained longer than one second (1.150 s and 1.261 s). This is a concrete articulation defect despite the overall median RH gate remaining about 0.23 s.
- The Windows lightweight update ZIP was inspected: it contains the Studio EXE replacement and APPLY_UPDATE.bat; it deliberately preserves the existing _internal folder and retains a .bak rollback copy. Do not hand it over as a full fresh installation.

### New targeted correction on the same branch

- Added a crisp-profile RH melody gate ceiling of 1.5 beats. At 123 BPM this allows a deliberate hold up to about 0.73 s but prevents multi-beat tails such as the two measured outliers.
- Kept the existing LH bass ceiling at 2 beats. No global note-density increase and no additional MIDI tracks.
- Added a regression test for the melody ceiling; retained the existing LH ceiling test.
- Code commit: `60b17197b78618c5cc78bad9472fb44531a5fd10`.
- Test commit: `40e6c98df6830e850c62dd69df143acefb1f05dd`.
- Current-head Python CI run [49093330982](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49093330982), real-audio Ensemble run [49093330969](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49093330969), and Windows build run [49093327375](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49093327375) are in progress.
- Acceptance gate: require both CI and Windows smoke checks to pass, then inspect the reopened MIDI for RH maximum gate <=1.5 beats, LH maximum <=2 beats, preserved same-pitch attacks, exactly two tracks, and no regression in source phrase evidence. The artifact is not accepted until this real-audio rerun is inspected.
- PR #8 remains Draft/open/unmerged. NARAKA MIDI MASTER remains untouched.


### Follow-up: regression found and narrowed (2026-12-13)

- The first 1.5-beat RH ceiling caused two existing articulation regressions: a natural 0.8 s melody hold was shortened, and a test explicitly disabling audio-release analysis still saw its expected rhythm note-off altered. Result: 274 passed, 2 failed on Python 3.10/3.11; ensemble real-audio run stopped before transcription because it runs unit tests first.
- The Windows build on the previous code commit did pass backend/resource verification, packaging and GUI smoke test, but is not the final candidate after the gate adjustment.
- Corrective decision: relax RH crisp ceiling from 1.5 to 1.9 beats. This preserves the existing 0.8 s natural hold at 120 BPM, while clipping the previously observed 1.15 s and 1.261 s tails to <=0.95 s at 120 BPM. LH remains capped at 2 beats.
- Added/updated regression assertion to require a 2.0 s melody event to be clipped to <=0.95 s for a 0.5 s beat.
- Code commit: `d8ecd23688ea6009aee2bdf7b494471b6722bb0c`.
- Test commit: `98e5acffbec09519290363860121515c68d3c895`.
- Fresh Python CI [49095430089](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49095430089), Windows build [49095430149](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49095430149), and Ensemble real-audio run [49095430087](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49095430087) are queued/in progress. No MIDI accepted or released yet.

## 2026-12-13 — Full-song Ensemble result and natural melody-hold regression

- Latest successful real-audio run on code commit `98e5acffbec09519290363860121515c68d3c895`: [run 49095433838](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49095433838), artifact [16668093790](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49095433838). All three model backends and the vocal/instrumental stem evidence ran; full MP3 duration 137.555 s.
- Reopened MIDI: 831 events, exactly 2 piano tracks (570 RH / 261 LH). RH median gate 0.224 s, max 0.856 s; LH median 0.430 s, max 0.975 s. No exported note exceeds 2 s. This is a structural audit, not a musicality score.
- Vocal evidence ledger: 305/431 strict one-to-one matches (70.77%); 355/431 pitch-class aligned allowing up to two octaves (82.37%); 11/12 evidence phrases have a retained/aligned event. The unmatched 126 events and one very short phrase (80.967–81.082 s) remain an explicit review target. These are model-evidence alignment metrics, not ground-truth transcription accuracy.
- Compared with the preceding inspected artifact (817 notes, 542 RH / 275 LH; strict 69.86%, broad 81.54%), the new sample has 14 more notes, 28 more RH and 14 fewer LH. The strict/broad vocal metrics moved only modestly; do not call this a breakthrough without listening.
- A later stale run at source commit `d8ecd236...` failed one melody-gate assertion because that run had the older 1.5-beat test expectation. The current branch subsequently updated the assertion to the intended 1.9-beat ceiling, preserving natural 0.8 s holds at 120 BPM while clipping excessive multi-beat tails. A dedicated regression test was added to preserve a natural 0.8 s melody hold.
- Current branch head: `8dd92f7df2464037bd7f78dc1fc3fcc9537857bd`. Python CI runs [49096714590](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49096714590) and [49096708419](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49096708419), plus current-head real-audio run [49096708402](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49096708402), are running. Both Python 3.11 jobs have passed; Python 3.10 and the fresh audio inference are still running at this checkpoint.
- Windows Ensemble build [49095430149](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49095430149) has verified all three AI packages, Transkun resources and the pianist articulation module; PyInstaller packaging and GUI smoke test are still in progress. This build is from the preceding code head and must not be described as the latest full release.
- Next gate: finish current-head Python CI and fresh MP3 run; inspect its reopened MIDI and compare phrase coverage, RH/LH balance, note-off tails and polyphony. Finish Windows packaging and GUI smoke test. Keep the original MP3 as content authority, exactly two piano tracks, concise attacks and restrained LH accompaniment.
- PR #8 remains Draft/open/unmerged. Do not hand off this intermediate MIDI or updater as the final package. NARAKA MIDI MASTER remains untouched.

## 2026-12-13 — Vocal-led melody path correction (validation pending)

- Fresh full-song audit artifact from run [49096708402](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49096708402), source commit `8dd92f7df2464037bd7f78dc1fc3fcc9537857bd`: 842 exported events, 2 tracks (570 RH / 272 LH), 137.555 s. RH median gate 0.224 s; LH median 0.430 s; no note longer than 2 s.
- This run's vocal evidence retention regressed versus the prior inspected artifact: 300/438 strict matches (68.49%), 351/438 pitch-class aligned within two octaves (80.14%), with 8/10 phrases containing retained evidence. Two short phrases lacked aligned notes: 78.718–79.068 s and 80.967–81.077 s. Do not treat activity coverage (100%) as melody coverage; it only means some MIDI note overlaps active audio.
- Inspecting the evidence ledger showed the vocal events existed in the fused model data but lost the melodic-path competition / phrase eligibility. Example at 80.967 s: vocal_lead + Basic Pitch event pitch 63, confidence 0.508, salience 0.499, not selected; neighboring instrumental events won. This points to melodic candidate selection, not model inference or missing audio.
- Code commits `7eaf03de1a09cd3b48b566311295fde54393c9c7` and tests `3eb2e4745c513a51adbbcc3b65b7be525e0ea096`: allow a moderate isolated vocal-led attack (confidence >=0.50, salience >=0.45) into the melody candidate path and add a +0.25 vocal-provenance anchor to path scoring. It remains a single coherent melody path; no extra track or support-note budget is added.
- Added regression tests: isolated moderate vocal attack can anchor melody; vocal provenance wins a close competition against a stronger-but-not-overwhelming instrumental candidate.
- Validation on test commit `3eb2e474...`: Python CI run [49098193592](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49098193592) pending; real-audio run [49098193593](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49098193593) pending. The previous code-head Windows build [49098177137](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49098177137) is also running; it uses the same production code commit `7eaf03de...` (the later commit only adds tests).
- Earlier Windows build [49095430149](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49095430149) succeeded end-to-end, including packaging, GUI smoke test, portable app artifact and lightweight in-place updater. However it is from older code commit `d8ecd236...`; do not distribute it as the latest build.
- Next gate: CI must pass on test commit; fresh full-song audit must show improved vocal phrase retention without uncontrolled density or left-hand masking; latest Windows build must complete. Do not hand over the MIDI sample as a final arrangement. PR #8 stays Draft/open/unmerged; Naraka MIDI Master remains untouched.


## 2026-12-13 — Vocal-anchor regression fixed; ensemble validation passed

- Production commit: `ab0b6c893340dbdc1cd030deb12384932b0bb943`.
- Corrected the moderate isolated vocal-anchor eligibility rule: a candidate carrying `instrumental_support` provenance is not promoted solely by the moderate-confidence fallback. Strong vocal evidence and phrase-connected vocal evidence remain eligible.
- Python CI passed on Python 3.10 and 3.11 (push and PR checks).
- Full-song ensemble transcription passed on the 137.555-second test MP3. All three models contributed: YourMT3, Basic Pitch, Transkun V2; vocal-lead and instrumental-support stems also contributed.
- Full-song diagnostic: 842 exported note events, exactly two piano tracks (579 RH / 263 LH), 123.05 BPM, inference 475.84 seconds. RH median gate 0.224s / p90 0.268s; LH median gate 0.430s / p90 0.731s; no exported note longer than 2 seconds.
- Vocal evidence retention diagnostic: 321/439 strict same/one-octave matches (73.12%); 375/439 pitch-class alignments within two octaves (85.42%); 12/13 phrases have pitch-class alignment. These are diagnostics, not ground-truth pitch accuracy or proof of musical quality.
- Compared with the previously inspected 8dd92f7 artifact: strict retention 68.49% -> 73.12%; broad pitch-class alignment 80.14% -> 85.42%. Phrase denominator and model evidence can vary between runs; do not treat the percentages as a calibrated score.
- Windows portable application build passed backend/resource verification, packaging, packaged GUI startup smoke test, and lightweight in-place update packaging. Artifacts: `GIA-CAT-LINH-AI-Music-Studio-Windows` and `GIA-CAT-LINH-LIGHTWEIGHT-UPDATE` from workflow run 49101858412.
- Remaining audio-review targets: short vocal phrase 77.20–77.346s is only recovered with a two-octave register shift; phrase 78.944–79.068s (two vocal evidence events) still lacks pitch-class alignment. Review pitch correction and register fitting before calling the MIDI musically accepted.
- Do not distribute this sample MIDI as the final deliverable. Do not merge PR #8. Keep the Naraka MIDI Master repository untouched.
- Next: inspect the remaining vocal mismatch and two-hand register split; run regression tests and full-song ensemble again after any production change. Then perform genuine listening/reference comparison before release.


## 2026-12-13 — Protect independent-model pitch consensus; fresh full-song audit

- Production correction: commit `187f2801b1e507e088e3fbebd28a4a172845b586` prevents Vocal Intelligence theory-based pitch correction from overriding a source pitch when at least two independent primary model families agree on that pitch. Basic Pitch-derived aliases (`vocal_lead`, `instrumental_support`) count as one family, not separate independent models.
- Regression test commit: `c05b088fd02f9c3a2bec3134d912853ecc649808`; verifies a YourMT3 + Basic Pitch consensus at pitch 63 is not changed to pitch 64 by a theory suggestion.
- Python CI on the current test head passed on Python 3.10 and 3.11, including tests and Ruff: [run 49104701090](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49104701090).
- Full real-audio Ensemble run passed on the same head: [run 49104697262](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49104697262), artifact [16671929427](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49104697262). All three primary models ran on the 137.555-second MP3, with vocal/instrumental stem evidence.
- Reopened MIDI: 847 note events, exactly two tracks (578 RH / 269 LH), tempo 123.05 BPM. RH median gate 0.219 s, p90 0.268 s; LH median 0.430 s, p90 0.731 s. No notes longer than 2 s; peak polyphony 6 overall. These are structural diagnostics, not a musical-quality score.
- Vocal evidence retention: 315/430 strict same/one-octave matches (73.26%); 372/430 pitch-class alignments within two octaves (86.51%); all 13/13 evidence phrases have at least one broad pitch-class alignment. This is alignment to the system's own vocal-stem evidence, not ground-truth pitch accuracy.
- The previously problematic 78.944–79.068 s region now has pitch-class-aligned output. The vocal evidence at pitch 56 is arranged at pitch 80 (+24 semitones), consistent with the existing two-octave register-fit allowance; do not mistake this broad alignment for proof that the exact piano register is ideal. The short 77.20–77.346 s phrase is also broad-aligned.
- Compared with the preceding inspected artifact (842 exported notes, 579 RH / 263 LH; 73.12% strict, 85.42% broad, 12/13 broad phrases), the new artifact has 847 notes, 578 RH / 269 LH; strict retention 73.26%, broad alignment 86.51%, 13/13 broad phrases. This is a modest diagnostic improvement, not a proven musical breakthrough.
- Windows build from production commit `187f2801...` is still running at checkpoint [run 49104686335](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49104686335); PyInstaller packaging, GUI smoke test and updater/package uploads have not yet completed. Do not distribute a Windows package until all steps pass.
- Next: complete Windows build/smoke test; inspect any package artifact; then continue with the two-hand register split (LH currently reaches MIDI 64) and verify the arrangement against the source by actual listening before any final handoff. Do not increase density just to improve retention. Keep two tracks, crisp attacks, complete MP3 content, subdued LH accompaniment. PR #8 remains Draft/open/unmerged; NARAKA MIDI MASTER remains untouched.


## 2026-12-13 — Crisp support-note sustain cap (validation running)

- Full-song artifact [16671929427](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49104697262) exposed one right-hand harmony/support note lasting 1.095 s. Its evidence ledger showed a long Transkun sustain (about 2.30 s) merged with a much shorter YourMT3 event (about 90 ms). The existing crisp gate ceiling applied to melody/bass roles only, so this support note escaped it.
- Targeted correction in `src/gcl_transcriber/pianist.py`: crisp articulation now caps every non-bass voice (melody, harmony and inner voice) at 1.9 beats; bass remains capped at 2 beats. This does not extend short notes, alter pitch, or change the two-hand layout.
- Regression test added in `tests/test_pianist.py` using the observed long harmony-support case.
- Production commit: `34423e046dcc7855b2d08e310a7b74fe9ae27c76`; regression test commit: `d40bfa7ab5e0a1ecdce0aab7fdc6ceae20d01ccf`.
- Windows build workflow now contains a direct smoke assertion for the crisp support-note gate: `21ece6d04ca9bd407b776a23d0cd7af96aa881f9`.
- Current Python CI run [49106347018](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49106347018), fresh three-model real-audio run [49106293894](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49106293894), and Windows build [49106347047](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49106347047) are running. The Windows workflow includes backend/resource verification, the new gate assertion, packaged GUI startup/single-instance smoke test, and both package uploads.
- Acceptance: Python 3.10/3.11 + Ruff must pass; full MP3 artifact must be reopened to verify the long support-note tail is capped without harming natural holds, source phrase alignment, RH/LH balance or repeated attacks; Windows build and GUI smoke test must pass. No MIDI or installer is approved yet.
- PR #8 remains Draft/open/unmerged. Keep the original MP3 as content authority, exactly two piano tracks, crisp attacks and restrained LH. NARAKA MIDI MASTER remains untouched.


## 2026-12-13 — Piano-hand register diagnostics refined

- Reopened full-song artifact [16673790501](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49106293894): 843 exported MIDI events, exactly two tracks (590 RH / 253 LH), 123.05 BPM.
- The previously targeted long harmony event at 86.228 s is 0.918 s in the exported MIDI, within the 1.9-beat Crisp cap (~0.926 s). No exported event exceeds 1 second. The evidence ledger still preserves the original long model evidence for auditability; the export is what receives the piano gate.
- The LH track has 28/253 notes above middle C (MIDI 60), 11.1%; its highest pitch is E4 (MIDI 64). These are not automatically errors: inspected examples are mostly supported by two or more independent model families and are plausible hand-crossing/chord tones. Do not clamp all notes to MIDI 60.
- Updated `diagnostics.py` to report `notes_above_middle_c` and `notes_above_middle_c_ratio`; it now warns for persistent crossover (>25% of that hand) or excursions above G4 (MIDI 67), rather than warning on any single note above C4. This distinguishes normal occasional crossover from likely register drift.
- Added regression tests for occasional crossover, frequent crossover, and existing abnormal cases. Source commit `2728dfb`; tests `3a3ec34`; threshold boundary correction `a98d6b0`.
- Latest validation at head `a98d6b075050e1f47e55440ae43d4fab2afff5d1`: Python CI, Windows build and fresh full-song ensemble run are in progress: [Python CI](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49107772130), [Windows build](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49107768761), [real-audio run](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49107768778). Earlier Windows run was cancelled by subsequent source commits before packaging; no Windows deliverable has passed yet.
- Acceptance still requires Python 3.10/3.11 + Ruff, a fresh MP3 artifact verifying the updated diagnostic and articulation without damaging phrases/retriggers, and a complete Windows build + GUI smoke test. No interim MIDI is approved for handoff.
- Keep exactly two piano tracks; MP3 remains the source-content authority; no forced left-hand octave clamp. PR #8 remains Draft/open/unmerged. NARAKA MIDI MASTER remains untouched.


---

## Continuation checkpoint — 2026-12-13 (Windows package built; diagnostic wording corrected)

- Windows workflow [49107768761](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49107768761) succeeded on source commit `a98d6b075050e1f47e55440ae43d4fab2afff5d1`: all three AI backends and Transkun resources verified, full Windows application built, packaged GUI startup/model-enabled smoke test passed, and both portable-app (about 3.09 GB) and lightweight-update (about 50 MB) artifacts uploaded. This proves packaging/startup, not local GPU performance or musical quality. The package predates the subsequent diagnostic wording-only fix.
- Python CI and the real-audio workflow both failed at unit tests before the full MP3 transcription stage. The same two assertions failed on Python 3.10 and 3.11: the hand-crossover warnings contained the English track label but omitted the Vietnamese phrase `tay trái` expected by tests. The crossover calculation itself and the >25% / above-G4 rule were not the failure.
- Corrected the user-facing warning to explicitly label `tay trái` and corrected the nearby threshold comment to say >25%, commit `57d43e933d547413fd3f78ed1d799700a42b0d22`. This is a wording/comment correction only; it does not alter note generation or arrangement.
- Fresh CI and real-audio workflows triggered by this fix must pass before accepting another sample. The previous real-audio attempt [49107768778](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49107768778) did not reach transcription because the unit-test gate failed.
- Next: verify fresh Python 3.10/3.11 CI, then rerun the complete committed MP3 with all three models; inspect the actual two-track MIDI, phrase coverage, RH/LH balance, articulation and diagnostic warnings. Rebuild the Windows package from the corrected head after tests pass. Do not hand off the earlier package as the latest release.
- PR #8 remains draft/open against `development`; do not merge. NARAKA MIDI MASTER remains untouched.


---

## 2026-12-13 — Validation recovery and fresh ensemble sample accepted for structural review

- Fixed the Vietnamese left-hand warning assertion in commit `57d43e933d547413fd3f78ed1d799700a42b0d22`; Python CI now passes on both Python 3.10 and 3.11 with lint passing: [run 49111973378](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49111973378) and [run 49111977453](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49111977453).
- Fresh full-song three-model transcription passed all unit tests, ran YourMT3 + Basic Pitch + Transkun, transcribed the committed 137.555 s MP3 and uploaded [artifact 16676090988](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49111958418).
- Reopened the exported MIDI: exactly 2 piano tracks, 848 events (576 RH / 272 LH), 123.05 BPM; median note duration 0.268 s; no exported note exceeds 1 s; 5 notes are <=45 ms; peak polyphony 6. RH median note duration 0.224 s and LH 0.430 s. These are structural checks, not proof of musical correctness.
- Vocal evidence ledger: 432 vocal evidence events; 319/432 (73.84%) retained at same or one-octave pitch; 372/432 (86.11%) pitch-class aligned within two octaves; all 13/13 phrases have broad pitch-class alignment. One single-note phrase is represented two octaves higher, so it falls outside the strict same/one-octave metric but is not absent from the broader alignment. These are internal consistency metrics, not ground truth.
- LH has 30/272 notes above middle C (11.0%); highest pitch MIDI 68 (G#4), which triggers the conservative high-excursion warning. Do not automatically octave-clamp: inspect musical context and model provenance first. The latest warning now explicitly says `tay trái`.
- Latest Windows build [run 49111958413](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49111958413) succeeded on the same corrected source-code commit: all three AI backends and Transkun resources verified, full Windows app built, packaged GUI startup/model-enabled smoke test passed, and portable app (~3.09 GB) plus lightweight update (~50 MB) uploaded. Artifacts: [portable app 16675654455](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49111958413) and [lightweight update 16675634101](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49111958413). This is a packaging/startup verification, not a claim of local GPU speed or final musical quality.
- Next work: review the one two-octave vocal phrase and the isolated G#4 LH excursion against source/model provenance; inspect whether rapid RH repeated attacks are musically justified; refine arrangement only when evidence supports it. Do not deliver a MIDI as final solely because CI and packaging pass.
- PR #8 remains Draft/open/unmerged. The MP3 remains content authority; keep exactly two piano tracks, restrained accompaniment and crisp but not clipped articulation. NARAKA MIDI MASTER remains untouched.


## 2026-12-13 — False-positive hand-crossing warning corrected

- Review of the fresh MIDI showed the only LH note above G4 was G#4 (MIDI 68) at 76.77 s. Its selected arrangement evidence labels it as harmony and it is supported by Basic Pitch, the instrumental-support stem and YourMT3. This is a plausible upper chord tone, not persuasive evidence of hand-register drift.
- Refined the conservative LH high-excursion threshold from above G4 to above G5 (MIDI >79), while retaining the persistent-crossover rule (>25%). Commit `05bd862242aea76417f277728ffafa5ca009b903`.
- Added regression tests proving an isolated G#4 upper chord tone at exactly 25% does not warn, while an isolated G#5 excursion does: commit `4355b70fcb9efab88965443a6503b99d472805ad`.
- This only changes structural diagnostics, not note selection, pitch, timing or MIDI content. Fresh Python CI and full-audio workflow must pass before the next package/sample is accepted.


## Continuation checkpoint — 2026-12-14 (post-register unison collision audit)

- Latest full-song ensemble artifact from run [49121029921](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49121029921), artifact `16680185465`, was downloaded and inspected locally. The three required model families ran; 849 exported note events were present across the two event-bearing piano parts (RH 578 / LH 271), at 123.05 BPM.
- The sidecar reports 434 vocal-evidence events: 323 strict same/one-octave matches (74.42%), 376 pitch-class alignments within two octaves (86.64%); all 11 detected phrases had broad pitch-class alignment. One isolated one-note phrase at 77.2s has a two-octave register shift and therefore is not counted in strict retention. These are internal alignment diagnostics, not ground-truth transcription accuracy.
- Audit found near-simultaneous same-pitch collisions after melody octave fitting: independent melody/support roles could land on one piano key within a few milliseconds. MIDI same-pitch overlap normalization then shortened one event to a 2.2ms fragment. This explains at least some of the suspicious short retriggers; it is not evidence that every rapid repeated note is wrong.
- Code commit `5093a4e33b1ac176335e84c77a28a0f3794c711c` adds a narrow post-register merge: only overlapping same-pitch notes within 10ms are combined, preserving later repeated attacks. Test commit `b519d0c73c3f934bd1b8ff4b36a8d1ae25ad3dd5` adds coverage for octave-fit unison collisions and distinct 40ms retriggers.
- Python CI, Windows build, and both audio workflows on the prior code revision all passed (runs `49121055662`, `49121051978`, `49121009451`, `49121009423`, `49121029921`). The new post-register fix and tests are committed but still require fresh CI and full-song validation; do not treat the fix as accepted until those finish.
- Windows build artifact from run `49121009451`: portable app `16679673963` (~3.09GB), lightweight update `16679408099` (~50MB). Packaging/build passed; this is not a local GPU performance or musical-quality claim.
- PR #8 remains Draft/open/unmerged. Naraka MIDI Master remains untouched.

- Validation caught one test-expectation issue, not a product-code exception: crisp articulation had already shortened the longer support gate to 0.472s before the collision merge, while the first test expected the pre-articulation 0.480s. Corrected the expected value in commit `2318da6fbc2a261dd92c6a0d3466b103c53d37d0`.
- Further tightened the collision window from 25ms to 10ms in commit `fc7d72e857609fed9d9f42aa2fa3a222402f413e` so genuine very-fast repeated attacks are less likely to be collapsed. Added a 20ms reattack preservation test in commit `7fa58e599c7ced2bf81c7bb6ac19b60b8418037c`. Fresh CI, real-audio, and Windows-build validation is required for these final changes.


## Current validation update — 2026-12-14
- B3 register refinement is verified in full-song artifact from run [49245235318](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49245235318): source B3 at ~77.2 s exports as B4/MIDI 71 (not B5/MIDI 83). Actual MIDI and sidecar were inspected.
- Python 3.10/3.11 test and lint jobs passed on commit `5c95aa54eafdc3aba84c03a2facad5b5a34611ab`.
- Full-song output: 832 notes, exactly two event-bearing piano tracks (RH 573 / LH 259); RH median gate 0.222 s, LH 0.430 s; no notes over 2 s. Vocal-evidence alignment covers 11/11 phrases, but this is model-evidence alignment, not ground truth or proof of musical quality.
- Windows build run [49245217320](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49245217320) has passed all backend/resource checks, full application build, packaged GUI/model-enabled smoke test and lightweight update packaging. Lightweight update artifact `16731514133` was inspected; it is an EXE-only patch requiring the existing `_internal` folder, not a standalone installer.
- The portable Windows application artifact upload is still in progress. Do not mark the build fully complete or publish the portable package until the workflow concludes.
- Latest detailed checkpoint: `PROJECT_CONTROL/CHECKPOINT_2026-12-14_B3_VALIDATION.md`.
- Musical quality remains pending human audition. Preserve exactly two piano parts, source-led phrase content, concise attacks and subdued LH; do not infer quality from structural metrics.


## Continuation checkpoint — 2026-12-14 (rapid re-attack diagnostics and Windows package verified)

- Diagnostic implementation commit: `4f8af4c8414970928657cc73375293b3aed414af`. Regression tests: `e981a3acc1456bcb12ff689231d64325bccfe9f5`. Added separate onset-to-onset repeated-attack counts and same-pitch overlap counts (>10 ms), so short genuine retriggers are no longer conflated with overlapping gates. A warning is emitted for same-pitch gate overlaps.
- Python CI run [49252305051](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49252305051) completed successfully on both Python 3.10 and 3.11. Full-song Ensemble run [49252304979](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49252304979), artifact `16735750999`, completed successfully; downloaded and inspected the MIDI and sidecars.
- Verified full-song result: 137.555 s source, 844 exported MIDI events on exactly two event-bearing piano tracks (RH 574 / LH 270), tempo 123.05 BPM. RH median gate 0.224 s / p90 0.268 s, peak polyphony 4; LH median gate 0.430 s / p90 0.731 s, peak polyphony 4. No same-pitch overlaps over 10 ms. Onset-pair counts within 120 ms: RH 17, LH 6. These are diagnostic counts, not automatically errors. Left hand has 30/270 notes above MIDI 60 (11.1%); this remains an occasional-crossing review item, not a reason to clamp pitches blindly.
- All three model families ran on the full mix; vocal and instrumental stem passes contributed evidence. The sidecar reports 2,439 fused events before pianist arrangement and 844 exported notes. RMS source-activity coverage is 180/180 windows, but this is coarse activity coverage only—not proof of melody/phrase accuracy. The run used no reference MIDI.
- Windows build [49252284057](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49252284057) completed successfully: full Windows application build, packaged GUI/model-enabled smoke test, lightweight update package, and portable app artifact upload all passed. Portable artifact `16736925119` is about 3.09 GB; lightweight update artifact `16734618761` is about 50.2 MB. The lightweight update is an in-place EXE update and must not be presented as a standalone installer. Download from the Actions run page.
- This milestone improves diagnostics and confirms packaging; it does not change the music-generation algorithm and is not a musical-quality breakthrough. The MIDI has not been auditioned here and is not accepted as final. Next: phrase-level source-to-melody contour audit, LH chord/root support and dynamics, inspect the sparse pedal events before changing pedal logic, and check source tail coverage. Preserve exactly two piano parts, crisp distinct attacks, source-led content, and restrained LH density.
- PR #8 remains Draft/open/unmerged against `development`. NARAKA MIDI MASTER remains untouched.


## Latest continuation — 2026-12-14 (rapid re-attack preservation)

- Attack-aware re-attack preservation and same-pitch rhythm-grid protection are committed. Current branch head: `c90cb1ffa732cf41568bdf316a59e5b5976bcb65`; the latest commit adds tests only after the production-code commit `0e89506e631ffc8999b140cde1177fcc64e2b6ee`.
- Python CI passed on Python 3.10 and 3.11 (runs [49286385143](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385143), [49286389712](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286389712)).
- Full-song three-model + Demucs conversion passed on exact head `c90cb1f` (run [49286385186](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385186)); artifact [16752765433](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286385186/artifacts/16752765433) was downloaded and inspected.
- Result: 836 notes on exactly two piano tracks (RH 572 / LH 264), 123.0469 BPM. RH median gate 0.219 s / p90 0.268 s; LH median 0.430 s / p90 0.731 s. Same-pitch onset pairs within 120 ms: RH 18 / LH 7; same-pitch gate overlaps >10 ms: zero on both tracks. These rapid pairs need listening/source verification and are not automatically good or bad.
- All three model families contributed to the 2,425 fused events; vocal/instrumental stem evidence also contributed. Vocal-evidence alignment: 355/430 strict same/one-octave matches and 370/430 pitch-class matches within two octaves; 11/11 evidence phrases retained something. These are internal evidence-alignment diagnostics, not ground truth.
- Windows build [49286374447](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49286374447) passed packaged GUI startup and single-instance smoke test from production-code commit `0e89506`; latest `c90cb1f` adds tests only. Portable artifact `16753567798` (~2.88 GiB); lightweight updater `16751569541` (~47.9 MiB), EXE-only and requires existing `_internal`.
- Important unresolved musical review: 74–84 s remains dense/repetitive in RH (notably repeated pitches around MIDI 71/73 and later 80). Provenance is mixed vocal/instrumental; do not blindly suppress notes or clamp register. Also inspect the final source tail and LH chord/root support.
- No human audition or ground-truth comparison has accepted this MIDI. CI, full-song processing and GUI smoke tests do not establish musical quality.
- Detailed checkpoint: `PROJECT_CONTROL/CHECKPOINT_2026-12-14_RAPID_REATTACK_VALIDATION.md`.
- PR #8 remains Draft/open/unmerged against `development`; Naraka MIDI Master remains untouched.

## Continuation checkpoint — 2026-12-15 (Graphify non-blocking; validation audit)

- User explicitly relaxed the Graphify prerequisite: if installation/execution is blocked by DNS/network, skip Graphify and continue normal engineering. Apply Graphify only after network/DNS is healthy. Never fabricate graph output.
- Reviewed the current src/gcl_transcriber/pianist.py implementation. It preserves same-pitch re-attacks when two independent primary model families agree; the minimum spacing is 100 ms for bass and 55 ms for melody (or the configured onset tolerance if larger). Basic Pitch full/stem views remain one family. Existing transient evidence remains an additional route for preserving attacks.
- Exact PR head 47d63a6ef05fc7ba76242cc1943e9308ebc63a2b: Python CI PR run [49322917503](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322917503) completed successfully.
- Full-song three-model run [49322655134](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322655134) and Windows Ensemble build [49322655025](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49322655025) both completed successfully on production-code commit c217ddac2b3a9592878cbed50a6283918952172c, not the exact latest PR head. Their artifacts are available: MIDI/diagnostics 16773864128; portable Windows app 16775851382 (~3.09 GB); lightweight EXE-only update 16775780600 (~50 MB; requires existing _internal folder).
- Do not claim the audio artifact is musically accepted: no human audition/ground-truth score is recorded. Preserve two piano tracks, source-faithful structure, concise attacks and restrained left hand.
- Next gate: run full-song ensemble and Windows packaging from the exact current PR head after the latest test-only commits, then inspect the actual MIDI/sidecar and obtain listening feedback. Keep PR #8 Draft/unmerged. NARAKA MIDI MASTER remains untouched.
## 2026-12-15 — MIDI artifact audit (run 49322655134)

- Downloaded and parsed artifact 16773864128 (`Du_Thien_Te_Ensemble.mid`, `.json`, `.analysis.json`) rather than relying only on workflow success.
- Output: 740 notes, exactly two piano tracks, 123.05 BPM, 134.67s MIDI duration. RH 578 notes (pitch 56–90; median pitch 75; median gate 0.222s; p90 0.268s; peak polyphony 3). LH 162 notes (pitch 42–64; median pitch 49; median gate 0.368s; p90 0.731s; peak polyphony 3). Only five notes are <=45ms; none exceed 2s.
- RH contains 20 adjacent same-pitch onset pairs within 120ms; LH contains 3. There are zero same-pitch overlapping pairs >10ms in either track. These short repeats are candidates for source/listening review, not automatic errors.
- Critical diagnostic: source activity coverage is 180/180 windows, but the report explicitly defines this as coarse any-MIDI activity coverage, not melody/phrase accuracy. There is no reference MIDI in this run. Do not present 100% coverage as transcription accuracy.
- Compared with the earlier two-track pianist report in the Library (V3 report: RH 490 notes, pitch 56–80; LH 190 notes, pitch 30–57; RH median gate 0.213s, LH median 0.213s), the current ensemble arrangement has a much higher RH ceiling (90), a higher LH floor/ceiling (42–64), 88 more RH notes and 28 fewer LH notes. This is a diagnostic comparison between two generated candidates, not ground truth. Do not apply a blanket octave shift; audit hand routing and source-role assignment against actual vocal/instrumental evidence first.
- Next engineering focus: compare role labels to exported hand assignment; investigate why bass/LH notes are sparse and elevated while RH absorbs extra upper-register events; inspect LH long gates and repeated-note pairs. Preserve the two-track cap and source-faithful notes. Do not claim a musical breakthrough without listening/reference validation.