# Vocal Front-End — Lead Voice Without Echo

## Why this stage exists

The initial Unblend pass separates the full mix into a vocal stem and an instrumental stem. A vocal stem may still contain delay repeats, room echo, and reverb tails. Those reflections can blur syllable boundaries and create false or prolonged pitch evidence.

The experimental pipeline therefore adds a dedicated **De-Echo + De-Reverb** stage after Unblend and before Dettato:

1. Unblend creates the original vocals and instrumental stems.
2. The UVR FoxJoy `UVR-DeEcho-DeReverb.onnx` model splits the isolated vocal stem into:
   - `No Reverb`: the model's foreground/no-reverb candidate. This is saved as `vocals_dry.wav` and is the only vocal file passed to Dettato for melody transcription.
   - `Reverb`: the complementary residual, saved as `vocal_reverb_residual.wav` for A/B listening.
3. The `Reverb` residual is never added back into the foreground candidate and never passed to Dettato.
4. The instrumental stem remains unchanged and is used for accompaniment/harmony evidence.
5. The pianist arrangement consumes the dry-vocal melody evidence and the original instrumental evidence separately.

## Model and implementation

- Model: `UVR-DeEcho-DeReverb.onnx` (No Reverb / Reverb).
- Publisher: [port-uvr-deecho-onnx](https://github.com/santiquiroz/port-uvr-deecho-onnx), pinned source commit `18fb966dfb3a2cd6097c7c2aa3f15d602b2b70f0`.
- Model release: [models-v1.1](https://github.com/santiquiroz/port-uvr-deecho-onnx/releases/tag/models-v1.1).
- Model SHA-256: `fe64dfbbeb744cf8a648a25a473ce319bbfb59771eac01f4ff47a77312839bd3`.
- Runtime: ONNX Runtime; vendored processing driver uses NumPy + SciPy and does not need PyTorch for this cleanup stage.
- Driver source is vendored under `src/gcl_transcriber/uvr_deecho/` with its upstream MIT license. The model graph is downloaded by CI and hash-verified; model weights are not committed to the repository.
- Model training attribution: FoxJoy / official UVR model repository. Review both upstream driver and model terms before redistributing in a commercial package.

The model is run at a conservative aggression setting of 5. This aims to reduce delay/reverb tails without using a hard noise gate, time-stretch, or manual tail truncation.

## Files

- `vocals.wav`: original Unblend vocal stem, retained for A/B comparison.
- `vocals_dry.wav`: UVR `No Reverb` foreground candidate, used by Dettato.
- `vocal_reverb_residual.wav`: UVR `Reverb` residual, retained separately.
- `instrumental.wav`: original Unblend instrumental stem, unchanged.
- `vocal_cleanup_report.json`: model name, SHA-256, runtime provider, aggression, signal diagnostics and source policy.

## Important limitations

The `No Reverb` stem is a model-selected foreground candidate, **not a guarantee of an isolated single singer**. Doubled vocals, backing voices, breaths, consonant tails, and instrumental bleed may remain. The complementary `Reverb` stem is a model residual, not a certified pure reverb-only track. The model's usefulness must be judged by listening to this song.

Do not gate or truncate the dry candidate aggressively to make it sound close-miked. That can erase consonant releases, breath detail, quiet syllables and meaningful note tails. Do not normalize the residual into the foreground. Keep both outputs time-aligned and preserve the original Unblend stem for A/B review.

The model's own parity tests and timing figures are engineering evidence about the ONNX port, not proof that this recording becomes clearer. A human A/B listening check is still required before claiming a successful vocal cleanup.

## Acceptance checks

A real-audio experiment is technically valid only when:
- model SHA-256 matches the pinned release asset;
- input is finite stereo audio at 44.1 kHz;
- both outputs are finite stereo audio with exactly the same frame count as the input;
- the original vocal stem and residual remain available for comparison;
- only `vocals_dry.wav` is sent to the vocal MIDI recognizer.

These gates validate integrity, channel layout and alignment. They do not measure perceived lead-vocal clarity.
