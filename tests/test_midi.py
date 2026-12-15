import pretty_midi
import pytest

from gcl_transcriber.midi import build_midi, save_midi_verified


def test_build_midi_preserves_notes():
    midi = build_midi([(60, 0.0, 0.5, 90), (64, 0.5, 1.0, 80)])
    assert [n.pitch for n in midi.instruments[0].notes] == [60, 64]


def test_rejects_invalid_interval():
    with pytest.raises(ValueError):
        build_midi([(60, 1.0, 1.0, 90)])


def test_export_round_trip(tmp_path):
    target = save_midi_verified(build_midi([(60, 0.0, 0.5, 90)]), tmp_path / "check.mid")
    reopened = pretty_midi.PrettyMIDI(str(target))
    assert len(reopened.instruments[0].notes) == 1
    assert reopened.instruments[0].notes[0].pitch == 60


def test_export_verifies_track_identity_and_note_details(tmp_path):
    midi = pretty_midi.PrettyMIDI(initial_tempo=96)
    melody = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    accompaniment = pretty_midi.Instrument(program=0, name="Piano - Left Hand / Accompaniment")
    melody.notes.append(pretty_midi.Note(91, 72, 0.125, 0.625))
    accompaniment.notes.append(pretty_midi.Note(58, 48, 0.0, 0.75))
    midi.instruments.extend([melody, accompaniment])

    target = save_midi_verified(midi, tmp_path / "two_hands.mid")
    reopened = pretty_midi.PrettyMIDI(str(target))

    assert [track.name for track in reopened.instruments] == [
        "Piano - Right Hand / Melody",
        "Piano - Left Hand / Accompaniment",
    ]
    assert reopened.instruments[0].notes[0].velocity == 91
    assert reopened.instruments[1].notes[0].pitch == 48


def test_round_trip_allows_intentionally_empty_hand_track(tmp_path):
    midi = pretty_midi.PrettyMIDI()
    empty_hand = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    active_hand = pretty_midi.Instrument(program=0, name="Piano - Left Hand / Accompaniment")
    active_hand.notes.append(pretty_midi.Note(72, 48, 0.0, 0.5))
    midi.instruments.extend([empty_hand, active_hand])

    target = save_midi_verified(midi, tmp_path / "melody_only.mid")
    reopened = pretty_midi.PrettyMIDI(str(target))

    assert len(reopened.instruments) == 1
    assert reopened.instruments[0].name == "Piano - Left Hand / Accompaniment"


def test_export_normalizes_overlapping_same_pitch_retriggers(tmp_path):
    midi = pretty_midi.PrettyMIDI(initial_tempo=120)
    melody = pretty_midi.Instrument(program=0, name="Piano - Right Hand / Melody")
    accompaniment = pretty_midi.Instrument(program=0, name="Piano - Left Hand / Accompaniment")
    melody.notes.append(pretty_midi.Note(88, 72, 0.0, 0.8))
    accompaniment.notes.extend([
        pretty_midi.Note(64, 48, 0.0, 1.0),
        pretty_midi.Note(70, 48, 0.5, 0.75),
        pretty_midi.Note(58, 52, 0.5, 0.9),
        pretty_midi.Note(62, 52, 0.5, 0.7),
    ])
    midi.instruments.extend([melody, accompaniment])
    target = save_midi_verified(midi, tmp_path / "overlapping_retriggers.mid")
    reopened = pretty_midi.PrettyMIDI(str(target))
    left = reopened.instruments[1]
    pitch_48 = sorted((n for n in left.notes if n.pitch == 48), key=lambda n: n.start)
    pitch_52 = [n for n in left.notes if n.pitch == 52]
    assert len(pitch_48) == 2
    assert pitch_48[0].start == pytest.approx(0.0, abs=0.005)
    assert pitch_48[0].end == pytest.approx(0.5, abs=0.005)
    assert pitch_48[1].start == pytest.approx(0.5, abs=0.005)
    assert len(pitch_52) == 1
    assert pitch_52[0].end == pytest.approx(0.9, abs=0.005)


