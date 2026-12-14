import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pretty_midi
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from gcl_transcriber.qt_app import PianoRollView, WaveformWidget


def test_piano_roll_renders_notes_without_starting_inference():
    app = QApplication.instance() or QApplication([])
    midi = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0, name="Piano")
    piano.notes.append(pretty_midi.Note(velocity=80, pitch=60, start=1.0, end=1.5))
    piano.notes.append(pretty_midi.Note(velocity=72, pitch=48, start=2.0, end=2.75))
    piano.notes.append(pretty_midi.Note(velocity=65, pitch=26, start=3.0, end=3.5))
    piano.notes.append(pretty_midi.Note(velocity=68, pitch=98, start=4.0, end=4.5))
    midi.instruments.append(piano)
    bass = pretty_midi.Instrument(program=0, name="Bass")
    bass.notes.append(pretty_midi.Note(velocity=75, pitch=36, start=0.5, end=1.0))
    midi.instruments.append(bass)

    view = PianoRollView()
    view.set_midi(midi)

    assert len(view._items) == 5
    assert view.pitch_low <= 26
    assert view.pitch_high >= 98
    assert view.scene().sceneRect().width() >= midi.get_end_time() * 14

    view.set_track_filter(1)
    assert len(view._items) == 1
    assert view._items[0].note.pitch == 36
    view.set_track_filter(None)
    assert len(view._items) == 5
    view.close()
    app.processEvents()



def test_piano_roll_keyboard_transpose_and_delete():
    app = QApplication.instance() or QApplication([])
    midi = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0, name="Piano")
    piano.notes.append(pretty_midi.Note(velocity=80, pitch=60, start=1.0, end=1.5))
    piano.notes.append(pretty_midi.Note(velocity=75, pitch=64, start=2.0, end=2.5))
    midi.instruments.append(piano)

    view = PianoRollView()
    view.set_midi(midi)
    first_item = view._items[0]
    first_item.setSelected(True)
    view.setFocus()

    QTest.keyClick(view, Qt.Key.Key_Up)
    assert first_item.note.pitch == 61

    QTest.keyClick(view, Qt.Key.Key_Delete)
    assert len(piano.notes) == 1
    assert piano.notes[0].pitch == 64
    view.close()
    app.processEvents()



def test_piano_roll_edits_note_duration_and_velocity_with_shortcuts():
    app = QApplication.instance() or QApplication([])
    midi = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0, name="Piano")
    note = pretty_midi.Note(velocity=80, pitch=60, start=1.0, end=1.5)
    piano.notes.append(note)
    midi.instruments.append(piano)

    view = PianoRollView()
    view.set_midi(midi)
    view._items[0].setSelected(True)
    view.setFocus()

    QTest.keyClick(view, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier)
    assert note.end == 1.55

    QTest.keyClick(
        view, Qt.Key.Key_Up,
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
    )
    assert note.velocity == 85

    for _ in range(20):
        QTest.keyClick(view, Qt.Key.Key_Left, Qt.KeyboardModifier.ControlModifier)
    assert note.end - note.start >= 0.04

    view.close()
    app.processEvents()



