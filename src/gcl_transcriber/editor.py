"""Interactive piano-roll editor for reviewing and correcting generated MIDI."""
from __future__ import annotations

import tkinter as tk
from copy import deepcopy
from pathlib import Path
from tkinter import messagebox, ttk

import pretty_midi

from .midi import save_midi_verified


class PianoRollEditor(tk.Toplevel):
    """A lightweight note editor with drag, add, delete, transpose and history."""

    ROW = 14
    PX_PER_SECOND = 120
    LEFT = 58
    TOP = 18
    MIN_PITCH = 36
    MAX_PITCH = 96

    def __init__(self, master: tk.Misc, midi_path: Path, on_saved=None) -> None:
        super().__init__(master)
        self.title("GIA CAT LINH — PIANO ROLL")
        self.geometry("1120x720")
        self.minsize(820, 520)
        self.configure(bg="#0b1220")
        self.path = Path(midi_path)
        self.on_saved = on_saved
        self.midi = pretty_midi.PrettyMIDI(str(self.path))
        if not self.midi.instruments:
            raise ValueError("MIDI không có track nhạc cụ để chỉnh sửa.")
        self.track_index = 0
        self.selected: tuple[int, int] | None = None
        self.drag_origin: tuple[float, float, float, int, float] | None = None
        self.drag_mode = "move"
        self._drag_changed = False
        self.undo_stack: list[pretty_midi.PrettyMIDI] = []
        self.redo_stack: list[pretty_midi.PrettyMIDI] = []
        tempos, _ = self.midi.get_tempo_changes()
        self.tempo = float(tempos[0]) if len(tempos) else 120.0
        self.beat = 60.0 / max(20.0, self.tempo)
        self.snap = self.beat / 4
        self._build()
        self._draw()
        self.bind("<Delete>", lambda _e: self._delete())
        self.bind("<BackSpace>", lambda _e: self._delete())
        self.bind("<Control-z>", lambda _e: self._undo())
        self.bind("<Control-y>", lambda _e: self._redo())
        self.bind("<Left>", lambda _e: self._transpose(-1))
        self.bind("<Right>", lambda _e: self._transpose(1))
        self.canvas.focus_set()

    @property
    def track(self) -> pretty_midi.Instrument:
        return self.midi.instruments[self.track_index]

    def _build(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Editor.TFrame", background="#0b1220")
        style.configure("Editor.TLabel", background="#0b1220", foreground="#dce8f5")
        style.configure("Editor.TButton", padding=(10, 7))
        toolbar = ttk.Frame(self, style="Editor.TFrame", padding=10)
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="PIANO ROLL", style="Editor.TLabel",
                  font=("Segoe UI", 15, "bold")).pack(side="left", padx=(0, 16))
        ttk.Button(toolbar, text="＋ THÊM NỐT", command=self._add).pack(side="left", padx=3)
        ttk.Button(toolbar, text="XÓA NỐT", command=self._delete).pack(side="left", padx=3)
        ttk.Button(toolbar, text="− / + OCTAVE", command=lambda: self._transpose(12)).pack(side="left", padx=3)
        ttk.Button(toolbar, text="UNDO", command=self._undo).pack(side="left", padx=3)
        ttk.Button(toolbar, text="REDO", command=self._redo).pack(side="left", padx=3)
        ttk.Button(toolbar, text="LƯU MIDI", command=self._save).pack(side="right", padx=3)
        ttk.Label(toolbar, text="VELOCITY").pack(side="right", padx=(10, 4))
        self.velocity_var = tk.IntVar(value=76)
        self._velocity_before: pretty_midi.PrettyMIDI | None = None
        self.velocity_scale = ttk.Scale(
            toolbar, from_=1, to=127, orient="horizontal", length=105,
            variable=self.velocity_var, command=self._velocity_changed,
        )
        self.velocity_scale.pack(side="right", padx=3)
        self.velocity_scale.bind("<ButtonPress-1>", self._velocity_begin, add="+")
        self.velocity_scale.bind("<ButtonRelease-1>", self._velocity_end, add="+")

        body = ttk.Frame(self, style="Editor.TFrame", padding=(10, 0, 10, 8))
        body.pack(fill="both", expand=True)
        side = ttk.Frame(body, style="Editor.TFrame")
        side.pack(side="left", fill="y", padx=(0, 10))
        ttk.Label(side, text="TRACKS", style="Editor.TLabel",
                  font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(8, 5))
        self.track_list = tk.Listbox(
            side, width=25, height=12, bg="#111d2e", fg="#dce8f5",
            selectbackground="#167f78", relief="flat", activestyle="none",
            font=("Segoe UI", 9),
        )
        self.track_list.pack(fill="y")
        for index, instrument in enumerate(self.midi.instruments):
            label = instrument.name or f"Track {index + 1}"
            self.track_list.insert("end", f"{index + 1:02d}  {label}  ({len(instrument.notes)})")
        self.track_list.selection_set(0)
        self.track_list.bind("<<ListboxSelect>>", self._track_changed)

        area = ttk.Frame(body, style="Editor.TFrame")
        area.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(area, bg="#0d1727", highlightthickness=0,
                                scrollregion=(0, 0, 2000, 900))
        xbar = ttk.Scrollbar(area, orient="horizontal", command=self.canvas.xview)
        ybar = ttk.Scrollbar(area, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=xbar.set, yscrollcommand=ybar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        area.rowconfigure(0, weight=1)
        area.columnconfigure(0, weight=1)
        self.canvas.bind("<Button-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Double-Button-1>", self._double_click)
        ttk.Label(self, text="Kéo nốt để đổi cao độ/thời gian • Double-click vùng trống để thêm • Delete xóa • Ctrl+Z/Y hoàn tác/làm lại • ←/→ dịch nửa cung",
                  style="Editor.TLabel").pack(fill="x", padx=14, pady=(0, 10))

    def _x(self, seconds: float) -> float:
        return self.LEFT + seconds * self.PX_PER_SECOND

    def _y(self, pitch: int) -> float:
        return self.TOP + (self.MAX_PITCH - pitch) * self.ROW

    def _draw(self) -> None:
        c = self.canvas
        c.delete("all")
        duration = max(8.0, max((n.end for t in self.midi.instruments for n in t.notes), default=8.0) + 2)
        width = self._x(duration)
        height = self.TOP + (self.MAX_PITCH - self.MIN_PITCH + 1) * self.ROW
        c.configure(scrollregion=(0, 0, width + 40, height + 30))
        for pitch in range(self.MIN_PITCH, self.MAX_PITCH + 1):
            y = self._y(pitch)
            c.create_rectangle(0, y, width, y + self.ROW,
                               fill="#111d2e" if pitch % 12 in (1, 3, 6, 8, 10) else "#0d1727",
                               outline="")
            if pitch % 12 == 0:
                c.create_line(0, y, width, y, fill="#34465d")
                c.create_text(5, y + self.ROW / 2, text=pretty_midi.note_number_to_name(pitch),
                              anchor="w", fill="#9eb2c9", font=("Segoe UI", 8))
        bar = self.beat * 4
        t = 0.0
        while t <= duration:
            x = self._x(t)
            strong = abs((t / bar) - round(t / bar)) < 1e-5
            c.create_line(x, self.TOP, x, height, fill="#40536c" if strong else "#24354b",
                          width=2 if strong else 1)
            c.create_text(x + 3, 4, text=f"{t:.1f}s", anchor="nw",
                          fill="#8da4bd", font=("Segoe UI", 8))
            t += self.beat
        for index, note in enumerate(self.track.notes):
            x1, x2 = self._x(note.start), self._x(note.end)
            y1, y2 = self._y(note.pitch) + 1, self._y(note.pitch) + self.ROW - 1
            selected = self.selected == (self.track_index, index)
            color = "#f2c879" if selected else "#22b8ad"
            c.create_rectangle(x1, y1, max(x1 + 5, x2), y2, fill=color,
                               outline="#fff0c2" if selected else "#73e2d5", width=2 if selected else 1,
                               tags=(f"note-{index}",))
            c.create_line(x1 + 3, y1 + 2, x1 + 3, y2 - 2,
                          fill="#f8fbff", width=2, tags=(f"note-{index}",))
        c.tag_raise("all")

    def _track_changed(self, _event=None) -> None:
        selection = self.track_list.curselection()
        if selection:
            self.track_index = int(selection[0])
            self.selected = None
            self._draw()

    def _snapshot(self) -> None:
        self.undo_stack.append(deepcopy(self.midi))
        if len(self.undo_stack) > 80:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _note_at(self, x: float, y: float) -> int | None:
        if y < self.TOP or y >= self.TOP + (self.MAX_PITCH - self.MIN_PITCH + 1) * self.ROW:
            return None
        pitch = self.MAX_PITCH - int((y - self.TOP) // self.ROW)
        if pitch < self.MIN_PITCH or pitch > self.MAX_PITCH:
            return None
        time = (x - self.LEFT) / self.PX_PER_SECOND
        for index in range(len(self.track.notes) - 1, -1, -1):
            note = self.track.notes[index]
            if note.pitch == pitch and note.start - 0.04 <= time <= note.end + 0.04:
                return index
        return None

    def _press(self, event) -> None:
        self.canvas.focus_set()
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        index = self._note_at(x, y)
        if index is None:
            self.selected = None
            self._draw()
            return
        self.selected = (self.track_index, index)
        note = self.track.notes[index]
        self.drag_origin = (x, y, note.start, note.pitch, note.end - note.start)
        self.drag_mode = "resize" if abs(x - self._x(note.end)) <= 9 else "move"
        self._drag_changed = False
        self.velocity_scale.set(note.velocity)
        self.velocity_var.set(note.velocity)
        self._drag_before = deepcopy(self.midi)
        self._draw()

    def _drag(self, event) -> None:
        if not self.drag_origin or not self.selected:
            return
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        ox, oy, start, pitch, duration = self.drag_origin
        delta_time = round((x - ox) / self.PX_PER_SECOND / self.snap) * self.snap
        delta_pitch = round((oy - y) / self.ROW)
        note = self.track.notes[self.selected[1]]
        if self.drag_mode == "resize":
            note.start = start
            note.end = max(start + self.snap / 4, start + duration + delta_time)
        else:
            note.start = max(0.0, start + delta_time)
            note.end = note.start + duration
            note.pitch = max(self.MIN_PITCH, min(self.MAX_PITCH, pitch + delta_pitch))
        self._drag_changed = self._drag_changed or abs(x - ox) > 1 or abs(y - oy) > 1
        self._draw()

    def _release(self, _event=None) -> None:
        if self.drag_origin and self.selected and self._drag_changed:
            self._snapshot_from_drag()
        else:
            self._drag_before = None
        self.drag_origin = None
        self._drag_changed = False

    def _snapshot_from_drag(self) -> None:
        before = getattr(self, "_drag_before", None)
        if before is not None:
            self.undo_stack.append(before)
            if len(self.undo_stack) > 80:
                self.undo_stack.pop(0)
            self.redo_stack.clear()
            self._drag_before = None

    def _velocity_begin(self, _event=None) -> None:
        if self.selected and self.selected[0] == self.track_index:
            self._velocity_before = deepcopy(self.midi)
        else:
            self._velocity_before = None

    def _velocity_end(self, _event=None) -> None:
        before = self._velocity_before
        self._velocity_before = None
        if before is None or not self.selected:
            return
        index = self.selected[1]
        if index >= len(self.track.notes):
            return
        old_note = before.instruments[self.track_index].notes[index]
        if old_note.velocity != self.track.notes[index].velocity:
            self.undo_stack.append(before)
            if len(self.undo_stack) > 80:
                self.undo_stack.pop(0)
            self.redo_stack.clear()

    def _velocity_changed(self, value: str) -> None:
        if not self.selected or self.selected[0] != self.track_index:
            return
        index = self.selected[1]
        if index >= len(self.track.notes):
            return
        velocity = max(1, min(127, round(float(value))))
        note = self.track.notes[index]
        if note.velocity != velocity:
            note.velocity = velocity
            self._draw()

    def _double_click(self, event) -> None:
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        if self._note_at(x, y) is not None:
            return
        if y < self.TOP or y >= self.TOP + (self.MAX_PITCH - self.MIN_PITCH + 1) * self.ROW:
            return
        pitch = self.MAX_PITCH - int((y - self.TOP) // self.ROW)
        start = max(0.0, round(((x - self.LEFT) / self.PX_PER_SECOND) / self.snap) * self.snap)
        self._snapshot()
        self.track.notes.append(pretty_midi.Note(velocity=self.velocity_var.get(), pitch=pitch,
                                                 start=start, end=start + self.snap * 2))
        self.track.notes.sort(key=lambda n: (n.start, n.pitch))
        self._draw()

    def _add(self) -> None:
        self._snapshot()
        start = max((n.end for n in self.track.notes), default=0.0)
        start = round(start / self.snap) * self.snap
        new_note = pretty_midi.Note(self.velocity_var.get(), 60, start, start + self.snap * 2)
        self.track.notes.append(new_note)
        self.track.notes.sort(key=lambda n: (n.start, n.pitch))
        self.selected = (self.track_index, self.track.notes.index(new_note))
        self._draw()

    def _delete(self) -> None:
        if not self.selected or self.selected[0] != self.track_index:
            return
        index = self.selected[1]
        if index >= len(self.track.notes):
            return
        self._snapshot()
        self.track.notes.pop(index)
        self.selected = None
        self._draw()

    def _transpose(self, amount: int) -> None:
        if not self.selected or self.selected[0] != self.track_index:
            return
        index = self.selected[1]
        if index >= len(self.track.notes):
            return
        self._snapshot()
        note = self.track.notes[index]
        note.pitch = max(0, min(127, note.pitch + amount))
        self._draw()

    def _undo(self) -> None:
        if not self.undo_stack:
            return
        self.redo_stack.append(deepcopy(self.midi))
        self.midi = self.undo_stack.pop()
        self.selected = None
        self._draw()
        self._refresh_tracks()

    def _redo(self) -> None:
        if not self.redo_stack:
            return
        self.undo_stack.append(deepcopy(self.midi))
        self.midi = self.redo_stack.pop()
        self.selected = None
        self._draw()
        self._refresh_tracks()

    def _refresh_tracks(self) -> None:
        current = self.track_index
        self.track_list.delete(0, "end")
        for index, instrument in enumerate(self.midi.instruments):
            self.track_list.insert("end", f"{index + 1:02d}  {instrument.name or 'Track'}  ({len(instrument.notes)})")
        if self.midi.instruments:
            self.track_index = min(current, len(self.midi.instruments) - 1)
            self.track_list.selection_set(self.track_index)

    def _save(self) -> None:
        try:
            save_midi_verified(self.midi, self.path)
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror("Không thể lưu MIDI", str(exc), parent=self)
            return
        if self.on_saved:
            self.on_saved(self.path)
        messagebox.showinfo("Đã lưu", "MIDI đã được lưu và kiểm tra round-trip.", parent=self)
