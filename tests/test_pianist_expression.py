import numpy as np
import pretty_midi

from gcl_transcriber.pianist_expression import apply_musical_dynamics


def test_dynamics_adds_subtle_beat_and_phrase_accents_without_changing_notes():
    midi = pretty_midi.PrettyMIDI()
    lead = pretty_midi.Instrument(0, name="Piano - Right Hand / Vocal Melody")
    lead.notes = [
        pretty_midi.Note(velocity=70, pitch=64, start=0.0, end=0.25),
        pretty_midi.Note(velocity=70, pitch=65, start=0.5, end=0.75),
        pretty_midi.Note(velocity=70, pitch=67, start=2.0, end=2.25),
    ]
    midi.instruments.append(lead)
    before = [(n.pitch, n.start, n.end) for n in lead.notes]

    report = apply_musical_dynamics(midi, np.arange(0.0, 4.0, 0.5))

    assert report.notes_adjusted > 0
    assert report.phrase_starts_accented == 1
    assert lead.notes[0].velocity == 78
    assert lead.notes[2].velocity == 80
    assert [(n.pitch, n.start, n.end) for n in lead.notes] == before
    assert all(1 <= n.velocity <= 127 for n in lead.notes)


def test_dynamics_is_noop_without_a_reliable_beat_grid():
    midi = pretty_midi.PrettyMIDI()
    track = pretty_midi.Instrument(0, name="Piano")
    track.notes = [pretty_midi.Note(70, 60, 0.0, 0.3)]
    midi.instruments.append(track)

    report = apply_musical_dynamics(midi, np.asarray([0.0]))

    assert report.notes_adjusted == 0
    assert track.notes[0].velocity == 70
