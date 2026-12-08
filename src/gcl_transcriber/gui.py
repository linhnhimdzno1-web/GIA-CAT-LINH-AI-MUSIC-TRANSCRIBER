"""Desktop workbench for local audio-to-piano transcription."""
from __future__ import annotations

import ctypes
import importlib.util
import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .editor import PianoRollEditor
from .project import open_project, save_project
from .transcription import TranscriptionResult, transcribe_audio
from .updater import APP_VERSION, check_for_update, install_update


class _WindowsMciPlayer:
    """Use Windows' built-in Media Control Interface for audio and MIDI preview."""

    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("Phát trực tiếp hiện chỉ hỗ trợ Windows.")
        self._winmm = ctypes.WinDLL("winmm")
        self._winmm.mciSendStringW.argtypes = [
            ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p
        ]
        self._winmm.mciSendStringW.restype = ctypes.c_uint
        self._winmm.mciGetErrorStringW.argtypes = [
            ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint
        ]
        self._winmm.mciGetErrorStringW.restype = ctypes.c_int
        self._alias: str | None = None

    def _send(self, command: str) -> None:
        error = self._winmm.mciSendStringW(command, None, 0, None)
        if error:
            buffer = ctypes.create_unicode_buffer(256)
            self._winmm.mciGetErrorStringW(error, buffer, len(buffer))
            raise OSError(buffer.value or f"MCI error {error}")

    def stop(self) -> None:
        if self._alias is None:
            return
        alias = self._alias
        self._alias = None
        self._winmm.mciSendStringW(f"stop {alias}", None, 0, None)
        self._winmm.mciSendStringW(f"close {alias}", None, 0, None)

    def play(self, path: Path, *, midi: bool = False) -> None:
        self.stop()
        alias = "gcl_preview"
        quoted_path = str(path.resolve())
        command = (
            f'open "{quoted_path}" type sequencer alias {alias}'
            if midi else f'open "{quoted_path}" alias {alias}'
        )
        self._send(command)
        self._alias = alias
        try:
            self._send(f"play {alias}")
        except OSError:
            self.stop()
            raise


