"""Signal-based audio-to-piano analysis pipeline.

This is a transparent CPU baseline, not a claim of studio-grade polyphonic
transcription. It extracts stable pitch evidence, estimates tempo and optional
chords, then delegates musical reduction and arrangement to Pianist Intelligence.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import librosa
import numpy as np

from .audio import load_audio
from .midi import save_midi_verified
from .pianist import (
    ArrangementOptions,
    ChordEvidence,
    NoteEvidence,
    ReductionReport,
    arrange_as_piano,
    reduce_to_musical_essentials,
)


@dataclass(frozen=True)
class TranscriptionResult:
    midi_path: Path
    tempo_bpm: float
    duration_seconds: float
    detected_notes: int
    exported_notes: int
    detected_chords: int
    reduction: ReductionReport
    warnings: tuple[str, ...]


def _pitch_evidence(samples: np.ndarray, sr: int) -> list[NoteEvidence]:
    """Extract conservative predominant-pitch note segments using piptrack."""
    hop = 256
    spectrum = np.abs(librosa.stft(samples, n_fft=4096, hop_length=hop))
    pitches, magnitudes = librosa.piptrack(
        S=spectrum, sr=sr, n_fft=4096, hop_length=hop,
        fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7"),
        threshold=0.12,
    )
    peak_bins = np.argmax(magnitudes, axis=0)
    frame_mag = magnitudes[peak_bins, np.arange(magnitudes.shape[1])]
    frequencies = pitches[peak_bins, np.arange(pitches.shape[1])]
    midi_float = librosa.hz_to_midi(np.maximum(frequencies, 1e-6))
    midi_pitch = np.rint(midi_float).astype(int)
    valid = (frequencies > 0) & (frame_mag > max(float(frame_mag.max()) * 0.035, 1e-5))
    # Suppress octave/pitch flicker with a short median filter.
    from scipy.ndimage import median_filter
    midi_pitch = median_filter(midi_pitch, size=5)
    valid = median_filter(valid.astype(np.uint8), size=3).astype(bool)
    frame_times = librosa.frames_to_time(np.arange(len(midi_pitch)), sr=sr, hop_length=hop)
    notes: list[NoteEvidence] = []
    active_pitch: int | None = None
    start = 0
    values: list[float] = []

    def finish(stop: int) -> None:
        nonlocal active_pitch, values, start
        if active_pitch is not None and values:
            begin_time = float(frame_times[start])
            end_time = float(frame_times[max(start, stop - 1)] + hop / sr)
            if end_time - begin_time >= 0.075:
                confidence = float(np.clip(np.median(values), 0.0, 1.0))
                notes.append(NoteEvidence(
                    pitch=int(active_pitch), start=max(0.0, begin_time),
                    end=end_time, confidence=confidence,
                    velocity=int(np.clip(48 + confidence * 70, 1, 127)),
                    salience=confidence,
                ))
        active_pitch = None
        values = []

    for i, pitch in enumerate(midi_pitch):
        current = int(pitch) if valid[i] and 36 <= pitch <= 96 else None
        strength = float(frame_mag[i] / (float(frame_mag.max()) + 1e-9))
        if current != active_pitch:
            finish(i)
            active_pitch = current
            start = i
            values = [strength] if current is not None else []
        elif current is not None:
            values.append(strength)
    finish(len(midi_pitch))
    return notes


def _estimate_chords(samples: np.ndarray, sr: int, tempo: float) -> list[ChordEvidence]:
    """Estimate conservative major/minor chord regions from chroma templates."""
    hop = 512
    chroma = librosa.feature.chroma_cqt(y=samples, sr=sr, hop_length=hop)
    if chroma.size == 0:
        return []
    templates: list[tuple[int, str, np.ndarray]] = []
    for root in range(12):
        for quality, intervals in (("major", (0, 4, 7)), ("minor", (0, 3, 7))):
            template = np.zeros(12, dtype=np.float32)
            template[list((root + x) % 12 for x in intervals)] = 1.0
            templates.append((root, quality, template))
    beat_seconds = 60.0 / max(tempo, 40.0)
    window = max(4, int(round(beat_seconds * 2 * sr / hop)))
    chords: list[ChordEvidence] = []
    for begin in range(0, chroma.shape[1], window):
        end = min(chroma.shape[1], begin + window)
        profile = np.mean(chroma[:, begin:end], axis=1)
        norm = float(np.linalg.norm(profile))
        if norm < 1e-5:
            continue
        scores = [(float(np.dot(profile, t) / (norm * np.linalg.norm(t))), r, q)
                  for r, q, t in templates]
        scores.sort(reverse=True)
        score, root, quality = scores[0]
        # Require a useful margin over the runner-up to avoid fabricated harmony.
        margin = score - scores[1][0]
        if score >= 0.58 and margin >= 0.025:
            start_time = float(librosa.frames_to_time(begin, sr=sr, hop_length=hop))
            end_time = float(librosa.frames_to_time(end, sr=sr, hop_length=hop))
            chords.append(ChordEvidence(start_time, max(end_time, start_time + 0.1),
                                        root, quality, min(1.0, score)))
    return chords


def transcribe_audio(
    audio_path: str | Path,
    output_path: str | Path,
    *,
    level: str = "balanced",
    use_chords: bool = True,
) -> TranscriptionResult:
    """Analyze local audio and write a verified editable piano MIDI."""
    audio = load_audio(audio_path, sample_rate=22050)
    samples = audio.samples
    tempo_values = librosa.feature.tempo(y=samples, sr=audio.sample_rate, aggregate=np.median)
    tempo = float(np.clip(tempo_values[0] if len(tempo_values) else 100.0, 40.0, 220.0))
    raw_notes = _pitch_evidence(samples, audio.sample_rate)
    selected, report = reduce_to_musical_essentials(raw_notes, level=level)
    chords = _estimate_chords(samples, audio.sample_rate, tempo) if use_chords else []
    midi = arrange_as_piano(
        selected, chords,
        options=ArrangementOptions(level=level, tempo_bpm=tempo, accompaniment="broken"),
    )
    destination = save_midi_verified(midi, output_path)
    exported = sum(len(track.notes) for track in midi.instruments)
    warnings = (
        "Bản phân tích hiện dùng tín hiệu phổ và pitch tracking; âm thanh nhiều nhạc cụ có thể bị lẫn nốt.",
        "Hợp âm chỉ được thêm khi độ tin cậy đủ cao; đây chưa phải mô hình AI đa âm chuyên sâu.",
    )
    return TranscriptionResult(destination, tempo, audio.duration_seconds,
                               len(raw_notes), exported, len(chords), report, warnings)
