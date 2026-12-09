# GIA CAT LINH — AI MUSIC TRANSCRIBER
## Project Control Center

This folder is the persistent source of truth for project planning and continuity. Read these files before continuing work in a new ChatGPT conversation or after a context/session limit.

- [Roadmap](ROADMAP.md): planned phases and acceptance criteria.
- [Current status](STATUS.md): latest verified code state, outstanding checks, and next action.
- [Development handoff](../docs/DEVELOPMENT_HANDOFF.md): product boundaries, architecture decisions, hardware constraints, and prior history.

## Non-negotiable project boundary

This repository is **GIA CAT LINH – AI MUSIC TRANSCRIBER**, a standalone MP3/WAV-to-MIDI application. It is not NARAKA MIDI MASTER.

- Work only in this repository and its `development` branch unless explicitly instructed otherwise.
- Never edit, merge, rename, or integrate the NARAKA MIDI MASTER project.
- Do not describe a build as ready until the correct three-model Windows package has been built and verified.
- Keep this control center updated whenever architecture, status, tests, packaging, or priorities change.

## Product target

One audio input → all three models analyze the same audio → evidence fusion and Pianist Intelligence Engine → one editable MIDI → Piano Roll, playback/preview, and MIDI export.

Required models: **YourMT3+ + Basic Pitch + TransKun V2**. Run sequentially when practical to fit a 6 GB GPU. A missing, failed, or empty model must fail the ensemble clearly; never silently downgrade to one model.
