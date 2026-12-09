import pretty_midi
import pytest

from gcl_transcriber.pianist_arrangement import (
    ChordHypothesis,
    _limit_active_polyphony,
    arrange_source_aware_midi,
)


def _note(pitch, start, end, velocity=80):
    return pretty_midi.Note(velocity, pitch, start, end)


def test_source_roles_become_three_piano_parts_and_drums_are_ignored():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="VOCALS :: voice")
    voice.notes = [_note(64, 0.0, 0.3), _note(66, 0.5, 0.8)]
    bass = pretty_midi.Instrument(32, name="INSTRUMENTAL :: double bass")
    bass.notes = [_note(40, 0.0, 0.4)]
    piano = pretty_midi.Instrument(0, name="INSTRUMENTAL :: piano")
    piano.notes = [_note(60, 0.0, 0.2), _note(64, 0.01, 0.2)]
    drums = pretty_midi.Instrument(0, is_drum=True, name="VOCALS :: Drums")
    drums.notes = [_note(36, 0.0, 0.1)]
    source.instruments = [voice, bass, piano, drums]

    result, report = arrange_source_aware_midi(source, tempo_bpm=123.0)

    assert [track.name for track in result.instruments] == [
        "Piano - Right Hand / Vocal Melody",
        "Piano - Left Hand / Bass",
        "Piano - Accompaniment",
    ]
    assert report.ignored_drum_tracks == 1
    assert report.output_notes == 4
    assert result.get_tempo_changes()[1][0] == pytest.approx(123.0)


def test_duplicate_stem_detections_are_merged_but_repeated_attacks_survive():
    source = pretty_midi.PrettyMIDI()
    vocal = pretty_midi.Instrument(52, name="voice")
    vocal.notes = [
        _note(67, 1.0, 1.4, 70),
        _note(67, 1.02, 1.38, 95),
        _note(67, 1.12, 1.5, 85),
    ]
    source.instruments = [vocal]

    result, report = arrange_source_aware_midi(source, tempo_bpm=100.0)

    notes = result.instruments[0].notes
    assert len(notes) == 2
    assert notes[0].velocity == 95
    assert report.duplicate_notes_removed == 1


def test_simultaneous_accompaniment_bursts_are_limited_not_arpeggios():
    source = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(0, name="instrumental piano")
    piano.notes = [_note(48 + i, i * 0.005, 0.3, 70 + i) for i in range(8)]
    piano.notes += [_note(60, 0.3, 0.5), _note(64, 0.42, 0.6)]
    source.instruments = [piano]

    result, _ = arrange_source_aware_midi(source, tempo_bpm=90.0)

    pitches = [note.pitch for note in result.instruments[0].notes]
    assert len(pitches) == 7
    assert 55 in pitches
    assert 60 in pitches and 64 in pitches


def test_invalid_tempo_is_rejected():
    with pytest.raises(ValueError):
        arrange_source_aware_midi(pretty_midi.PrettyMIDI(), tempo_bpm=20.0)



def test_audio_supported_chords_add_a_separate_piano_harmony_track():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="voice")
    voice.notes = [_note(72, 0.0, 0.4)]
    source.instruments = [voice]
    chords = [
        ChordHypothesis(0.0, 2.0, root=0, quality="major", score=0.78, margin=0.09),
        # An ambiguous chord is not allowed to create notes.
        ChordHypothesis(2.0, 4.0, root=5, quality="minor", score=0.62, margin=0.02),
    ]

    result, report = arrange_source_aware_midi(
        source, tempo_bpm=120.0, chord_hypotheses=chords
    )

    harmony = next(
        track for track in result.instruments
        if track.name == "Piano - Audio-Supported Harmony"
    )
    assert report.inferred_chords == 1
    assert report.inferred_harmony_notes > 0
    assert all(note.velocity < 65 for note in harmony.notes)


def test_low_register_keys_are_routed_to_left_hand_bass():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="voice")
    voice.notes = [_note(72, 0.0, 0.3)]
    bass = pretty_midi.Instrument(32, name="double bass")
    bass.notes = [_note(38, 0.0, 0.3)]
    piano = pretty_midi.Instrument(0, name="piano")
    piano.notes = [_note(42, 0.5, 0.8), _note(60, 0.5, 0.8)]
    source.instruments = [voice, bass, piano]

    result, _ = arrange_source_aware_midi(source, tempo_bpm=120.0)

    left = next(track for track in result.instruments if "Left Hand" in track.name)
    accompaniment = next(track for track in result.instruments if "Accompaniment" in track.name)
    assert {note.pitch for note in left.notes} == {38, 42}
    assert {note.pitch for note in accompaniment.notes} == {60}


def test_accompaniment_active_polyphony_is_bounded_without_cutting_sequential_notes():
    notes = [_note(48 + i, 0.0, 0.4, 70 + i) for i in range(7)]
    notes += [_note(62, 0.45, 0.7, 90), _note(65, 0.72, 0.95, 90)]

    kept = _limit_active_polyphony(notes, max_active=4)

    assert len([note for note in kept if note.start == 0.0]) == 4
    assert any(note.pitch == 62 for note in kept)
    assert any(note.pitch == 65 for note in kept)
    events = sorted([(n.start, 1) for n in kept] + [(n.end, -1) for n in kept])
    active = peak = 0
    for _, delta in events:
        active += delta
        peak = max(peak, active)
    assert peak <= 4


def test_vocal_polyphony_is_reduced_to_a_coherent_right_hand_melody():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="VOCALS :: voice")
    voice.notes = [
        _note(60, 0.0, 0.4, 80),
        _note(72, 0.01, 0.4, 80),
        _note(62, 0.5, 0.9, 80),
        _note(74, 0.51, 0.9, 80),
    ]
    source.instruments = [voice]

    result, report = arrange_source_aware_midi(source, tempo_bpm=120.0)

    melody = result.instruments[0]
    assert len(melody.notes) == 2
    assert [note.pitch for note in melody.notes] == [60, 62]
    assert report.melody_notes == 2
