"""Windows-native preview transport shared by the desktop Studio."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path


class WindowsMciPlayer:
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