class TranscriberApp(tk.Tk):
    """Small, self-contained Windows UI; worker threads never touch Tk widgets."""

    def __init__(self) -> None:
        super().__init__()
        self.title("GIA CAT LINH — AI MUSIC TRANSCRIBER")
        self.geometry("1120x780")
        self.minsize(940, 700)
        self.configure(bg="#101b2b")
        self._apply_icon()
        self.source: Path | None = None
        self.output: Path | None = None
        self._player: _WindowsMciPlayer | None = None
        self._worker_messages: queue.Queue[tuple[str, object]] = queue.Queue()
        self._busy = False
        self._update_checking = False
        self._silent_update_check = True
        self._build()
        self._build_project_menu()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(100, self._poll_worker)
        self.after(1800, lambda: self._check_updates(silent=True))

    def _apply_icon(self) -> None:
        """Load the branded ICO from source checkout or PyInstaller bundle."""
        bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        icon_path = bundle_root / "assets" / "gcl_icon.ico"
        if icon_path.is_file():
            try:
                self.iconbitmap(default=str(icon_path))
            except tk.TclError:
                pass

    def _build(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#0b1220")
        style.configure("Hero.TFrame", background="#13263a")
        style.configure("HeroTitle.TLabel", background="#13263a", foreground="#82e6d6", font=("Segoe UI", 28, "bold"))
        style.configure("HeroSub.TLabel", background="#13263a", foreground="#b5c9dc", font=("Segoe UI", 10))
        style.configure("TButton", padding=(11, 9), font=("Segoe UI", 9))
        style.configure("Primary.TButton", padding=(16, 11), font=("Segoe UI", 10, "bold"), background="#167f78", foreground="#ffffff")
        style.map("Primary.TButton", background=[("active", "#21998e"), ("disabled", "#34495a")])
        style.configure("Quiet.TButton", padding=(10, 8), background="#1a2b40", foreground="#dce8f5")
        style.map("Quiet.TButton", background=[("active", "#29425d")])
        style.configure("TLabelframe", background="#111d2e", bordercolor="#263a52", relief="solid")
        style.configure("TLabelframe.Label", background="#111d2e", foreground="#68dbc8", font=("Segoe UI", 10, "bold"))
        style.configure("TLabel", background="#0b1220", foreground="#e6edf7")
        style.configure("Title.TLabel", font=("Segoe UI", 26, "bold"), foreground="#75e2d0")
        style.configure("Sub.TLabel", font=("Segoe UI", 10), foreground="#9db0c8")
        style.configure("TButton", padding=9)
        style.configure("TRadiobutton", background="#101b2b", foreground="#e6edf7")
        style.configure("TCheckbutton", background="#101b2b", foreground="#e6edf7")

        root = ttk.Frame(self, padding=28)
        root.pack(fill="both", expand=True)
        hero = ttk.Frame(root, style="Hero.TFrame", padding=(20, 17))
        hero.pack(fill="x", pady=(0, 16))
        hero_top = ttk.Frame(hero, style="Hero.TFrame")
        hero_top.pack(fill="x")
        ttk.Label(hero_top, text="GIA CAT LINH", style="HeroTitle.TLabel").pack(side="left")
        ttk.Label(hero_top, text=f"BUILD {APP_VERSION}", style="HeroSub.TLabel").pack(side="right", anchor="s", pady=8)
        ttk.Label(
            hero, text="AI MUSIC TRANSCRIBER     /     PIANIST INTELLIGENCE",
            style="HeroSub.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        source_box = ttk.LabelFrame(root, text="  1. ÂM THANH ĐẦU VÀO  ", padding=12)
        source_box.pack(fill="x", pady=(0, 12))
        source_row = ttk.Frame(source_box)
        source_row.pack(fill="x")
        self.file_label = ttk.Label(
            source_row, text="Chưa chọn tệp âm thanh", wraplength=650
        )
        self.file_label.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ttk.Button(source_row, text="MỞ AUDIO", command=self._choose).pack(side="right")
        action_row = ttk.Frame(source_box)
        action_row.pack(fill="x", pady=(8, 0))
        self.play_source_button = ttk.Button(
            action_row, text="▶ PHÁT AUDIO", command=self._play_source, state="disabled"
        )
        self.play_source_button.pack(side="left")
        ttk.Button(action_row, text="DỪNG", command=self._stop_preview).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(
            action_row, text="MỞ BẰNG TRÌNH PHÁT MẶC ĐỊNH", command=self._open_source
        ).pack(side="left", padx=(8, 0))

        settings = ttk.LabelFrame(root, text="  2. CÁCH PHÂN TÍCH VÀ PHỐI  ", padding=12)
        settings.pack(fill="x", pady=(0, 12))
        ttk.Label(settings, text="Bộ phân tích").grid(row=0, column=0, sticky="w")
        self.backend = tk.StringVar(value="auto")
        backend_row = ttk.Frame(settings)
        backend_row.grid(row=1, column=0, sticky="w", pady=(4, 12))
        basic_pitch_available = importlib.util.find_spec("basic_pitch") is not None
        torch_available = importlib.util.find_spec("torch") is not None
        transkun_available = (
            importlib.util.find_spec("transkun") is not None and torch_available
        )
        yourmt3_available = (
            importlib.util.find_spec("mt3_infer") is not None and torch_available
        )
        ensemble_available = (
            basic_pitch_available and transkun_available and yourmt3_available
        )
        for index, (value, label) in enumerate((
            ("auto", "Tự động (ưu tiên AI)"),
            ("ensemble", "Ensemble AI (3 mô hình)"),
            ("basic_pitch", "Basic Pitch AI (đa âm)"),
            ("transkun", "Transkun V2 — piano solo"),
            ("yourmt3", "YourMT3+ — full mix"),
            ("spectral", "Phân tích phổ (dự phòng)"),
        )):
            available = (
                ensemble_available if value == "ensemble"
                else basic_pitch_available if value == "basic_pitch"
                else transkun_available if value == "transkun"
                else yourmt3_available if value == "yourmt3"
                else True
            )
            state = "normal" if available else "disabled"
            ttk.Radiobutton(
                backend_row, text=label, value=value, variable=self.backend, state=state
            ).grid(row=index // 3, column=index % 3, sticky="w", padx=(0, 18), pady=(0, 4))
        if not basic_pitch_available or not transkun_available or not yourmt3_available:
            missing_models = []
            if not basic_pitch_available:
                missing_models.append("Basic Pitch (đa âm)")
            if not transkun_available:
                missing_models.append("Transkun V2 (piano solo)")
            if not yourmt3_available:
                missing_models.append("YourMT3+ (bản phối nhiều nhạc cụ)")
            ttk.Label(
                settings,
                text="Chưa cài: " + " và ".join(missing_models) + ". Cài gói mô hình bổ sung để bật lựa chọn này.",
                style="Sub.TLabel",
            ).grid(row=2, column=0, sticky="w", pady=(0, 8))

        ttk.Label(settings, text="Mật độ bản phối").grid(row=3, column=0, sticky="w")
        self.level = tk.StringVar(value="balanced")
        level_row = ttk.Frame(settings)
        level_row.grid(row=4, column=0, sticky="w", pady=(4, 10))
        for value, label in (
            ("simple", "Đơn giản"),
            ("balanced", "Cân bằng"),
            ("performance", "Biểu diễn"),
        ):
            ttk.Radiobutton(
                level_row, text=label, value=value, variable=self.level
            ).pack(side="left", padx=(0, 20))

        self.chords = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            settings,
            text="Suy luận hợp âm và thêm đệm tay trái (có thể làm thay đổi bản gốc)",
            variable=self.chords,
        ).grid(row=5, column=0, sticky="w")

        run_row = ttk.Frame(root)
        run_row.pack(fill="x", pady=(0, 10))
        self.run_button = ttk.Button(
            run_row, text="PHÂN TÍCH VÀ TẠO PIANO MIDI", command=self._run
        )
        self.run_button.configure(style="Primary.TButton")
        self.run_button.pack(side="left")
        self.progress = ttk.Progressbar(run_row, mode="indeterminate", length=220)
        self.progress.pack(side="left", fill="x", expand=True, padx=(14, 0))

        report_box = ttk.LabelFrame(root, text="  3. BÁO CÁO PHÂN TÍCH  ", padding=12)
        report_box.pack(fill="both", expand=True)
        self.status = tk.StringVar(
            value="Sẵn sàng. Chọn audio để bắt đầu; tệp được xử lý trực tiếp trên máy."
        )
        ttk.Label(report_box, textvariable=self.status, style="Sub.TLabel").pack(
            anchor="w", pady=(0, 8)
        )
        self.report = tk.Text(
            report_box, height=12, wrap="word", bg="#0b1421", fg="#e6edf7",
            insertbackground="#e6edf7", relief="flat", padx=12, pady=10,
            font=("Segoe UI", 10), state="disabled",
        )
        self.report.pack(fill="both", expand=True)
        footer = ttk.Frame(root)
        footer.pack(fill="x", pady=(10, 0))
        self.play_midi_button = ttk.Button(
            footer, text="▶ PHÁT MIDI", command=self._play_midi, state="disabled"
        )
        self.play_midi_button.pack(side="left")
        self.edit_midi_button = ttk.Button(
            footer, text="✎ PIANO ROLL", command=self._edit_midi, state="disabled"
        )
        self.edit_midi_button.pack(side="left", padx=(8, 0))
        self.open_midi_button = ttk.Button(
            footer, text="MỞ MIDI", command=self._open_midi, state="disabled"
        )
        self.open_midi_button.pack(side="left", padx=(8, 0))
        self.open_folder_button = ttk.Button(
            footer, text="MỞ THƯ MỤC KẾT QUẢ", command=self._open_output_folder,
            state="disabled",
        )
        self.open_folder_button.pack(side="left", padx=(8, 0))
        ttk.Button(footer, text="KIỂM TRA CẬP NHẬT", command=self._check_updates, style="Quiet.TButton").pack(side="right")
        ttk.Label(footer, text="Gia Cát Linh  |  Audio → AI → Piano Arrangement → MIDI", style="Sub.TLabel").pack(side="right", padx=(0, 14))

    def _build_project_menu(self) -> None:
        menu = tk.Menu(self)
        project_menu = tk.Menu(menu, tearoff=False)
        project_menu.add_command(label="Mở dự án…", command=self._open_project)
        project_menu.add_command(label="Lưu dự án…", command=self._save_project)
        menu.add_cascade(label="Dự án", menu=project_menu)
        self.configure(menu=menu)

    def _save_project(self) -> None:
        if self._busy:
            messagebox.showinfo("Đang phân tích", "Hãy đợi quá trình phân tích hoàn tất.")
            return
        if self.source is None or not self.source.is_file():
            messagebox.showinfo("Chưa có audio", "Hãy chọn audio trước khi lưu dự án.")
            return
        destination = filedialog.asksaveasfilename(
            title="Lưu dự án GIA CAT LINH",
            defaultextension=".gclproj",
            initialfile=f"{self.source.stem}_GiaCatLinh.gclproj",
            filetypes=[("GIA CAT LINH Project", "*.gclproj")],
        )
        if not destination:
            return
        try:
            project = save_project(
                destination,
                audio_path=self.source,
                midi_path=self.output if self.output and self.output.is_file() else None,
                settings={
                    "backend": self.backend.get(),
                    "level": self.level.get(),
                    "chords": self.chords.get(),
                },
            )
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror("Không thể lưu dự án", str(exc))
            return
        self.status.set(f"Đã lưu dự án độc lập: {project}")
        messagebox.showinfo(
            "Đã lưu dự án",
            "Dự án đã đóng gói audio gốc, MIDI hiện tại (nếu có) và thiết lập phân tích. "
            "Bạn có thể chuyển tệp .gclproj sang máy khác.",
        )

    def _open_project(self) -> None:
        if self._busy:
            messagebox.showinfo("Đang phân tích", "Hãy đợi quá trình phân tích hoàn tất.")
            return
        name = filedialog.askopenfilename(
            title="Mở dự án GIA CAT LINH",
            filetypes=[("GIA CAT LINH Project", "*.gclproj"), ("All files", "*.*")],
        )
        if not name:
            return
        try:
            session = open_project(name)
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror("Không thể mở dự án", str(exc))
            return
        self.source = session.audio_path
        self.output = session.midi_path
        self.file_label.configure(text=f"{self.source.name}  ·  Dự án: {session.project_path.name}")
        self.play_source_button.configure(state="normal")
        self.backend.set(session.settings.get("backend", "auto"))
        self.level.set(session.settings.get("level", "balanced"))
        self.chords.set(bool(session.settings.get("chords", False)))
        has_midi = self.output is not None and self.output.is_file()
        for button in (self.play_midi_button, self.edit_midi_button,
                       self.open_midi_button, self.open_folder_button):
            button.configure(state="normal" if has_midi else "disabled")
        self.status.set("Đã mở dự án. Audio và MIDI đã được khôi phục từ tệp đóng gói.")
        self._set_report(
            "DỰ ÁN ĐÃ MỞ\\n\\n"
            f"Audio: {self.source}\\n"
            f"MIDI: {self.output if has_midi else 'Chưa có MIDI'}\\n"
            f"Bộ phân tích: {self.backend.get()}\\n"
            f"Mật độ bản phối: {self.level.get()}\\n"
            f"Suy luận hợp âm: {'Bật' if self.chords.get() else 'Tắt'}"
        )

    def _set_report(self, content: str) -> None:
        self.report.configure(state="normal")
        self.report.delete("1.0", "end")
        self.report.insert("1.0", content)
        self.report.configure(state="disabled")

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
            self.play_source_button.configure(state="normal")
            self.status.set("Đã chọn audio. Hãy chọn cách phối rồi bắt đầu phân tích.")
            self._set_report(
                "Chưa phân tích.\n\n"
                "Transkun V2 dành cho bản thu piano solo; Basic Pitch phù hợp hơn với một nguồn đa âm. "
                "Bộ phân tích phổ là phương án dự phòng. Hợp âm suy luận đang tắt mặc định để không tự thêm nốt không có trong bản thu."
            )

    def _get_player(self) -> _WindowsMciPlayer:
        if self._player is None:
            self._player = _WindowsMciPlayer()
        return self._player

    def _play_preview(self, path: Path, *, midi: bool = False) -> None:
        if not path.exists():
            messagebox.showerror("Không tìm thấy tệp", str(path))
            return
        try:
            self._get_player().play(path, midi=midi)
            self.status.set("Đang phát MIDI…" if midi else "Đang phát audio gốc…")
        except (OSError, AttributeError) as exc:
            messagebox.showerror(
                "Không thể phát tệp",
                f"Windows không mở được định dạng này bằng bộ phát tích hợp.\n\n{exc}\n\n"
                "Bạn có thể mở tệp bằng trình phát mặc định của Windows.",
            )

    def _play_source(self) -> None:
        if self.source:
            self._play_preview(self.source)

    def _play_midi(self) -> None:
        if self.output:
            self._play_preview(self.output, midi=True)

    def _edit_midi(self) -> None:
        if not self.output or not self.output.exists():
            messagebox.showinfo("Chưa có MIDI", "Hãy tạo hoặc mở một bản MIDI trước.")
            return
        try:
            PianoRollEditor(self, self.output, on_saved=self._midi_edited)
        except Exception as exc:  # noqa: BLE001 - report editor initialization failures
            messagebox.showerror("Không thể mở Piano Roll", str(exc))

    def _midi_edited(self, path: Path) -> None:
        self.output = path
        self.status.set("Đã lưu thay đổi Piano Roll và kiểm tra lại MIDI.")

    def _stop_preview(self) -> None:
        if self._player is not None:
            self._player.stop()
        self.status.set("Đã dừng phát.")

    def _open_path(self, path: Path) -> None:
        try:
            os.startfile(str(path))  # type: ignore[attr-defined]  # Windows desktop target
        except (OSError, AttributeError) as exc:
            messagebox.showerror("Không thể mở tệp", str(exc))

    def _open_source(self) -> None:
        if self.source and self.source.exists():
            self._open_path(self.source)

    def _open_midi(self) -> None:
        if self.output and self.output.exists():
            self._open_path(self.output)

    def _open_output_folder(self) -> None:
        if self.output and self.output.parent.exists():
            self._open_path(self.output.parent)

    def _run(self) -> None:
        if self._busy:
            return
        if self.source is None or not self.source.exists():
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
        self._busy = True
        self.run_button.configure(state="disabled")
        self.play_midi_button.configure(state="disabled")
        self.open_midi_button.configure(state="disabled")
        self.edit_midi_button.configure(state="disabled")
        self.open_folder_button.configure(state="disabled")
        if backend == "ensemble":
            self.status.set("Đang chạy Ensemble AI: YourMT3+ → Basic Pitch → Transkun…")
        elif backend == "yourmt3":
            self.status.set("Đang khởi tạo YourMT3+; lần đầu có thể tải mô hình khoảng 536 MB…")
        elif backend == "transkun":
            self.status.set("Đang khởi tạo Transkun V2 cho piano solo…")
        else:
            self.status.set("Đang phân tích… Có thể mất vài phút với audio dài.")
        self._set_report(
            "Đang xử lý audio…\n\n"
            "1. Trích xuất bằng chứng nốt nhạc\n"
            "2. Ước lượng nhịp và hòa âm\n"
            "3. Giữ các bè đa âm và sắp xếp hai tay\n"
            "4. Xuất MIDI và kiểm tra khả năng mở lại"
        )
        self.progress.start(12)
        threading.Thread(
            target=self._worker,
            args=(source, Path(output), level, use_chords, backend),
            daemon=True,
        ).start()

    def _worker(
        self, source: Path, output: Path, level: str,
        use_chords: bool, backend: str,
    ) -> None:
        try:
            result = transcribe_audio(
                source, output, level=level, use_chords=use_chords, backend=backend
            )
            self._worker_messages.put(("success", result))
        except Exception as exc:  # noqa: BLE001 - display actionable backend errors
            self._worker_messages.put(("error", str(exc)))

    def _poll_worker(self) -> None:
        try:
            kind, payload = self._worker_messages.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_worker)
            return

        if kind in {"update", "update_error"}:
            if self._busy:
                self._worker_messages.put((kind, payload))
                self.after(500, self._poll_worker)
                return
            self._update_checking = False
            if kind == "update":
                self._offer_update(payload)
            elif not self._silent_update_check:
                messagebox.showerror("Lỗi cập nhật", str(payload))
            self._silent_update_check = False
            self.after(100, self._poll_worker)
            return

        self.progress.stop()
        self._busy = False
        self.run_button.configure(state="normal")
        if kind == "success" and isinstance(payload, TranscriptionResult):
            self._show_result(payload)
        else:
            error = str(payload)
            self.status.set("Phân tích thất bại.")
            self._set_report(f"Không thể hoàn tất phân tích.\n\nChi tiết: {error}")
            messagebox.showerror("Lỗi phân tích", error)
        self.after(100, self._poll_worker)

    def _show_result(self, result: TranscriptionResult) -> None:
        self.output = result.midi_path
        self.play_midi_button.configure(state="normal")
        self.edit_midi_button.configure(state="normal")
        self.open_midi_button.configure(state="normal")
        self.open_folder_button.configure(state="normal")
        self.status.set("Hoàn tất. MIDI đã được lưu và kiểm tra bằng cách mở lại.")
        report = [
            "KẾT QUẢ PHÂN TÍCH",
            f"Audio dài: {result.duration_seconds:.1f} giây",
            f"Tempo ước tính: {result.tempo_bpm:.1f} BPM",
            f"Bộ phân tích thực tế: {result.backend}",
            "",
            "BẢN PHỐI PIANO",
            f"Nốt bằng chứng ban đầu: {result.detected_notes}",
            f"Nốt sau khi sắp xếp: {result.exported_notes}",
            f"Vùng hợp âm nhận diện: {result.detected_chords}",
            f"Nốt giữ lại sau lọc: {result.reduction.kept_notes}",
            f"Nốt loại do độ tin cậy / giá trị thấp: {result.reduction.removed_low_value}",
            f"Nốt trùng đã gộp: {result.reduction.removed_duplicates}",
            "",
            "TỆP MIDI",
            str(result.midi_path),
            "",
            "LƯU Ý",
            *[f"• {warning}" for warning in result.warnings],
        ]
        self._set_report("\n".join(report))
        messagebox.showinfo(
            "Đã tạo Piano MIDI",
            "Đã xuất và kiểm tra MIDI thành công.\n\n"
            f"Tempo: {result.tempo_bpm:.1f} BPM\n"
            f"Nốt MIDI: {result.exported_notes}\n"
            f"File: {result.midi_path}",
        )

    def _check_updates(self, *, silent: bool = False) -> None:
        if self._update_checking:
            return
        self._update_checking = True
        self._silent_update_check = silent
        if not silent:
            self.status.set("Đang kiểm tra bản cập nhật trên GitHub…")

        def worker() -> None:
            try:
                self._worker_messages.put(("update", check_for_update()))
            except Exception as exc:  # noqa: BLE001 - surfaced to the desktop UI
                self._worker_messages.put(("update_error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _offer_update(self, update: object) -> None:
        if update is None:
            self.status.set(f"Đang dùng phiên bản {APP_VERSION}.")
            if not self._silent_update_check:
                messagebox.showinfo("Không có bản mới", f"GIA CAT LINH {APP_VERSION} đang là phiên bản mới nhất.")
            return
        version = getattr(update, "version", "mới")
        if not messagebox.askyesno("Có bản cập nhật mới", f"Đã tìm thấy phiên bản {version}.\n\nTải xuống, xác minh SHA-256, sao lưu và cài đặt?"):
            return
        try:
            install_update(update)
            self.destroy()
        except Exception as exc:  # noqa: BLE001 - show updater failure in the UI
            messagebox.showerror("Không thể cập nhật", str(exc))
            self.status.set("Cập nhật thất bại; phiên bản hiện tại vẫn được giữ nguyên.")

    def _on_close(self) -> None:
        if self._player is not None:
            self._player.stop()
        self.destroy()


def main() -> None:
    TranscriberApp().mainloop()


if __name__ == "__main__":
    main()
