import pretty_midi
import pytest

from gcl_transcriber.pianist import (
    ArrangementOptions,
    ChordEvidence,
    NoteEvidence,
    apply_audio_guided_dynamics,
    arrange_as_piano,
    reduce_to_musical_essentials,
    select_melodic_line,
)


def test_reduction_keeps_confident_melody_and_deduplicates():
    notes = [
        NoteEvidence(60, 0.0, 0.5, confidence=0.95, salience=0.9),
        NoteEvidence(60, 0.01, 0.49, confidence=0.7, salience=0.8),
        NoteEvidence(62, 0.5, 0.8, confidence=0.2, salience=0.9),
        NoteEvidence(64, 0.8, 1.0, confidence=0.9, salience=0.2),
    ]
    kept, report = reduce_to_musical_essentials(notes, level="balanced")
    assert [n.pitch for n in kept] == [60]
    assert kept[0].start == 0.0
    assert kept[0].end == 0.5
    assert kept[0].velocity == 80
    assert report.removed_duplicates == 1
    assert report.removed_low_value == 2


def test_duplicate_reduction_unions_source_model_and_instrument_provenance():
    notes = [
        NoteEvidence(
            60, 0.0, 0.5, confidence=0.95, salience=0.9,
            source_models=("yourmt3",), source_programs=(0,),
            source_instruments=("Piano",),
        ),
        NoteEvidence(
            60, 0.01, 0.49, confidence=0.7, salience=0.8,
            source_models=("transkun",), source_programs=(40,),
            source_instruments=("Violin",),
        ),
    ]
    kept, _ = reduce_to_musical_essentials(notes)
    assert len(kept) == 1
    assert kept[0].source_models == ("transkun", "yourmt3")
    assert kept[0].source_programs == (0, 40)
    assert kept[0].source_instruments == ("Piano", "Violin")


def test_simple_reduction_is_sparser_than_performance():
    notes = [
        NoteEvidence(pitch, i * 0.2, i * 0.2 + 0.15, salience=value)
        for i, (pitch, value) in enumerate([(60, 0.9), (62, 0.4), (64, 0.25)])
    ]
    simple, _ = reduce_to_musical_essentials(notes, level="simple")
    performance, _ = reduce_to_musical_essentials(notes, level="performance")
    assert len(simple) < len(performance)


def test_arrangement_creates_melody_and_intentional_accompaniment():
    melody = [NoteEvidence(72, 0.0, 0.4), NoteEvidence(74, 0.5, 0.9)]
    chords = [ChordEvidence(0.0, 2.0, root=0, quality="major")]
    midi = arrange_as_piano(
        melody, chords,
        options=ArrangementOptions(tempo_bpm=120, accompaniment="broken"),
    )
    assert len(midi.instruments) == 3
    assert midi.instruments[0].name.endswith("Melody")
    assert midi.instruments[1].name.endswith("Source")
    assert midi.instruments[2].name.endswith("Inferred Harmony")
    assert len(midi.instruments[0].notes) == 2
    assert len(midi.instruments[1].notes) == 0
    assert len(midi.instruments[2].notes) >= 3
    assert all(isinstance(n, pretty_midi.Note) for t in midi.instruments for n in t.notes)


def test_no_chord_evidence_does_not_invent_accompaniment():
    midi = arrange_as_piano([NoteEvidence(60, 0.0, 0.5)])
    assert len(midi.instruments[0].notes) == 1
    assert len(midi.instruments[1].notes) == 0


def test_invalid_confidence_is_rejected():
    with pytest.raises(ValueError):
        reduce_to_musical_essentials([NoteEvidence(60, 0.0, 0.5, confidence=1.2)])


def test_low_register_source_notes_are_assigned_to_left_hand():
    midi = arrange_as_piano([
        NoteEvidence(48, 0.0, 0.4),
        NoteEvidence(72, 0.5, 0.9),
    ])
    assert [note.pitch for note in midi.instruments[0].notes] == [72]
    assert [note.pitch for note in midi.instruments[1].notes] == [48]


def test_melodic_line_prefers_coherent_contour_over_competing_notes():
    notes = [
        NoteEvidence(72, 0.00, 0.35, confidence=0.96, salience=0.96),
        NoteEvidence(60, 0.02, 0.30, confidence=0.95, salience=0.95),
        NoteEvidence(74, 0.50, 0.82, confidence=0.75, salience=0.75),
        NoteEvidence(84, 0.52, 0.80, confidence=0.85, salience=0.85),
        NoteEvidence(90, 1.00, 1.25, confidence=1.00, salience=1.00),
    ]

    melody = select_melodic_line(notes)

    assert [note.pitch for note in melody] == [72, 74]



def test_melodic_selector_supports_a_bass_register_center():
    notes = [
        NoteEvidence(36, 0.0, 0.3, confidence=0.8, salience=0.8),
        NoteEvidence(48, 0.01, 0.3, confidence=0.8, salience=0.8),
        NoteEvidence(38, 0.5, 0.8, confidence=0.8, salience=0.8),
        NoteEvidence(50, 0.51, 0.8, confidence=0.8, salience=0.8),
    ]
    bass = select_melodic_line(
        notes, minimum_pitch=24, maximum_pitch=54, register_center=42.0
    )
    assert [note.pitch for note in bass] == [36, 38]


