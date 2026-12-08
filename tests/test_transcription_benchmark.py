"""Synthetic audio-to-note regression checks.

These tests measure only controlled tones. They are not a substitute for
real-recording benchmarks with aligned reference MIDI.
"""
import numpy as np

from gcl_transcriber.transcription import _pitch_evidence


def _render_phrase(sample_rate: int = 22050) -> tuple[np.ndarray, list[tuple[int, float, float]]]:
    events = [
        (48, 0.20, 0.62),
        (60, 0.82, 1.24),
        (64, 1.44, 1.86),
        (72, 2.06, 2.48),
    ]
    duration = 2.8
    audio = np.zeros(round(duration * sample_rate), dtype=np.float32)
    for pitch, start, end in events:
        begin = round(start * sample_rate)
        stop = round(end * sample_rate)
        time = np.arange(stop - begin, dtype=np.float32) / sample_rate
        frequency = 440.0 * 2.0 ** ((pitch - 69) / 12.0)
        # A soft attack/release avoids unrealistic hard discontinuities.
        envelope = np.ones_like(time)
        ramp = max(1, round(0.025 * sample_rate))
        envelope[:ramp] = np.linspace(0.0, 1.0, ramp, dtype=np.float32)
        envelope[-ramp:] = np.linspace(1.0, 0.0, ramp, dtype=np.float32)
        audio[begin:stop] += 0.35 * envelope * np.sin(2 * np.pi * frequency * time)
    return audio, events


def test_synthetic_phrase_recovers_pitch_and_approximate_onsets():
    sample_rate = 22050
    audio, expected = _render_phrase(sample_rate)
    detected = _pitch_evidence(audio, sample_rate)

    matched = 0
    for pitch, start, _end in expected:
        candidates = [
            note for note in detected
            if note.pitch == pitch and abs(note.start - start) <= 0.12
        ]
        if candidates:
            matched += 1

    # Controlled, isolated tones should be a strong baseline. Real mixed music
    # is intentionally held to a separate, as-yet-unbuilt reference benchmark.
    assert matched >= 3
