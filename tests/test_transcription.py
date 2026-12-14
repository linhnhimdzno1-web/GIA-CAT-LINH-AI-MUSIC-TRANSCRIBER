import json

import numpy as np
import pretty_midi
import pytest
import soundfile as sf

from gcl_transcriber.transcription import _pitch_evidence, transcribe_audio


@pytest.fixture(autouse=True)
def _isolate_transcription_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("GCL_TRANSCRIPTION_CACHE_DIR", str(tmp_path / "model-cache"))



def test_transcribe_sine_audio_to_verified_midi(tmp_path):
    import soundfile as sf

    sr = 22050
    time = np.arange(sr * 2) / sr
    audio = 0.3 * np.sin(2 * np.pi * 440 * time)
    source = tmp_path / "tone.wav"
    destination = tmp_path / "result.mid"
    sf.write(source, audio, sr)

    result = transcribe_audio(source, destination, use_chords=False, backend="spectral")

    assert destination.is_file()
    assert result.duration_seconds > 1.9
    assert result.tempo_bpm >= 40
    assert result.detected_notes >= 1
    assert result.exported_notes >= 1
    assert result.pre_serialization_notes is not None
    assert result.pre_serialization_notes >= result.exported_notes
    assert result.backend == "spectral"
    assert result.sidecar_path == destination.with_suffix(".analysis.json")
    assert result.sidecar_path.is_file()
    reopened = pretty_midi.PrettyMIDI(str(destination))
    saved_note_count = sum(len(track.notes) for track in reopened.instruments)
    assert result.exported_notes == saved_note_count
    payload = json.loads(result.sidecar_path.read_text(encoding="utf-8"))
    assert len(payload["note_evidence_ledger"]["exported_midi_events"]) == saved_note_count
    assert payload["midi_quality"]["note_count"] == saved_note_count


def test_pitch_evidence_keeps_simultaneous_chord_tones():
    sr = 22050
    time = np.arange(sr * 2) / sr
    frequencies = (261.63, 329.63, 392.00)
    audio = sum(0.2 * np.sin(2 * np.pi * hz * time) for hz in frequencies)
    notes = _pitch_evidence(audio.astype(np.float32), sr)

    pitches = {note.pitch for note in notes if note.end - note.start > 0.5}
    assert {60, 64, 67}.issubset(pitches)


def test_pitch_evidence_ignores_silence():
    notes = _pitch_evidence(np.zeros(22050, dtype=np.float32), 22050)
    assert notes == []


def test_transcribe_rejects_unknown_backend(tmp_path):
    import pytest
    import soundfile as sf

    source = tmp_path / "silent.wav"
    sf.write(source, np.zeros(22050, dtype=np.float32), 22050)
    with pytest.raises(ValueError, match="backend"):
        transcribe_audio(source, tmp_path / "bad.mid", backend="unknown")


def test_short_clip_uses_safe_tempo_fallback_and_exports(tmp_path):
    import soundfile as sf

    sr = 22050
    time = np.arange(sr) / sr
    source = tmp_path / "short.wav"
    sf.write(source, 0.2 * np.sin(2 * np.pi * 440 * time), sr)

    result = transcribe_audio(source, tmp_path / "short.mid", use_chords=True, backend="spectral")

    assert result.tempo_bpm == 100.0
    assert result.detected_chords == 0


def test_chord_estimator_skips_too_short_audio():
    from gcl_transcriber.transcription import _estimate_chords

    chords = _estimate_chords(np.zeros(5000, dtype=np.float32), 22050, 100.0)

    assert chords == []


def test_adjacent_identical_chords_merge_into_one_harmonic_phrase():
    from gcl_transcriber.pianist import ChordEvidence
    from gcl_transcriber.transcription import _merge_adjacent_chords

    regions = [
        ChordEvidence(0.0, 2.0, 0, "major", 0.92),
        ChordEvidence(2.0, 4.0, 0, "major", 0.86),
        ChordEvidence(4.0, 6.0, 7, "major", 0.81),
    ]

    merged = _merge_adjacent_chords(regions)

    assert len(merged) == 2
    assert (merged[0].start, merged[0].end) == (0.0, 4.0)
    assert merged[0].confidence == 0.86
    assert merged[1].root == 7


def test_auto_backend_falls_back_to_basic_pitch_when_multitrack_fails__removed():
    # The former fallback tests are intentionally retired: the product's
    # default path is now a strict three-model ensemble with no silent downgrade.
    pass
def test_auto_backend_falls_back_to_spectral_when_all_ai_models_fail__removed():
    # The former fallback tests are intentionally retired: the product's
    # default path is now a strict three-model ensemble with no silent downgrade.
    pass
def test_auto_backend_prefers_full_mix_model_when_available__removed():
    # The former fallback tests are intentionally retired: the product's
    # default path is now a strict three-model ensemble with no silent downgrade.
    pass
def test_chord_estimator_recognizes_major_seventh_template(monkeypatch):
    from gcl_transcriber import transcription

    chroma = np.zeros((12, 48), dtype=np.float32)
    chroma[[0, 4, 7, 11], :] = 1.0
    monkeypatch.setattr(
        transcription.librosa.feature,
        "chroma_cqt",
        lambda **_kwargs: chroma,
    )

    chords = transcription._estimate_chords(
        np.ones(22050 * 3, dtype=np.float32), 22050, 120.0
    )

    assert chords
    assert all(chord.root == 0 and chord.quality == "major7" for chord in chords)


def test_chord_estimator_recognizes_dominant_seventh_template(monkeypatch):
    from gcl_transcriber import transcription

    chroma = np.zeros((12, 48), dtype=np.float32)
    chroma[[7, 11, 2, 5], :] = 1.0
    monkeypatch.setattr(
        transcription.librosa.feature,
        "chroma_cqt",
        lambda **_kwargs: chroma,
    )

    chords = transcription._estimate_chords(
        np.ones(22050 * 3, dtype=np.float32), 22050, 120.0
    )

    assert chords
    assert all(chord.root == 7 and chord.quality == "dominant7" for chord in chords)



