"""Qt-based professional desktop workspace for GIA CAT LINH AI Music Transcriber.

The inference core remains UI-independent. Long-running inference executes in a
QThread; the editor manipulates the current MIDI object and writes verified
snapshots for preview, project save and export.
"""
from __future__ import annotations

import copy
import ctypes
import shutil
import sys
import threading
from pathlib import Path

import numpy as np
import pretty_midi
from PySide6.QtCore import (
    QLockFile,
    QObject,
    QPointF,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    Signal,
)
from PySide6.QtGui import QAction, QBrush, QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .audio import load_audio
from .diagnostics import summarize_midi_structure
from .hardware import detect_hardware
from .midi import save_midi_verified
from .playback import WindowsMciPlayer
from .project import open_project, save_project
from .transcription import (
    TranscriptionCancelled,
    TranscriptionProgress,
    TranscriptionResult,
    transcribe_audio,
)

APP_BG = "#08111f"
PANEL = "#101d2e"
PANEL_ALT = "#14253a"
BORDER = "#263b53"
TEXT = "#e8f0fa"
MUTED = "#91a6bd"
TEAL = "#36d6c4"
GOLD = "#e7c27a"
TRACK_COLORS = ("#35bdb4", "#d6ad68", "#8aa5ff", "#c08be0", "#e58f9b")
PITCH_LOW = 28
PITCH_HIGH = 96
PX_PER_SECOND = 14.0
ROW_HEIGHT = 13.0


class _TranscriptionWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)
    cancelled = Signal()
    progress = Signal(object)

    def __init__(
        self,
        audio_path: Path,
        output_path: Path,
        cancel_event: threading.Event,
    ) -> None:
        super().__init__()
        self.audio_path = audio_path
        self.output_path = output_path
        self.cancel_event = cancel_event

    def run(self) -> None:
        try:
            result = transcribe_audio(
                self.audio_path, self.output_path,
                level="balanced", use_chords=False, backend="ensemble",
                progress_event_callback=self.progress.emit,
                cancel_event=self.cancel_event,
            )
            self.finished.emit(result)
        except TranscriptionCancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001 - surface worker/UI failures to the user
            self.failed.emit(f"{type(exc).__name__}: {exc}")




