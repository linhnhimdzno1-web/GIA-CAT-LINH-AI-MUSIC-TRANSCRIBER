# Vocal Front-End — Dry Lead Extraction

## Why this stage exists

The initial Unblend pass separates the full mix into a vocal stem and an instrumental stem. A vocal stem can still contain room reverb, delay-like tails, and other vocal ambience. The MIDI lead detector can mistake repeated tails for additional events or let them blur note onsets.

The experimental pipeline therefore adds a second, dedicated de-reverb stage **after** Unblend and **before** Dettato:

1. Unblend creates the original vocals and instrumental stems.
2. UVR's `UVR-De-Reverb-aufr33-jarredou.pth` model creates two named components:
   - `Dry`: the dry/foreground vocal candidate. This is the only vocal file passed to Dettato for melody transcription.
   - `No Dry`: the paired residual. It is saved separately for listening and diagnostics; it is never added back to the dry voice and never used as the melody source.
3. The instrumental stem remains unchanged and is still used for accompaniment/harmony evidence.
4. The final MIDI arrangement remains a separate, source-aware pianist stage.

## Files

- `vocals.wav`: original Unblend vocal stem, retained for A/B comparison.
- `vocals_dry.wav`: de-reverberated lead-vocal candidate used by Dettato.
- `vocal_reverb_residual.wav`: secondary No Dry output, retained separately.
- `vocal_cleanup_report.json`: model, duration, stem names and signal diagnostics.

## Important limitations

The secondary output is a model residual, not a certified isolated reverb-only stem. The dry output is a model-selected dry-vocal candidate, not a guarantee that every backing voice, doubled take, delay repeat or instrument bleed has been removed. The model is intended to reduce reverb/echo-like tails; its effectiveness must be judged by listening to this song.

Do not forcefully gate or truncate the dry vocal to make it sound close-miked. That can erase consonant releases, breath detail, quiet syllables and note tails. Do not normalize the residual into the dry file. Keep both outputs time-aligned and preserve the original Unblend vocal for A/B review.

## Model and runtime

- Model filename: `UVR-De-Reverb-aufr33-jarredou.pth`.
- Runtime: `audio-separator==0.49.1`.
- The model is downloaded into the Actions worker's model cache at runtime; model weights are not committed to this repository.
- The model registry identifies the primary stem as `Dry`; code fails loudly if the model does not return explicit Dry and No Dry/Reverb outputs.
- Credit: UVR / Audio Separator project and the model contributors. Review model-weight licensing before redistributing weights inside a commercial package.

## Acceptance checks

A real-audio experiment is considered technically valid only when both stems:
- decode as finite, non-empty audio;
- preserve the input sample rate and stereo channels;
- remain within 50 ms of the input duration;
- are saved independently without mixing the residual back into the dry stem.

Those checks validate format and alignment, not perceived vocal quality. A human A/B listening check is still required before claiming that the main voice is clearer.
