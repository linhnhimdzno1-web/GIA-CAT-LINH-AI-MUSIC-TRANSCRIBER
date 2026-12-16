"""Strict three-model audio-to-piano transcription and arrangement pipeline.

The user-facing workflow requires YourMT3+, Basic Pitch and TransKun V2 to
process the same audio and contribute evidence to one MIDI. Specialist and
spectral adapters remain internal development/test paths, never silent
fallbacks for a failed ensemble. Pianist Intelligence arranges fused evidence.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import librosa
import numpy as np
import pretty_midi

from .audio import load_audio
from .midi import save_midi_verified
from .music_theory import MusicTheoryReport, analyze_music_theory
from .phrase_analysis import PhraseAnalysisReport, analyze_phrases
from .pianist import (
    ArrangementOptions,
    ChordEvidence,
    NoteEvidence,
    ReductionReport,
    apply_audio_guided_dynamics,
    arrange_as_piano,
    reduce_to_musical_essentials,
    select_melodic_line,
)
from .rhythm import RhythmReport, analyze_rhythm
from .section_analysis import SectionAnalysisReport, analyze_sections
from .vocal_guidance import VocalGuidanceReport, analyze_vocal_guidance
from .voice_leading import VoiceLeadingReport, analyze_voice_leading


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
    backend: str
    music_theory: MusicTheoryReport | None = None
    rhythm: RhythmReport | None = None
    phrase_analysis: PhraseAnalysisReport | None = None
    section_analysis: SectionAnalysisReport | None = None
    voice_leading: VoiceLeadingReport | None = None
    vocal_guidance: VocalGuidanceReport | None = None


# Keep the heavyweight YourMT3 checkpoint resident between files. Loading it
# repeatedly can cost minutes and unnecessarily allocate/free GPU memory.
_YOURMT3_MODELS: dict[str, object] = {}
_YOURMT3_MODEL_LOCK = threading.Lock()


def _get_yourmt3_model(device: str):
    """Load YourMT3 once per device for the lifetime of the desktop process."""
    with _YOURMT3_MODEL_LOCK:
        model = _YOURMT3_MODELS.get(device)
        if model is None:
            from mt3_infer import load_model

            model = load_model("yourmt3", device=device)
            _YOURMT3_MODELS[device] = model
        return model


def _pitch_evidence(samples: np.ndarray, sr: int) -> list[NoteEvidence]:
    """Extract conservative polyphonic note segments from spectral peaks.

    Multiple simultaneous local peaks are retained per frame. This is a
    lightweight signal baseline; harmonic overtones can still cause false
    positives on dense mixes, so downstream reduction remains conservative.
    """
    from scipy.ndimage import median_filter

    hop = 256
    spectrum = np.abs(librosa.stft(samples, n_fft=4096, hop_length=hop))
    pitches, magnitudes = librosa.piptrack(
        S=spectrum, sr=sr, n_fft=4096, hop_length=hop,
        fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7"),
        threshold=0.10,
    )
    frame_count = magnitudes.shape[1]
    if frame_count == 0 or float(magnitudes.max()) < 1e-7:
        return []

    # Pitch activation is accumulated from several strongest local peaks,
    # rather than selecting only one predominant pitch for the whole frame.
    activations = np.zeros((49, frame_count), dtype=np.float32)  # MIDI 36..84
    global_peak = float(magnitudes.max())
    for frame in range(frame_count):
        frame_mags = magnitudes[:, frame]
        if not np.any(frame_mags):
            continue
        peak_indices = np.argpartition(frame_mags, -min(8, len(frame_mags)))[-min(8, len(frame_mags)):]
        peak_indices = peak_indices[np.argsort(frame_mags[peak_indices])[::-1]]
        frame_peak = float(frame_mags[peak_indices[0]])
        for bin_index in peak_indices:
            magnitude = float(frame_mags[bin_index])
            frequency = float(pitches[bin_index, frame])
            if magnitude < max(frame_peak * 0.13, global_peak * 0.002):
                continue
            if frequency <= 0:
                continue
            pitch = round(float(librosa.hz_to_midi(frequency)))
            if 36 <= pitch <= 84:
                activations[pitch - 36, frame] = max(
                    activations[pitch - 36, frame], magnitude
                )

    # Smooth isolated FFT-bin flicker without merging separate musical events.
    activations = median_filter(activations, size=(1, 3))
    frame_times = librosa.frames_to_time(
        np.arange(frame_count), sr=sr, hop_length=hop
    )
    notes: list[NoteEvidence] = []
    for pitch_index, row in enumerate(activations):
        peak = float(row.max())
        if peak < global_peak * 0.012:
            continue
        threshold = max(peak * 0.22, global_peak * 0.003)
        active = row >= threshold
        # Bridge a single silent frame to avoid chopping sustained piano notes.
        for frame in range(1, frame_count - 1):
            if active[frame - 1] and active[frame + 1]:
                active[frame] = True

        edges = np.diff(np.pad(active.astype(np.int8), (1, 1)))
        starts = np.flatnonzero(edges == 1)
        stops = np.flatnonzero(edges == -1)
        for begin, stop in zip(starts, stops, strict=True):
            duration = (stop - begin) * hop / sr
            if duration < 0.075:
                continue
            segment = row[begin:stop]
            strength = float(np.median(segment) / (global_peak + 1e-9))
            persistence = min(1.0, duration / 0.18)
            confidence = float(np.clip(0.35 + 0.55 * strength + 0.10 * persistence, 0.0, 1.0))
            start_time = float(frame_times[begin])
            end_time = float(frame_times[min(stop - 1, frame_count - 1)] + hop / sr)
            notes.append(NoteEvidence(
                pitch=pitch_index + 36,
                start=max(0.0, start_time),
                end=max(start_time + 0.06, end_time),
                confidence=confidence,
                velocity=int(np.clip(48 + confidence * 70, 1, 127)),
                salience=float(np.clip(0.25 + 0.75 * strength / max(peak / global_peak, 1e-6), 0.0, 1.0)),
            ))
    return sorted(notes, key=lambda note: (note.start, note.pitch))


def _basic_pitch_evidence(audio_path: Path) -> list[NoteEvidence]:
    """Run Spotify Basic Pitch when the optional ML extra is installed."""
    try:
        from basic_pitch.inference import predict
    except ImportError as exc:
        raise RuntimeError(
            "Chưa cài Basic Pitch. Hãy cài bằng lệnh: pip install basic-pitch"
        ) from exc

    # Basic Pitch prints the input path to stdout. On Windows the default
    # console encoding (for example cp1252) cannot encode Vietnamese filenames.
    # Run inference on an ASCII-only temporary copy so valid user filenames
    # never crash transcription before the model starts.
    with tempfile.TemporaryDirectory(prefix="gcl_basic_pitch_") as folder:
        safe_audio_path = Path(folder) / f"input_audio{audio_path.suffix.lower() or '.wav'}"
        shutil.copyfile(audio_path, safe_audio_path)
        _, _, events = predict(
            safe_audio_path,
            onset_threshold=0.48,
            frame_threshold=0.28,
            minimum_note_length=85.0,
            minimum_frequency=float(librosa.note_to_hz("C2")),
            maximum_frequency=float(librosa.note_to_hz("C7")),
            multiple_pitch_bends=False,
            melodia_trick=True,
        )
    notes: list[NoteEvidence] = []
    for event in events:
        start, end, pitch, amplitude = event[:4]
        pitch = int(pitch)
        confidence = float(np.clip(amplitude, 0.0, 1.0))
        if 36 <= pitch <= 84 and end > start:
            notes.append(NoteEvidence(
                pitch=pitch,
                start=max(0.0, float(start)),
                end=float(end),
                confidence=confidence,
                velocity=int(np.clip(42 + confidence * 85, 1, 127)),
                salience=confidence,
            ))
    return notes



_TRANSKUN_MODELS: dict[str, object] = {}
_TRANSKUN_MODEL_LOCK = threading.Lock()


def _get_transkun_model(device: str):
    """Load the packaged Transkun checkpoint once per device."""
    with _TRANSKUN_MODEL_LOCK:
        cached = _TRANSKUN_MODELS.get(device)
        if cached is not None:
            return cached
        try:
            import moduleconf
            import pkg_resources
            import torch
            import transkun  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                'Chưa cài Transkun V2. Cài bằng: pip install -e ".[piano]"'
            ) from exc
        conf_path = pkg_resources.resource_filename("transkun", "pretrained/2.0.conf")
        weight_path = pkg_resources.resource_filename("transkun", "pretrained/2.0.pt")
        if not Path(conf_path).is_file() or not Path(weight_path).is_file():
            raise RuntimeError("Không tìm thấy checkpoint/config Transkun trong gói cài đặt.")
        manager = moduleconf.parseFromFile(conf_path)
        model_class = manager["Model"].module.TransKun
        model = model_class(conf=manager["Model"].config).to(device)
        try:
            checkpoint = torch.load(weight_path, map_location=device, weights_only=False)
        except TypeError:
            checkpoint = torch.load(weight_path, map_location=device)
        state = checkpoint.get("best_state_dict", checkpoint.get("state_dict"))
        if state is None:
            raise RuntimeError("Checkpoint Transkun không chứa state_dict hợp lệ.")
        model.load_state_dict(state, strict=False)
        model.eval()
        _TRANSKUN_MODELS[device] = model
        return model


def _transkun_evidence(
    audio_path: Path,
) -> tuple[list[NoteEvidence], list[dict[str, float]], str]:
    """Run Transkun V2 in-process, including inside a frozen Windows app."""
    try:
        import soxr
        import torch
        from transkun.Data import writeMidi
    except ImportError as exc:
        raise RuntimeError(
            'Chưa cài Transkun V2. Cài bằng: pip install -e ".[piano]"'
        ) from exc

    device = "cuda" if torch.cuda.is_available() else "cpu"
    # Decode through librosa rather than pydub: this avoids requiring a
    # system-wide ffprobe executable in the portable Windows application.
    samples, sample_rate = librosa.load(
        str(audio_path), sr=None, mono=False, dtype=np.float32
    )
    if samples.ndim == 1:
        samples = samples[:, None]
    else:
        samples = samples.T
    if samples.size == 0:
        raise RuntimeError("Audio không có dữ liệu để Transkun nhận dạng.")
    model = _get_transkun_model(device)
    if sample_rate != model.fs:
        samples = soxr.resample(samples, sample_rate, model.fs, axis=0)
    tensor = torch.from_numpy(np.asarray(samples, dtype=np.float32)).to(device)
    with torch.no_grad():
        estimated = model.transcribe(
            tensor, stepInSecond=None, segmentSizeInSecond=None,
            discardSecondHalf=False,
        )
    predicted = writeMidi(estimated)

    notes: list[NoteEvidence] = []
    pedal_controls: list[pretty_midi.ControlChange] = []
    for instrument in predicted.instruments:
        for note in instrument.notes:
            if note.end > note.start:
                notes.append(NoteEvidence(
                    pitch=note.pitch,
                    start=max(0.0, note.start),
                    end=note.end,
                    # TransKun's MIDI export does not expose calibrated per-note
                    # probabilities. Use a neutral prior: it can refine notes
                    # corroborated by another model, but cannot promote an
                    # isolated event as high-confidence evidence by itself.
                    confidence=0.50,
                    velocity=int(np.clip(note.velocity, 1, 127)),
                    salience=0.50,
                    source_programs=(int(instrument.program),),
                    source_instruments=((instrument.name or f"GM-{instrument.program}"),),
                ))
        pedal_controls.extend(
            control for control in instrument.control_changes
            if control.number == 64
        )

    pedals: list[dict[str, float]] = []
    pedal_start: float | None = None
    for control in sorted(pedal_controls, key=lambda item: item.time):
        if control.value >= 64 and pedal_start is None:
            pedal_start = control.time
        elif control.value < 64 and pedal_start is not None:
            if control.time > pedal_start:
                pedals.append({"start": pedal_start, "end": control.time})
            pedal_start = None
    return sorted(notes, key=lambda note: (note.start, note.pitch)), pedals, f"transkun_v2_{device}"


def _yourmt3_evidence(
    audio_path: Path,
) -> tuple[list[NoteEvidence], list[dict[str, float]], str]:
    """Run YourMT3 for full-mix multitrack transcription."""
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError(
            'Chưa cài YourMT3+. Cài bằng: pip install -e ".[multitrack]"'
        ) from exc

    device = "cuda" if torch.cuda.is_available() else "cpu"
    audio, _ = librosa.load(str(audio_path), sr=16000, mono=True)
    if audio.size == 0:
        raise RuntimeError("Audio không có dữ liệu để nhận dạng.")

    model = _get_yourmt3_model(device)
    prediction = model.transcribe(audio, sr=16000)
    with tempfile.TemporaryDirectory(prefix="gcl_yourmt3_") as folder:
        predicted_path = Path(folder) / "yourmt3_prediction.mid"
        prediction.save(str(predicted_path))
        predicted = pretty_midi.PrettyMIDI(str(predicted_path))

    notes: list[NoteEvidence] = []
    pedal_controls: list[pretty_midi.ControlChange] = []
    for instrument in predicted.instruments:
        if instrument.is_drum:
            continue
        for note in instrument.notes:
            if 21 <= note.pitch <= 108 and note.end > note.start:
                notes.append(NoteEvidence(
                    pitch=note.pitch,
                    start=max(0.0, note.start),
                    end=note.end,
                    # YourMT3 MIDI export carries no calibrated per-note
                    # probability. Keep a neutral prior instead of presenting
                    # every decoded event as 96% certain; model agreement and
                    # downstream musical structure provide additional evidence.
                    confidence=0.50,
                    velocity=int(np.clip(note.velocity, 1, 127)),
                    salience=0.50,
                    source_programs=(int(instrument.program),),
                    source_instruments=((instrument.name or f"GM-{instrument.program}"),),
                ))
        pedal_controls.extend(
            control for control in instrument.control_changes
            if control.number == 64
        )

    pedals: list[dict[str, float]] = []
    pedal_start: float | None = None
    for control in sorted(pedal_controls, key=lambda item: item.time):
        if control.value >= 64 and pedal_start is None:
            pedal_start = control.time
        elif control.value < 64 and pedal_start is not None:
            if control.time > pedal_start:
                pedals.append({"start": pedal_start, "end": control.time})
            pedal_start = None
    return sorted(notes, key=lambda note: (note.start, note.pitch)), pedals, f"yourmt3_{device}"




def _ensemble_consensus(
    sources: list[tuple[str, list[NoteEvidence]]],
    *,
    onset_tolerance: float = 0.09,
) -> list[NoteEvidence]:
    """Fuse note events from independent models without blindly unioning them.

    YourMT3 is the full-mix anchor. Basic Pitch and Transkun corroborate or
    contribute isolated events only when their own confidence is strong.
    Matching is pitch- and onset-aware; one event per source can join a cluster.
    """
    weights = {"yourmt3": 1.0, "basic_pitch": 0.90, "transkun": 0.85}
    ordered = sorted(
        ((name, note) for name, notes in sources for note in notes),
        key=lambda item: (item[1].start, item[1].pitch),
    )
    clusters: list[list[tuple[str, NoteEvidence]]] = []
    for name, note in ordered:
        candidates = []
        for index, cluster in enumerate(clusters):
            if any(source == name for source, _ in cluster):
                continue
            same_pitch = [event for _, event in cluster if event.pitch == note.pitch]
            if not same_pitch:
                continue
            anchor = min(same_pitch, key=lambda event: abs(event.start - note.start))
            delta = abs(anchor.start - note.start)
            overlap = max(0.0, min(anchor.end, note.end) - max(anchor.start, note.start))
            shorter = max(0.04, min(anchor.end - anchor.start, note.end - note.start))
            if delta <= onset_tolerance and (overlap / shorter >= 0.20 or delta <= 0.045):
                candidates.append((delta, index))
        if candidates:
            clusters[min(candidates)[1]].append((name, note))
        else:
            clusters.append([(name, note)])

    fused: list[NoteEvidence] = []
    for cluster in clusters:
        names = {name for name, _ in cluster}
        primary = [note for name, note in cluster if name == "yourmt3"]
        strongest = max(note.confidence * note.salience for _, note in cluster)
        # YourMT3 anchors full-mix detections. Cross-model agreement is the
        # strongest evidence; specialist-only events remain eligible under
        # source-calibrated gates so TransKun can contribute real piano notes.
        if not primary and len(names) < 2:
            only_source = next(iter(names))
            duration = max(note.end - note.start for _, note in cluster)
            solo_threshold = {"basic_pitch": 0.70, "transkun": 0.80}.get(only_source, 1.1)
            minimum_duration = 0.075 if only_source == "transkun" else 0.045
            if strongest < solo_threshold or duration < minimum_duration:
                continue
        total = sum(weights.get(name, 0.0) for name, _ in cluster)
        start = sum(note.start * weights.get(name, 0.0) for name, note in cluster) / total
        end = sum(note.end * weights.get(name, 0.0) for name, note in cluster) / total
        confidence = sum(note.confidence * weights.get(name, 0.0) for name, note in cluster) / total
        salience = sum(note.salience * weights.get(name, 0.0) for name, note in cluster) / total
        velocity = round(sum(note.velocity * weights.get(name, 0.0) for name, note in cluster) / total)
        fused.append(NoteEvidence(
            pitch=cluster[0][1].pitch,
            start=max(0.0, start),
            end=max(start + 0.04, end),
            confidence=float(np.clip(confidence, 0.0, 1.0)),
            velocity=int(np.clip(velocity, 1, 127)),
            salience=float(np.clip(salience, 0.0, 1.0)),
            source_models=tuple(sorted(names)),
            source_programs=tuple(sorted({program for _, note in cluster for program in note.source_programs})),
            source_instruments=tuple(sorted({name for _, note in cluster for name in note.source_instruments})),
        ))
    return sorted(fused, key=lambda note: (note.start, note.pitch))




def _ensemble_vote_distribution(notes: list[NoteEvidence]) -> dict[str, int]:
    """Count fused note events supported by one, two, or all three models."""
    return {
        f"{votes}_model": sum(len(note.source_models) == votes for note in notes)
        for votes in (1, 2, 3)
    }


def _ensemble_contribution_summary(notes: list[NoteEvidence]) -> dict[str, object]:
    """Summarize which model evidence survives the complete piano reduction."""
    models = ("yourmt3", "basic_pitch", "transkun")
    return {
        "model_notes": {
            model: sum(model in note.source_models for note in notes)
            for model in models
        },
        "vote_distribution": _ensemble_vote_distribution(notes),
        "notes_without_provenance": sum(not note.source_models for note in notes),
    }


def _instrument_contribution_summary(notes: list[NoteEvidence]) -> dict[str, object]:
    """Count final piano notes carrying each source program/name independently.

    Program numbers and instrument labels are separate histograms because
    consensus can merge evidence from different instruments/models into one
    piano event; pairing sorted values would invent a false relationship.
    """
    program_counts: dict[int, int] = {}
    instrument_counts: dict[str, int] = {}
    notes_without_instrument_identity = 0
    for note in notes:
        programs = set(note.source_programs)
        instruments = set(note.source_instruments)
        if not programs and not instruments:
            notes_without_instrument_identity += 1
        for program in programs:
            program_counts[program] = program_counts.get(program, 0) + 1
        for instrument in instruments:
            instrument_counts[instrument] = instrument_counts.get(instrument, 0) + 1
    return {
        "program_notes": dict(sorted(program_counts.items())),
        "instrument_notes": dict(sorted(instrument_counts.items())),
        "notes_without_instrument_identity": notes_without_instrument_identity,
    }


def _all_ensemble_backends_available() -> bool:
    """Return whether all three optional model runtimes are installed."""
    import importlib.util

    try:
        return all(
            importlib.util.find_spec(name) is not None
            for name in ("torch", "basic_pitch", "transkun", "mt3_infer")
        )
    except (ImportError, ValueError):
        return False


def _release_ensemble_model_memory(name: str) -> None:
    """Free each heavyweight model before loading the next one on a 6 GB GPU."""
    import gc

    if name == "yourmt3":
        _YOURMT3_MODELS.clear()
        try:
            from mt3_infer import clear_cache
            clear_cache()
        except ImportError:
            pass
    elif name == "transkun":
        _TRANSKUN_MODELS.clear()
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass


def _configure_torch_cpu_threads(torch_module, cpu_threads: int | None = None) -> int:
    """Scale CPU-side tensor work to the host without oversubscribing it."""
    available = max(1, cpu_threads or os.cpu_count() or 1)
    # Leave capacity for audio decoding, UI and the OS; larger machines can
    # use more CPU parallelism, while the reference 8-thread PC gets 6 workers.
    workers = max(1, min(32, available - max(1, available // 8)))
    torch_module.set_num_threads(workers)
    try:
        torch_module.set_num_interop_threads(max(1, min(4, workers // 2)))
    except RuntimeError:
        # PyTorch only permits this setting before its inter-op pool starts.
        pass
    return workers


def _ensemble_evidence(
    audio_path: Path,
    progress_callback: Callable[[str, str], None] | None = None,
) -> tuple[list[NoteEvidence], list[dict[str, float]], str, tuple[str, ...]]:
    """Run all three specialist models sequentially and fuse their evidence."""
    try:
        import torch
        _configure_torch_cpu_threads(torch)
    except ImportError:
        # Each mandatory model adapter will produce its own actionable error.
        pass
    outputs: list[tuple[str, list[NoteEvidence]]] = []
    pedals: list[dict[str, float]] = []
    failures: list[str] = []
    runners = (
        ("yourmt3", lambda: _yourmt3_evidence(audio_path)),
        ("basic_pitch", lambda: (_basic_pitch_evidence(audio_path), [], "basic_pitch")),
        ("transkun", lambda: _transkun_evidence(audio_path)),
    )

    # Every backend receives the exact same original audio path. Continue
    # attempting the remaining models after a failure, but never return a
    # partial ensemble as if it were a complete three-model result.
    for name, runner in runners:
        model_status = "failed"
        if progress_callback is not None:
            progress_callback(name, "running")
        try:
            notes, model_pedals, _backend = runner()
            if not notes:
                failures.append(f"{name}: mô hình chạy xong nhưng không phát hiện nốt hợp lệ.")
            else:
                outputs.append((name, notes))
                model_status = "succeeded"
                if name == "transkun":
                    pedals.extend(model_pedals)
        except Exception as exc:  # noqa: BLE001 - collect all model diagnostics
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
        finally:
            _release_ensemble_model_memory(name)
            if progress_callback is not None:
                progress_callback(name, model_status)

    completed = {name for name, _ in outputs}
    required = {"yourmt3", "basic_pitch", "transkun"}
    missing = sorted(required - completed)
    if failures or missing:
        details = " | ".join(failures)
        if missing:
            details = (details + " | " if details else "") + "Thiếu kết quả: " + ", ".join(missing)
        raise RuntimeError(
            "Ensemble AI bắt buộc cả 3 mô hình (YourMT3+, Basic Pitch, TransKun V2). "
            "Không tạo MIDI từ kết quả thiếu mô hình. " + details
        )

    fused = _ensemble_consensus(outputs)
    if not fused:
        raise RuntimeError(
            "Cả 3 mô hình đã chạy thành công nhưng bộ hợp nhất không tìm được nốt phù hợp. "
            "Không xuất MIDI một phần; cần kiểm tra audio hoặc hiệu chỉnh bộ hợp nhất."
        )
    counts = ", ".join(f"{name}: {len(notes)}" for name, notes in outputs)
    votes = _ensemble_vote_distribution(fused)
    vote_summary = ", ".join(f"{count} mô hình: {votes[f'{count}_model']} nốt" for count in (1, 2, 3))
    summary = (
        f"Đã chạy đủ 3 mô hình trên cùng audio — {counts}; "
        f"sau hợp nhất: {len(fused)} nốt; bằng chứng theo số mô hình đồng thuận: {vote_summary}."
    )
    return fused, pedals, "ensemble_yourmt3_basic_pitch_transkun", (summary,)


def _stabilize_note_onsets(
    notes: list[NoteEvidence],
    beat_times: np.ndarray,
    tempo_bpm: float,
    *,
    subdivisions_per_beat: int = 4,
    max_snap_seconds: float = 0.055,
) -> list[NoteEvidence]:
    """Gently align near-grid detections without forcing expressive notes.

    Only onsets already close to a sixteenth-note grid are moved. Notes farther
    away are left untouched, preserving syncopation, pickup notes and rubato.
    A stable beat interval is required before any correction is applied.
    """
    if len(notes) < 2 or beat_times.size < 3 or tempo_bpm <= 0:
        return notes
    intervals = np.diff(beat_times)
    intervals = intervals[(intervals > 0.25) & (intervals < 1.5)]
    if intervals.size < 2:
        return notes
    beat_seconds = float(np.median(intervals))
    variability = float(np.median(np.abs(intervals - beat_seconds)) / beat_seconds)
    if variability > 0.16:
        return notes

    grid_step = beat_seconds / subdivisions_per_beat
    tolerance = min(max_snap_seconds, grid_step * 0.32)
    anchor = float(beat_times[0])
    stabilized: list[NoteEvidence] = []
    for note in notes:
        grid_index = round((note.start - anchor) / grid_step)
        snapped = anchor + grid_index * grid_step
        if abs(snapped - note.start) <= tolerance:
            shift = snapped - note.start
            start = max(0.0, snapped)
            end = max(start + 0.04, note.end + shift)
            stabilized.append(NoteEvidence(
                pitch=note.pitch,
                start=start,
                end=end,
                confidence=note.confidence,
                velocity=note.velocity,
                salience=note.salience,
                source_models=note.source_models,
                source_programs=note.source_programs,
                source_instruments=note.source_instruments,
            ))
        else:
            stabilized.append(note)
    return sorted(stabilized, key=lambda note: (note.start, note.pitch))



def _merge_adjacent_chords(
    chords: list[ChordEvidence], *, max_gap_seconds: float = 0.08
) -> list[ChordEvidence]:
    """Join adjacent windows with identical harmony into one phrase-level region."""
    if not chords:
        return []
    merged: list[ChordEvidence] = [chords[0]]
    for chord in chords[1:]:
        previous = merged[-1]
        same_harmony = (
            chord.root == previous.root and chord.quality == previous.quality
        )
        if same_harmony and chord.start <= previous.end + max_gap_seconds:
            merged[-1] = ChordEvidence(
                start=previous.start,
                end=max(previous.end, chord.end),
                root=previous.root,
                quality=previous.quality,
                confidence=min(previous.confidence, chord.confidence),
            )
        else:
            merged.append(chord)
    return merged


def _estimate_chords(samples: np.ndarray, sr: int, tempo: float) -> list[ChordEvidence]:
    """Estimate supported triad and seventh-chord regions from chroma templates."""
    hop = 512
    # Very short clips do not contain enough harmonic context for a stable chord.
    if samples.size < int(sr * 1.25):
        return []
    try:
        chroma = librosa.feature.chroma_cqt(y=samples, sr=sr, hop_length=hop)
    except (ValueError, librosa.util.exceptions.ParameterError):
        return []
    if chroma.size == 0:
        return []
    templates: list[tuple[int, str, np.ndarray]] = []
    chord_intervals = (
        ("major", (0, 4, 7)),
        ("minor", (0, 3, 7)),
        ("diminished", (0, 3, 6)),
        ("augmented", (0, 4, 8)),
        ("sus2", (0, 2, 7)),
        ("sus4", (0, 5, 7)),
        ("dominant7", (0, 4, 7, 10)),
        ("major7", (0, 4, 7, 11)),
        ("minor7", (0, 3, 7, 10)),
    )
    for root in range(12):
        for quality, intervals in chord_intervals:
            template = np.zeros(12, dtype=np.float32)
            template[[(root + interval) % 12 for interval in intervals]] = 1.0
            templates.append((root, quality, template))
    beat_seconds = 60.0 / max(tempo, 40.0)
    window = max(4, round(beat_seconds * 2 * sr / hop))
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
    return _merge_adjacent_chords(chords)



def _retain_harmonic_support(
    notes: list[NoteEvidence],
    melody: list[NoteEvidence],
    *,
    onset_tolerance: float = 0.085,
    max_supporting_voices: int = 2,
) -> list[NoteEvidence]:
    """Keep credible chord tones around each selected melody onset.

    The melody selector intentionally returns one note per onset. For piano
    output that is too restrictive, so this restores up to two independently
    detected consonant tones without allowing every spectral peak through.
    """
    if not melody:
        return []
    if onset_tolerance < 0 or max_supporting_voices < 0:
        raise ValueError("Invalid harmonic-support selection settings")

    selected: dict[tuple[int, int, int], NoteEvidence] = {}
    consonant_intervals = {3, 4, 5, 7, 8, 9, 12}
    for lead in melody:
        selected[(lead.pitch, round(lead.start * 1000), round(lead.end * 1000))] = lead
        nearby = [
            note for note in notes
            if note is not lead
            and abs(note.start - lead.start) <= onset_tolerance
            and note.pitch != lead.pitch
            and abs(note.pitch - lead.pitch) in consonant_intervals
            and note.confidence >= 0.42
            and note.salience >= 0.35
        ]
        nearby.sort(
            key=lambda note: (
                note.confidence * note.salience,
                note.end - note.start,
            ),
            reverse=True,
        )
        for note in nearby[:max_supporting_voices]:
            key = (note.pitch, round(note.start * 1000), round(note.end * 1000))
            selected[key] = note

    return sorted(selected.values(), key=lambda note: (note.start, note.pitch))



def _reduce_to_playable_piano_voices(
    notes: list[NoteEvidence],
    *,
    maximum_upper_support: int = 2,
) -> list[NoteEvidence]:
    """Reduce full-mix detections to a playable melody/support/bass texture.

    The full-mix model often emits several instruments as pitched MIDI tracks.
    Treating every non-drum event as a piano key creates dense, competing notes.
    Keep one phrase-coherent upper line, at most two independently detected
    consonant support voices near each lead onset, and a separate low-register
    bass line. This is a conservative piano reduction, not a claim that every
    source instrument has been identified correctly.
    """
    if maximum_upper_support < 0:
        raise ValueError("maximum_upper_support must not be negative")
    upper = [
        note for note in notes
        if 55 <= note.pitch <= 96
    ]
    bass = [
        note for note in notes
        if 24 <= note.pitch <= 54
    ]
    lead = select_melodic_line(
        upper, minimum_pitch=55, maximum_pitch=96,
        onset_tolerance=0.085, register_center=72.0,
    )
    upper_voices = _retain_harmonic_support(
        upper, lead, onset_tolerance=0.085,
        max_supporting_voices=maximum_upper_support,
    )
    bass_line = select_melodic_line(
        bass, minimum_pitch=24, maximum_pitch=54,
        onset_tolerance=0.12, register_center=42.0,
    )
    combined = upper_voices + bass_line
    # A note can only enter one register bucket, but deduplicate defensively
    # after the independent voice paths are combined.
    unique: dict[tuple[int, int, int], NoteEvidence] = {}
    for note in combined:
        key = (note.pitch, round(note.start * 1000), round(note.end * 1000))
        unique[key] = note
    return sorted(unique.values(), key=lambda note: (note.start, note.pitch))



def _apply_vocal_guidance_suggestions(
    notes: list[NoteEvidence],
    report: VocalGuidanceReport,
    *,
    maximum_onset_delta: float = 0.12,
    minimum_overlap_ratio: float = 0.20,
    maximum_source_confidence: float = 0.77,
) -> tuple[list[NoteEvidence], VocalGuidanceReport]:
    """Apply only suggestions that safely map to one weak output note.

    Matching uses pitch, onset proximity and interval overlap so a nearby
    repeated note of the same pitch is not accidentally changed.
    """
    if maximum_onset_delta < 0 or not 0.0 <= minimum_overlap_ratio <= 1.0:
        raise ValueError("Invalid vocal suggestion matching tolerance")
    if not 0.0 <= maximum_source_confidence <= 1.0:
        raise ValueError("maximum_source_confidence must be between 0 and 1")

    updated_notes = list(notes)
    updated_suggestions = []
    claimed_indices: set[int] = set()
    for suggestion in report.suggestions:
        matches: list[tuple[float, int, NoteEvidence]] = []
        for index, note in enumerate(updated_notes):
            if (
                index in claimed_indices
                or note.pitch != suggestion.source_pitch
                or note.confidence > maximum_source_confidence
            ):
                continue
            onset_delta = abs(note.start - suggestion.start)
            if onset_delta > maximum_onset_delta:
                continue
            overlap = max(
                0.0,
                min(note.end, suggestion.end) - max(note.start, suggestion.start),
            )
            shorter = max(
                0.04,
                min(note.end - note.start, suggestion.end - suggestion.start),
            )
            if overlap / shorter < minimum_overlap_ratio:
                continue
            matches.append((onset_delta, index, note))

        if not matches:
            updated_suggestions.append(suggestion)
            continue

        _, index, source_note = min(matches, key=lambda item: item[0])
        claimed_indices.add(index)
        updated_notes[index] = NoteEvidence(
            pitch=suggestion.suggested_pitch,
            start=source_note.start,
            end=source_note.end,
            confidence=source_note.confidence,
            velocity=source_note.velocity,
            salience=source_note.salience,
            source_models=source_note.source_models,
        )
        updated_suggestions.append(replace(suggestion, applied=True))

    return updated_notes, replace(
        report, suggestions=tuple(updated_suggestions)
    )


def transcribe_audio(
    audio_path: str | Path,
    output_path: str | Path,
    *,
    level: str = "balanced",
    use_chords: bool = False,
    backend: str = "ensemble",
    progress_callback: Callable[[str, str], None] | None = None,
) -> TranscriptionResult:
    """Analyze local audio and write a verified editable piano MIDI."""
    if backend not in ("auto", "basic_pitch", "spectral", "transkun", "yourmt3", "ensemble"):
        raise ValueError("backend must be ensemble (auto is a strict-ensemble compatibility alias)")
    audio = load_audio(audio_path, sample_rate=22050)
    samples = audio.samples
    # Rhythm Intelligence provides the shared beat grid used by both the
    # analysis report and conservative onset stabilization.
    rhythm_report = analyze_rhythm(samples, audio.sample_rate)
    tempo = rhythm_report.tempo_bpm or 100.0
    beat_times = np.asarray(rhythm_report.beat_times, dtype=np.float64)
    selected_backend = backend
    backend_warning: str | None = None
    pedal_events: list[dict[str, float]] = []
    if backend == "transkun":
        raw_notes, pedal_events, selected_backend = _transkun_evidence(audio.source)
    elif backend == "yourmt3":
        raw_notes, pedal_events, selected_backend = _yourmt3_evidence(audio.source)
    elif backend in ("ensemble", "auto"):
        # "auto" remains a compatibility alias only; it no longer falls back
        # to a single model or the spectral baseline.
        if progress_callback is None:
            ensemble_result = _ensemble_evidence(audio.source)
        else:
            ensemble_result = _ensemble_evidence(
                audio.source, progress_callback=progress_callback
            )
        raw_notes, pedal_events, selected_backend, ensemble_warnings = ensemble_result
        if ensemble_warnings:
            backend_warning = "Ensemble AI: " + " | ".join(ensemble_warnings)
    elif backend == "basic_pitch":
        try:
            raw_notes = _basic_pitch_evidence(audio.source)
            selected_backend = "basic_pitch"
        except Exception as exc:
            raise RuntimeError(f"Basic Pitch không thể phân tích tệp này: {exc}") from exc
    else:
        raw_notes = _pitch_evidence(samples, audio.sample_rate)
    selected, report = reduce_to_musical_essentials(raw_notes, level=level)
    # Correct only small onset deviations close to a stable sixteenth-note grid.
    # This reduces model timing jitter without quantizing expressive passages.
    selected = _stabilize_note_onsets(selected, beat_times, tempo)
    # Full-mix transcription can decode several non-drum instruments at once.
    # Converting every pitched event directly to piano produces an unplayable
    # wall of notes. Reduce to a coherent upper melody, limited consonant support,
    # and a separate bass line before the pianist/arrangement analysis.
    arrangement_notes = _reduce_to_playable_piano_voices(selected)
    theory_report = analyze_music_theory(
        samples,
        audio.sample_rate,
        note_evidence=arrangement_notes,
        window_seconds=max(0.75, 120.0 / max(tempo, 40.0)),
    )
    vocal_report = analyze_vocal_guidance(
        raw_notes,
        key=theory_report.key,
        key_confidence=theory_report.key_confidence,
        key_margin=theory_report.key_margin,
        chord_segments=theory_report.chords,
    )
    # Map proposed pitches to exact weak MIDI events; never alter an unrelated
    # repeated note of the same pitch.
    arrangement_notes, vocal_report = _apply_vocal_guidance_suggestions(
        arrangement_notes, vocal_report
    )
    # Restore a restrained source-relative dynamic contour where the model
    # MIDI velocities are compressed. This only nudges velocity; it never
    # changes note timing or pitch and is disabled automatically for uniform
    # source energy so it cannot fabricate a crescendo.
    arrangement_notes = apply_audio_guided_dynamics(
        arrangement_notes, samples, audio.sample_rate
    )
    phrase_report = analyze_phrases(arrangement_notes)
    section_report = analyze_sections(samples, audio.sample_rate, arrangement_notes)
    voice_report = analyze_voice_leading(arrangement_notes)
    chords = [
        ChordEvidence(
            start=segment.start,
            end=segment.end,
            root=segment.root,
            quality=segment.quality,
            confidence=segment.confidence,
        )
        for segment in theory_report.chords
    ] if use_chords else []
    midi = arrange_as_piano(
        arrangement_notes, chords,
        options=ArrangementOptions(level=level, tempo_bpm=tempo, accompaniment="broken"),
    )
    if pedal_events and midi.instruments:
        pedal_track = midi.instruments[0]
        for event in pedal_events:
            pedal_track.control_changes.extend((
                pretty_midi.ControlChange(number=64, value=127, time=event["start"]),
                pretty_midi.ControlChange(number=64, value=0, time=event["end"]),
            ))
        pedal_track.control_changes.sort(key=lambda control: control.time)
    destination = save_midi_verified(midi, output_path)
    exported = sum(len(track.notes) for track in midi.instruments)
    warnings = [
        "Các nốt đa âm từ mô hình được giữ lại; hãy nghe đối chiếu trước khi dùng làm bản cuối.",
        "Hợp âm suy luận chỉ được thêm khi bạn chủ động bật tùy chọn.",
    ]
    applied_vocal = sum(
        1 for suggestion in vocal_report.suggestions if suggestion.applied
    )
    pending_vocal = len(vocal_report.suggestions) - applied_vocal
    if vocal_report.suggestions:
        warnings.append(
            f"Vocal Intelligence đề xuất {len(vocal_report.suggestions)} điều chỉnh: "
            f"đã áp dụng {applied_vocal}, còn chờ đối chiếu {pending_vocal}."
        )
    if applied_vocal:
        warnings.append(
            f"Vocal Intelligence đã hiệu chỉnh {applied_vocal} nốt yếu trong bản piano; "
            "cao độ gốc và cao độ thay thế được ghi trong báo cáo phân tích."
        )
    if pending_vocal:
        warnings.append(
            f"Có {pending_vocal} gợi ý thanh nhạc chưa được áp dụng vì không khớp nốt đầu ra; "
            "hãy kiểm tra thủ công."
        )
    if selected_backend.startswith("transkun"):
        warnings.append("Transkun V2 được tối ưu cho piano solo, không phải bản phối nhiều nhạc cụ.")
    elif selected_backend.startswith("yourmt3"):
        warnings.append("YourMT3 nhận diện nhiều nhạc cụ; khi gom về piano, một số bè có thể cần biên tập lại.")
    elif selected_backend == "spectral_fallback":
        warnings.append("Bộ phân tích phổ dự phòng có thể nhầm họa âm trong bản phối dày.")
    elif selected_backend == "basic_pitch":
        warnings.append("Basic Pitch hoạt động tốt nhất với một nguồn nhạc cụ riêng lẻ.")
    if selected_backend.startswith("ensemble"):
        contribution = _ensemble_contribution_summary(arrangement_notes)
        model_counts = contribution["model_notes"]
        vote_counts = contribution["vote_distribution"]
        warnings.append(
            "Dấu vết mô hình trong bản piano cuối — "
            f"YourMT3: {model_counts['yourmt3']}, "
            f"Basic Pitch: {model_counts['basic_pitch']}, "
            f"TransKun: {model_counts['transkun']} nốt có hỗ trợ; "
            f"đồng thuận 1/2/3 mô hình: "
            f"{vote_counts['1_model']}/{vote_counts['2_model']}/{vote_counts['3_model']}; "
            f"không có dấu vết: {contribution['notes_without_provenance']}."
        )
        instrument_contribution = _instrument_contribution_summary(arrangement_notes)
        warnings.append(
            "Danh tính nhạc cụ nguồn trong bản piano cuối — "
            f"program: {instrument_contribution['program_notes']}; "
            f"nhãn: {instrument_contribution['instrument_notes']}; "
            f"không xác định nhạc cụ: "
            f"{instrument_contribution['notes_without_instrument_identity']} nốt."
        )
    if backend_warning:
        warnings.append(backend_warning)
    return TranscriptionResult(
        destination, tempo, audio.duration_seconds, len(raw_notes),
        exported, len(chords), report, tuple(warnings), selected_backend,
        theory_report, rhythm_report, phrase_report, section_report, voice_report, vocal_report,
    )
