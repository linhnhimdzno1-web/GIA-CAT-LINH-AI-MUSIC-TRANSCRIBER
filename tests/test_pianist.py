import pretty_midi
import pytest

from gcl_transcriber.pianist import (
    ArrangementOptions,
    ChordEvidence,
    NoteEvidence,
    arrange_as_piano,
    reduce_to_musical_essentials,
    select_melodic_line,
    select_piano_voices,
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



def test_piano_voice_reduction_rejects_dense_competing_instrument_events():
    notes = [
        NoteEvidence(72, 0.00, 0.30, confidence=0.95, salience=0.95),
        NoteEvidence(74, 0.50, 0.80, confidence=0.94, salience=0.93),
        NoteEvidence(76, 1.00, 1.30, confidence=0.94, salience=0.93),
        NoteEvidence(48, 0.00, 0.35, confidence=0.92, salience=0.92),
        NoteEvidence(50, 0.50, 0.85, confidence=0.91, salience=0.91),
        NoteEvidence(52, 1.00, 1.35, confidence=0.91, salience=0.91),
        # Loud competing high line and short transients should not be copied wholesale.
        NoteEvidence(86, 0.01, 0.24, confidence=1.0, salience=1.0),
        NoteEvidence(89, 0.51, 0.55, confidence=0.55, salience=0.9),
        NoteEvidence(87, 1.01, 1.22, confidence=0.7, salience=0.7),
        NoteEvidence(64, 0.00, 0.20, confidence=0.88, salience=0.86),
        NoteEvidence(67, 0.00, 0.20, confidence=0.88, salience=0.86),
        NoteEvidence(69, 0.00, 0.20, confidence=0.88, salience=0.86),
    ]
    chords = [ChordEvidence(0.0, 2.0, root=0, quality="major", confidence=0.95)]
    reduced = select_piano_voices(notes, chords)
    assert len(reduced) < len(notes)
    assert sum(note.pitch >= 60 for note in reduced) <= 3 * 3
    assert all(note.end - note.start >= 0.055 for note in reduced)


def test_piano_voice_reduction_keeps_melody_bass_and_only_supported_inner_tones():
    notes = [
        NoteEvidence(72, 0.00, 0.30, confidence=0.95, salience=0.95),
        NoteEvidence(48, 0.00, 0.35, confidence=0.92, salience=0.92),
        NoteEvidence(64, 0.01, 0.25, confidence=0.88, salience=0.86),
        NoteEvidence(67, 0.02, 0.24, confidence=0.87, salience=0.85),
        NoteEvidence(66, 0.03, 0.24, confidence=0.99, salience=0.99),
    ]
    chords = [ChordEvidence(0.0, 0.5, root=0, quality="major", confidence=0.95)]
    reduced = select_piano_voices(notes, chords)
    pitches = {note.pitch for note in reduced}
    assert 72 in pitches
    assert 48 in pitches
    assert 64 in pitches
    assert 67 in pitches
    assert 66 not in pitches
    roles = {note.pitch: note.voice for note in reduced}
    assert roles[72] == "melody"
    assert roles[48] == "bass"
    assert roles[64] == "inner"
    assert roles[67] == "inner"



def test_piano_voice_reduction_does_not_collapse_sixteenth_note_melody():
    notes = [
        NoteEvidence(72, 0.000, 0.090, confidence=0.92, salience=0.92),
        NoteEvidence(74, 0.122, 0.212, confidence=0.92, salience=0.92),
        NoteEvidence(76, 0.244, 0.334, confidence=0.92, salience=0.92),
        NoteEvidence(77, 0.366, 0.456, confidence=0.92, salience=0.92),
    ]
    reduced = select_piano_voices(notes)
    assert [note.pitch for note in reduced] == [72, 74, 76, 77]

def test_voice_reduction_does_not_promote_unverified_inner_chord_tones():
    notes = [
        NoteEvidence(72, 0.00, 0.32, confidence=0.96, salience=0.95),
        NoteEvidence(64, 0.01, 0.25, confidence=0.94, salience=0.93),
        NoteEvidence(67, 0.02, 0.26, confidence=0.93, salience=0.92),
        NoteEvidence(48, 0.00, 0.35, confidence=0.92, salience=0.91),
    ]

    reduced = select_piano_voices(notes, chords=())
    pitches = {note.pitch for note in reduced}

    assert 72 in pitches
    assert 48 in pitches
    assert 64 not in pitches
    assert 67 not in pitches

def test_piano_voice_reduction_preserves_chord_supported_arpeggiated_accompaniment():
    notes = [
        NoteEvidence(72, 0.00, 0.45, confidence=0.95, salience=0.95),
        NoteEvidence(74, 0.50, 0.95, confidence=0.94, salience=0.93),
        NoteEvidence(76, 1.00, 1.45, confidence=0.94, salience=0.93),
        NoteEvidence(48, 0.00, 0.35, confidence=0.92, salience=0.92),
        NoteEvidence(50, 0.50, 0.85, confidence=0.91, salience=0.91),
        NoteEvidence(52, 1.00, 1.35, confidence=0.91, salience=0.91),
        # Arpeggiated C-major support starts while the melody is sustaining.
        NoteEvidence(60, 0.25, 0.40, confidence=0.90, salience=0.90),
        NoteEvidence(64, 0.75, 0.90, confidence=0.90, salience=0.90),
        NoteEvidence(67, 1.25, 1.40, confidence=0.90, salience=0.90),
    ]
    chords = [ChordEvidence(0.0, 1.6, root=0, quality="major", confidence=0.95)]

    reduced = select_piano_voices(notes, chords)
    roles = {note.pitch: note.voice for note in reduced}

    assert roles[72] == "melody"
    assert roles[48] == "bass"
    assert roles[60] == "accompaniment"
    assert roles[64] == "accompaniment"
    assert roles[67] == "accompaniment"


def test_arrangement_routes_explicit_voice_roles_to_separate_midi_tracks():
    notes = [
        NoteEvidence(72, 0.0, 0.4, voice="melody"),
        NoteEvidence(48, 0.0, 0.4, voice="bass"),
        NoteEvidence(64, 0.0, 0.3, voice="inner"),
    ]

    midi = arrange_as_piano(notes)
    tracks = {instrument.name: [note.pitch for note in instrument.notes]
              for instrument in midi.instruments}

    assert tracks["Piano - Right Hand / Melody"] == [72]
    assert tracks["Piano - Left Hand / Source"] == [48]
    assert tracks["Piano - Source Accompaniment"] == [64]


def test_unverified_short_countertones_are_not_assumed_to_be_piano_chord_tones():
    # These upper notes overlap the melody, but are substantially shorter.
    # Without chord evidence, they must not become inner voices merely because
    # their pitch classes happen to form a familiar triad with the lead.
    notes = [
        NoteEvidence(72, 0.00, 0.32, confidence=0.96, salience=0.95),
        NoteEvidence(64, 0.01, 0.25, confidence=0.94, salience=0.93),
        NoteEvidence(67, 0.02, 0.26, confidence=0.93, salience=0.92),
        NoteEvidence(48, 0.00, 0.35, confidence=0.92, salience=0.91),
    ]

    reduced = select_piano_voices(notes, chords=())

    assert {(note.pitch, note.voice) for note in reduced} == {
        (72, "melody"),
        (48, "bass"),
    }


def test_melodic_line_preserves_fast_successive_notes_and_repeated_attacks():
    notes = [
        NoteEvidence(72, 0.000, 0.090, confidence=0.95, salience=0.95),
        NoteEvidence(72, 0.060, 0.150, confidence=0.96, salience=0.96),
        NoteEvidence(74, 0.120, 0.210, confidence=0.94, salience=0.94),
        NoteEvidence(76, 0.180, 0.270, confidence=0.93, salience=0.93),
    ]

    melody = select_melodic_line(
        notes, minimum_pitch=60, maximum_pitch=88, onset_tolerance=0.085
    )

    assert [note.pitch for note in melody] == [72, 72, 74, 76]
    assert [note.start for note in melody] == [0.0, 0.06, 0.12, 0.18]


def test_melodic_line_still_groups_rolled_chord_tones_as_one_onset():
    notes = [
        NoteEvidence(72, 0.000, 0.420, confidence=0.95, salience=0.95),
        NoteEvidence(67, 0.035, 0.390, confidence=0.99, salience=0.99),
        NoteEvidence(64, 0.070, 0.400, confidence=0.99, salience=0.99),
        NoteEvidence(74, 0.500, 0.850, confidence=0.93, salience=0.93),
    ]

    melody = select_melodic_line(notes, onset_tolerance=0.085)

    assert [note.pitch for note in melody] == [72, 74]
