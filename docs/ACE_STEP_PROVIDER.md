# ACE-Step cover provider

The experimental remake branch now has a provider adapter for a separately running local ACE-Step HTTP API.

## Local service contract

Start ACE-Step 1.5's local API server separately and configure its base URL (default `http://127.0.0.1:8001`). If API authentication is enabled, set `ACESTEP_API_KEY` in the environment. The adapter uses only Python's standard library; it does not download model weights or silently call a hosted endpoint.

## Source-conditioned cover request

The adapter submits the original audio as multipart `src_audio` with `task_type=cover`, uses a fixed seed, requests WAV output, and polls the documented `/query_result` endpoint. It writes the candidate to a new output path and creates a sidecar `.remake.json` containing input/output SHA-256 hashes, model, settings, task ID and provider result.

Default candidate settings are `acestep-v15-turbo`, 8 inference steps, fixed seed, and cover strength 1.0. These are reproducibility/starting settings, not a claim of melody preservation. The ACE-Step API documents cover mode and source-audio upload; it also states that the 5Hz LM is skipped for cover tasks. Therefore, do not expect the small LM to repair melody copying in this mode.

## Safety and quality

- Original audio is never overwritten.
- The generated file is only a candidate; run the source-vs-candidate identity gate and lead-contour validation before transcription.
- Keep every seed and manifest for A/B comparison.
- If the candidate changes the lead melody, reject it and use the original De-Echo route.
- The adapter is not wired into the desktop default pipeline yet.

Official API reference: https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/API.md