def test_harmonic_support_restores_consonant_piano_chord_tones():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _retain_harmonic_support

    lead = NoteEvidence(72, 1.0, 1.5, confidence=0.9, salience=0.9)
    support_third = NoteEvidence(68, 1.01, 1.45, confidence=0.8, salience=0.8)
    support_fifth = NoteEvidence(67, 1.02, 1.4, confidence=0.75, salience=0.7)
    weak_peak = NoteEvidence(70, 1.01, 1.3, confidence=0.2, salience=0.9)
    dissonant_peak = NoteEvidence(71, 1.01, 1.3, confidence=0.9, salience=0.9)
    late_note = NoteEvidence(64, 1.3, 1.6, confidence=0.9, salience=0.9)

    result = _retain_harmonic_support(
        [lead, support_third, support_fifth, weak_peak, dissonant_peak, late_note],
        [lead],
    )

    assert {note.pitch for note in result} == {67, 68, 72}
    assert len(result) == 3


def test_harmonic_support_does_not_duplicate_melody():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _retain_harmonic_support

    lead = NoteEvidence(72, 0.0, 0.5)
    octave_duplicate = NoteEvidence(72, 0.01, 0.48)

    result = _retain_harmonic_support([lead, octave_duplicate], [lead])

    assert result == [lead]



def test_transcription_preserves_simultaneous_upper_chord_voices(tmp_path, monkeypatch):
    import pretty_midi
    import soundfile as sf

    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    sr = 22050
    source = tmp_path / "polyphonic.wav"
    samples = np.zeros(sr * 2, dtype=np.float32)
    sf.write(source, samples, sr)

    # Three notes at the same onset represent a piano chord. A melody-only
    # selector would retain just one of these notes and destroy the voicing.
    evidence = [
        NoteEvidence(60, 0.2, 0.8, confidence=0.95, salience=0.95),
        NoteEvidence(64, 0.2, 0.8, confidence=0.92, salience=0.90),
        NoteEvidence(67, 0.2, 0.8, confidence=0.90, salience=0.88),
    ]
    monkeypatch.setattr(transcription, "_pitch_evidence", lambda _y, _sr: evidence)

    destination = tmp_path / "polyphonic.mid"
    transcription.transcribe_audio(
        source, destination, backend="spectral", use_chords=False
    )

    exported = pretty_midi.PrettyMIDI(str(destination))
    pitches = {
        note.pitch
        for instrument in exported.instruments
        for note in instrument.notes
    }
    assert {60, 64, 67}.issubset(pitches)


def test_transkun_backend_preserves_chord_and_sustain_pedal(tmp_path, monkeypatch):
    import pretty_midi
    import soundfile as sf

    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    source = tmp_path / "piano.wav"
    sf.write(source, np.zeros(22050 * 2, dtype=np.float32), 22050)
    evidence = [
        NoteEvidence(60, 0.2, 0.7, confidence=0.98, velocity=72, salience=0.98),
        NoteEvidence(64, 0.2, 0.7, confidence=0.98, velocity=68, salience=0.98),
        NoteEvidence(67, 0.2, 0.7, confidence=0.98, velocity=66, salience=0.98),
    ]
    monkeypatch.setattr(
        transcription,
        "_transkun_evidence",
        lambda _path: (evidence, [{"start": 0.1, "end": 0.9}], "transkun_v2_cpu"),
    )

    destination = tmp_path / "piano.mid"
    result = transcription.transcribe_audio(
        source, destination, backend="transkun", use_chords=False
    )

    midi = pretty_midi.PrettyMIDI(str(destination))
    pitches = {
        note.pitch
        for instrument in midi.instruments
        for note in instrument.notes
    }
    pedal = [
        control
        for instrument in midi.instruments
        for control in instrument.control_changes
        if control.number == 64
    ]

    import pytest

    assert result.backend == "transkun_v2_cpu"
    assert {60, 64, 67}.issubset(pitches)
    assert [event.value for event in pedal] == [127, 0]
    assert pedal[0].time == pytest.approx(0.1, abs=0.002)
    assert pedal[1].time == pytest.approx(0.9, abs=0.002)


def test_transkun_resampling_handles_stereo_without_axis_keyword():
    from gcl_transcriber.transcription import _resample_audio_channels

    audio = np.column_stack((
        np.linspace(-1.0, 1.0, 8, dtype=np.float32),
        np.linspace(1.0, -1.0, 8, dtype=np.float32),
    ))
    calls = []

    def fake_resample(channel, input_rate, output_rate):
        calls.append((channel.copy(), input_rate, output_rate))
        return channel[::2]

    result = _resample_audio_channels(audio, 22050, 16000, fake_resample)

    assert result.shape == (4, 2)
    assert len(calls) == 2
    assert all(call[1:] == (22050, 16000) for call in calls)
    np.testing.assert_array_equal(result[:, 0], audio[::2, 0])
    np.testing.assert_array_equal(result[:, 1], audio[::2, 1])


def test_transkun_resampling_handles_mono():
    from gcl_transcriber.transcription import _resample_audio_channels

    audio = np.arange(8, dtype=np.float32)
    calls = []

    def fake_resample(samples, input_rate, output_rate):
        calls.append((input_rate, output_rate))
        return samples[::2]

    result = _resample_audio_channels(audio, 22050, 16000, fake_resample)

    assert result.shape == (4,)
    assert calls == [(22050, 16000)]


