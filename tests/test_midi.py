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
