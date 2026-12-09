import pretty_midi
import pytest

from gcl_transcriber.pianist_arrangement import (
    ChordHypothesis,
    arrange_source_aware_midi,
)


def _note(pitch, start, end, velocity=80):
    return pretty_midi.Note(velocity, pitch, start, end)


def test_source_roles_export_only_two_piano_parts_and_ignore_drums():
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
    ]
    assert report.ignored_drum_tracks == 1
    assert report.output_tracks == 2
    assert report.output_notes == 3
    assert report.omitted_accompaniment_notes == 2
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


def test_high_accompaniment_is_not_exported_as_extra_tracks():
    source = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(0, name="instrumental piano")
    piano.notes = [_note(48 + i, i * 0.005, 0.3, 70 + i) for i in range(8)]
    piano.notes += [_note(60, 0.3, 0.5), _note(64, 0.42, 0.6)]
    source.instruments = [piano]

    result, report = arrange_source_aware_midi(source, tempo_bpm=90.0)

    assert result.instruments == []
    assert report.output_tracks == 0
    assert report.output_notes == 0
    assert report.omitted_accompaniment_notes == 10


def test_invalid_tempo_is_rejected():
    with pytest.raises(ValueError):
        arrange_source_aware_midi(pretty_midi.PrettyMIDI(), tempo_bpm=20.0)


def test_chords_remain_analysis_only_and_do_not_create_backing_track():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="voice")
    voice.notes = [_note(72, 0.0, 0.4)]
    source.instruments = [voice]
    chords = [
        ChordHypothesis(0.0, 2.0, root=0, quality="major", score=0.78, margin=0.09),
        # An ambiguous chord is not counted as reliable analysis evidence.
        ChordHypothesis(2.0, 4.0, root=5, quality="minor", score=0.62, margin=0.02),
    ]

    result, report = arrange_source_aware_midi(
        source, tempo_bpm=120.0, chord_hypotheses=chords
    )

    assert len(result.instruments) == 1
    assert result.instruments[0].name == "Piano - Right Hand / Vocal Melody"
    assert report.analyzed_chords == 1
    assert report.inferred_harmony_notes == 0


def test_low_keyboard_notes_do_not_compete_with_an_explicit_bass_track():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="voice")
    voice.notes = [_note(72, 0.0, 0.3)]
    bass = pretty_midi.Instrument(32, name="double bass")
    bass.notes = [_note(38, 0.0, 0.3)]
    piano = pretty_midi.Instrument(0, name="piano")
    piano.notes = [_note(42, 0.5, 0.8), _note(60, 0.5, 0.8)]
    source.instruments = [voice, bass, piano]

    result, report = arrange_source_aware_midi(source, tempo_bpm=120.0)

    left = next(track for track in result.instruments if "Left Hand" in track.name)
    assert {note.pitch for note in left.notes} == {38}
    assert len(result.instruments) == 2
    assert report.omitted_accompaniment_notes == 2


def test_bass_contour_prefers_low_line_over_simultaneous_chord_tone():
    source = pretty_midi.PrettyMIDI()
    bass = pretty_midi.Instrument(32, name="instrumental double bass")
    bass.notes = [
        _note(40, 0.0, 0.35, 85),
        _note(50, 0.01, 0.34, 85),
        _note(41, 0.5, 0.85, 85),
        _note(52, 0.51, 0.84, 85),
        _note(43, 1.0, 1.35, 85),
    ]
    source.instruments = [bass]

    result, report = arrange_source_aware_midi(source, tempo_bpm=120.0)

    assert len(result.instruments) == 1
    assert result.instruments[0].name == "Piano - Left Hand / Bass"
    assert [note.pitch for note in result.instruments[0].notes] == [40, 41, 43]
    assert report.bass_notes == 3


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



def test_low_keyboard_notes_are_a_fallback_only_when_bass_stem_is_missing():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="voice")
    voice.notes = [_note(72, 0.0, 0.3)]
    piano = pretty_midi.Instrument(0, name="instrumental piano")
    piano.notes = [_note(40, 0.0, 0.3)]
    source.instruments = [voice, piano]

    result, report = arrange_source_aware_midi(source, tempo_bpm=120.0)

    left = next(track for track in result.instruments if "Left Hand" in track.name)
    assert [note.pitch for note in left.notes] == [40]
    assert report.omitted_accompaniment_notes == 0


def test_reliable_chord_root_helps_choose_the_bass_note_without_adding_notes():
    source = pretty_midi.PrettyMIDI()
    bass = pretty_midi.Instrument(32, name="instrumental double bass")
    bass.notes = [
        _note(36, 0.0, 0.35, 80),  # C: chord root
        _note(40, 0.01, 0.35, 80),  # E: chord third
    ]
    source.instruments = [bass]
    chords = [
        ChordHypothesis(
            start=0.0, end=0.5, root=0, quality="major",
            score=0.90, margin=0.18,
        )
    ]

    result, report = arrange_source_aware_midi(
        source, tempo_bpm=120.0, chord_hypotheses=chords
    )

    assert len(result.instruments) == 1
    assert [note.pitch for note in result.instruments[0].notes] == [36]
    assert report.bass_notes == 1
    assert report.inferred_harmony_notes == 0