def test_transkun_adapter_reads_note_events_and_pedal_from_model_midi(tmp_path, monkeypatch):
    import contextlib
    import sys
    import types

    import pretty_midi

    from gcl_transcriber.transcription import _transkun_evidence

    source = tmp_path / "input.wav"
    source.write_bytes(b"mock audio")
    midi = pretty_midi.PrettyMIDI()
    instrument = pretty_midi.Instrument(program=0)
    instrument.notes.append(
        pretty_midi.Note(velocity=83, pitch=72, start=0.25, end=0.75)
    )
    instrument.control_changes.extend((
        pretty_midi.ControlChange(number=64, value=127, time=0.2),
        pretty_midi.ControlChange(number=64, value=0, time=0.9),
    ))
    midi.instruments.append(instrument)

    class FakeTensor:
        def to(self, _device):
            return self

    class FakeModel:
        fs = 16000

        def transcribe(self, tensor, **kwargs):
            assert isinstance(tensor, FakeTensor)
            assert kwargs["discardSecondHalf"] is False
            return object()

    torch_stub = types.ModuleType("torch")
    torch_stub.cuda = types.SimpleNamespace(is_available=lambda: False)
    torch_stub.from_numpy = lambda _samples: FakeTensor()
    torch_stub.no_grad = contextlib.nullcontext
    transkun_stub = types.ModuleType("transkun")
    transkun_stub.__path__ = []
    data_stub = types.ModuleType("transkun.Data")
    data_stub.writeMidi = lambda _events: midi
    monkeypatch.setitem(sys.modules, "torch", torch_stub)
    monkeypatch.setitem(sys.modules, "transkun", transkun_stub)
    monkeypatch.setitem(sys.modules, "transkun.Data", data_stub)
    monkeypatch.setattr(
        "gcl_transcriber.transcription._get_transkun_model",
        lambda _device: FakeModel(),
    )
    monkeypatch.setattr(
        "gcl_transcriber.transcription.librosa.load",
        lambda *_args, **_kwargs: (np.ones(16000, dtype=np.float32), 16000),
    )

    notes, pedals, backend = _transkun_evidence(source)

    assert [(note.pitch, note.start, note.end, note.velocity) for note in notes] == [
        (72, 0.25, 0.75, 83)
    ]
    assert pedals[0]["start"] == pytest.approx(0.2)
    assert pedals[0]["end"] == pytest.approx(0.9)
    assert backend == "transkun_v2_cpu"


def test_yourmt3_adapter_imports_multitrack_notes_and_ignores_drums(tmp_path, monkeypatch):
    import sys
    import types

    import pretty_midi

    from gcl_transcriber import transcription

    monkeypatch.setattr(transcription, "ensure_yourmt3_checkpoint", lambda: None)
    source = tmp_path / "mix.wav"
    source.write_bytes(b"mock audio")
    torch_stub = types.ModuleType("torch")
    torch_stub.cuda = types.SimpleNamespace(is_available=lambda: True)
    mt3_stub = types.ModuleType("mt3_infer")

    class FakePrediction:
        def save(self, path):
            midi = pretty_midi.PrettyMIDI()
            keys = pretty_midi.Instrument(program=0)
            keys.notes.append(
                pretty_midi.Note(velocity=91, pitch=64, start=0.1, end=0.6)
            )
            keys.control_changes.extend((
                pretty_midi.ControlChange(number=64, value=127, time=0.05),
                pretty_midi.ControlChange(number=64, value=0, time=0.8),
            ))
            drums = pretty_midi.Instrument(program=0, is_drum=True)
            drums.notes.append(
                pretty_midi.Note(velocity=100, pitch=36, start=0.1, end=0.2)
            )
            midi.instruments.extend((keys, drums))
            midi.write(path)

    class FakeModel:
        def transcribe(self, audio, sr):
            assert len(audio) == 16000
            assert sr == 16000
            return FakePrediction()

    mt3_stub.load_model = lambda name, device: (
        FakeModel() if name == "yourmt3" and device == "cuda" else None
    )
    monkeypatch.setitem(sys.modules, "torch", torch_stub)
    monkeypatch.setitem(sys.modules, "mt3_infer", mt3_stub)
    monkeypatch.setattr(
        transcription.librosa, "load",
        lambda *_args, **_kwargs: (np.ones(16000, dtype=np.float32), 16000),
    )

    notes, pedals, backend = transcription._yourmt3_evidence(source)

    assert [note.pitch for note in notes] == [64]
    import pytest

    assert pedals[0]["start"] == pytest.approx(0.05)
    assert pedals[0]["end"] == pytest.approx(0.8)
    assert backend == "yourmt3_cuda"



def test_yourmt3_model_is_cached_per_device(monkeypatch):
    import sys
    import types

    from gcl_transcriber import transcription

    monkeypatch.setattr(transcription, "ensure_yourmt3_checkpoint", lambda: None)
    calls = []
    fake_model = object()
    mt3_stub = types.ModuleType("mt3_infer")

    def fake_load_model(name, device):
        calls.append((name, device))
        return fake_model

    mt3_stub.load_model = fake_load_model
    monkeypatch.setitem(sys.modules, "mt3_infer", mt3_stub)
    monkeypatch.setattr(transcription, "_YOURMT3_MODELS", {})

    first = transcription._get_yourmt3_model("cpu")
    second = transcription._get_yourmt3_model("cpu")

    assert first is fake_model
    assert second is fake_model
    assert calls == [("yourmt3", "cpu")]

def test_stabilize_note_onsets_only_snaps_near_stable_sixteenth_grid():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _stabilize_note_onsets

    notes = [
        NoteEvidence(60, 0.132, 0.432, confidence=0.9),
        NoteEvidence(64, 0.205, 0.505, confidence=0.9),
    ]
    result = _stabilize_note_onsets(
        notes, np.array([0.0, 0.5, 1.0, 1.5]), 120.0
    )

    assert result[0].start == 0.125
    assert result[0].end == 0.425
    # This onset is too far from the grid and remains expressive/unchanged.
    assert result[1].start == 0.205



def test_stabilize_note_onsets_does_not_snap_same_pitch_reattacks_together():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _stabilize_note_onsets

    notes = [
        NoteEvidence(72, 0.005, 0.105, confidence=0.9),
        NoteEvidence(72, 0.025, 0.125, confidence=0.9),
    ]
    result = _stabilize_note_onsets(
        notes, np.array([0.0, 0.5, 1.0, 1.5]), 120.0
    )

    assert len(result) == 2
    assert result[0].start == pytest.approx(0.0)
    # Both raw onsets are near the same sixteenth-note grid point. The second
    # one remains at its source time instead of being collapsed onto the first.
    assert result[1].start == pytest.approx(0.025)
    assert result[1].start > result[0].start



def test_stabilize_note_onsets_preserves_fused_model_provenance_and_role():
    from gcl_transcriber.pianist import EvidenceContribution, NoteEvidence
    from gcl_transcriber.transcription import _stabilize_note_onsets

    contribution = EvidenceContribution(
        source="yourmt3", pitch=60, start=0.132, end=0.432,
        confidence=0.9, salience=0.8, velocity=77,
    )
    note = NoteEvidence(
        60, 0.132, 0.432, confidence=0.9, velocity=77, salience=0.8,
        provenance=(contribution,), role="melody",
    )

    result = _stabilize_note_onsets(
        [note, NoteEvidence(64, 0.8, 1.1)],
        np.array([0.0, 0.5, 1.0, 1.5]), 120.0,
    )

    snapped = next(item for item in result if item.pitch == 60)
    assert snapped.start == pytest.approx(0.125)
    assert snapped.provenance == (contribution,)
    assert snapped.role == "melody"