def test_piano_roll_undo_and_redo_restore_note_edits():
    app = QApplication.instance() or QApplication([])
    midi = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0, name="Piano")
    piano.notes.append(pretty_midi.Note(velocity=80, pitch=60, start=1.0, end=1.5))
    midi.instruments.append(piano)

    view = PianoRollView()
    view.set_midi(midi)
    view._items[0].setSelected(True)
    view.setFocus()

    QTest.keyClick(view, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier)
    assert view._midi.instruments[0].notes[0].end == 1.55

    QTest.keyClick(view, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    assert view._midi.instruments[0].notes[0].end == 1.5

    QTest.keyClick(view, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
    assert view._midi.instruments[0].notes[0].end == 1.55

    view.close()
    app.processEvents()



def test_waveform_widget_click_emits_seek_position_and_tracks_playhead():
    app = QApplication.instance() or QApplication([])
    widget = WaveformWidget()
    widget.resize(400, 100)
    widget.set_waveform([-0.5, -0.2, -0.7], [0.5, 0.2, 0.7], 120.0)
    requested = []
    widget.seek_requested.connect(requested.append)
    widget.show()
    app.processEvents()

    QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=QPoint(200, 50))
    assert requested
    assert abs(requested[-1] - 60.0) < 0.5

    widget.set_position(75.0)
    assert widget._position == 75.0
    widget.set_position(150.0)
    assert widget._position == 120.0
    widget.close()
    app.processEvents()



def test_piano_roll_playhead_tracks_seconds_and_clears_safely():
    app = QApplication.instance() or QApplication([])
    midi = pretty_midi.PrettyMIDI()
    piano = pretty_midi.Instrument(program=0, name="Piano")
    piano.notes.append(pretty_midi.Note(velocity=80, pitch=60, start=1.0, end=1.5))
    midi.instruments.append(piano)

    view = PianoRollView()
    view.set_midi(midi)
    view.set_playhead(5.25)
    assert abs(view._playhead_item.line().x1() - 73.5) < 1e-6

    view.set_midi(None)
    assert view._playhead_item is None
    view.set_playhead(6.0)
    view.close()
    app.processEvents()



def test_studio_single_instance_lock_rejects_second_process(tmp_path):
    from gcl_transcriber.qt_app import _acquire_instance_lock

    first = _acquire_instance_lock(tmp_path)
    second = _acquire_instance_lock(tmp_path)

    assert first is not None
    assert second is None
    first.unlock()
    third = _acquire_instance_lock(tmp_path)
    assert third is not None
    third.unlock()


def test_transcription_worker_emits_cancelled_without_failed_dialog(monkeypatch, tmp_path):
    import threading

    from gcl_transcriber import qt_app
    from gcl_transcriber.transcription import TranscriptionCancelled

    cancel_event = threading.Event()
    cancel_event.set()
    monkeypatch.setattr(
        qt_app,
        "transcribe_audio",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            TranscriptionCancelled("cancelled")
        ),
    )
    worker = qt_app._TranscriptionWorker(
        tmp_path / "audio.wav", tmp_path / "output.mid", cancel_event
    )
    cancelled = []
    failed = []
    worker.cancelled.connect(lambda: cancelled.append(True))
    worker.failed.connect(failed.append)

    worker.run()

    assert cancelled == [True]
    assert failed == []



def test_studio_processing_report_tracks_real_model_chunk_progress():
    from gcl_transcriber.qt_app import StudioWindow
    from gcl_transcriber.transcription import TranscriptionProgress

    app = QApplication.instance() or QApplication([])
    window = StudioWindow()

    window._update_analysis_progress(TranscriptionProgress(
        stage="yourmt3",
        state="running",
        percent=15,
        detail="Hoàn tất đoạn 2/5",
        model="yourmt3",
        current=2,
        total=5,
    ))

    assert window.progress.minimum() == 0
    assert window.progress.maximum() == 100
    assert window.progress.value() == 15
    row = window._progress_stage_rows["yourmt3"]
    assert window.progress_table.item(row, 1).text() == "Đang chạy"
    assert window.progress_table.item(row, 2).text() == "2/5"
    assert window.progress_table.item(row, 3).text() == "Hoàn tất đoạn 2/5"

    window._update_analysis_progress(TranscriptionProgress(
        stage="yourmt3",
        state="succeeded",
        percent=28,
        detail="YourMT3+ hoàn tất",
        model="yourmt3",
    ))
    assert window.progress.value() == 28
    assert window.progress_table.item(row, 1).text() == "Hoàn tất ✓"

    window.close()
    app.processEvents()



def test_transcription_worker_disables_inferred_chord_arpeggiation_by_default(monkeypatch, tmp_path):
    import threading

    from gcl_transcriber import qt_app

    captured = {}

    def fake_transcribe(*args, **kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(qt_app, "transcribe_audio", fake_transcribe)
    worker = qt_app._TranscriptionWorker(
        tmp_path / "audio.wav", tmp_path / "output.mid", threading.Event()
    )
    completed = []
    worker.finished.connect(completed.append)

    worker.run()

    assert captured["backend"] == "ensemble"
    assert captured["use_chords"] is False
    assert completed
