import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pretty_midi
from PySide6.QtWidgets import QApplication

from gcl_transcriber.qt_app import PianoRollView


def test_piano_roll_renders_notes_without_starting_inference():
    app = QApplication.instance() or QApplication([])
    midi = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0, name="Piano")
    piano.notes.append(pretty_midi.Note(velocity=80, pitch=60, start=1.0, end=1.5))
    piano.notes.append(pretty_midi.Note(velocity=72, pitch=48, start=2.0, end=2.75))
    midi.instruments.append(piano)

    view = PianoRollView()
    view.set_midi(midi)

    assert len(view._items) == 2
    assert view.scene().sceneRect().width() >= midi.get_end_time() * 14
    view.close()
    app.processEvents()