def test_stabilize_note_onsets_skips_unstable_beat_tracking():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _stabilize_note_onsets

    notes = [
        NoteEvidence(60, 0.132, 0.432),
        NoteEvidence(64, 0.632, 0.932),
    ]
    result = _stabilize_note_onsets(
        notes, np.array([0.0, 0.5, 1.4, 1.9, 2.8]), 120.0
    )

    assert result == notes




def test_ensemble_consensus_merges_matching_notes_from_three_models():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    yourmt3 = [NoteEvidence(60, 1.00, 1.50, confidence=0.90, salience=0.90)]
    basic = [NoteEvidence(60, 1.03, 1.48, confidence=0.82, salience=0.85)]
    transkun = [NoteEvidence(60, 0.98, 1.46, confidence=0.95, salience=0.92)]

    fused = _ensemble_consensus([
        ("yourmt3", yourmt3),
        ("basic_pitch", basic),
        ("transkun", transkun),
    ])

    assert len(fused) == 1
    assert fused[0].pitch == 60
    assert fused[0].start == pytest.approx(1.0, abs=0.03)
    assert fused[0].end == pytest.approx(1.48, abs=0.03)


def test_ensemble_consensus_rejects_weak_single_model_hallucination():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    weak = NoteEvidence(91, 0.5, 0.7, confidence=0.35, salience=0.3)
    assert _ensemble_consensus([("basic_pitch", [weak])]) == []


def test_ensemble_consensus_keeps_strong_single_model_event():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    strong = NoteEvidence(72, 0.5, 0.9, confidence=0.92, salience=0.9)
    fused = _ensemble_consensus([("transkun", [strong])])

    assert len(fused) == 1
    assert fused[0].pitch == 72


def test_ensemble_runner_requires_all_three_models_and_reports_failures(tmp_path, monkeypatch):
    import soundfile as sf

    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    source = tmp_path / "ensemble.wav"
    sf.write(source, np.zeros(22050, dtype=np.float32), 22050)
    primary = [NoteEvidence(60, 0.2, 0.7, confidence=0.9, salience=0.9)]
    supporting = [NoteEvidence(60, 0.21, 0.68, confidence=0.9, salience=0.9)]
    calls = []
    released = []

    def yourmt3(path):
        calls.append(("yourmt3", path))
        return primary, [], "yourmt3_cpu"

    def basic(path):
        calls.append(("basic_pitch", path))
        return supporting

    def transkun(path):
        calls.append(("transkun", path))
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(transcription, "_yourmt3_evidence", yourmt3)
    monkeypatch.setattr(transcription, "_basic_pitch_evidence", basic)
    monkeypatch.setattr(transcription, "_transkun_evidence", transkun)
    monkeypatch.setattr(
        transcription, "_release_ensemble_model_memory",
        lambda name: released.append(name),
    )

    with pytest.raises(RuntimeError, match="TransKun V2"):
        transcription._ensemble_evidence(source)

    assert [name for name, _ in calls] == ["yourmt3", "basic_pitch", "transkun"]
    assert all(path != source and path.suffix == ".wav" for _, path in calls)
    assert released == ["yourmt3", "basic_pitch", "transkun"]


def test_ensemble_runner_rejects_empty_model_output(tmp_path, monkeypatch):
    import soundfile as sf

    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    source = tmp_path / "empty_model.wav"
    sf.write(source, np.zeros(22050, dtype=np.float32), 22050)
    note = [NoteEvidence(60, 0.2, 0.7, confidence=0.9, salience=0.9)]
    monkeypatch.setattr(transcription, "_yourmt3_evidence", lambda path: (note, [], "yourmt3"))
    monkeypatch.setattr(transcription, "_basic_pitch_evidence", lambda path: [])
    monkeypatch.setattr(transcription, "_transkun_evidence", lambda path: (note, [], "transkun"))
    monkeypatch.setattr(transcription, "_release_ensemble_model_memory", lambda _name: None)

    with pytest.raises(RuntimeError, match="Basic Pitch"):
        transcription._ensemble_evidence(source)


def test_ensemble_runner_fuses_all_three_models_into_one_result(tmp_path, monkeypatch):
    import soundfile as sf

    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    source = tmp_path / "same_input.wav"
    sf.write(source, np.zeros(22050, dtype=np.float32), 22050)
    calls = []
    def event(pitch, start):
        return [NoteEvidence(pitch, start, start + 0.45, confidence=0.9, salience=0.9)]
    monkeypatch.setattr(transcription, "_yourmt3_evidence", lambda path: (calls.append(("yourmt3", path)) or (event(60, 0.2), [], "yourmt3")))
    monkeypatch.setattr(transcription, "_basic_pitch_evidence", lambda path: (calls.append(("basic_pitch", path)) or event(60, 0.21)))
    monkeypatch.setattr(transcription, "_transkun_evidence", lambda path: (calls.append(("transkun", path)) or (event(64, 0.8), [], "transkun")))
    monkeypatch.setattr(transcription, "_release_ensemble_model_memory", lambda _name: None)

    notes, pedals, backend, diagnostics = transcription._ensemble_evidence(source)

    assert [name for name, _ in calls] == ["yourmt3", "basic_pitch", "transkun"]
    assert all(path != source and path.suffix == ".wav" for _, path in calls)
    assert len(notes) == 2
    assert pedals == []
    assert backend == "ensemble_yourmt3_basic_pitch_transkun"
    assert diagnostics and "Đã chạy đủ 3 mô hình" in diagnostics[0]
