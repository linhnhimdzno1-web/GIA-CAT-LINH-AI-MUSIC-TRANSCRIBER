import numpy as np
import pytest

from gcl_transcriber.transcription import _pitch_evidence, transcribe_audio


def test_playable_piano_reduction_limits_upper_voices_and_keeps_bass():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _reduce_to_playable_piano_voices

    notes = [
        NoteEvidence(72, 0.00, 0.35, confidence=0.8, salience=0.8),
        NoteEvidence(86, 0.01, 0.30, confidence=0.8, salience=0.8),
        NoteEvidence(60, 0.02, 0.28, confidence=0.8, salience=0.8),
        NoteEvidence(74, 0.50, 0.82, confidence=0.8, salience=0.8),
        NoteEvidence(88, 0.51, 0.80, confidence=0.8, salience=0.8),
        NoteEvidence(62, 0.52, 0.78, confidence=0.8, salience=0.8),
        NoteEvidence(76, 1.00, 1.30, confidence=0.8, salience=0.8),
        NoteEvidence(90, 1.01, 1.28, confidence=0.8, salience=0.8),
        NoteEvidence(40, 0.00, 0.30, confidence=0.8, salience=0.8),
        NoteEvidence(41, 0.50, 0.80, confidence=0.8, salience=0.8),
    ]

    reduced = _reduce_to_playable_piano_voices(notes)
    pitches = {note.pitch for note in reduced}
    assert {72, 74, 76}.issubset(pitches)
    assert {40, 41}.issubset(pitches)
    assert 90 not in pitches
    assert all(24 <= note.pitch <= 96 for note in reduced)


def test_instrument_contribution_summary_counts_final_note_provenance():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _instrument_contribution_summary

    notes = [
        NoteEvidence(
            60, 0.0, 0.3, source_programs=(0,),
            source_instruments=("Acoustic Grand Piano",),
        ),
        NoteEvidence(
            64, 0.4, 0.7, source_programs=(0, 40),
            source_instruments=("Acoustic Grand Piano", "Violin"),
        ),
        NoteEvidence(67, 0.8, 1.0),
    ]

    summary = _instrument_contribution_summary(notes)

    assert summary["program_notes"] == {0: 2, 40: 1}
    assert summary["instrument_notes"] == {
        "Acoustic Grand Piano": 2,
        "Violin": 1,
    }
    assert summary["notes_without_instrument_identity"] == 1


def test_ensemble_consensus_preserves_multitrack_instrument_identity():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    sources = [
        ("yourmt3", [
            NoteEvidence(
                72, 1.0, 1.3, confidence=0.5, salience=0.5,
                source_programs=(0,), source_instruments=("Acoustic Grand Piano",),
            )
        ]),
        ("basic_pitch", [NoteEvidence(72, 1.01, 1.29, confidence=0.8, salience=0.8)]),
        ("transkun", [
            NoteEvidence(
                72, 1.02, 1.28, confidence=0.5, salience=0.5,
                source_programs=(40,), source_instruments=("Violin",),
            )
        ]),
    ]

    fused = _ensemble_consensus(sources)

    assert len(fused) == 1
    assert fused[0].source_models == ("basic_pitch", "transkun", "yourmt3")
    assert fused[0].source_programs == (0, 40)
    assert fused[0].source_instruments == ("Acoustic Grand Piano", "Violin")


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
    assert result.backend == "spectral"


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
    # TransKun MIDI has no calibrated confidence field; adapter must not
    # fabricate near-certain probabilities from the mere presence of a note.
    assert notes[0].confidence == pytest.approx(0.50)
    assert notes[0].salience == pytest.approx(0.50)
    assert pedals[0]["start"] == pytest.approx(0.2)
    assert pedals[0]["end"] == pytest.approx(0.9)
    assert backend == "transkun_v2_cpu"


def test_yourmt3_adapter_imports_multitrack_notes_and_ignores_drums(tmp_path, monkeypatch):
    import sys
    import types

    import pretty_midi

    from gcl_transcriber import transcription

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

    # YourMT3 MIDI export has no calibrated note-level probability.
    assert notes[0].confidence == pytest.approx(0.50)
    assert notes[0].salience == pytest.approx(0.50)
    assert pedals[0]["start"] == pytest.approx(0.05)
    assert pedals[0]["end"] == pytest.approx(0.8)
    assert backend == "yourmt3_cuda"



