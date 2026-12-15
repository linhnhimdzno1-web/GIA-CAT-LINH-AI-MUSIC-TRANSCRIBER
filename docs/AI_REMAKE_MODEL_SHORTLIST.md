# AI Remake model shortlist

Research snapshot: 2026-12-10. Model claims below are upstream project claims, not independent benchmarks by GCL.

## First candidate: ACE-Step 1.5

Official repository: https://github.com/ACE-Music/ACE-Step-1.5

Why it is the first candidate to benchmark:
- MIT-licensed project and locally runnable inference.
- Exposes audio-reference/cover, repaint/edit and track-separation workflows.
- Its model documentation describes audio understanding metadata such as BPM, key/scale and time signature.
- The task documentation describes cover/edit modes, including a mode intended to preserve melody during lyric edits and a remix mode that changes melody.

Risks:
- A cover/remix model is not a guaranteed melody-preserving restoration model.
- The upstream model zoo describes melody-copy ability as model-size dependent; small LM variants are weaker than larger ones.
- The larger XL DiT variant has a substantially higher VRAM requirement. The user's GTX 1660 Ti has 6 GB VRAM, so do not assume the XL variant will fit.
- The project advertises a low-VRAM configuration for some variants, but actual memory use depends on model pair, precision, offload, CUDA/PyTorch versions and sequence length. Benchmark on target hardware before integration.

Decision:
- Prototype a small/base ACE-Step 1.5 configuration as a candidate provider, with CPU offload if supported.
- Do not make it the default or bundle large checkpoints until a measured test proves it can preserve the lead contour and section timing on GCL's sample.
- Keep the original and current De-Echo routes as A/B controls.

## Evaluation protocol before adoption

For the Dữ thiên tề sample, generate no fewer than three fixed-seed candidates with the same source and configuration. Record model/version, seed, settings, runtime, peak VRAM and output hashes. Evaluate:
1. Key and chroma identity.
2. Lead melody contour and semitone agreement, not just global key.
3. Phrase/onset timing and tempo drift.
4. Section order and coverage.
5. Vocal activity and separation leakage.
6. Listening comparison against original and current dry-vocal stem.
7. Downstream MIDI quality, including note count, duration distribution, false notes and pianist listenability.

A candidate only advances when it improves vocal intelligibility without materially changing the source melody. A high quality score or a clean-sounding output alone is not enough.

## Official references

- ACE-Step 1.5 repository and license: https://github.com/ACE-Music/ACE-Step-1.5
- ACE-Step inference task guide: https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/INFERENCE.md