def test_auto_backend_prefers_ensemble_when_all_three_models_are_installed(tmp_path, monkeypatch):
    import soundfile as sf

    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    source = tmp_path / "auto_ensemble.wav"
    sf.write(source, np.zeros(22050, dtype=np.float32), 22050)
    notes = [NoteEvidence(67, 0.1, 0.5, confidence=0.9, salience=0.9)]
    monkeypatch.setattr(transcription, "_all_ensemble_backends_available", lambda: True)
    monkeypatch.setattr(
        transcription,
        "_ensemble_evidence",
        lambda _path: (notes, [], "ensemble_yourmt3_basic_pitch_transkun", ()),
    )

    def unexpected_single_model(_path):
        raise AssertionError("Auto should prefer Ensemble AI when all models are installed")

    monkeypatch.setattr(transcription, "_yourmt3_evidence", unexpected_single_model)

    result = transcribe_audio(source, tmp_path / "auto_ensemble.mid", use_chords=False)

    assert result.backend == "ensemble_yourmt3_basic_pitch_transkun"
    assert result.detected_notes == 1


def test_explicit_ensemble_backend_runs_three_model_fusion(tmp_path, monkeypatch):
    import soundfile as sf

    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    source = tmp_path / "explicit_ensemble.wav"
    sf.write(source, np.zeros(22050, dtype=np.float32), 22050)
    notes = [NoteEvidence(69, 0.15, 0.55, confidence=0.91, salience=0.9)]
    calls = []

    def ensemble(_path):
        calls.append("ensemble")
        return notes, [], "ensemble_yourmt3_basic_pitch_transkun", ()

    monkeypatch.setattr(transcription, "_ensemble_evidence", ensemble)

    def unexpected_single_model(_path):
        raise AssertionError("Explicit Ensemble must not fall back to spectral or a single model")

    monkeypatch.setattr(transcription, "_yourmt3_evidence", unexpected_single_model)
    monkeypatch.setattr(transcription, "_basic_pitch_evidence", unexpected_single_model)

    result = transcribe_audio(
        source, tmp_path / "explicit_ensemble.mid",
        use_chords=False, backend="ensemble",
    )

    assert calls == ["ensemble"]
    assert result.backend == "ensemble_yourmt3_basic_pitch_transkun"
    assert result.detected_notes == 1
    assert any("Phân vai nguồn trước khi lọc phần đệm" in warning for warning in result.warnings)

def test_transcription_defaults_to_strict_ensemble():
    import inspect

    from gcl_transcriber.transcription import transcribe_audio

    assert inspect.signature(transcribe_audio).parameters["backend"].default == "ensemble"



def test_ensemble_emits_running_and_terminal_model_states(monkeypatch, tmp_path):
    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    sf.write(tmp_path / "source.wav", np.zeros(22050, dtype=np.float32), 22050)
    evidence = [NoteEvidence(60, 0.0, 0.5, confidence=0.9, salience=0.9)]
    monkeypatch.setattr(
        transcription, "_yourmt3_evidence",
        lambda _path: (evidence, [], "yourmt3"),
    )
    monkeypatch.setattr(
        transcription, "_basic_pitch_evidence",
        lambda _path: evidence,
    )
    monkeypatch.setattr(
        transcription, "_transkun_evidence",
        lambda _path: (evidence, [], "transkun"),
    )
    monkeypatch.setattr(transcription, "_release_ensemble_model_memory", lambda _name: None)
    monkeypatch.setattr(transcription, "_ensemble_consensus", lambda _outputs: evidence)
    # This test verifies model progress events, not the optional stem gate.
    monkeypatch.setattr(transcription, "_should_run_vocal_separation", lambda _outputs: False)

    events = []
    fused, _pedals, backend, _warnings = transcription._ensemble_evidence(
        tmp_path / "source.wav",
        progress_callback=lambda model, state: events.append((model, state)),
    )

    assert backend == "ensemble_yourmt3_basic_pitch_transkun"
    assert fused == evidence
    assert events == [
        ("yourmt3", "running"), ("yourmt3", "succeeded"),
        ("basic_pitch", "running"), ("basic_pitch", "succeeded"),
        ("transkun", "running"), ("transkun", "succeeded"),
        ("vocal_separation", "skipped"),
    ]


def test_ensemble_progress_marks_failed_model_and_still_runs_remaining(monkeypatch, tmp_path):
    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    sf.write(tmp_path / "source.wav", np.zeros(22050, dtype=np.float32), 22050)
    evidence = [NoteEvidence(60, 0.0, 0.5, confidence=0.9, salience=0.9)]
    calls = []

    def broken(_path):
        calls.append("yourmt3")
        raise RuntimeError("checkpoint unavailable")

    def basic(_path):
        calls.append("basic_pitch")
        return evidence

    def transkun(_path):
        calls.append("transkun")
        return evidence, [], "transkun"

    monkeypatch.setattr(transcription, "_yourmt3_evidence", broken)
    monkeypatch.setattr(transcription, "_basic_pitch_evidence", basic)
    monkeypatch.setattr(transcription, "_transkun_evidence", transkun)
    monkeypatch.setattr(transcription, "_release_ensemble_model_memory", lambda _name: None)
    events = []

    with pytest.raises(RuntimeError, match="checkpoint unavailable"):
        transcription._ensemble_evidence(
            tmp_path / "source.wav",
            progress_callback=lambda model, state: events.append((model, state)),
        )

    assert calls == ["yourmt3", "basic_pitch", "transkun"]
    assert ("yourmt3", "failed") in events
    assert ("basic_pitch", "succeeded") in events
    assert ("transkun", "succeeded") in events



def test_torch_cpu_threads_scale_with_host_and_leave_headroom():
    from gcl_transcriber.transcription import _configure_torch_cpu_threads

    class FakeTorch:
        intra = None
        inter = None

        @classmethod
        def set_num_threads(cls, value):
            cls.intra = value

        @classmethod
        def set_num_interop_threads(cls, value):
            cls.inter = value

    assert _configure_torch_cpu_threads(FakeTorch, 8) == 7
    assert FakeTorch.intra == 7
    assert FakeTorch.inter == 3
    assert _configure_torch_cpu_threads(FakeTorch, 4) == 3
    assert _configure_torch_cpu_threads(FakeTorch, 64) == 32



def test_ensemble_consensus_accepts_only_strong_vocal_lead_solo_notes():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    strong_lead = NoteEvidence(
        74, 0.5, 0.72, confidence=0.92, salience=0.90
    )
    weak_lead = NoteEvidence(
        76, 1.0, 1.22, confidence=0.55, salience=0.50
    )
    bass_leak = NoteEvidence(
        43, 1.5, 1.8, confidence=0.99, salience=0.99
    )

    fused = _ensemble_consensus([
        ("vocal_lead", [strong_lead, weak_lead, bass_leak])
    ])

    assert [note.pitch for note in fused] == [74]