def test_yourmt3_model_is_cached_per_device(monkeypatch):
    import sys
    import types

    from gcl_transcriber import transcription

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



def test_ensemble_contribution_summary_counts_surviving_piano_evidence():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_contribution_summary

    notes = [
        NoteEvidence(60, 0.0, 0.3, source_models=("yourmt3", "basic_pitch")),
        NoteEvidence(64, 0.5, 0.8, source_models=("transkun",)),
        NoteEvidence(67, 1.0, 1.3, source_models=()),
        NoteEvidence(72, 1.5, 1.8, source_models=("yourmt3", "basic_pitch", "transkun")),
    ]

    assert _ensemble_contribution_summary(notes) == {
        "model_notes": {
            "yourmt3": 2,
            "basic_pitch": 2,
            "transkun": 2,
        },
        "vote_distribution": {
            "1_model": 1,
            "2_model": 1,
            "3_model": 1,
        },
        "notes_without_provenance": 1,
    }


def test_ensemble_consensus_records_model_provenance_and_vote_distribution():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus, _ensemble_vote_distribution

    yourmt3 = [
        NoteEvidence(60, 0.0, 0.4, confidence=0.9, salience=0.9),
        NoteEvidence(64, 1.0, 1.4, confidence=0.9, salience=0.9),
    ]
    basic = [
        NoteEvidence(60, 0.01, 0.39, confidence=0.8, salience=0.8),
        NoteEvidence(67, 2.0, 2.4, confidence=0.5, salience=0.5),
    ]
    transkun = [
        NoteEvidence(60, 0.02, 0.38, confidence=0.5, salience=0.5),
        NoteEvidence(64, 1.02, 1.38, confidence=0.5, salience=0.5),
    ]

    fused = _ensemble_consensus([
        ("yourmt3", yourmt3),
        ("basic_pitch", basic),
        ("transkun", transkun),
    ])

    assert fused[0].source_models == ("basic_pitch", "transkun", "yourmt3")
    assert fused[1].source_models == ("transkun", "yourmt3")
    assert _ensemble_vote_distribution(fused) == {
        "1_model": 0,
        "2_model": 1,
        "3_model": 1,
    }


def test_uncalibrated_transkun_event_cannot_pass_solo_confidence_gate():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    # TransKun's MIDI writer exports no calibrated note probability.
    # Its neutral prior must not be mistaken for a strong solo detection.
    uncalibrated = NoteEvidence(
        72, 0.5, 0.9, confidence=0.50, salience=0.50
    )
    assert _ensemble_consensus([("transkun", [uncalibrated])]) == []


def test_uncalibrated_transkun_still_refines_a_corroborated_note():
    from gcl_transcriber.pianist import NoteEvidence
    from gcl_transcriber.transcription import _ensemble_consensus

    primary = NoteEvidence(
        72, 0.50, 0.80, confidence=0.96, salience=0.96
    )
    transkun = NoteEvidence(
        72, 0.54, 0.84, confidence=0.50, salience=0.50
    )
    fused = _ensemble_consensus([
        ("yourmt3", [primary]),
        ("transkun", [transkun]),
    ])

    assert len(fused) == 1
    assert 0.50 < fused[0].start < 0.54
    assert fused[0].confidence < primary.confidence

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
    assert all(path == source for _, path in calls)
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
    assert all(path == source for _, path in calls)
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

def test_transcription_defaults_to_strict_ensemble():
    import inspect

    from gcl_transcriber.transcription import transcribe_audio

    assert inspect.signature(transcribe_audio).parameters["backend"].default == "ensemble"



def test_ensemble_emits_running_and_terminal_model_states(monkeypatch, tmp_path):
    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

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
    ]


def test_ensemble_progress_marks_failed_model_and_still_runs_remaining(monkeypatch, tmp_path):
    from gcl_transcriber import transcription
    from gcl_transcriber.pianist import NoteEvidence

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
