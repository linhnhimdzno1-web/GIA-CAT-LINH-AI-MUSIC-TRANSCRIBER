"""Tkinter desktop front end for local audio-to-piano transcription."""
from __future__ import annotations

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .transcription import transcribe_audio


class TranscriberApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("GIA CAT LINH — AI MUSIC TRANSCRIBER")
        self.geometry("780x540")
        self.minsize(680, 460)
        self.configure(bg="#101b2b")
        self.source: Path | None = None
        self._build()

    def _build(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#101b2b")
        style.configure("TLabel", background="#101b2b", foreground="#e6edf7")
        style.configure("Title.TLabel", font=("Segoe UI", 21, "bold"), foreground="#65d6c4")
        style.configure("Sub.TLabel", font=("Segoe UI", 10), foreground="#9db0c8")
        style.configure("TButton", padding=10)
        style.configure("TRadiobutton", background="#101b2b", foreground="#e6edf7")
        style.configure("TCheckbutton", background="#101b2b", foreground="#e6edf7")

        root = ttk.Frame(self, padding=24)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="GIA CAT LINH", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            root, text="AI MUSIC TRANSCRIBER  •  PIANIST INTELLIGENCE",
            style="Sub.TLabel"
        ).pack(anchor="w", pady=(3, 24))

        ttk.Label(root, text="TỆP ÂM THANH").pack(anchor="w")
        file_row = ttk.Frame(root)
        file_row.pack(fill="x", pady=(6, 16))
        self.file_label = ttk.Label(file_row, text="Chưa chọn tệp âm thanh", wraplength=520)
        self.file_label.pack(side="left", fill="x", expand=True, padx=(0, 12))
        ttk.Button(file_row, text="MỞ AUDIO", command=self._choose).pack(side="right")

        ttk.Label(root, text="BỘ PHÂN TÍCH").pack(anchor="w", pady=(2, 6))
        self.backend = tk.StringVar(value="auto")
        backend_row = ttk.Frame(root)
        backend_row.pack(anchor="w")
        for value, label in (
            ("auto", "Tự động (ưu tiên AI)"),
            ("basic_pitch", "Basic Pitch AI"),
            ("spectral", "Phổ âm thanh"),
        ):
            ttk.Radiobutton(
                backend_row, text=label, value=value, variable=self.backend
            ).pack(side="left", padx=(0, 16))

        ttk.Label(root, text="MẬT ĐỘ BẢN PHỐI").pack(anchor="w", pady=(22, 6))
        self.level = tk.StringVar(value="balanced")
        level_row = ttk.Frame(root)
        level_row.pack(anchor="w")
        for value, label in (
            ("simple", "Đơn giản"),
            ("balanced", "Cân bằng"),
            ("performance", "Biểu diễn"),
        ):
            ttk.Radiobutton(
                level_row, text=label, value=value, variable=self.level
            ).pack(side="left", padx=(0, 20))

        self.chords = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            root,
            text="Nhận diện hợp âm và tạo đệm tay trái khi có đủ bằng chứng",
            variable=self.chords,
        ).pack(anchor="w", pady=(20, 16))

        self.run_button = ttk.Button(
            root, text="PHÂN TÍCH VÀ XUẤT PIANO MIDI", command=self._run
        )
        self.run_button.pack(anchor="w", pady=4)
        self.progress = ttk.Progressbar(root, mode="indeterminate")
        self.progress.pack(fill="x", pady=(14, 6))
        self.status = tk.StringVar(
            value="Sẵn sàng. Âm thanh được xử lý trực tiếp trên máy tính."
        )
        ttk.Label(root, textvariable=self.status, wraplength=700).pack(anchor="w")
        ttk.Label(
            root,
            text="Gia Cát Linh  |  Basic Pitch là mô hình tùy chọn; có thể cài riêng.",
            style="Sub.TLabel",
        ).pack(side="bottom", anchor="w", pady=(20, 0))

    def _choose(self) -> None:
        name = filedialog.askopenfilename(
            title="Chọn file âm thanh",
            filetypes=[
                ("Audio", "*.wav *.mp3 *.flac *.m4a *.ogg *.aiff *.aif"),
                ("All files", "*.*"),
            ],
        )
        if name:
            self.source = Path(name)
            self.file_label.configure(text=str(self.source))

    def _run(self) -> None:
        if self.source is None:
            messagebox.showinfo("Chưa có audio", "Hãy chọn một file audio trước.")
            return
        output = filedialog.asksaveasfilename(
            title="Lưu bản piano MIDI",
            defaultextension=".mid",
            initialfile=f"{self.source.stem}_GiaCatLinh.mid",
            filetypes=[("MIDI", "*.mid")],
        )
        if not output:
            return
        source = self.source
        level = self.level.get()
        use_chords = self.chords.get()
        backend = self.backend.get()
        self.run_button.configure(state="disabled")
        self.status.set("Đang phân tích âm thanh và xây dựng bản piano…")
        self.progress.start(12)
        thread = threading.Thread(
            target=self._worker,
            args=(source, output, level, use_chords, backend),
            daemon=True,
        )
        thread.start()

    def _worker(
        self, source: Path, output: str, level: str,
        use_chords: bool, backend: str
    ) -> None:
        try:
            result = transcribe_audio(
                source, output, level=level, use_chords=use_chords, backend=backend
            )
            message = (
                "Hoàn tất và đã kiểm tra MIDI.\n"
                f"Bộ phân tích: {result.backend}\n"
                f"Tempo ước tính: {result.tempo_bpm:.1f} BPM\n"
                f"Nốt phát hiện: {result.detected_notes} | "
                f"Nốt MIDI: {result.exported_notes}\n"
                f"Hợp âm: {result.detected_chords}\n"
                f"File: {result.midi_path}"
            )
            self.after(0, lambda: self._done(message))
        except Exception as exc:  # noqa: BLE001 - surface backend failures to the user
            error = str(exc)
            self.after(0, lambda error=error: self._failed(error))

    def _done(self, message: str) -> None:
        self.progress.stop()
        self.run_button.configure(state="normal")
        self.status.set("Đã xuất MIDI và kiểm tra khả năng mở lại file.")
        messagebox.showinfo("Hoàn tất", message)

    def _failed(self, error: str) -> None:
        self.progress.stop()
        self.run_button.configure(state="normal")
        self.status.set("Phân tích thất bại.")
        messagebox.showerror("Lỗi phân tích", error)


def main() -> None:
    TranscriberApp().mainloop()


if __name__ == "__main__":
    main()