def test_performance_accompaniment_is_denser_than_balanced():
    chord = [ChordEvidence(0.0, 4.0, root=0, quality="major", confidence=0.95)]
    balanced = arrange_as_piano(
        [], chord, options=ArrangementOptions(level="balanced", tempo_bpm=120)
    )
    performance = arrange_as_piano(
        [], chord, options=ArrangementOptions(level="performance", tempo_bpm=120)
    )

    assert len(performance.instruments[2].notes) > len(balanced.instruments[2].notes)


def test_melody_velocity_gets_subtle_bar_downbeat_accent():
    melody = [
        NoteEvidence(72, 0.0, 0.4, velocity=70),
        NoteEvidence(74, 0.5, 0.9, velocity=70),
        NoteEvidence(76, 1.0, 1.4, velocity=70),
        NoteEvidence(77, 1.5, 1.9, velocity=70),
        NoteEvidence(79, 2.0, 2.4, velocity=70),
    ]
    midi = arrange_as_piano(
        melody, options=ArrangementOptions(tempo_bpm=120, beats_per_bar=4)
    )
    velocities = [note.velocity for note in midi.instruments[0].notes]

    assert velocities[0] == 76
    assert velocities[1] == 70
    assert velocities[2] == 73
    assert max(velocities) - min(velocities) <= 6


def test_melodic_line_uses_whole_phrase_to_reject_a_loud_upper_chord_tone():
    notes = [
        NoteEvidence(72, 0.00, 0.45, confidence=0.91, salience=0.90),
        NoteEvidence(86, 0.01, 0.70, confidence=1.00, salience=1.00),
        NoteEvidence(74, 0.50, 0.88, confidence=0.90, salience=0.90),
        NoteEvidence(76, 1.00, 1.35, confidence=0.90, salience=0.90),
        NoteEvidence(77, 1.50, 1.85, confidence=0.90, salience=0.90),
    ]
    melody = select_melodic_line(notes)
    assert [note.pitch for note in melody] == [72, 74, 76, 77]


def test_melodic_line_keeps_a_real_high_register_melody_with_strong_evidence():
    notes = [
        NoteEvidence(60, 0.00, 0.25, confidence=0.65, salience=0.60),
        NoteEvidence(84, 0.02, 0.30, confidence=0.99, salience=0.99),
        NoteEvidence(62, 0.50, 0.75, confidence=0.65, salience=0.60),
        NoteEvidence(86, 0.52, 0.82, confidence=0.99, salience=0.99),
        NoteEvidence(64, 1.00, 1.25, confidence=0.65, salience=0.60),
        NoteEvidence(87, 1.02, 1.30, confidence=0.99, salience=0.99),
    ]
    melody = select_melodic_line(notes)
    assert [note.pitch for note in melody] == [84, 86, 87]


def test_melodic_line_allows_a_supported_octave_leap():
    notes = [
        NoteEvidence(68, 0.00, 0.30, confidence=0.94, salience=0.92),
        NoteEvidence(80, 0.50, 0.80, confidence=0.98, salience=0.96),
        NoteEvidence(81, 1.00, 1.30, confidence=0.96, salience=0.95),
    ]
    melody = select_melodic_line(notes)
    assert [note.pitch for note in melody] == [68, 80, 81]



def test_audio_guided_dynamics_adds_only_a_bounded_relative_contour():
    import numpy as np

    sample_rate = 1000
    samples = np.zeros(1000, dtype=np.float32)
    for start, amplitude in [(0.1, 0.08), (0.3, 0.16), (0.5, 0.32), (0.7, 0.64)]:
        index = int(start * sample_rate)
        samples[index:index + 100] = amplitude

    notes = [
        NoteEvidence(60 + i, start, start + 0.08, velocity=90)
        for i, start in enumerate((0.1, 0.3, 0.5, 0.7))
    ]
    adjusted = apply_audio_guided_dynamics(notes, samples, sample_rate)

    velocities = [note.velocity for note in adjusted]
    assert velocities == sorted(velocities)
    assert max(velocities) - min(velocities) <= 10
    assert all(note.pitch == original.pitch for note, original in zip(adjusted, notes))
    assert all(note.start == original.start for note, original in zip(adjusted, notes))


def test_audio_guided_dynamics_does_not_invent_contrast_in_uniform_audio():
    import numpy as np

    samples = np.full(1000, 0.2, dtype=np.float32)
    notes = [
        NoteEvidence(60 + i, start, start + 0.08, velocity=91)
        for i, start in enumerate((0.1, 0.3, 0.5, 0.7))
    ]

    adjusted = apply_audio_guided_dynamics(notes, samples, 1000)

    assert [note.velocity for note in adjusted] == [91, 91, 91, 91]


def test_audio_guided_dynamics_validates_audio_and_settings():
    import numpy as np

    note = [NoteEvidence(60, 0.0, 0.2)]
    with pytest.raises(ValueError, match="finite"):
        apply_audio_guided_dynamics(note, np.array([np.nan]), 22050)
    with pytest.raises(ValueError, match="positive"):
        apply_audio_guided_dynamics(note, np.zeros(10), 0)
