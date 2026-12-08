"""Small Tkinter desktop front end for the local transcription pipeline."""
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
        self.geometry("760x480")
        self.minsize(640, 400)
        self.configure(bg="#101b2b")
        self.source: Path | None = None
        self._build()

    def _build(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#101b2b")
        style.configure("TLabel", background="#101b2b", foreground="#e6edf7")
        style.configure("Title.TLabel", font=("Segoe UI", 19, "bold"), foreground="#65d6c4")
        style.configure("TButton", padding=9)
        style.configure("TRadiobutton", background="#101b2b", foreground="#e6edf7")
        root = ttk.Frame(self, padding=22)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="GIA CAT LINH", style="Title.TLabel").pack(anchor="w")
        ttk.Label(root, text="AI MUSIC TRANSCRIBER  •  PIANIST INTELLIGENCE").pack(anchor="w", pady=(2, 22))
        self.file_label = ttk.Label(root, text="Chưa chọn tệp âm thanh")
        self.file_label.pack(anchor="w", pady=8)
        ttk.Button(root, text="MỞ FILE AUDIO", command=self._choose).pack(anchor="w", pady=6)
        ttk.Label(root, text="Mật độ bản phối").pack(anchor="w", pady=(18, 5))
        self.level = tk.StringVar(value="balanced")
        row = ttk.Frame(root)
        row.pack(anchor="w")
        for value, label in (("simple", "Đơn giản"), ("balanced", "Cân bằng"), ("performance", "Biểu diễn")):
            ttk.Radiobutton(row, text=label, value=value, variable=self.level).pack(side="left", padx=(0, 18))
        self.chords = tk.BooleanVar(value=True)
        ttk.Checkbutton(root, text="Thử nhận diện hợp âm và tạo đệm tay trái (chỉ khi đủ tin cậy)",
                        variable=self.chords).pack(anchor="w", pady=14)
        self.run_button = ttk.Button(root, text="PHÂN TÍCH VÀ XUẤT MIDI", command=self._run)
        self.run_button.pack(anchor="w", pady=8)
        self.status = tk.StringVar(value="Sẵn sàng. Audio được xử lý trực tiếp trên máy tính.")
        ttk.Label(root, textvariable=self.status, wraplength=680).pack(anchor="w", pady=18)
        ttk.Label(root, text="Gia Cát Linh  |  Bản nền phân tích thử nghiệm — chất lượng phụ thuộc bản thu",
                  foreground="#8ea2bb").pack(side="bottom", anchor="w")

    def _choose(self) -> None:
        name = filedialog.askopenfilename(
            title="Chọn file âm thanh",
            filetypes=[("Audio", "*.wav *.mp3 *.flac *.m4a *.ogg *.aiff"), ("All files", "*.*")]
        )
        if name:
            self.source = Path(name)
            self.file_label.configure(text=str(self.source))

    def _run(self) -> None:
        if self.source is None:
            messagebox.showinfo("Chưa có audio", "Hãy chọn một file audio trước.")
            return
        output = filedialog.asksaveasfilename(
            title="Lưu bản piano MIDI", defaultextension=".mid",
            initialfile=f"{self.source.stem}_GiaCatLinh.mid",
            filetypes=[("MIDI", "*.mid")]
        )
        if not output:
            return
        self.run_button.configure(state="disabled")
        self.status.set("Đang phân tích âm thanh… vui lòng chờ.")
        level = self.level.get()\n        use_chords = self.chords.get()\n        thread = threading.Thread(\n            target=self._worker, args=(output, level, use_chords), daemon=True\n        )
        thread.start()

    def _worker(self, output: str) -> None:
        try:
            result = transcribe_audio(self.source, output, level=self.level.get(),
                                      use_chords=self.chords.get())
            message = (f"Hoàn tất và đã kiểm tra MIDI.\nTempo ước tính: {result.tempo_bpm:.1f} BPM"
                       f"\nNốt phát hiện: {result.detected_notes} | Nốt MIDI: {result.exported_notes}"
                       f"\nHợp âm: {result.detected_chords}\nFile: {result.midi_path}")
            self.after(0, lambda: self._done(message))
        except Exception as exc:  # noqa: BLE001 - show unexpected backend errors in the UI
            error = str(exc)
            self.after(0, lambda error=error: self._failed(error))

    def _done(self, message: str) -> None:
        self.run_button.configure(state="normal")
        self.status.set("Đã xuất MIDI thành công.")
        messagebox.showinfo("Hoàn tất", message)

    def _failed(self, error: str) -> None:
        self.run_button.configure(state="normal")
        self.status.set("Phân tích thất bại.")
        messagebox.showerror("Lỗi phân tích", error)


def main() -> None:
    TranscriberApp().mainloop()


if __name__ == "__main__":
    main()