def test_ensemble_uses_demucs_vocal_as_auxiliary_not_replacement(
    tmp_path, monkeypatch
):
    import importlib.util
    from types import SimpleNamespace

    import soundfile as sf

    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    source = tmp_path / "full_mix.wav"
    vocal = tmp_path / "separated_vocals.wav"
    accompaniment = tmp_path / "separated_no_vocals.wav"
    sf.write(source, np.zeros(22050, dtype=np.float32), 22050)
    sf.write(vocal, np.zeros(22050, dtype=np.float32), 22050)
    sf.write(accompaniment, np.zeros(22050, dtype=np.float32), 22050)

    monkeypatch.setattr(
        importlib.util, "find_spec",
        lambda name: object() if name == "demucs" else None,
    )

    class FakeSeparator:
        def __init__(self, **_kwargs):
            pass

        def separate(self, input_path, _output_dir):
            assert input_path == source
            return SimpleNamespace(
                vocals_path=vocal,
                accompaniment_path=accompaniment,
            )

    from gcl_transcriber import vocal_separation
    monkeypatch.setattr(
        vocal_separation, "DemucsVocalSeparator", FakeSeparator
    )

    full_mix_calls = []
    released = []
    primary = [NoteEvidence(48, 0.2, 0.6, confidence=0.95, salience=0.95)]
    support = [NoteEvidence(48, 0.21, 0.59, confidence=0.9, salience=0.9)]
    lead = [NoteEvidence(74, 0.8, 1.0, confidence=0.96, salience=0.95)]

    def yourmt3(path):
        full_mix_calls.append(("yourmt3", path))
        return primary, [], "yourmt3_cpu"

    def basic(path):
        full_mix_calls.append(("basic_pitch", path))
        return lead if path == vocal else support

    def transkun(path):
        full_mix_calls.append(("transkun", path))
        return support, [], "transkun_cpu"

    monkeypatch.setattr(transcription, "_yourmt3_evidence", yourmt3)
    monkeypatch.setattr(transcription, "_basic_pitch_evidence", basic)
    monkeypatch.setattr(transcription, "_transkun_evidence", transkun)
    monkeypatch.setattr(
        transcription, "_release_ensemble_model_memory",
        lambda name: released.append(name),
    )

    fused, _pedals, backend, warnings = transcription._ensemble_evidence(source)

    separated_paths = {vocal, accompaniment}
    primary_paths = [
        path for _name, path in full_mix_calls if path not in separated_paths
    ]
    assert len(primary_paths) == 3
    assert all(path != source and path.suffix == ".wav" for path in primary_paths)
    assert ("basic_pitch", vocal) in full_mix_calls
    assert ("basic_pitch", accompaniment) in full_mix_calls
    assert {note.pitch for note in fused} >= {48, 74}
    assert backend == "ensemble_yourmt3_basic_pitch_transkun"
    assert any("Vocal stem đóng góp" in warning for warning in warnings)
    assert any("Instrumental stem đóng góp" in warning for warning in warnings)
    assert released.count("basic_pitch") == 2



def test_ensemble_fusion_records_per_model_note_provenance():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    fused = _ensemble_consensus([
        ("yourmt3", [NoteEvidence(72, 0.20, 0.55, 0.90, 84, 0.90)]),
        ("basic_pitch", [NoteEvidence(72, 0.22, 0.53, 0.85, 79, 0.82)]),
        ("transkun", [NoteEvidence(72, 0.19, 0.54, 0.92, 88, 0.91)]),
    ])

    assert len(fused) == 1
    assert {item.source for item in fused[0].provenance} == {
        "yourmt3", "basic_pitch", "transkun"
    }
    assert all(item.pitch == 72 for item in fused[0].provenance)


def test_vocal_separation_gate_skips_when_lead_is_already_corroborated():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _should_run_vocal_separation

    evidence = [
        NoteEvidence(72, 0.0, 0.25, confidence=0.92, salience=0.90),
        NoteEvidence(74, 0.5, 0.8, confidence=0.90, salience=0.88),
        NoteEvidence(76, 1.0, 1.3, confidence=0.91, salience=0.91),
        NoteEvidence(48, 0.0, 0.5, confidence=0.95, salience=0.95),
    ]
    assert _should_run_vocal_separation([
        ("yourmt3", evidence),
        ("basic_pitch", evidence),
        ("transkun", evidence),
    ]) is False


def test_vocal_separation_gate_skips_if_primary_model_is_missing():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _should_run_vocal_separation

    evidence = [NoteEvidence(60, 0.0, 0.5, confidence=0.9, salience=0.9)]
    assert _should_run_vocal_separation([
        ("basic_pitch", evidence), ("transkun", evidence)
    ]) is False



def test_transcription_does_not_infer_chords_by_default():
    import inspect

    from gcl_transcriber.transcription import transcribe_audio

    assert inspect.signature(transcribe_audio).parameters["use_chords"].default is False



def test_ensemble_retry_reuses_successful_models_and_only_reruns_failed_backend(
    tmp_path, monkeypatch
):
    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    source = tmp_path / "recover.wav"
    sf.write(source, np.zeros(2 * 22050, dtype=np.float32), 22050)
    note = [NoteEvidence(72, 0.2, 0.6, confidence=0.9, salience=0.9)]
    calls = {"yourmt3": 0, "basic_pitch": 0, "transkun": 0}
    basic_should_fail = {"value": True}

    def yourmt3(_path):
        calls["yourmt3"] += 1
        return note, [], "yourmt3_cpu"

    def basic_pitch(_path):
        calls["basic_pitch"] += 1
        if basic_should_fail["value"]:
            raise RuntimeError("temporary Basic Pitch failure")
        return note

    def transkun(_path):
        calls["transkun"] += 1
        return note, [], "transkun_v2_cpu"

    monkeypatch.setattr(transcription, "_yourmt3_evidence", yourmt3)
    monkeypatch.setattr(transcription, "_basic_pitch_evidence", basic_pitch)
    monkeypatch.setattr(transcription, "_transkun_evidence", transkun)
    monkeypatch.setattr(transcription, "_release_ensemble_model_memory", lambda _name: None)

    with pytest.raises(RuntimeError, match="temporary Basic Pitch failure"):
        transcription._ensemble_evidence(source)

    assert calls == {"yourmt3": 1, "basic_pitch": 1, "transkun": 1}
    basic_should_fail["value"] = False
    states = []
    fused, _pedals, backend, _warnings = transcription._ensemble_evidence(
        source,
        progress_callback=lambda model, state: states.append((model, state)),
    )

    assert calls == {"yourmt3": 1, "basic_pitch": 2, "transkun": 1}
    assert ("yourmt3", "cached") in states
    assert ("transkun", "cached") in states
    assert ("basic_pitch", "succeeded") in states
    assert backend == "ensemble_yourmt3_basic_pitch_transkun"
    assert len(fused) == 1


