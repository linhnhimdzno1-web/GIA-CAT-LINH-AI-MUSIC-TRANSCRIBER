# Running the experimental ACE-Step remake route

This is an opt-in developer prototype. It requires ACE-Step 1.5 and its local API server to be installed and running separately. It does not ship or download model weights and does not call a hosted service.

## Recommended 6 GB GPU setup

Follow ACE-Step's official Windows installation guide and use the 2B Turbo configuration with LM disabled / full CPU offload as recommended for GPUs at or below 6 GB VRAM. Do not attempt the XL 4B model on a 6 GB GPU.

Start the ACE-Step API server using its official launch instructions, then confirm the API is reachable at `http://127.0.0.1:8001`. If authentication is enabled, set `ACESTEP_API_KEY`. Optionally set `ACESTEP_API_URL` to a different local URL.

## Run one faithful candidate

After installing this project in its virtual environment:

```powershell
gcl-remake-ace-step "D:\Music\original.mp3" "D:\Music\candidate.wav" --bpm 123 --key "A minor" --seed 20261210
```

The original is read-only. The output is written to a separate WAV and a companion `.remake.json` manifest containing the source/output SHA-256, model settings, seed and provider task ID.

You can also run it as a Python module:

```powershell
python -m gcl_transcriber.remake_cli "D:\Music\original.mp3" "D:\Music\candidate.wav"
```

## Important

ACE-Step's cover task is source-conditioned but is not a guaranteed note-for-note restoration. The task skips the 5Hz LM. The generated WAV must be compared with the original and current De-Echo stems; do not transcribe it until the identity and lead-melody checks accept it.
