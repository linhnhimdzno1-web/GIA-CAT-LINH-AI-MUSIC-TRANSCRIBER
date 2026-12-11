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
import traceback
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import librosa
import numpy as np
import pretty_midi

from .audio import load_audio
from .audio_chunking import run_chunked_audio_model
from .fusion_calibration import VOCAL_LEAD_WEIGHT, load_fusion_weights
from .midi import save_midi_verified
from .music_theory import MusicTheoryReport, analyze_music_theory
from .phrase_analysis import PhraseAnalysisReport, analyze_phrases
from .pianist import (
    ArrangementOptions,
    ChordEvidence,
    EvidenceContribution,
    NoteEvidence,
    PianoRoleReport,
    ReductionReport,
    arrange_as_piano,
    assign_piano_roles,
    assign_two_hand_parts,
    reduce_to_musical_essentials,
    select_left_hand_rhythm_voicing,
    select_pianist_core_voices,
)
from .quality_report import write_quality_sidecar
from .rhythm import RhythmReport, analyze_rhythm
from .section_analysis import SectionAnalysisReport, analyze_sections
from .transcription_cache import load_model_output, save_model_output
from .vocal_guidance import VocalGuidanceReport, analyze_vocal_guidance
from .voice_leading import VoiceLeadingReport, analyze_voice_leading
from .yourmt3_checkpoint import ensure_yourmt3_checkpoint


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
    sidecar_path: Path | None = None
    piano_roles: PianoRoleReport | None = None
    pre_serialization_notes: int | None = None


class TranscriptionCancelled(RuntimeError):
    """Raised when a user requests a safe stop between model tasks."""


@dataclass(frozen=True)
class TranscriptionProgress:
    """A truthful UI progress event emitted by a completed processing unit."""

    stage: str
    state: str
    percent: int
    detail: str = ""
    model: str | None = None
    current: int | None = None
    total: int | None = None


def _emit_progress(
    callback: Callable[[TranscriptionProgress], None] | None,
    stage: str,
    state: str,
    percent: int,
    detail: str = "",
    *,
    model: str | None = None,
    current: int | None = None,
    total: int | None = None,
) -> None:
    if callback is not None:
        callback(TranscriptionProgress(
            stage=stage,
            state=state,
            percent=max(0, min(100, int(percent))),
            detail=detail,
            model=model,
            current=current,
            total=total,
        ))




def _check_cancelled(cancel_event: threading.Event | None) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise TranscriptionCancelled(
            "Đã nhận yêu cầu hủy. Ứng dụng dừng an toàn sau tác vụ mô hình hiện tại."
        )


# Keep the heavyweight YourMT3 checkpoint resident between files. Loading it
# repeatedly can cost minutes and unnecessarily allocate/free GPU memory.
_YOURMT3_MODELS: dict[str, object] = {}
_YOURMT3_MODEL_LOCK = threading.Lock()


def _is_cuda_oom(error: Exception) -> bool:
    """Recognize CUDA allocation failures without hiding unrelated model errors."""
    message = f"{type(error).__name__}: {error}".lower()
    return any(marker in message for marker in (
        "cuda out of memory",
        "out of memory",
        "cudnn_status_alloc_failed",
        "cuda error: memory",
    ))


def _get_yourmt3_model(device: str):
    """Load YourMT3 once per device for the lifetime of the desktop process."""
    with _YOURMT3_MODEL_LOCK:
        model = _YOURMT3_MODELS.get(device)
        if model is None:
            # The upstream YourMT3 checkpoint is stored as a Git-LFS object.
            # Prepare it through Hugging Face's HTTPS API before calling
            # mt3-infer so portable Windows users do not need Git/Git LFS.
            ensure_yourmt3_checkpoint()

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