def test_fusion_confidence_increases_with_independent_model_agreement():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    note = NoteEvidence(72, 1.0, 1.4, confidence=0.68, salience=0.96)
    single = _ensemble_consensus([("yourmt3", [note])])[0].confidence
    double = _ensemble_consensus([
        ("yourmt3", [note]),
        ("basic_pitch", [note]),
    ])[0].confidence
    triple = _ensemble_consensus([
        ("yourmt3", [note]),
        ("basic_pitch", [note]),
        ("transkun", [note]),
    ])[0].confidence

    assert 0.0 < single < double < triple <= 1.0


def test_transcription_cancellation_is_honored_before_audio_processing():
    import threading

    from gcl_transcriber.transcription import TranscriptionCancelled, transcribe_audio

    cancel_event = threading.Event()
    cancel_event.set()
    with pytest.raises(TranscriptionCancelled):
        transcribe_audio(
            "this-file-does-not-need-to-exist.wav",
            "never-export.mid",
            cancel_event=cancel_event,
        )



def test_yourmt3_retries_cpu_when_cuda_model_loading_or_inference_ooms(
    tmp_path, monkeypatch
):
    import sys
    from types import ModuleType, SimpleNamespace

    import pretty_midi

    from gcl_transcriber import transcription

    source = tmp_path / "yourmt3_oom.wav"
    sf.write(source, np.zeros(16000, dtype=np.float32), 16000)
    torch_stub = ModuleType("torch")
    torch_stub.cuda = SimpleNamespace(is_available=lambda: True)
    monkeypatch.setitem(sys.modules, "torch", torch_stub)
    monkeypatch.setattr(
        transcription.librosa,
        "load",
        lambda *_args, **_kwargs: (np.ones(16000, dtype=np.float32), 16000),
    )
    calls = []
    released = []

    class FakePrediction:
        def save(self, path):
            midi = pretty_midi.PrettyMIDI()
            instrument = pretty_midi.Instrument(program=0)
            instrument.notes.append(pretty_midi.Note(85, 72, 0.1, 0.5))
            midi.instruments.append(instrument)
            midi.write(path)

    class FakeModel:
        def __init__(self, device):
            self.device = device

        def transcribe(self, _audio, sr):
            assert sr == 16000
            calls.append(self.device)
            if self.device == "cuda":
                raise RuntimeError("CUDA out of memory")
            return FakePrediction()

    monkeypatch.setattr(
        transcription,
        "_get_yourmt3_model",
        lambda device: FakeModel(device),
    )
    monkeypatch.setattr(
        transcription,
        "_release_ensemble_model_memory",
        lambda name: released.append(name),
    )

    notes, _pedals, backend = transcription._yourmt3_evidence(source)

    assert calls == ["cuda", "cpu"]
    assert released == ["yourmt3"]
    assert [note.pitch for note in notes] == [72]
    assert backend == "yourmt3_cpu"


def test_transkun_retries_cpu_when_cuda_inference_ooms(tmp_path, monkeypatch):
    import contextlib
    import sys
    from types import ModuleType, SimpleNamespace

    import pretty_midi

    from gcl_transcriber import transcription

    source = tmp_path / "transkun_oom.wav"
    sf.write(source, np.zeros(16000, dtype=np.float32), 16000)
    torch_stub = ModuleType("torch")
    torch_stub.cuda = SimpleNamespace(is_available=lambda: True)
    torch_stub.from_numpy = lambda samples: SimpleNamespace(to=lambda _device: samples)
    torch_stub.no_grad = contextlib.nullcontext
    soxr_stub = ModuleType("soxr")
    soxr_stub.resample = lambda samples, *_args, **_kwargs: samples
    transkun_stub = ModuleType("transkun")
    transkun_stub.__path__ = []
    data_stub = ModuleType("transkun.Data")
    predicted = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0)
    piano.notes.append(pretty_midi.Note(82, 60, 0.2, 0.6))
    predicted.instruments.append(piano)
    data_stub.writeMidi = lambda _events: predicted
    monkeypatch.setitem(sys.modules, "torch", torch_stub)
    monkeypatch.setitem(sys.modules, "soxr", soxr_stub)
    monkeypatch.setitem(sys.modules, "transkun", transkun_stub)
    monkeypatch.setitem(sys.modules, "transkun.Data", data_stub)
    monkeypatch.setattr(
        transcription.librosa,
        "load",
        lambda *_args, **_kwargs: (
            np.ones(16000, dtype=np.float32),
            16000,
        ),
    )
    calls = []
    released = []

    class FakeModel:
        fs = 16000

        def __init__(self, device):
            self.device = device

        def transcribe(self, _tensor, **_kwargs):
            calls.append(self.device)
            if self.device == "cuda":
                raise RuntimeError("CUDA out of memory")
            return object()

    monkeypatch.setattr(
        transcription, "_get_transkun_model", lambda device: FakeModel(device)
    )
    monkeypatch.setattr(
        transcription,
        "_release_ensemble_model_memory",
        lambda name: released.append(name),
    )

    notes, _pedals, backend = transcription._transkun_evidence(source)

    assert calls == ["cuda", "cpu"]
    assert released == ["transkun"]
    assert [note.pitch for note in notes] == [60]
    assert backend == "transkun_v2_cpu"


def test_cuda_oom_detector_does_not_classify_unrelated_errors():
    from gcl_transcriber.transcription import _is_cuda_oom

    assert _is_cuda_oom(RuntimeError("CUDA out of memory"))
    assert _is_cuda_oom(RuntimeError("CUDNN_STATUS_ALLOC_FAILED"))
    assert not _is_cuda_oom(RuntimeError("corrupt MIDI output"))