def test_each_hand_releases_overlapping_notes_before_the_next_attack():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="voice")
    voice.notes = [_note(60, 0.0, 0.9), _note(62, 0.4, 0.8)]
    bass = pretty_midi.Instrument(32, name="double bass")
    bass.notes = [_note(36, 0.0, 0.8), _note(38, 0.4, 0.9)]
    source.instruments = [voice, bass]

    result, report = arrange_source_aware_midi(source, tempo_bpm=120.0)

    assert len(result.instruments) == 2
    for track in result.instruments:
        notes = sorted(track.notes, key=lambda note: note.start)
        assert len(notes) == 2
        assert notes[0].end == pytest.approx(notes[1].start - 0.018)
    assert report.overlap_notes_trimmed == 2
    assert report.notes_shortened >= 1



def test_long_notes_are_capped_by_hand_specific_beat_gate():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="voice")
    voice.notes = [_note(67, 0.1, 2.1, 70)]
    bass = pretty_midi.Instrument(32, name="double bass")
    bass.notes = [_note(36, 0.1, 2.1, 70)]
    source.instruments = [voice, bass]

    result, report = arrange_source_aware_midi(source, tempo_bpm=120.0)

    melody = next(track for track in result.instruments if "Right Hand" in track.name)
    left = next(track for track in result.instruments if "Left Hand" in track.name)
    assert melody.notes[0].start == pytest.approx(0.1)
    assert left.notes[0].start == pytest.approx(0.1)
    assert melody.notes[0].end == pytest.approx(0.1 + 0.5 * 0.78)
    assert left.notes[0].end == pytest.approx(0.1 + 0.5 * 0.86)
    assert report.notes_shortened == 2
    assert report.duration_seconds_removed > 2.0


def test_short_source_notes_keep_their_original_release():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="voice")
    voice.notes = [_note(67, 0.1, 0.22, 80)]
    source.instruments = [voice]

    result, report = arrange_source_aware_midi(source, tempo_bpm=120.0)

    note = result.instruments[0].notes[0]
    assert note.start == pytest.approx(0.1)
    assert note.end == pytest.approx(0.22)
    assert report.notes_shortened == 0


def test_two_track_piano_keeps_sparse_inner_voicing_and_source_arpeggio():
    source = pretty_midi.PrettyMIDI()
    voice = pretty_midi.Instrument(52, name="VOCALS :: voice")
    voice.notes = [
        _note(72, 0.0, 0.34, 88),
        _note(74, 0.5, 0.84, 86),
        _note(76, 1.0, 1.34, 87),
    ]
    bass = pretty_midi.Instrument(32, name="INSTRUMENTAL :: bass")
    bass.notes = [
        _note(48, 0.0, 0.34, 90),
        _note(43, 0.5, 0.84, 88),
        _note(36, 1.0, 1.34, 91),
    ]
    piano = pretty_midi.Instrument(0, name="INSTRUMENTAL :: piano")
    # A chord tone at the melody attack plus a light, source-detected arpeggio.
    piano.notes = [
        _note(64, 0.01, 0.28, 76),
        _note(55, 0.25, 0.39, 68),
        _note(60, 0.50, 0.64, 70),
        _note(55, 0.75, 0.89, 67),
        _note(64, 1.00, 1.14, 69),
        _note(55, 1.25, 1.39, 66),
    ]
    source.instruments = [voice, bass, piano]
    chords = [
        ChordHypothesis(
            start=0.0, end=1.5, root=0, quality="major",
            score=0.90, margin=0.16,
        )
    ]

    result, report = arrange_source_aware_midi(
        source, tempo_bpm=120.0, chord_hypotheses=chords
    )

    assert len(result.instruments) == 2
    right = next(track for track in result.instruments if "Right Hand" in track.name)
    left = next(track for track in result.instruments if "Left Hand" in track.name)
    right_pitches = {note.pitch for note in right.notes}
    left_pitches = {note.pitch for note in left.notes}
    # The detected vocal lead and bass remain present.
    assert {72, 74, 76}.issubset(right_pitches)
    assert {48, 43, 36}.issubset(left_pitches)
    # Piano-source support is added without creating third/fourth tracks.
    assert 64 in right_pitches
    assert 55 in left_pitches
    assert report.inner_voice_notes >= 1
    assert report.accompaniment_voice_notes >= 2
    assert report.inferred_harmony_notes == 0
    assert report.output_notes > report.melody_notes + report.bass_notes