def _write_backend_traceback(backend: str, details: str) -> Path | None:
    """Persist full backend tracebacks for packaged Windows support diagnostics."""
    try:
        if os.name == "nt":
            base = Path(os.getenv("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        else:
            base = Path.home() / ".local" / "share"
        log_dir = base / "GIA CAT LINH" / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        safe_name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in backend)
        log_path = log_dir / f"{safe_name}_latest.log"
        log_path.write_text(details, encoding="utf-8")
        return log_path
    except OSError:
        return None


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


def _resample_audio_channels(
    samples: np.ndarray,
    input_rate: int,
    output_rate: int,
    resample_channel: Callable[..., np.ndarray],
) -> np.ndarray:
    """Resample mono or channel-last audio without relying on a resampler axis kwarg."""
    audio = np.asarray(samples)
    if audio.ndim == 1:
        return np.asarray(resample_channel(audio, input_rate, output_rate), dtype=np.float32)
    if audio.ndim != 2:
        raise ValueError(f"Expected mono or channel-last audio, got shape {audio.shape!r}.")
    channels = [
        np.asarray(
            resample_channel(audio[:, channel], input_rate, output_rate),
            dtype=np.float32,
        )
        for channel in range(audio.shape[1])
    ]
    if not channels:
        return np.empty((0, 0), dtype=np.float32)
    lengths = {channel.size for channel in channels}
    if len(lengths) != 1:
        raise RuntimeError("Audio resampler returned inconsistent channel lengths.")
    return np.column_stack(channels)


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

    def infer_on(target_device: str):
        target_model = _get_transkun_model(target_device)
        model_samples = samples
        if sample_rate != target_model.fs:
            model_samples = _resample_audio_channels(
                model_samples, sample_rate, target_model.fs, soxr.resample
            )
        tensor = torch.from_numpy(
            np.asarray(model_samples, dtype=np.float32)
        ).to(target_device)
        with torch.no_grad():
            return target_model.transcribe(
                tensor,
                stepInSecond=None,
                segmentSizeInSecond=None,
                discardSecondHalf=False,
            )

    try:
        estimated = infer_on(device)
    except Exception as exc:
        if device != "cuda" or not _is_cuda_oom(exc):
            raise
        exc.__traceback__ = None
        _release_ensemble_model_memory("transkun")
        device = "cpu"
        estimated = infer_on(device)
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
                    # TransKun MIDI output has no calibrated event probability.
                    confidence=0.68,
                    velocity=int(np.clip(note.velocity, 1, 127)),
                    salience=0.98,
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

    model = None
    try:
        model = _get_yourmt3_model(device)
        prediction = model.transcribe(audio, sr=16000)
    except Exception as exc:
        if device != "cuda" or not _is_cuda_oom(exc):
            raise
        exc.__traceback__ = None
        model = None
        _release_ensemble_model_memory("yourmt3")
        device = "cpu"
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
                    # This backend does not expose calibrated note probabilities.
                    # 0.68 is a neutral model prior; fusion confidence is computed
                    # later from cross-model agreement and timing consistency.
                    confidence=0.68,
                    velocity=int(np.clip(note.velocity, 1, 127)),
                    salience=0.96,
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
    weights = {
        **load_fusion_weights(),
        "vocal_lead": VOCAL_LEAD_WEIGHT,
        "instrumental_support": 0.78,
    }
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
        # These values are evidence indices, not calibrated probabilities.
        # Primary source coverage and onset agreement dominate the fused score;
        # native confidence contributes only when a backend actually exposes it.
        primary_total = sum(
            weights.get(source, 0.0)
            for source in ("yourmt3", "basic_pitch", "transkun")
        )
        primary_support = (
            sum(weights.get(source, 0.0) for source in names if source in {
                "yourmt3", "basic_pitch", "transkun"
            }) / primary_total
            if primary_total else 0.0
        )
        weighted_start = sum(
            note.start * weights.get(name, 0.0) for name, note in cluster
        ) / max(total := sum(weights.get(name, 0.0) for name, _ in cluster), 1e-9)
        onset_deviation = sum(
            abs(note.start - weighted_start) * weights.get(name, 0.0)
            for name, note in cluster
        ) / max(total, 1e-9)
        timing_consistency = float(np.exp(-onset_deviation / max(onset_tolerance, 0.01)))
        model_confidence = sum(
            note.confidence * weights.get(name, 0.0)
            for name, note in cluster
        ) / max(total, 1e-9)
        fusion_confidence = float(np.clip(
            0.55 * primary_support
            + 0.30 * timing_consistency
            + 0.15 * model_confidence,
            0.0,
            1.0,
        ))
        # YourMT3 anchors full-mix detections. Cross-model agreement is the
        # strongest evidence; specialist-only events remain eligible under
        # source-calibrated gates so TransKun can contribute real piano notes.
        if not primary and len(names) < 2:
            only_source = next(iter(names))
            duration = max(note.end - note.start for _, note in cluster)
            solo_threshold = {
                "basic_pitch": 0.70,
                "transkun": 0.62,
                "vocal_lead": 0.78,
                "instrumental_support": 0.86,
            }.get(only_source, 1.1)
            minimum_duration = (
                0.075
                if only_source in {"transkun", "vocal_lead", "instrumental_support"}
                else 0.045
            )
            # Vocal-only notes may add melody recall, but are restricted to a
            # plausible lead register and require strong, sustained evidence.
            vocal_out_of_range = (
                only_source == "vocal_lead"
                and not (55 <= cluster[0][1].pitch <= 88)
            )
            if strongest < solo_threshold or duration < minimum_duration or vocal_out_of_range:
                continue
        total = sum(weights.get(name, 0.0) for name, _ in cluster)
        start = sum(note.start * weights.get(name, 0.0) for name, note in cluster) / total
        end = sum(note.end * weights.get(name, 0.0) for name, note in cluster) / total
        salience = sum(note.salience * weights.get(name, 0.0) for name, note in cluster) / total
        velocity = round(sum(note.velocity * weights.get(name, 0.0) for name, note in cluster) / total)
        provenance = tuple(
            EvidenceContribution(
                source=name,
                pitch=note.pitch,
                start=note.start,
                end=note.end,
                confidence=note.confidence,
                salience=note.salience,
                velocity=note.velocity,
            )
            for name, note in cluster
        )
        fused.append(NoteEvidence(
            pitch=cluster[0][1].pitch,
            start=max(0.0, start),
            end=max(start + 0.04, end),
            confidence=fusion_confidence,
            velocity=int(np.clip(velocity, 1, 127)),
            salience=float(np.clip(salience, 0.0, 1.0)),
            provenance=provenance,
        ))
    return sorted(fused, key=lambda note: (note.start, note.pitch))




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


def _should_run_vocal_separation(
    outputs: list[tuple[str, list[NoteEvidence]]],
) -> bool:
    """Use inter-model agreement, not raw upper-register note counts, to gate Demucs.

    A dense arrangement can make every model appear to contain a strong lead
    simply because the full mix has many notes between MIDI 55 and 88. What
    matters is whether those models agree on the same pitch and attack. When
    the aligned full-mix lead candidates are mostly single-model events, source
    separation is the next useful experiment.
    """
    required_sources = {"yourmt3", "basic_pitch", "transkun"}
    by_source = {name: notes for name, notes in outputs if name in required_sources}
    if set(by_source) != required_sources:
        # The primary ensemble will fail closed; an optional stem pass cannot
        # repair a missing mandatory backend result.
        return False
    if not any(by_source.values()):
        return True

    primary_outputs = [
        (name, by_source[name])
        for name in ("yourmt3", "basic_pitch", "transkun")
    ]
    aligned = _ensemble_consensus(primary_outputs)
    lead_candidates = [
        note for note in aligned if 55 <= note.pitch <= 88
    ]
    if not lead_candidates:
        return True

    primary_support = [
        len({
            contribution.source
            for contribution in note.provenance
            if contribution.source in required_sources
        })
        for note in lead_candidates
    ]
    corroborated_ratio = sum(count >= 2 for count in primary_support) / len(
        primary_support
    )
    return corroborated_ratio < 0.45


def _ensemble_evidence(
    audio_path: Path,
    progress_callback: Callable[[str, str], None] | None = None,
    cancel_event: threading.Event | None = None,
    progress_event_callback: Callable[[TranscriptionProgress], None] | None = None,
) -> tuple[list[NoteEvidence], list[dict[str, float]], str, tuple[str, ...]]:
    """Run the three full-mix models and add Demucs only when lead evidence is weak.

    Demucs is an auxiliary fourth evidence stream. The source remains the
    control path and the mandatory three models always process the full mix.
    """
    try:
        import torch
        _configure_torch_cpu_threads(torch)
    except ImportError:
        pass

    outputs: list[tuple[str, list[NoteEvidence]]] = []
    pedals: list[dict[str, float]] = []
    failures: list[str] = []
    warnings: list[str] = []
    runners = (
        ("yourmt3", lambda chunk_path: _yourmt3_evidence(chunk_path)),
        (
            "basic_pitch",
            lambda chunk_path: (
                _basic_pitch_evidence(chunk_path), [], "basic_pitch"
            ),
        ),
        ("transkun", lambda chunk_path: _transkun_evidence(chunk_path)),
    )

    model_progress = {
        "yourmt3": (7, 28),
        "basic_pitch": (28, 45),
        "transkun": (45, 70),
    }
    model_titles = {
        "yourmt3": "YourMT3+",
        "basic_pitch": "Basic Pitch",
        "transkun": "TransKun V2",
    }

    for name, runner in runners:
        _check_cancelled(cancel_event)
        model_status = "failed"
        failure_detail = ""
        range_start, range_end = model_progress[name]
        if progress_callback is not None:
            progress_callback(name, "running")
        _emit_progress(
            progress_event_callback, name, "running", range_start,
            f"Chuẩn bị {model_titles[name]}", model=name,
        )
        try:
            cached = load_model_output(audio_path, name)
            if cached is not None:
                notes, model_pedals, _backend = cached
                outputs.append((name, notes))
                if name == "transkun":
                    pedals.extend(model_pedals)
                model_status = "cached"
                continue

            def cancel_check() -> None:
                _check_cancelled(cancel_event)

            # Conservative windows for the 6 GB reference GPU. TransKun's
            # piano model is the most memory-sensitive; Basic Pitch is lighter.
            segment_seconds = {
                "yourmt3": 32.0,
                "basic_pitch": 45.0,
                "transkun": 24.0,
            }[name]
            def report_chunk(
                current: int,
                total: int,
                *,
                model_name: str = name,
                model_start: int = range_start,
                model_end: int = range_end,
                event_callback: Callable[[TranscriptionProgress], None] | None = progress_event_callback,
            ) -> None:
                fraction = current / max(1, total)
                percent = model_start + round((model_end - model_start) * fraction)
                detail = (
                    f"Hoàn tất đoạn {current}/{total}"
                    if current else f"Đã chia audio thành {total} đoạn; chuẩn bị suy luận"
                )
                _emit_progress(
                    event_callback, model_name, "running", percent, detail,
                    model=model_name, current=current, total=total,
                )

            notes, model_pedals, _backend, chunk_count = run_chunked_audio_model(
                audio_path,
                runner,
                segment_seconds=segment_seconds,
                overlap_seconds=2.5,
                chunk_threshold_seconds=60.0,
                cancel_check=cancel_check,
                progress_callback=report_chunk,
            )
            if not notes:
                failures.append(f"{name}: mô hình chạy xong nhưng không phát hiện nốt hợp lệ.")
            else:
                outputs.append((name, notes))
                model_status = "succeeded"
                try:
                    save_model_output(audio_path, name, notes, model_pedals, _backend)
                except OSError as cache_error:
                    warnings.append(
                        f"Không lưu được cache {name}; kết quả hiện tại vẫn được giữ: "
                        f"{cache_error}"
                    )
                if chunk_count > 1:
                    warnings.append(
                        f"{name}: xử lý {chunk_count} đoạn chồng lấp 2,5 giây; "
                        "đã khôi phục timeline gốc."
                    )
                if name == "transkun":
                    pedals.extend(model_pedals)
        except TranscriptionCancelled:
            raise
        except Exception as exc:  # noqa: BLE001 - collect all model diagnostics
            # The packaged GUI previously showed only the exception summary,
            # hiding the exact third-party call that failed. Keep a full trace
            # beside the user's local app data so compatibility bugs can be
            # fixed precisely without asking for a multi-gigabyte reinstall.
            trace_text = traceback.format_exc()
            log_path = _write_backend_traceback(name, trace_text)
            detail = f"{name}: {type(exc).__name__}: {exc}"
            if log_path is not None:
                detail += f" (log: {log_path})"
            failures.append(detail)
            failure_detail = detail
        finally:
            _release_ensemble_model_memory(name)
            final_percent = range_end if model_status in ("succeeded", "cached") else range_start
            final_detail = {
                "succeeded": f"{model_titles[name]} hoàn tất",
                "cached": f"{model_titles[name]} khôi phục từ cache",
                "failed": failure_detail or f"{model_titles[name]} thất bại",
            }[model_status]
            _emit_progress(
                progress_event_callback, name, model_status, final_percent,
                final_detail, model=name,
            )
            if progress_callback is not None:
                progress_callback(name, model_status)

    # Run separation after the sequential primary passes have released their
    # checkpoints. This auxiliary pass is intentionally optional.
    try:
        import importlib.util

        _check_cancelled(cancel_event)
        if _should_run_vocal_separation(outputs):
            if importlib.util.find_spec("demucs") is None:
                warnings.append(
                    "Bằng chứng giai điệu full-mix còn yếu nhưng Demucs chưa được cài; "
                    "tiếp tục với ensemble gốc. Cài extra separation để bật phân tích vocal."
                )
                _emit_progress(
                    progress_event_callback, "vocal_separation", "skipped", 78,
                    "Demucs chưa được cài; bỏ qua tách vocal bổ trợ",
                )
                _emit_progress(
                    progress_event_callback, "vocal_lead", "skipped", 78,
                    "Không chạy vì Demucs chưa được cài",
                )
                _emit_progress(
                    progress_event_callback, "instrumental_support", "skipped", 78,
                    "Không chạy vì Demucs chưa được cài",
                )
                if progress_callback is not None:
                    progress_callback("vocal_separation", "skipped")
            else:
                from .vocal_separation import DemucsVocalSeparator

                _emit_progress(
                    progress_event_callback, "vocal_separation", "running", 70,
                    "Demucs đang tách vocal / nhạc nền",
                )
                if progress_callback is not None:
                    progress_callback("vocal_separation", "running")
                with tempfile.TemporaryDirectory(prefix="gcl_vocal_ensemble_") as workspace:
                    separated = DemucsVocalSeparator(
                        device="auto", segment_seconds=6, shifts=1
                    ).separate(audio_path, Path(workspace) / "separation")
                    _check_cancelled(cancel_event)
                    _emit_progress(
                        progress_event_callback, "vocal_separation", "succeeded", 74,
                        "Tách vocal / nhạc nền hoàn tất",
                    )
                    if progress_callback is not None:
                        progress_callback("vocal_separation", "succeeded")

                    _emit_progress(
                        progress_event_callback, "vocal_lead", "running", 74,
                        "Basic Pitch phân tích stem vocal",
                    )
                    vocal_ok = False
                    try:
                        vocal_notes = _basic_pitch_evidence(separated.vocals_path)
                        if vocal_notes:
                            outputs.append(("vocal_lead", vocal_notes))
                            vocal_ok = True
                            warnings.append(
                                f"Vocal stem đóng góp {len(vocal_notes)} nốt bằng chứng giai điệu."
                            )
                        else:
                            warnings.append(
                                "Demucs tách được vocal nhưng Basic Pitch không tìm thấy nốt vocal hợp lệ."
                            )
                    except Exception as exc:  # noqa: BLE001 - keep the second stem independent
                        warnings.append(
                            f"Basic Pitch không đọc được vocal stem: {type(exc).__name__}: {exc}"
                        )
                    finally:
                        vocal_state = "succeeded" if vocal_ok else "skipped"
                        _emit_progress(
                            progress_event_callback, "vocal_lead", vocal_state, 76,
                            "Đã xử lý stem vocal" if vocal_ok else "Không có nốt vocal bổ trợ",
                        )

                    _check_cancelled(cancel_event)
                    _emit_progress(
                        progress_event_callback, "instrumental_support", "running", 76,
                        "Basic Pitch phân tích stem nhạc nền",
                    )
                    instrumental_ok = False
                    try:
                        instrumental_notes = _basic_pitch_evidence(
                            separated.accompaniment_path
                        )
                        if instrumental_notes:
                            outputs.append(("instrumental_support", instrumental_notes))
                            instrumental_ok = True
                            warnings.append(
                                "Instrumental stem đóng góp "
                                f"{len(instrumental_notes)} nốt bằng chứng bass/hòa âm."
                            )
                        else:
                            warnings.append(
                                "Basic Pitch không tìm thấy nốt hợp lệ trong instrumental stem."
                            )
                    except Exception as exc:  # noqa: BLE001 - optional support must not block vocal
                        warnings.append(
                            "Basic Pitch không đọc được instrumental stem: "
                            f"{type(exc).__name__}: {exc}"
                        )
                    finally:
                        _release_ensemble_model_memory("basic_pitch")
                        support_state = "succeeded" if instrumental_ok else "skipped"
                        _emit_progress(
                            progress_event_callback, "instrumental_support", support_state, 78,
                            "Đã xử lý stem nhạc nền" if instrumental_ok else "Không có nốt nhạc nền bổ trợ",
                        )
        else:
            _emit_progress(
                progress_event_callback, "vocal_separation", "skipped", 78,
                "Không cần tách vocal bổ trợ",
            )
            _emit_progress(
                progress_event_callback, "vocal_lead", "skipped", 78,
                "Không cần phân tích stem vocal",
            )
            _emit_progress(
                progress_event_callback, "instrumental_support", "skipped", 78,
                "Không cần phân tích stem nhạc nền",
            )
            if progress_callback is not None:
                progress_callback("vocal_separation", "skipped")
    except TranscriptionCancelled:
        raise
    except Exception as exc:  # noqa: BLE001 - optional enhancement must not block baseline
        warnings.append(
            f"Không hoàn tất được tách vocal bổ trợ; tiếp tục bằng full mix: "
            f"{type(exc).__name__}: {exc}"
        )
        _emit_progress(
            progress_event_callback, "vocal_separation", "skipped", 78,
            "Bỏ qua tách vocal bổ trợ do lỗi: " + f"{type(exc).__name__}: {exc}",
        )
        if progress_callback is not None:
            progress_callback("vocal_separation", "skipped")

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

    _emit_progress(progress_event_callback, "fusion", "running", 78, "Đối chiếu nốt giữa ba mô hình")
    fused = _ensemble_consensus(outputs)
    if not fused:
        raise RuntimeError(
            "Cả 3 mô hình đã chạy thành công nhưng bộ hợp nhất không tìm được nốt phù hợp. "
            "Không xuất MIDI một phần; cần kiểm tra audio hoặc hiệu chỉnh bộ hợp nhất."
        )
    counts = ", ".join(f"{name}: {len(notes)}" for name, notes in outputs)
    summary = (
        f"Đã chạy đủ 3 mô hình trên full mix — {counts}; "
        f"sau hợp nhất: {len(fused)} nốt."
    )
    _emit_progress(
        progress_event_callback, "fusion", "succeeded", 80,
        f"Hợp nhất xong {len(fused):,} nốt từ ba mô hình",
    )
    return fused, pedals, "ensemble_yourmt3_basic_pitch_transkun", (summary, *warnings)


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
                provenance=note.provenance,
                role=note.role,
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
        # Change only the proposed pitch. Preserve role and provenance so
        # later piano-hand assignment and model audit remain trustworthy.
        updated_notes[index] = replace(
            source_note,
            pitch=suggestion.suggested_pitch,
        )
        updated_suggestions.append(replace(suggestion, applied=True))

    return updated_notes, replace(
        report, suggestions=tuple(updated_suggestions)
    )


def _select_ensemble_hand_notes(
    full_fused_evidence: list[NoteEvidence],
    reduced_tagged_evidence: list[NoteEvidence],
    *,
    tempo_bpm: float,
) -> tuple[list[NoteEvidence], list[NoteEvidence]]:
    """Keep the reduced melodic path for RH and build LH from tagged full evidence.

    The full fused model ledger is deliberately passed through role assignment
    before the LH selector. It is not safe to call the core-voice selector on
    raw events whose role is still "unknown", because that would silently
    discard the right-hand melody path as well.
    """
    full_tagged_evidence, _full_role_report = assign_piano_roles(
        full_fused_evidence
    )
    core_notes = select_pianist_core_voices(
        reduced_tagged_evidence,
        max_support_notes_per_onset=2,
        onset_tolerance=0.055,
    )
    # Route corroborated inner/harmony notes around the two selected hand
    # anchors. This restores source-backed mid-register RH support without
    # forcing those notes through the melody octave-fit pass.
    right_hand_notes, _core_left_support = assign_two_hand_parts(core_notes)
    left_hand_notes = select_left_hand_rhythm_voicing(
        full_tagged_evidence,
        right_hand_notes=right_hand_notes,
        beat_seconds=60.0 / max(tempo_bpm, 40.0),
        onset_tolerance=0.055,
        minimum_spacing_fraction=0.33,
        maximum_support_notes_per_onset=1,
    )
    return right_hand_notes, left_hand_notes


def transcribe_audio(
    audio_path: str | Path,
    output_path: str | Path,
    *,
    level: str = "balanced",
    use_chords: bool = False,
    backend: str = "ensemble",
    progress_callback: Callable[[str, str], None] | None = None,
    cancel_event: threading.Event | None = None,
    progress_event_callback: Callable[[TranscriptionProgress], None] | None = None,
) -> TranscriptionResult:
    """Analyze local audio and write a verified editable piano MIDI."""
    if backend not in ("auto", "basic_pitch", "spectral", "transkun", "yourmt3", "ensemble"):
        raise ValueError("backend must be ensemble (auto is a strict-ensemble compatibility alias)")
    _check_cancelled(cancel_event)
    _emit_progress(progress_event_callback, "audio_decode", "running", 0, "Đang giải mã và chuẩn hóa audio")
    audio = load_audio(audio_path, sample_rate=22050)
    samples = audio.samples
    _emit_progress(progress_event_callback, "audio_decode", "succeeded", 3, "Giải mã audio hoàn tất")
    # Rhythm Intelligence provides the shared beat grid used by both the
    # analysis report and conservative onset stabilization.
    _emit_progress(progress_event_callback, "rhythm_analysis", "running", 3, "Đang phân tích nhịp và phách")
    rhythm_report = analyze_rhythm(samples, audio.sample_rate)
    _emit_progress(progress_event_callback, "rhythm_analysis", "succeeded", 7, "Phân tích nhịp và phách hoàn tất")
    _check_cancelled(cancel_event)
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
        ensemble_kwargs = {}
        if progress_callback is not None:
            ensemble_kwargs["progress_callback"] = progress_callback
        if progress_event_callback is not None:
            ensemble_kwargs["progress_event_callback"] = progress_event_callback
        if cancel_event is not None:
            ensemble_kwargs["cancel_event"] = cancel_event
        ensemble_result = _ensemble_evidence(audio.source, **ensemble_kwargs)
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

    # Single-backend runs are reserved for controlled benchmarks and internal
    # diagnostics. Give their events the same provenance contract as ensemble
    # output so every generated sidecar remains auditable.
    if selected_backend != "ensemble_yourmt3_basic_pitch_transkun":
        if selected_backend.startswith("yourmt3"):
            evidence_source = "yourmt3"
        elif selected_backend.startswith("transkun"):
            evidence_source = "transkun"
        elif selected_backend.startswith("basic_pitch"):
            evidence_source = "basic_pitch"
        else:
            evidence_source = selected_backend
        raw_notes = [
            replace(
                note,
                provenance=note.provenance or (
                    EvidenceContribution(
                        source=evidence_source,
                        pitch=note.pitch,
                        start=note.start,
                        end=note.end,
                        confidence=note.confidence,
                        salience=note.salience,
                        velocity=note.velocity,
                    ),
                ),
            )
            for note in raw_notes
        ]

    _check_cancelled(cancel_event)
    _emit_progress(progress_event_callback, "note_reduction", "running", 80, "Lọc nốt và giữ lại bằng chứng âm nhạc đáng tin cậy")
    selected, report = reduce_to_musical_essentials(raw_notes, level=level)
    _emit_progress(progress_event_callback, "note_reduction", "succeeded", 82, f"Rút gọn còn {len(selected):,} nốt ứng viên")
    # Correct only small onset deviations close to a stable sixteenth-note grid.
    # This reduces model timing jitter without quantizing expressive passages.
    _emit_progress(
        progress_event_callback, "rhythm_alignment", "running", 82,
        "Đối chiếu onset với lưới nhịp; không ép các nốt rubato",
    )
    selected = _stabilize_note_onsets(selected, beat_times, tempo)
    _emit_progress(
        progress_event_callback, "rhythm_alignment", "succeeded", 83,
        "Hiệu chỉnh các onset gần lưới nhịp, giữ lại rubato",
    )
    # Preserve the complete polyphonic note set returned by the transcription
    # backend. A single-line melody selector is useful for lead extraction, but
    # it is destructive for piano transcription: it discards inner voices,
    # repeated chord tones and simultaneous notes. Register-based hand assignment
    # happens in arrange_as_piano without deleting source evidence.
    arrangement_notes = list(selected)
    _check_cancelled(cancel_event)
    _emit_progress(progress_event_callback, "music_theory", "running", 83, "Phân tích giọng, hợp âm và quan hệ hòa âm")
    theory_report = analyze_music_theory(
        samples,
        audio.sample_rate,
        note_evidence=arrangement_notes,
        window_seconds=max(0.75, 120.0 / max(tempo, 40.0)),
    )
    _emit_progress(progress_event_callback, "music_theory", "succeeded", 87, "Phân tích nhạc lý hoàn tất")
    _check_cancelled(cancel_event)
    _emit_progress(progress_event_callback, "vocal_guidance", "running", 87, "Đối chiếu giai điệu với ngữ điệu thanh nhạc")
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
    _emit_progress(progress_event_callback, "vocal_guidance", "succeeded", 89, "Đối chiếu và hiệu chỉnh gợi ý giai điệu hoàn tất")
    _emit_progress(progress_event_callback, "piano_roles", "running", 89, "Phân vai melody, bass, harmony và inner voice")
    arrangement_notes, piano_role_report = assign_piano_roles(arrangement_notes)
    if selected_backend == "ensemble_yourmt3_basic_pitch_transkun":
        # Keep the coherent RH lead path, but rebuild the LH from the complete
        # fused evidence ledger. Requiring two model votes for every bass note
        # previously discarded strong solo YourMT3 anchors and left only one
        # note per sparse onset group.
        # The reduced arrangement is useful for the lead, but it discards
        # many valid accompaniment attacks before the left-hand selector sees
        # them. Let the LH engine inspect the full fused ledger instead; its
        # model-family gate, rhythmic spacing and consonant-tone filter decide
        # which source-backed bass events belong in the piano part.
        right_hand_notes, left_hand_notes = _select_ensemble_hand_notes(
            raw_notes,
            arrangement_notes,
            tempo_bpm=tempo,
        )
        arrangement_notes = [*right_hand_notes, *left_hand_notes]
        piano_role_report = replace(
            piano_role_report,
            bass_notes=len(left_hand_notes),
            harmony_notes=sum(note.role == "harmony" for note in right_hand_notes),
            inner_voice_notes=sum(note.role == "inner_voice" for note in right_hand_notes),
        )
    _emit_progress(progress_event_callback, "piano_roles", "succeeded", 91, "Phân vai piano hoàn tất")
    _check_cancelled(cancel_event)
    _emit_progress(progress_event_callback, "phrase_analysis", "running", 91, "Tìm câu nhạc và motif lặp")
    phrase_report = analyze_phrases(arrangement_notes)
    _emit_progress(progress_event_callback, "phrase_analysis", "succeeded", 93, "Phân tích câu nhạc hoàn tất")
    _check_cancelled(cancel_event)
    _emit_progress(progress_event_callback, "section_analysis", "running", 93, "Phân tích cấu trúc các đoạn nhạc")
    section_report = analyze_sections(samples, audio.sample_rate, arrangement_notes)
    _emit_progress(progress_event_callback, "section_analysis", "succeeded", 95, "Phân tích cấu trúc hoàn tất")
    _check_cancelled(cancel_event)
    _emit_progress(progress_event_callback, "voice_leading", "running", 95, "Kiểm tra chuyển động các bè piano")
    voice_report = analyze_voice_leading(arrangement_notes)
    _emit_progress(progress_event_callback, "voice_leading", "succeeded", 96, "Kiểm tra voice-leading hoàn tất")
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
    _emit_progress(progress_event_callback, "piano_arrangement", "running", 96, "Chuyển thể bằng Piano Intelligence và sắp xếp hai tay")
    midi = arrange_as_piano(
        arrangement_notes, chords,
        options=ArrangementOptions(
            level=level,
            tempo_bpm=tempo,
            accompaniment="broken",
            articulation="crisp",
            # Fit only explicit melody/bass anchors. Corroborated harmony
            # and inner-voice notes routed into the RH retain source pitch.
            # This lets the piano lead sit in a comfortable register while
            # preserving lower source-backed RH support tones.
            fit_reference_register=(
                selected_backend == "ensemble_yourmt3_basic_pitch_transkun"
            ),
        ),
        audio_samples=samples,
        sample_rate=audio.sample_rate,
    )
    _emit_progress(progress_event_callback, "piano_arrangement", "succeeded", 97, "Bản piano đã được dựng")
    _check_cancelled(cancel_event)
    if pedal_events and midi.instruments:
        pedal_track = midi.instruments[0]
        for event in pedal_events:
            pedal_track.control_changes.extend((
                pretty_midi.ControlChange(number=64, value=127, time=event["start"]),
                pretty_midi.ControlChange(number=64, value=0, time=event["end"]),
            ))
        pedal_track.control_changes.sort(key=lambda control: control.time)
    _emit_progress(progress_event_callback, "midi_validation", "running", 97, "Đang ghi và xác minh MIDI đầu ra")
    pre_serialization_events = sum(len(track.notes) for track in midi.instruments)
    destination = save_midi_verified(midi, output_path)
    # Report the exact note count that survives MIDI serialization and reload.
    # The serializer intentionally coalesces same-pitch events that quantize to
    # the same MIDI tick; pre-save and on-disk counts must not be conflated.
    serialized_midi = pretty_midi.PrettyMIDI(str(destination))
    exported = sum(len(track.notes) for track in serialized_midi.instruments)
    _emit_progress(progress_event_callback, "midi_validation", "succeeded", 99, f"MIDI đã xác minh: {exported:,} nốt")
    warnings = [
        (
            f"Vai trò piano: {piano_role_report.melody_notes} melody, "
            f"{piano_role_report.bass_notes} bass, "
            f"{piano_role_report.harmony_notes} harmony, "
            f"{piano_role_report.inner_voice_notes} inner voice."
        ),
        "Fusion confidence là chỉ số đồng thuận/timing, không phải xác suất đã hiệu chuẩn.",
        "Các nốt đa âm từ mô hình được giữ lại; hãy nghe đối chiếu trước khi dùng làm bản cuối.",
        "Hợp âm suy luận chỉ được thêm khi bạn chủ động bật tùy chọn.",
    ]
    if pre_serialization_events != exported:
        warnings.append(
            "Chuẩn hóa MIDI đã gộp một số sự kiện cùng tick: "
            f"{pre_serialization_events} trước tuần tự hóa, {exported} sau khi mở lại file."
        )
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
    if backend_warning:
        warnings.append(backend_warning)
    sidecar_path: Path | None = None
    try:
        sidecar_path = write_quality_sidecar(
            destination,
            audio.source,
            serialized_midi,
            backend=selected_backend,
            tempo_bpm=tempo,
            raw_evidence=raw_notes,
            selected_evidence=arrangement_notes,
            reduction=report,
            warnings=warnings,
        )
    except (OSError, TypeError, ValueError) as exc:
        warnings.append(f"Không ghi được báo cáo bằng chứng MIDI: {type(exc).__name__}: {exc}")
    _emit_progress(progress_event_callback, "complete", "succeeded", 100, "Hoàn tất toàn bộ pipeline")
    return TranscriptionResult(
        destination, tempo, audio.duration_seconds, len(raw_notes),
        exported, len(chords), report, tuple(warnings), selected_backend,
        theory_report, rhythm_report, phrase_report, section_report, voice_report,
        vocal_report, sidecar_path, piano_role_report, pre_serialization_events,
    )