def test_vocal_pitch_correction_preserves_note_role_and_model_provenance():
    from gcl_transcriber.pianist import EvidenceContribution, NoteEvidence
    from gcl_transcriber.transcription import _apply_vocal_guidance_suggestions
    from gcl_transcriber.vocal_guidance import (
        VocalGuidanceReport,
        VocalNoteSuggestion,
    )

    contribution = EvidenceContribution(
        source="yourmt3", pitch=60, start=1.0, end=1.5,
        confidence=0.61, salience=0.72, velocity=83,
    )
    source_note = NoteEvidence(
        pitch=60, start=1.0, end=1.5, confidence=0.61,
        velocity=83, salience=0.72,
        provenance=(contribution,), role="melody",
    )
    suggestion = VocalNoteSuggestion(
        start=1.0, end=1.5, source_pitch=60, suggested_pitch=62,
        source_confidence=0.61, score=0.91, margin=0.24,
        improvement=0.18, velocity=83, reasons=("supported by scale",),
    )
    report = VocalGuidanceReport(
        anchor_count=2, inspected_candidates=1, unresolved_candidates=0,
        tessitura_low=60, tessitura_high=76, suggestions=(suggestion,),
        warnings=(),
    )

    corrected, updated_report = _apply_vocal_guidance_suggestions(
        [source_note], report
    )

    assert corrected[0].pitch == 62
    assert corrected[0].role == "melody"
    assert corrected[0].provenance == (contribution,)
    assert corrected[0].start == source_note.start
    assert corrected[0].end == source_note.end
    assert corrected[0].velocity == source_note.velocity
    assert corrected[0].confidence == source_note.confidence
    assert corrected[0].salience == source_note.salience
    assert updated_report.suggestions[0].applied is True

def test_vocal_pitch_correction_does_not_override_two_model_pitch_consensus():
    from gcl_transcriber.pianist import EvidenceContribution, NoteEvidence
    from gcl_transcriber.transcription import _apply_vocal_guidance_suggestions
    from gcl_transcriber.vocal_guidance import (
        VocalGuidanceReport,
        VocalNoteSuggestion,
    )

    provenance = (
        EvidenceContribution(
            source="yourmt3", pitch=63, start=1.0, end=1.3,
            confidence=0.68, salience=0.90, velocity=82,
        ),
        EvidenceContribution(
            source="vocal_lead", pitch=63, start=1.0, end=1.3,
            confidence=0.55, salience=0.62, velocity=78,
        ),
    )
    source_note = NoteEvidence(
        pitch=63, start=1.0, end=1.3, confidence=0.58,
        velocity=80, salience=0.70, provenance=provenance, role="melody",
    )
    suggestion = VocalNoteSuggestion(
        start=1.0, end=1.3, source_pitch=63, suggested_pitch=64,
        source_confidence=0.58, score=0.94, margin=0.25,
        improvement=0.20, velocity=80, reasons=("supported by scale",),
    )
    report = VocalGuidanceReport(
        anchor_count=3, inspected_candidates=1, unresolved_candidates=0,
        tessitura_low=60, tessitura_high=76, suggestions=(suggestion,),
        warnings=(),
    )

    corrected, updated_report = _apply_vocal_guidance_suggestions(
        [source_note], report
    )

    assert corrected[0].pitch == 63
    assert corrected[0].provenance == provenance
    assert updated_report.suggestions[0].applied is False


def test_serialized_note_count_and_sidecar_match_midi_after_tick_coalescing(tmp_path, monkeypatch):
    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

    sample_rate = 22050
    source = tmp_path / "count-audit.wav"
    sf.write(source, np.zeros(sample_rate * 2, dtype=np.float32), sample_rate)

    evidence = [
        NoteEvidence(60, 0.2, 0.5, confidence=0.9, salience=0.9),
        NoteEvidence(48, 0.2, 0.7, confidence=0.9, salience=0.9),
    ]
    monkeypatch.setattr(transcription, "_pitch_evidence", lambda _samples, _sr: evidence)

    def make_colliding_midi(*_args, **_kwargs):
        midi = pretty_midi.PrettyMIDI(initial_tempo=120)
        right = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
        left = pretty_midi.Instrument(program=0, name="Piano - Left Hand / Source")
        # Same pitch and same tick, with different ends/velocities: serializer
        # deliberately retains one deterministic event for this collision.
        right.notes.extend([
            pretty_midi.Note(55, 60, 0.2, 0.5),
            pretty_midi.Note(88, 60, 0.2, 0.8),
        ])
        left.notes.append(pretty_midi.Note(60, 48, 0.2, 0.7))
        midi.instruments.extend((right, left))
        return midi

    monkeypatch.setattr(transcription, "arrange_as_piano", make_colliding_midi)
    destination = tmp_path / "count-audit.mid"
    result = transcribe_audio(source, destination, backend="spectral", use_chords=False)

    reopened = pretty_midi.PrettyMIDI(str(destination))
    actual_count = sum(len(track.notes) for track in reopened.instruments)
    assert result.pre_serialization_notes == 3
    assert result.exported_notes == actual_count == 2
    assert any("3 trước tuần tự hóa, 2 sau" in warning for warning in result.warnings)

    payload = json.loads(result.sidecar_path.read_text(encoding="utf-8"))
    assert payload["midi_quality"]["note_count"] == 2
    assert len(payload["note_evidence_ledger"]["exported_midi_events"]) == 2




def test_vocal_separation_gate_uses_cross_model_note_agreement():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _should_run_vocal_separation

    outputs = [
        ("yourmt3", [
            NoteEvidence(72, 0.0, 0.3, confidence=0.96, salience=0.94),
            NoteEvidence(79, 1.0, 1.3, confidence=0.92, salience=0.91),
        ]),
        ("basic_pitch", [
            NoteEvidence(74, 0.5, 0.8, confidence=0.96, salience=0.94),
            NoteEvidence(81, 1.5, 1.8, confidence=0.92, salience=0.91),
        ]),
        ("transkun", [
            NoteEvidence(76, 1.0, 1.3, confidence=0.96, salience=0.94),
            NoteEvidence(83, 2.0, 2.3, confidence=0.92, salience=0.91),
        ]),
    ]

    assert _should_run_vocal_separation(outputs) is True
