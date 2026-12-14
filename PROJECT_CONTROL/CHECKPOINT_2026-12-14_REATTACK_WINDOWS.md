# Checkpoint — 2026-12-14: rapid re-attack diagnostics and Windows package

## Scope
- Repository: `linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER`
- Branch: `feature/ai-remake-intelligence`
- PR #8 stays Draft/open/unmerged; base `development`.
- This is the AI Music Transcriber only. Do not modify Naraka MIDI Master.

## Verified code and tests
- Diagnostic code: `4f8af4c8414970928657cc73375293b3aed414af`.
- Regression tests: `e981a3acc1456bcb12ff689231d64325bccfe9f5`.
- New per-track metrics distinguish same-pitch onset pairs within 120 ms from same-pitch overlaps exceeding 10 ms. Genuine fast retriggers can exist without overlapping gates; only the latter triggers the new warning.
- Python CI [49252305051](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49252305051): Python 3.10 and 3.11 passed.

## Full-song audit
- Ensemble run [49252304979](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49252304979), artifact `16735750999`, downloaded and inspected.
- Source: 137.555 s; tempo estimate 123.05 BPM; 844 exported note events on exactly two event-bearing piano tracks.
- RH: 574 notes, pitch 61–90, median gate 0.224 s, p90 0.268 s, peak polyphony 4, 17 same-pitch onset pairs within 120 ms, zero same-pitch overlaps >10 ms.
- LH: 270 notes, pitch 36–64, median gate 0.430 s, p90 0.731 s, peak polyphony 4, 6 same-pitch onset pairs within 120 ms, zero same-pitch overlaps >10 ms. 30/270 LH notes are above MIDI 60 (11.1%); occasional crossings are not automatically errors.
- All three model families ran on the full mix; vocal and instrumental stem passes contributed evidence. There were 2,439 fused events before arrangement. No reference MIDI was used.
- RMS activity coverage is 180/180 windows, but this only indicates coarse source activity and does not establish melody or phrase accuracy.

## Windows package
- Windows run [49252284057](https://github.com/linhnhimdzno1-web/GIA-CAT-LINH-AI-MUSIC-TRANSCRIBER/actions/runs/49252284057) passed the full app build, packaged GUI/model-enabled smoke test, lightweight update packaging and artifact uploads.
- Portable artifact: `16736925119`, ~3.09 GB.
- Lightweight update: `16734618761`, ~50.2 MB. This is an in-place EXE patch that requires the existing runtime folder; it is not a standalone installer.

## Important caveat and next steps
This milestone improves diagnostics and confirms Windows packaging; it does not change transcription/arrangement logic and does not prove musical quality. The MIDI has not been auditioned here and is not accepted as final.

Next engineering work:
1. Audit phrase-level source-to-exported melody contour, especially register consistency; do not use blind octave clamping.
2. Review LH root/chord support, crossings and dynamics while keeping LH subordinate.
3. Inspect why pedal events are sparse before changing pedal logic; do not add pedal mechanically.
4. Check source outro/tail coverage before deciding whether any notes are missing.
5. Preserve exactly two piano parts, crisp distinct repeated attacks, source-led content and bounded density.

The user's PC minimum baseline remains Xeon E3-1270 v3, GTX 1660 Ti 6 GB, 16 GB DDR3, Windows 10; ensure the app remains viable on this baseline. PR #8 remains Draft/open/unmerged.