class _WaveformWorker(QThread):
    ready = Signal(str, object, object, float)
    failed = Signal(str, str)

    def __init__(self, audio_path: Path, parent=None) -> None:
        super().__init__(parent)
        self.audio_path = audio_path

    def run(self) -> None:
        try:
            audio = load_audio(self.audio_path, sample_rate=11025)
            samples = audio.samples
            bucket_count = min(3000, max(1, samples.size // 256))
            chunks = np.array_split(samples, bucket_count)
            lows = np.asarray([float(np.min(chunk)) for chunk in chunks], dtype=np.float32)
            highs = np.asarray([float(np.max(chunk)) for chunk in chunks], dtype=np.float32)
            self.ready.emit(str(self.audio_path), lows, highs, audio.duration_seconds)
        except Exception as exc:  # noqa: BLE001 - report decode failures to the Studio
            self.failed.emit(str(self.audio_path), f"{type(exc).__name__}: {exc}")


class WaveformWidget(QWidget):
    seek_requested = Signal(float)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._lows = np.empty(0, dtype=np.float32)
        self._highs = np.empty(0, dtype=np.float32)
        self._duration = 0.0
        self._position = 0.0
        self.setMinimumHeight(94)
        self.setMaximumHeight(130)
        self.setToolTip("Nhấp vào waveform để phát từ vị trí đó")

    def set_waveform(self, lows, highs, duration: float) -> None:
        self._lows = np.asarray(lows, dtype=np.float32)
        self._highs = np.asarray(highs, dtype=np.float32)
        self._duration = max(0.0, float(duration))
        self._position = 0.0
        self.update()

    def clear_waveform(self) -> None:
        self._lows = np.empty(0, dtype=np.float32)
        self._highs = np.empty(0, dtype=np.float32)
        self._duration = 0.0
        self._position = 0.0
        self.update()

    def set_position(self, seconds: float) -> None:
        self._position = min(max(0.0, float(seconds)), self._duration)
        self.update()

    def mousePressEvent(self, event) -> None:
        if self._duration > 0 and self.width() > 0:
            fraction = min(1.0, max(0.0, event.position().x() / self.width()))
            self.seek_requested.emit(fraction * self._duration)
            event.accept()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        bounds = self.rect()
        painter.fillRect(bounds, QColor("#091321"))
        plot = bounds.adjusted(10, 9, -10, -20)
        if self._lows.size == 0 or plot.width() <= 0 or plot.height() <= 0:
            painter.setPen(QColor("#91a6bd"))
            painter.drawText(plot, Qt.AlignmentFlag.AlignCenter, "Mở audio để tải waveform")
            painter.end()
            return

        center = plot.center().y()
        amplitude = max(1.0, plot.height() * 0.44)
        painter.setPen(QPen(QColor("#28445c"), 1))
        painter.drawLine(plot.left(), center, plot.right(), center)
        count = int(self._lows.size)
        painter.setPen(QPen(QColor("#36d6c4"), 1))
        for index, (low, high) in enumerate(zip(self._lows, self._highs)):
            x = plot.left() + (index / max(1, count - 1)) * plot.width()
            painter.drawLine(
                QPointF(x, center - float(high) * amplitude),
                QPointF(x, center - float(low) * amplitude),
            )

        painter.setPen(QPen(QColor("#35516d"), 1))
        for fraction in (0.0, 0.25, 0.5, 0.75, 1.0):
            x = plot.left() + fraction * plot.width()
            painter.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
        painter.setPen(QColor("#91a6bd"))
        for fraction in (0.0, 0.5, 1.0):
            x = plot.left() + fraction * plot.width()
            label = f"{self._duration * fraction:.0f}s"
            painter.drawText(int(x - 18), bounds.bottom() - 3, label)

        playhead_x = plot.left() + (self._position / self._duration) * plot.width()
        painter.setPen(QPen(QColor("#e7c27a"), 2))
        painter.drawLine(QPointF(playhead_x, plot.top()), QPointF(playhead_x, plot.bottom()))
        painter.end()


class _StudioMciPlayer(WindowsMciPlayer):
    """MCI transport with millisecond position and source-audio seeking."""

    def __init__(self) -> None:
        super().__init__()
        self._current_path: str | None = None
        self._current_is_midi = False

    def play(self, path: Path, *, midi: bool = False) -> None:
        super().play(path, midi=midi)
        self._current_path = str(path.resolve())
        self._current_is_midi = midi
        self._send("set gcl_preview time format milliseconds")

    def position_ms(self) -> int | None:
        if self._alias is None:
            return None
        buffer = ctypes.create_unicode_buffer(64)
        error = self._winmm.mciSendStringW(
            "status gcl_preview position", buffer, len(buffer), None
        )
        if error:
            return None
        try:
            return int(buffer.value)
        except (TypeError, ValueError):
            return None

    def seek_audio(self, path: Path, position_ms: int) -> None:
        resolved = str(path.resolve())
        if self._alias is None or self._current_path != resolved or self._current_is_midi:
            self.play(path, midi=False)
        self._send("stop gcl_preview")
        self._send(f"seek gcl_preview to {max(0, int(position_ms))}")
        self._send("play gcl_preview")


class _PianoNoteItem(QGraphicsRectItem):
    def __init__(self, note: pretty_midi.Note, on_select,
                 pitch_low: int, pitch_high: int, track_index: int) -> None:
        super().__init__(0, 0, max(8.0, (note.end - note.start) * PX_PER_SECOND), ROW_HEIGHT - 2)
        self.note = note
        self.pitch_low = pitch_low
        self.pitch_high = pitch_high
        self.track_index = track_index
        self.track_color = TRACK_COLORS[track_index % len(TRACK_COLORS)]
        self.on_select = on_select
        self.setBrush(QBrush(QColor(self.track_color)))
        self.setPen(QPen(QColor("#b8f7eb"), 0.7))
        self.setFlags(
            QGraphicsRectItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsRectItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsRectItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setPos(note.start * PX_PER_SECOND, (self.pitch_high - note.pitch) * ROW_HEIGHT)
        self.setToolTip(
            f"{pretty_midi.note_number_to_name(note.pitch)}  "
            f"{note.start:.3f}s – {note.end:.3f}s  velocity {note.velocity}"
        )

    def mousePressEvent(self, event) -> None:
        self.on_select(self.note)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)


class PianoRollView(QGraphicsView):
    note_selected = Signal(object)
    midi_edited = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(QColor("#091321"))
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setMinimumHeight(390)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._midi: pretty_midi.PrettyMIDI | None = None
        self._items: list[_PianoNoteItem] = []
        self._instrument_index: int | None = None
        self._press_positions = {}
        self._playhead_seconds = 0.0
        self._playhead_item = None
        self._undo_stack: list[list[pretty_midi.Instrument]] = []
        self._redo_stack: list[list[pretty_midi.Instrument]] = []

    def _push_undo_state(self) -> None:
        if self._midi is None:
            return
        self._undo_stack.append(copy.deepcopy(self._midi.instruments))
        if len(self._undo_stack) > 100:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _restore_history(self, source, destination) -> None:
        if self._midi is None or not source:
            return
        destination.append(copy.deepcopy(self._midi.instruments))
        self._midi.instruments = copy.deepcopy(source.pop())
        self._render_midi()
        self.midi_edited.emit()

    def undo(self) -> None:
        self._restore_history(self._undo_stack, self._redo_stack)

    def redo(self) -> None:
        self._restore_history(self._redo_stack, self._undo_stack)

    def mousePressEvent(self, event) -> None:
        self._press_positions = {
            item: (item.pos(), item.note.pitch, item.note.start, item.note.end, item.note.velocity)
            for item in self._items
        }
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        changed = False
        changed_items = [
            item for item, state in self._press_positions.items()
            if item.pos() != state[0]
        ]
        if changed_items:
            self._push_undo_state()
        for item, state in self._press_positions.items():
            previous_position = state[0]
            if item.pos() == previous_position:
                continue
            x = max(0.0, item.pos().x())
            y = min(
                (item.pitch_high - item.pitch_low) * ROW_HEIGHT,
                max(0.0, item.pos().y()),
            )
            pitch = max(
                item.pitch_low,
                min(item.pitch_high, item.pitch_high - round(y / ROW_HEIGHT)),
            )
            start = round((x / PX_PER_SECOND) / 0.025) * 0.025
            duration = max(0.06, item.note.end - item.note.start)
            item.note.pitch = pitch
            item.note.start = start
            item.note.end = start + duration
            item.setPos(start * PX_PER_SECOND, (item.pitch_high - pitch) * ROW_HEIGHT)
            changed = True
        self._press_positions.clear()
        if changed:
            self.midi_edited.emit()

    def mouseDoubleClickEvent(self, event) -> None:
        if self._midi is None or self.itemAt(event.position().toPoint()) is not None:
            super().mouseDoubleClickEvent(event)
            return
        point = self.mapToScene(event.position().toPoint())
        pitch = max(
            self.pitch_low,
            min(self.pitch_high, self.pitch_high - round(point.y() / ROW_HEIGHT)),
        )
        start = max(0.0, round((point.x() / PX_PER_SECOND) / 0.025) * 0.025)
        track_index = self._instrument_index if self._instrument_index is not None else 0
        if track_index >= len(self._midi.instruments):
            super().mouseDoubleClickEvent(event)
            return
        self._push_undo_state()
        note = pretty_midi.Note(
            velocity=80, pitch=pitch, start=start, end=start + 0.25
        )
        self._midi.instruments[track_index].notes.append(note)
        self._render_midi()
        self.note_selected.emit(note)
        self.midi_edited.emit()
        event.accept()

    def keyPressEvent(self, event) -> None:
        selected = [item for item in self._items if item.isSelected()]
        modifiers = event.modifiers()
        if modifiers & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_Z:
            self.undo()
            event.accept()
            return
        if modifiers & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_Y:
            self.redo()
            event.accept()
            return
        if selected and modifiers & Qt.KeyboardModifier.ControlModifier:
            key = event.key()
            if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
                delta = 0.05 if key == Qt.Key.Key_Right else -0.05
                self._push_undo_state()
                for item in selected:
                    duration = max(0.04, item.note.end - item.note.start + delta)
                    item.note.end = item.note.start + duration
                self._render_midi(preserve_selection=True)
                self.midi_edited.emit()
                event.accept()
                return
            if (
                modifiers & Qt.KeyboardModifier.ShiftModifier
                and key in (Qt.Key.Key_Up, Qt.Key.Key_Down)
            ):
                delta = 5 if key == Qt.Key.Key_Up else -5
                self._push_undo_state()
                for item in selected:
                    item.note.velocity = max(1, min(127, item.note.velocity + delta))
                self._render_midi(preserve_selection=True)
                self.note_selected.emit(selected[-1].note)
                self.midi_edited.emit()
                event.accept()
                return
        if selected and event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self._push_undo_state()
            for item in selected:
                track = self._midi.instruments[item.track_index]
                if item.note in track.notes:
                    track.notes.remove(item.note)
            self._render_midi()
            self.midi_edited.emit()
            event.accept()
            return
        if selected and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            semitones = 12 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            if event.key() == Qt.Key.Key_Down:
                semitones *= -1
            selected_note = selected[-1].note
            self._push_undo_state()
            for item in selected:
                item.note.pitch = max(0, min(127, item.note.pitch + semitones))
            self._render_midi(preserve_selection=True)
            self.note_selected.emit(selected_note)
            self.midi_edited.emit()
            event.accept()
            return
        if (
            event.key() == Qt.Key.Key_A
            and event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            for item in self._items:
                item.setSelected(True)
            event.accept()
            return
        super().keyPressEvent(event)

    def set_midi(self, midi: pretty_midi.PrettyMIDI | None) -> None:
        self._midi = midi
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._instrument_index = None
        self._render_midi()

    def set_track_filter(self, instrument_index: int | None) -> None:
        self._instrument_index = instrument_index
        self._render_midi()

    def _render_midi(self, *, preserve_selection: bool = False) -> None:
        midi = self._midi
        selected_note_ids = (
            {id(item.note) for item in self._items if item.isSelected()}
            if preserve_selection else set()
        )
        self._items.clear()
        scene = self.scene()
        scene.clear()
        self._playhead_item = None
        if midi is None:
            scene.setSceneRect(0, 0, 1200, 900)
            return
        notes = [
            note for index, track in enumerate(midi.instruments)
            if self._instrument_index is None or index == self._instrument_index
            for note in track.notes
        ]
        if notes:
            self.pitch_low = max(0, min(PITCH_LOW, min(note.pitch for note in notes) - 3))
            self.pitch_high = min(127, max(PITCH_HIGH, max(note.pitch for note in notes) + 3))
        else:
            self.pitch_low, self.pitch_high = PITCH_LOW, PITCH_HIGH
        duration = max(30.0, midi.get_end_time() + 3.0)
        width = duration * PX_PER_SECOND
        height = (self.pitch_high - self.pitch_low + 1) * ROW_HEIGHT
        for pitch in range(self.pitch_low, self.pitch_high + 1):
            y = (self.pitch_high - pitch) * ROW_HEIGHT
            if pitch % 12 in (1, 3, 6, 8, 10):
                scene.addRect(0, y, width, ROW_HEIGHT, QPen(Qt.PenStyle.NoPen),
                              QBrush(QColor("#0d1a2a")))
            if pitch % 12 == 0:
                scene.addLine(0, y, width, y, QPen(QColor("#2c425b"), 0.8))
            if pitch % 12 == 0:
                label = scene.addText(pretty_midi.note_number_to_name(pitch))
                label.setDefaultTextColor(QColor("#a6bbd0"))
                label.setPos(2, y - 1)
        for second in range(int(duration) + 1):
            x = second * PX_PER_SECOND
            scene.addLine(x, 0, x, height, QPen(QColor("#1d3047"), 0.7))
        for track_index, instrument in enumerate(midi.instruments):
            if self._instrument_index is not None and track_index != self._instrument_index:
                continue
            for note in instrument.notes:
                item = _PianoNoteItem(
                    note, self.note_selected.emit,
                    self.pitch_low, self.pitch_high, track_index,
                )
                scene.addItem(item)
                if id(note) in selected_note_ids:
                    item.setSelected(True)
                self._items.append(item)
        scene.setSceneRect(0, 0, width, height)
        self._playhead_item = scene.addLine(
            0, 0, 0, height, QPen(QColor("#e7c27a"), 2)
        )
        self._playhead_item.setZValue(1000)
        self.set_playhead(self._playhead_seconds)

    def set_playhead(self, seconds: float) -> None:
        self._playhead_seconds = max(0.0, float(seconds))
        if self._playhead_item is not None:
            x = self._playhead_seconds * PX_PER_SECOND
            line = self._playhead_item.line()
            self._playhead_item.setLine(x, 0, x, line.y2())
            rect = self.scene().sceneRect()
            if x > rect.right() - 8:
                self.scene().setSceneRect(rect.united(self._playhead_item.boundingRect()))

    def select_all_notes(self) -> None:
        for item in self._items:
            item.setSelected(True)


class StudioWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("GIA CAT LINH — AI MUSIC TRANSCRIBER")
        self.resize(1500, 940)
        self.setMinimumSize(1120, 720)
        self.audio_path: Path | None = None
        self.midi_path: Path | None = None
        self.midi: pretty_midi.PrettyMIDI | None = None
        self.result: TranscriptionResult | None = None
        self._thread: QThread | None = None
        self._worker: _TranscriptionWorker | None = None
        self._cancel_event: threading.Event | None = None
        self._close_after_cancel = False
        self._progress_value = 0
        self._active_progress_stage: str | None = None
        self._progress_stage_rows: dict[str, int] = {}
        self._player: _StudioMciPlayer | None = None
        self._wave_threads: list[_WaveformWorker] = []
        self._transport_timer = QTimer(self)
        self._transport_timer.setInterval(40)
        self._transport_timer.timeout.connect(self._update_playhead)
        self._build_ui()
        self._apply_style()
        self._build_menu()
        self.setStatusBar(QStatusBar())
        profile = detect_hardware()
        self.statusBar().showMessage(
            "Phần cứng: " + profile.baseline_summary
            + " • Tự điều chỉnh theo máy; ensemble chạy tuần tự"
        )

    def _build_ui(self) -> None:
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(12)

        header = QFrame()
        header.setObjectName("header")
        header_layout = QHBoxLayout(header)
        brand = QVBoxLayout()
        title = QLabel("GIA CAT LINH")
        title.setObjectName("brand")
        subtitle = QLabel("AI MUSIC TRANSCRIBER     /     PIANIST INTELLIGENCE")
        subtitle.setObjectName("subtitle")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header_layout.addLayout(brand)
        header_layout.addStretch(1)
        self.file_label = QLabel("Chưa có bản nhạc")
        self.file_label.setObjectName("fileLabel")
        header_layout.addWidget(self.file_label, 1)
        self.open_button = self._button("MỞ AUDIO", self.open_audio, primary=True)
        self.analyze_button = self._button("PHÂN TÍCH AI", self.start_analysis, primary=True)
        self.analyze_button.setEnabled(False)
        self.cancel_button = self._button("HỦY", self.cancel_analysis)
        self.cancel_button.setEnabled(False)
        header_layout.addWidget(self.open_button)
        header_layout.addWidget(self.analyze_button)
        header_layout.addWidget(self.cancel_button)
        outer.addWidget(header)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFormat("0% • Sẵn sàng phân tích")
        outer.addWidget(self.progress)

        process_panel = QFrame()
        process_panel.setObjectName("report")
        process_layout = QVBoxLayout(process_panel)
        process_layout.setContentsMargins(9, 7, 9, 7)
        process_header = QHBoxLayout()
        process_header.addWidget(self._section_label("BÁO CÁO TIẾN TRÌNH THỰC TẾ"))
        self.progress_detail_label = QLabel("Chưa bắt đầu phân tích.")
        self.progress_detail_label.setObjectName("timelineText")
        self.progress_detail_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        process_header.addWidget(self.progress_detail_label, 1)
        process_layout.addLayout(process_header)

        self.progress_table = QTableWidget()
        self.progress_table.setObjectName("progressTable")
        self.progress_table.setColumnCount(4)
        self.progress_table.setHorizontalHeaderLabels(
            ["Công đoạn", "Trạng thái", "Tiến độ", "Chi tiết thực tế"]
        )
        self.progress_table.setRowCount(20)
        self.progress_table.verticalHeader().setVisible(False)
        self.progress_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.progress_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.progress_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.progress_table.setAlternatingRowColors(True)
        self.progress_table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.progress_table.verticalHeader().setDefaultSectionSize(22)
        self.progress_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.progress_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.progress_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.progress_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.progress_table.setMinimumHeight(150)
        self.progress_table.setMaximumHeight(190)
        self._progress_stage_rows = {
            key: index for index, (key, _title) in enumerate((
                ("audio_decode", "Giải mã & chuẩn hóa audio"),
                ("rhythm_analysis", "Phân tích nhịp / phách"),
                ("yourmt3", "YourMT3+"),
                ("basic_pitch", "Basic Pitch"),
                ("transkun", "TransKun V2"),
                ("vocal_separation", "Tách vocal bổ trợ (Demucs)"),
                ("vocal_lead", "Phân tích stem vocal"),
                ("instrumental_support", "Phân tích stem nhạc nền"),
                ("fusion", "Hợp nhất bằng chứng 3 mô hình"),
                ("note_reduction", "Lọc nốt / giảm nhiễu"),
                ("rhythm_alignment", "Căn chỉnh nhịp"),
                ("music_theory", "Phân tích nhạc lý / hợp âm"),
                ("vocal_guidance", "Vocal Intelligence"),
                ("piano_roles", "Phân vai hai tay piano"),
                ("phrase_analysis", "Phân tích câu nhạc / motif"),
                ("section_analysis", "Phân tích cấu trúc bài"),
                ("voice_leading", "Kiểm tra chuyển động bè"),
                ("piano_arrangement", "Chuyển thể Piano Intelligence"),
                ("midi_validation", "Ghi & xác minh MIDI"),
                ("complete", "Hoàn tất pipeline / nạp MIDI"),
            ))
        }
        for key, row in self._progress_stage_rows.items():
            title = dict((
                ("audio_decode", "Giải mã & chuẩn hóa audio"),
                ("rhythm_analysis", "Phân tích nhịp / phách"),
                ("yourmt3", "YourMT3+"),
                ("basic_pitch", "Basic Pitch"),
                ("transkun", "TransKun V2"),
                ("vocal_separation", "Tách vocal bổ trợ (Demucs)"),
                ("vocal_lead", "Phân tích stem vocal"),
                ("instrumental_support", "Phân tích stem nhạc nền"),
                ("fusion", "Hợp nhất bằng chứng 3 mô hình"),
                ("note_reduction", "Lọc nốt / giảm nhiễu"),
                ("rhythm_alignment", "Căn chỉnh nhịp"),
                ("music_theory", "Phân tích nhạc lý / hợp âm"),
                ("vocal_guidance", "Vocal Intelligence"),
                ("piano_roles", "Phân vai hai tay piano"),
                ("phrase_analysis", "Phân tích câu nhạc / motif"),
                ("section_analysis", "Phân tích cấu trúc bài"),
                ("voice_leading", "Kiểm tra chuyển động bè"),
                ("piano_arrangement", "Chuyển thể Piano Intelligence"),
                ("midi_validation", "Ghi & xác minh MIDI"),
                ("complete", "Hoàn tất pipeline / nạp MIDI"),
            ))[key]
            values = (title, "Chờ", "—", "Chưa đến lượt")
            for column, value in enumerate(values):
                self.progress_table.setItem(row, column, QTableWidgetItem(value))
        process_layout.addWidget(self.progress_table)
        outer.addWidget(process_panel)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = self._panel("COLLABORATIVE AI ENSEMBLE")
        left.setMinimumWidth(225)
        left.setMaximumWidth(290)
        left_layout = left.layout()
        self.model_status_labels = {}
        for key, name, description in (
            ("yourmt3", "01  YOURMT3+", "Phân tích đa nhạc cụ"),
            ("basic_pitch", "02  BASIC PITCH", "Bắt nốt và đường cao độ"),
            ("transkun", "03  TRANSKUN V2", "Phân tích piano đa âm"),
        ):
            card = self._model_card(name, description)
            self.model_status_labels[key] = card.status_label
            left_layout.addWidget(card)
        left_layout.addSpacing(12)
        left_layout.addWidget(self._section_label("MUSICAL INTELLIGENCE"))
        self.tempo_value = self._metric("TEMPO", "— BPM")
        self.duration_value = self._metric("SOURCE LENGTH", "—")
        self.note_value = self._metric("EXPORTED NOTES", "—")
        left_layout.addWidget(self.tempo_value)
        left_layout.addWidget(self.duration_value)
        left_layout.addWidget(self.note_value)
        left_layout.addStretch(1)
        left_layout.addWidget(self._button("PHÁT AUDIO GỐC", self.play_audio))
        left_layout.addWidget(self._button("PHÁT MIDI HIỆN TẠI", self.play_midi))
        left_layout.addWidget(self._button("DỪNG PHÁT", self.stop_preview))
        left_layout.addWidget(self._button("LƯU DỰ ÁN", self.save_session))
        left_layout.addWidget(self._button("XUẤT MIDI", self.export_midi))

        center = QWidget()
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(10, 0, 10, 0)
        center_layout.setSpacing(8)
        timeline = QFrame()
        timeline.setObjectName("timeline")
        timeline_layout = QVBoxLayout(timeline)
        timeline_layout.addWidget(self._section_label("SOURCE TIMELINE  /  FULL-SONG STRUCTURE"))
        self.timeline_label = QLabel("Mở audio để bắt đầu • Giữ nguyên intro, thân bài và ending")
        self.timeline_label.setObjectName("timelineText")
        self.waveform = WaveformWidget()
        self.waveform.seek_requested.connect(self._seek_audio)
        timeline_layout.addWidget(self.waveform)
        timeline_layout.addWidget(self.timeline_label)
        center_layout.addWidget(timeline)
        piano_header = QHBoxLayout()
        piano_header.addWidget(self._section_label("PIANO ROLL"))
        piano_header.addStretch(1)
        self.track_selector = QComboBox()
        self.track_selector.addItem("Tất cả bè", -1)
        self.track_selector.setMinimumWidth(180)
        self.track_selector.currentIndexChanged.connect(self._change_track_filter)
        piano_header.addWidget(QLabel("Bè:"))
        piano_header.addWidget(self.track_selector)
        piano_header.addWidget(QLabel("Double-click thêm • Delete xóa • ↑/↓ cao độ • Ctrl+←/→ độ dài • Ctrl+Shift+↑/↓ velocity • Ctrl+Z/Y hoàn tác"))
        center_layout.addLayout(piano_header)
        self.piano_roll = PianoRollView()
        self.piano_roll.note_selected.connect(self._show_selected_note)
        self.piano_roll.midi_edited.connect(self._save_edited_midi)
        center_layout.addWidget(self.piano_roll, 1)
        self.selection_label = QLabel("Chưa chọn nốt")
        self.selection_label.setObjectName("selection")
        center_layout.addWidget(self.selection_label)

        right = self._panel("NOTE INSPECTOR")
        right.setMinimumWidth(190)
        right.setMaximumWidth(250)
        self.inspector = QLabel("Chọn một nốt trong Piano Roll để xem thông tin.")
        self.inspector.setWordWrap(True)
        self.inspector.setObjectName("inspector")
        right.layout().addWidget(self.inspector)
        right.layout().addSpacing(16)
        right.layout().addWidget(self._section_label("ARRANGEMENT POLICY"))
        policy = QLabel(
            "FAITHFUL TO SOURCE\n\n"
            "• Giữ nguyên toàn bộ timeline\n"
            "• Không tự thêm climax/fill\n"
            "• Không biến transient thành nốt piano\n"
            "• Đệm suy luận ở mức thận trọng"
        )
        policy.setWordWrap(True)
        policy.setObjectName("policy")
        right.layout().addWidget(policy)
        right.layout().addStretch(1)

        split.addWidget(left)
        split.addWidget(center)
        split.addWidget(right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setStretchFactor(2, 0)
        outer.addWidget(split, 1)

        report = QFrame()
        report.setObjectName("report")
        report_layout = QVBoxLayout(report)
        report_layout.addWidget(self._section_label("ANALYSIS REPORT"))
        self.report_label = QLabel("Báo cáo cấu trúc MIDI sẽ xuất hiện sau khi phân tích.")
        self.report_label.setWordWrap(True)
        self.report_label.setObjectName("reportText")
        report_layout.addWidget(self.report_label)
        outer.addWidget(report)
        self.setCentralWidget(root)

    def _apply_style(self) -> None:
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background:{APP_BG}; color:{TEXT}; font-family:'Segoe UI'; font-size:10pt; }}
            #header {{ background:{PANEL_ALT}; border:1px solid {BORDER}; border-radius:12px; }}
            #brand {{ color:{TEAL}; font-size:25pt; font-weight:800; letter-spacing:2px; }}
            #subtitle {{ color:{MUTED}; font-size:8pt; letter-spacing:1px; }}
            #fileLabel {{ color:#c4d4e5; padding:8px; }}
            #panel {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:10px; }}
            #section {{ color:{TEAL}; font-size:9pt; font-weight:700; letter-spacing:1px; }}
            #metric {{ background:{PANEL_ALT}; border:1px solid {BORDER}; border-radius:7px; padding:8px; }}
            #metricTitle {{ color:{MUTED}; font-size:8pt; }}
            #metricValue {{ color:{GOLD}; font-size:15pt; font-weight:700; }}
            #timeline, #report {{ background:{PANEL}; border:1px solid {BORDER}; border-radius:9px; padding:5px; }}
            #timelineText, #reportText {{ color:#c4d4e5; }}
            #selection {{ color:{GOLD}; padding:5px; }}
            #inspector, #policy {{ background:{PANEL_ALT}; border:1px solid {BORDER}; border-radius:8px; padding:10px; }}
            QPushButton {{ background:#1a3048; color:{TEXT}; border:1px solid #35516d; border-radius:7px; padding:9px 13px; font-weight:600; }}
            QPushButton:hover {{ background:#24445f; border-color:{TEAL}; }}
            QPushButton:disabled {{ color:#64778a; background:#172536; border-color:#26384b; }}
            QProgressBar {{ background:{PANEL}; color:{TEXT}; border:1px solid {BORDER}; border-radius:5px; height:16px; text-align:center; }}
            QProgressBar::chunk {{ background:{TEAL}; border-radius:4px; }}
            QStatusBar {{ color:{MUTED}; }}
            QSplitter::handle {{ background:{BORDER}; width:3px; }}
        """)

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("Tệp")
        for label, callback in (
            ("Mở audio…", self.open_audio),
            ("Mở dự án…", self.open_session),
            ("Lưu dự án…", self.save_session),
            ("Xuất MIDI…", self.export_midi),
        ):
            action = QAction(label, self)
            action.triggered.connect(callback)
            file_menu.addAction(action)

    def _button(self, label: str, callback, primary: bool = False) -> QPushButton:
        button = QPushButton(label)
        button.clicked.connect(callback)
        if primary:
            button.setStyleSheet(
                f"background:{TEAL}; color:#06141d; border:0; font-weight:800; padding:11px 16px;"
            )
        return button

    def _panel(self, title: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("panel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(9)
        layout.addWidget(self._section_label(title))
        return frame

    def _section_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("section")
        return label

    def _model_card(self, name: str, description: str) -> QFrame:
        card = QFrame()
        card.setObjectName("metric")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 7, 8, 7)
        title = QLabel(name)
        title.setStyleSheet(f"color:{GOLD};font-weight:800;")
        detail = QLabel(description + "\nChờ phân tích")
        detail.setObjectName("metricTitle")
        layout.addWidget(title)
        layout.addWidget(detail)
        card.status_label = detail
        return card

    def _metric(self, title: str, value: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("metric")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(8, 6, 8, 6)
        name = QLabel(title)
        name.setObjectName("metricTitle")
        value_label = QLabel(value)
        value_label.setObjectName("metricValue")
        layout.addWidget(name)
        layout.addWidget(value_label)
        frame.value_label = value_label
        return frame

    def _set_metric(self, frame: QFrame, value: str) -> None:
        frame.value_label.setText(value)

    def open_audio(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, "Chọn tệp âm thanh", "",
            "Audio (*.mp3 *.wav *.flac *.m4a *.ogg *.aiff);;All files (*)",
        )
        if not name:
            return
        self.audio_path = Path(name)
        self.waveform.clear_waveform()
        self._load_waveform(self.audio_path)
        self.midi_path = None
        self.midi = None
        self.result = None
        self.piano_roll.set_midi(None)
        self._refresh_track_selector()
        self._set_metric(self.tempo_value, "— BPM")
        self._set_metric(self.duration_value, "—")
        self._set_metric(self.note_value, "—")
        self.file_label.setText(self.audio_path.name)
        self.timeline_label.setText(f"NGUỒN: {self.audio_path.name}  •  Toàn bộ bản ghi sẽ được giữ nguyên")
        self.analyze_button.setEnabled(True)
        self.report_label.setText("Đã nạp audio. Sẵn sàng chạy đủ ba mô hình AI.")
        self.statusBar().showMessage("Đã nạp nguồn âm thanh.")

    def start_analysis(self) -> None:
        if self.audio_path is None or self._thread is not None:
            return
        output = self.audio_path.with_name(self.audio_path.stem + "_GiaCatLinh.mid")
        self.analyze_button.setEnabled(False)
        self.open_button.setEnabled(False)
        self.result = None
        self.midi_path = None
        self.midi = None
        self.piano_roll.set_midi(None)
        self._refresh_track_selector()
        self._set_metric(self.tempo_value, "— BPM")
        self._set_metric(self.duration_value, "—")
        self._set_metric(self.note_value, "—")
        self.report_label.setText(
            "Đang xử lý lượt mới. MIDI cũ trên ổ đĩa không được xem là kết quả của lượt này."
        )
        for label in self.model_status_labels.values():
            label.setText(label.text().splitlines()[0] + "\nĐang chờ")
            label.setStyleSheet("")
        self._progress_value = 0
        self._active_progress_stage = None
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("0% • Đang khởi động pipeline")
        self.progress_detail_label.setText("Đang chuẩn bị các công đoạn.")
        self._reset_progress_table()
        self.statusBar().showMessage("Bắt đầu phân tích: giải mã audio → 3 mô hình → hợp nhất → piano → MIDI.")
        self._cancel_event = threading.Event()
        self._thread = QThread(self)
        self._worker = _TranscriptionWorker(
            self.audio_path, output, self._cancel_event
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._update_analysis_progress)
        self._worker.finished.connect(self._analysis_finished)
        self._worker.failed.connect(self._analysis_failed)
        self._worker.cancelled.connect(self._analysis_cancelled)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._worker.cancelled.connect(self._thread.quit)
        self.cancel_button.setEnabled(True)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._clear_worker)
        self._thread.start()

    def _reset_progress_table(self) -> None:
        titles = {
            "audio_decode": "Giải mã & chuẩn hóa audio",
            "rhythm_analysis": "Phân tích nhịp / phách",
            "yourmt3": "YourMT3+",
            "basic_pitch": "Basic Pitch",
            "transkun": "TransKun V2",
            "vocal_separation": "Tách vocal bổ trợ (Demucs)",
            "vocal_lead": "Phân tích stem vocal",
            "instrumental_support": "Phân tích stem nhạc nền",
            "fusion": "Hợp nhất bằng chứng 3 mô hình",
            "note_reduction": "Lọc nốt / giảm nhiễu",
            "rhythm_alignment": "Căn chỉnh nhịp",
            "music_theory": "Phân tích nhạc lý / hợp âm",
            "vocal_guidance": "Vocal Intelligence",
            "piano_roles": "Phân vai hai tay piano",
            "phrase_analysis": "Phân tích câu nhạc / motif",
            "section_analysis": "Phân tích cấu trúc bài",
            "voice_leading": "Kiểm tra chuyển động bè",
            "piano_arrangement": "Chuyển thể Piano Intelligence",
            "midi_validation": "Ghi & xác minh MIDI",
            "complete": "Hoàn tất pipeline / nạp MIDI",
        }
        for key, row in self._progress_stage_rows.items():
            values = (titles[key], "Chờ", "—", "Chưa đến lượt")
            for column, value in enumerate(values):
                item = self.progress_table.item(row, column)
                if item is None:
                    item = QTableWidgetItem()
                    self.progress_table.setItem(row, column, item)
                item.setText(value)

    def _update_analysis_progress(self, event: TranscriptionProgress) -> None:
        row = self._progress_stage_rows.get(event.stage)
        state_labels = {
            "running": "Đang chạy",
            "succeeded": "Hoàn tất ✓",
            "cached": "Dùng cache ✓",
            "failed": "Thất bại ✕",
            "skipped": "Bỏ qua",
        }
        if row is not None:
            self.progress_table.item(row, 1).setText(state_labels.get(event.state, event.state))
            chunk_text = (
                f"{event.current}/{event.total}"
                if event.current is not None and event.total is not None
                else f"{event.percent}%"
            )
            self.progress_table.item(row, 2).setText(chunk_text)
            self.progress_table.item(row, 3).setText(event.detail or "—")
            self.progress_table.scrollToItem(self.progress_table.item(row, 0))

        if event.state == "running":
            self._active_progress_stage = event.stage
        elif (
            event.state in ("succeeded", "cached", "failed", "skipped")
            and self._active_progress_stage == event.stage
        ):
            self._active_progress_stage = None
        if event.percent >= self._progress_value:
            self._progress_value = event.percent
            self.progress.setValue(self._progress_value)
        self.progress.setFormat(f"{self._progress_value}% • {event.detail or event.stage}")
        self.progress_detail_label.setText(
            f"{self._progress_value}%  |  {event.detail or event.stage}"
        )
        self.statusBar().showMessage(
            f"{event.percent}% — {event.detail or event.stage}"
        )

        model_label = self.model_status_labels.get(event.model or event.stage)
        if model_label is not None:
            if event.state == "running":
                message = (
                    f"Đang xử lý đoạn {event.current}/{event.total}"
                    if event.current is not None and event.total is not None
                    else "Đang khởi chạy"
                )
                if event.model == "yourmt3" and event.current is None:
                    message = "Đang tải / nạp checkpoint nếu cần"
                color = TEAL
            elif event.state == "succeeded":
                message, color = "Hoàn tất ✓", "#74d69a"
            elif event.state == "cached":
                message, color = "Khôi phục cache ✓", "#74d69a"
            elif event.state == "failed":
                message, color = "Thất bại ✕", "#f07878"
            else:
                message, color = "Bỏ qua", MUTED
            model_label.setText(model_label.text().splitlines()[0] + "\n" + message)
            model_label.setStyleSheet(f"color:{color};")

    def cancel_analysis(self) -> None:
        if self._cancel_event is None or self._thread is None:
            return
        self._cancel_event.set()
        self.cancel_button.setEnabled(False)
        self.progress.setFormat("Đang dừng an toàn sau tác vụ mô hình hiện tại…")
        self.statusBar().showMessage(
            "Đã yêu cầu hủy. Kết quả các mô hình đã hoàn tất được giữ trong cache."
        )

    def _analysis_cancelled(self) -> None:
        for label in self.model_status_labels.values():
            if (
                "Đang phân tích" in label.text()
                or "Đang xử lý đoạn" in label.text()
                or "Đang khởi chạy" in label.text()
                or "checkpoint" in label.text().lower()
            ):
                label.setText(label.text().splitlines()[0] + "\nĐã hủy")
                label.setStyleSheet(f"color:{MUTED};")
        self.progress.setRange(0, 100)
        self.progress.setValue(self._progress_value)
        self.progress.setFormat(f"Đã hủy tại {self._progress_value}% • Cache đã hoàn tất được giữ lại")
        self.progress_detail_label.setText(
            f"Đã dừng an toàn tại {self._progress_value}%. Có thể tiếp tục từ cache mô hình đã hoàn tất."
        )
        if self._active_progress_stage in self._progress_stage_rows:
            row = self._progress_stage_rows[self._active_progress_stage]
            self.progress_table.item(row, 1).setText("Đã hủy")
            self.progress_table.item(row, 3).setText("Người dùng yêu cầu dừng.")
        self.statusBar().showMessage(
            "Đã dừng an toàn. Các mô hình đã hoàn tất sẽ được khôi phục từ cache lần sau."
        )

    def _clear_worker(self) -> None:
        self._thread = None
        self._worker = None
        self._cancel_event = None
        self.open_button.setEnabled(True)
        self.analyze_button.setEnabled(self.audio_path is not None)
        self.cancel_button.setEnabled(False)
        if self._close_after_cancel:
            self._close_after_cancel = False
            QTimer.singleShot(0, self.close)

    def _analysis_finished(self, result: TranscriptionResult) -> None:
        self.result = result
        self.midi_path = result.midi_path
        self._load_midi(result.midi_path)
        self.progress.setRange(0, 100)
        self._progress_value = 100
        self.progress.setValue(100)
        self.progress.setFormat("100% • Phân tích hoàn tất • Đã xác minh MIDI")
        self.progress_detail_label.setText(
            f"Hoàn tất. Đã xác minh {result.exported_notes:,} nốt MIDI từ {result.backend}."
        )
        self.statusBar().showMessage("100% — Hoàn tất phân tích ensemble; MIDI đã được xác minh.")
        theory_lines = []
        if result.rhythm is not None:
            rhythm = result.rhythm
            bpm_text = (
                f"Tempo: {rhythm.tempo_bpm:.1f} BPM"
                if rhythm.tempo_bpm is not None else "Tempo: chưa xác định"
            )
            meter_text = (
                f"  •  Nhịp: {rhythm.meter}"
                if rhythm.meter else "  •  Số chỉ nhịp: chưa đủ bằng chứng"
            )
            theory_lines.append(
                bpm_text + meter_text
                + f"  •  Độ ổn định phách: {rhythm.beat_confidence:.0%}"
            )
            if rhythm.tempo_hypotheses:
                theory_lines.append(
                    "Các cách cảm nhận tempo khả dĩ: "
                    + " / ".join(f"{value:.1f}" for value in rhythm.tempo_hypotheses)
                    + " BPM (cần nghe xác nhận)"
                )
            if rhythm.meter_alternatives:
                theory_lines.append(
                    "Nhịp thay thế: " + ", ".join(rhythm.meter_alternatives)
                )
            theory_lines.extend(rhythm.warnings)
        if result.phrase_analysis is not None:
            phrase_report = result.phrase_analysis
            motif_count = len(phrase_report.motifs)
            theory_lines.append(
                f"Câu nhạc: {len(phrase_report.phrases)} đoạn • "
                f"Motif lặp khả nghi: {motif_count}"
            )
            for motif in phrase_report.motifs[:3]:
                intervals = ", ".join(f"{value:+d}" for value in motif.intervals)
                starts = ", ".join(f"{item.start:.1f}s" for item in motif.occurrences[:4])
                theory_lines.append(
                    f"Motif [{intervals}] xuất hiện tại: {starts} "
                    "(giả thuyết, không phải nhãn cấu trúc chắc chắn)"
                )
            theory_lines.extend(phrase_report.warnings)
        if result.section_analysis is not None:
            section_report = result.section_analysis
            theory_lines.append(
                f"Cấu trúc toàn bài: {len(section_report.sections)} vùng • "
                f"{len(section_report.candidate_boundaries)} ranh giới nghi vấn"
            )
            for section in section_report.sections[:8]:
                repeat = (
                    f" • nhóm lặp {section.recurrence_group + 1}"
                    if section.recurrence_group is not None else ""
                )
                theory_lines.append(
                    f"Vùng {section.index + 1}: {section.start:.1f}–{section.end:.1f}s"
                    f" • năng lượng {section.energy:.3f}"
                    f" • mật độ nốt {section.note_density:.1f}/s{repeat}"
                )
            theory_lines.extend(section_report.warnings)
        if result.voice_leading is not None:
            voice_report = result.voice_leading
            theory_lines.append(
                f"Piano/Voice Leading: {len(voice_report.voicing_events)} thế hợp âm nguồn • "
                f"{len(voice_report.transitions)} chuyển tiếp • "
                f"bước nhảy tối đa {voice_report.max_voice_leap} bán cung"
            )
            if voice_report.transitions:
                theory_lines.append(
                    f"Chuyển động trung bình giữa các bè: "
                    f"{voice_report.mean_voice_motion:.1f} bán cung"
                )
            for issue in voice_report.issues[:5]:
                theory_lines.append(
                    f"[{issue.severity.upper()}] {issue.start:.1f}s: {issue.message}"
                )
            theory_lines.extend(voice_report.warnings)
        if result.piano_roles is not None:
            roles = result.piano_roles
            theory_lines.append(
                f"Piano Role Intelligence: melody {roles.melody_notes} • "
                f"bass {roles.bass_notes} • harmony {roles.harmony_notes} • "
                f"inner voice {roles.inner_voice_notes}"
            )
        if result.vocal_guidance is not None:
            vocal_report = result.vocal_guidance
            tessitura = (
                f"{vocal_report.tessitura_low}–{vocal_report.tessitura_high}"
                if vocal_report.tessitura_low is not None
                and vocal_report.tessitura_high is not None else "chưa đủ dữ liệu"
            )
            theory_lines.append(
                f"Vocal Intelligence: {vocal_report.anchor_count} nốt tựa • "
                f"âm vực ước lượng {tessitura} • "
                f"{len(vocal_report.suggestions)} gợi ý • "
                f"giữ {vocal_report.preserved_passing_tones} nốt lướt/hàng xóm, "
                f"{vocal_report.preserved_chord_tones} nốt hợp âm, "
                f"{vocal_report.preserved_ornaments} nốt trang trí"
            )
            for suggestion in vocal_report.suggestions[:6]:
                source_name = pretty_midi.note_number_to_name(suggestion.source_pitch)
                proposed_name = pretty_midi.note_number_to_name(suggestion.suggested_pitch)
                reasons = "; ".join(suggestion.reasons[:3])
                status = "ĐÃ ÁP DỤNG" if suggestion.applied else "CHỜ ĐỐI CHIẾU"
                theory_lines.append(
                    f"{suggestion.start:.2f}s: {source_name} → {proposed_name} "
                    f"[{status}] (điểm {suggestion.score:.0%}, chênh {suggestion.margin:.0%}) "
                    f"• {reasons}"
                )
            theory_lines.extend(vocal_report.warnings)
        if result.music_theory is not None:
            theory = result.music_theory
            key_text = (
                f"Giọng: {theory.key} (điểm tương hợp {theory.key_confidence:.0%})"
                if theory.key else "Giọng: chưa đủ bằng chứng"
            )
            theory_lines.append(key_text)
            if theory.key_alternatives:
                theory_lines.append("Giọng thay thế: " + ", ".join(theory.key_alternatives[:3]))
            if theory.chords:
                chord_text = "  •  ".join(
                    f"{segment.start:.1f}s {segment.chord}"
                    + (
                        f" (đảo { {'first': 1, 'second': 2, 'third': 3}.get(segment.inversion, 0) })"
                        if segment.inversion else ""
                    )
                    + f" (điểm tương hợp {segment.confidence:.0%})"
                    for segment in theory.chords[:8]
                )
                theory_lines.append("Hòa âm: " + chord_text)
            theory_lines.extend(theory.warnings)
        self.report_label.setText(
            f"Backend: {result.backend}  •  {result.detected_notes:,} nốt bằng chứng  •  "
            f"{result.exported_notes:,} nốt xuất  •  {result.detected_chords} hợp âm  •  "
            f"{result.duration_seconds:.1f}s\n"
            + "\n".join(theory_lines + list(result.warnings))
            + (
                f"\nBáo cáo bằng chứng: {result.sidecar_path}"
                if result.sidecar_path is not None else
                "\nKhông tạo được báo cáo bằng chứng riêng."
            )
        )

    def _analysis_failed(self, message: str) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(self._progress_value)
        self.progress.setFormat(f"Thất bại tại {self._progress_value}% • Không xuất bản kết quả một phần")
        self.progress_detail_label.setText("Thất bại: " + message)
        if self._active_progress_stage in self._progress_stage_rows:
            row = self._progress_stage_rows[self._active_progress_stage]
            self.progress_table.item(row, 1).setText("Thất bại ✕")
            self.progress_table.item(row, 3).setText(message)
        self.statusBar().showMessage("Pipeline thất bại; xem công đoạn và chi tiết lỗi trong bảng.")
        QMessageBox.critical(self, "Không thể hoàn tất phân tích", message)

    def _load_midi(self, path: Path) -> None:
        self.midi = pretty_midi.PrettyMIDI(str(path))
        self.piano_roll.set_midi(self.midi)
        self._refresh_track_selector()
        tempi = self.midi.estimate_tempi()
        estimated_tempo = float(tempi[0]) if len(tempi) else 120.0
        self._set_metric(self.tempo_value, f"{estimated_tempo:.1f} BPM")
        self._set_metric(self.duration_value, f"{self.midi.get_end_time():.1f}s")
        self._set_metric(self.note_value, str(sum(len(t.notes) for t in self.midi.instruments)))
        if self.audio_path:
            self.timeline_label.setText(
                f"{self.audio_path.name}  •  {self.midi.get_end_time():.1f}s MIDI  •  "
                "Chỉnh sửa không phá hủy"
            )
        diagnostics, warnings = summarize_midi_structure(
            self.midi, max(self.midi.get_end_time(), 0.1)
        )
        self.report_label.setText(
            f"Tracks: {diagnostics['midi_tracks']}  •  Pitch: "
            f"{diagnostics['pitch_min']}–{diagnostics['pitch_max']}  •  "
            f"Warnings: {len(warnings)}\n" + "\n".join(warnings or ["Không có cảnh báo cấu trúc."])
        )

    def _change_track_filter(self, _combo_index: int) -> None:
        data = self.track_selector.currentData()
        self.piano_roll.set_track_filter(None if data == -1 else int(data))

    def _refresh_track_selector(self) -> None:
        self.track_selector.blockSignals(True)
        self.track_selector.clear()
        self.track_selector.addItem("Tất cả bè", -1)
        if self.midi is not None:
            for index, instrument in enumerate(self.midi.instruments):
                name = instrument.name.strip() or f"Track {index + 1}"
                self.track_selector.addItem(f"{index + 1:02d}  {name}", index)
        self.track_selector.setCurrentIndex(0)
        self.track_selector.blockSignals(False)

    def _show_selected_note(self, note: pretty_midi.Note) -> None:
        name = pretty_midi.note_number_to_name(note.pitch)
        self.inspector.setText(
            f"NOTE\n\n{name}  (MIDI {note.pitch})\n\n"
            f"Start: {note.start:.3f}s\nEnd: {note.end:.3f}s\n"
            f"Duration: {note.end - note.start:.3f}s\nVelocity: {note.velocity}\n\n"
            "Kéo nốt trên Piano Roll để thay đổi cao độ hoặc vị trí."
        )
        self.selection_label.setText(f"Đang chọn: {name}  •  {note.start:.3f}s  •  velocity {note.velocity}")

    def _save_edited_midi(self) -> bool:
        if self.midi is None or self.midi_path is None:
            return False
        try:
            save_midi_verified(self.midi, self.midi_path)
        except (OSError, RuntimeError, ValueError) as exc:
            self.statusBar().showMessage(f"Không lưu được MIDI đã chỉnh sửa: {exc}")
            QMessageBox.warning(self, "Lỗi xác minh MIDI", str(exc))
            return False
        self._set_metric(self.note_value, str(sum(len(t.notes) for t in self.midi.instruments)))
        self.statusBar().showMessage("Đã lưu thay đổi Piano Roll vào MIDI hiện tại.", 2500)
        return True

    def _ensure_player(self) -> _StudioMciPlayer:
        if self._player is None:
            self._player = _StudioMciPlayer()
        return self._player

    def _load_waveform(self, path: Path) -> None:
        worker = _WaveformWorker(path, self)
        self._wave_threads.append(worker)
        worker.ready.connect(self._waveform_ready)
        worker.failed.connect(self._waveform_failed)
        worker.finished.connect(lambda current=worker: self._wave_threads.remove(current)
                                if current in self._wave_threads else None)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _waveform_ready(self, source: str, lows, highs, duration: float) -> None:
        if self.audio_path is None or str(self.audio_path) != source:
            return
        self.waveform.set_waveform(lows, highs, duration)
        self.timeline_label.setText(
            f"{self.audio_path.name}  •  {duration:.1f}s  •  Nhấp waveform để nghe từ vị trí bất kỳ"
        )
        self.statusBar().showMessage("Đã tải waveform nguồn âm thanh.", 3000)

    def _waveform_failed(self, source: str, message: str) -> None:
        if self.audio_path is not None and str(self.audio_path) == source:
            self.statusBar().showMessage(f"Không tạo được waveform: {message}", 7000)

    def _seek_audio(self, seconds: float) -> None:
        if self.audio_path is None:
            return
        try:
            self._ensure_player().seek_audio(self.audio_path, round(seconds * 1000))
            self.waveform.set_position(seconds)
            self.piano_roll.set_playhead(seconds)
            self._transport_timer.start()
        except Exception as exc:  # noqa: BLE001 - surface seek failures to the user
            QMessageBox.warning(self, "Tua audio", str(exc))

    def _update_playhead(self) -> None:
        if self._player is None:
            self._transport_timer.stop()
            return
        position = self._player.position_ms()
        if position is None:
            self._transport_timer.stop()
            return
        self.waveform.set_position(position / 1000.0)
        self.piano_roll.set_playhead(position / 1000.0)

    def play_audio(self) -> None:
        if self.audio_path is None:
            return
        try:
            self._ensure_player().play(self.audio_path)
            self._transport_timer.start()
        except Exception as exc:  # noqa: BLE001 - surface player failures in the UI
            QMessageBox.warning(self, "Phát audio", str(exc))

    def stop_preview(self) -> None:
        if self._player is not None:
            self._player.stop()
        self._transport_timer.stop()

    def play_midi(self) -> None:
        if self.midi_path is None or not self.midi_path.is_file():
            QMessageBox.information(self, "Phát MIDI", "Hãy phân tích hoặc mở một dự án có MIDI trước.")
            return
        try:
            if not self._save_edited_midi():
                return
            self._ensure_player().play(self.midi_path, midi=True)
            self._transport_timer.start()
        except Exception as exc:  # noqa: BLE001 - surface player failures in the UI
            QMessageBox.warning(self, "Phát MIDI", str(exc))

    def save_session(self) -> None:
        if self.audio_path is None:
            QMessageBox.information(self, "Lưu dự án", "Hãy mở audio trước.")
            return
        name, _ = QFileDialog.getSaveFileName(self, "Lưu dự án", "", "GCL Project (*.gclproj)")
        if not name:
            return
        try:
            if self.midi is not None and not self._save_edited_midi():
                return
            path = save_project(
                name, audio_path=self.audio_path, midi_path=self.midi_path,
                settings={"backend": "ensemble", "arrangement": "faithful_to_source"},
            )
            self.statusBar().showMessage(f"Đã lưu dự án: {path}")
        except Exception as exc:  # noqa: BLE001 - surface project/export failures in the UI
            QMessageBox.critical(self, "Lưu dự án thất bại", str(exc))

    def open_session(self) -> None:
        name, _ = QFileDialog.getOpenFileName(self, "Mở dự án", "", "GCL Project (*.gclproj)")
        if not name:
            return
        try:
            session = open_project(name)
            self.audio_path = session.audio_path
            self.waveform.clear_waveform()
            if self.audio_path is not None:
                self._load_waveform(self.audio_path)
            self.midi_path = session.midi_path
            self.midi = None
            self.result = None
            self.file_label.setText(Path(name).name)
            self.analyze_button.setEnabled(self.audio_path is not None)
            if self.midi_path:
                self._load_midi(self.midi_path)
            else:
                self.piano_roll.set_midi(None)
            self._refresh_track_selector()
            self.timeline_label.setText(f"DỰ ÁN: {Path(name).name}")
            self.statusBar().showMessage("Đã mở dự án.")
        except Exception as exc:  # noqa: BLE001 - surface project/export failures in the UI
            QMessageBox.critical(self, "Không thể mở dự án", str(exc))

    def export_midi(self) -> None:
        if self.midi is None or self.midi_path is None:
            QMessageBox.information(self, "Xuất MIDI", "Chưa có bản MIDI để xuất.")
            return
        default = self.audio_path.with_suffix(".mid").name if self.audio_path else self.midi_path.name
        name, _ = QFileDialog.getSaveFileName(self, "Xuất MIDI", default, "MIDI (*.mid)")
        if not name:
            return
        try:
            if not self._save_edited_midi():
                return
            destination = Path(name)
            if destination.suffix.lower() != ".mid":
                destination = destination.with_suffix(".mid")
            shutil.copy2(self.midi_path, destination)
            self.statusBar().showMessage(f"Đã xuất MIDI: {destination}")
        except Exception as exc:  # noqa: BLE001 - surface project/export failures in the UI
            QMessageBox.critical(self, "Xuất MIDI thất bại", str(exc))

    def closeEvent(self, event) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._close_after_cancel = True
            self.cancel_analysis()
            QMessageBox.information(
                self,
                "Đang dừng phân tích",
                "Ứng dụng sẽ tự đóng sau khi dừng an toàn giữa các tác vụ mô hình. "
                "Không cần tắt cưỡng bức.",
            )
            event.ignore()
            return
        self._transport_timer.stop()
        if self._player is not None:
            self._player.stop()
        for worker in self._wave_threads:
            if worker.isRunning():
                worker.wait(1000)
        super().closeEvent(event)


def _acquire_instance_lock(app_data: Path) -> QLockFile | None:
    """Acquire an OS-visible lock so only one Studio GUI instance can open."""
    app_data.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(app_data / "studio-instance.lock"))
    lock.setStaleLockTime(30_000)
    return lock if lock.tryLock(100) else None


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("GIA CAT LINH AI Music Transcriber")
    app.setOrganizationName("Gia Cat Linh")
    app_data = Path(
        QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        )
    )
    instance_lock = _acquire_instance_lock(app_data)
    if instance_lock is None:
        # A second frozen executable can be launched accidentally by a child
        # process. Exit silently so no second Studio/dialog window is created.
        return
    app.aboutToQuit.connect(instance_lock.unlock)
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    icon_path = bundle_root / "assets" / "gcl_icon.ico"
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))
    window = StudioWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