def test_export_collapses_duplicate_same_pitch_same_onset(tmp_path):
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano - Left Hand / Accompaniment")
    track.notes.extend([
        pretty_midi.Note(50, 48, 0.0, 0.5),
        pretty_midi.Note(80, 48, 0.0, 0.8),
    ])
    midi.instruments.append(track)
    target = save_midi_verified(midi, tmp_path / "duplicate_onset.mid")
    reopened = pretty_midi.PrettyMIDI(str(target))
    assert len(reopened.instruments[0].notes) == 1
    assert reopened.instruments[0].notes[0].velocity == 80
    assert reopened.instruments[0].notes[0].end == pytest.approx(0.8, abs=0.005)

def test_failed_round_trip_keeps_existing_destination_and_cleans_temp(tmp_path, monkeypatch):
    from unittest.mock import patch

    import gcl_transcriber.midi as midi_module

    midi = build_midi([(60, 0.0, 0.5, 90)])
    target = tmp_path / "already-good.mid"
    target.write_bytes(b"previous-valid-output")

    with patch.object(
        midi_module.pretty_midi,
        "PrettyMIDI",
        side_effect=RuntimeError("forced read-back failure"),
    ), pytest.raises(RuntimeError, match="forced read-back failure"):
        save_midi_verified(midi, target)

    assert target.read_bytes() == b"previous-valid-output"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["already-good.mid"]


def test_export_does_not_mutate_input_note_durations(tmp_path):
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(program=0, name="Piano")
    track.notes.extend([
        pretty_midi.Note(70, 48, 0.0, 1.0),
        pretty_midi.Note(80, 48, 0.5, 0.75),
    ])
    midi.instruments.append(track)
    original_intervals = [(note.start, note.end) for note in track.notes]

    save_midi_verified(midi, tmp_path / "non_mutating.mid")

    assert [(note.start, note.end) for note in track.notes] == original_intervals

def test_round_trip_matches_simultaneous_events_after_tick_quantization(tmp_path):
    midi = pretty_midi.PrettyMIDI(initial_tempo=120, resolution=220)
    track = pretty_midi.Instrument(program=0, name="Piano")
    # These starts quantize to the same MIDI tick. Their serialized order may
    # differ from their sub-tick floating-point source order.
    track.notes.extend([
        pretty_midi.Note(49, 49, 0.1000, 0.5000),
        pretty_midi.Note(76, 45, 0.1005, 0.6000),
    ])
    midi.instruments.append(track)

    target = save_midi_verified(midi, tmp_path / "tick_collision.mid")
    reopened = pretty_midi.PrettyMIDI(str(target))
    notes = reopened.instruments[0].notes

    assert len(notes) == 2
    assert {(note.pitch, note.velocity) for note in notes} == {(49, 49), (45, 76)}



def test_round_trip_preserves_sub_tick_note_before_same_pitch_retrigger(tmp_path):
    midi = pretty_midi.PrettyMIDI(initial_tempo=120, resolution=220)
    track = pretty_midi.Instrument(program=0, name="Piano - Left Hand / Accompaniment")
    track.notes.extend([
        # This gate is shorter than one MIDI tick at this tempo. Without
        # tick-grid normalization its note-off can be paired with the next
        # same-pitch event by a MIDI reader.
        pretty_midi.Note(98, 40, 75.7198, 75.7208),
        pretty_midi.Note(82, 40, 75.8802, 76.1200),
    ])
    midi.instruments.append(track)

    target = save_midi_verified(midi, tmp_path / "sub_tick_retrigger.mid")
    reopened = pretty_midi.PrettyMIDI(str(target))
    notes = sorted(reopened.instruments[0].notes, key=lambda note: note.start)

    assert len(notes) == 2
    assert [note.pitch for note in notes] == [40, 40]
    assert [note.velocity for note in notes] == [98, 82]
    assert 0 < notes[0].end - notes[0].start < 0.01
    assert notes[0].end <= notes[1].start + 1e-9
    assert notes[1].end - notes[1].start > 0.1
