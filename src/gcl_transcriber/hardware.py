"""Best-effort local hardware inventory and product baseline guidance."""
from __future__ import annotations

import ctypes
import os
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class HardwareProfile:
    cpu_threads: int
    memory_gb: float | None
    gpu_name: str | None
    vram_gb: float | None
    meets_cpu_baseline: bool
    meets_memory_baseline: bool
    meets_gpu_baseline: bool | None

    @property
    def baseline_summary(self) -> str:
        memory = f"{self.memory_gb:.0f} GB RAM" if self.memory_gb is not None else "RAM chưa đọc được"
        gpu = self.gpu_name or "GPU NVIDIA chưa xác định"
        if self.vram_gb is not None:
            gpu += f" • {self.vram_gb:.1f} GB VRAM"
        return f"{self.cpu_threads} luồng CPU • {memory} • {gpu}"

def _memory_gb() -> float | None:
    try:
        if os.name == "nt":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return status.ullTotalPhys / (1024 ** 3)
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1024 ** 3)
    except (AttributeError, OSError, ValueError):
        return None

def _nvidia_gpu() -> tuple[str | None, float | None]:
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=1.5, check=True,
        )
        name, memory = (part.strip() for part in result.stdout.strip().splitlines()[0].split(",", 1))
        return name, float(memory) / 1024.0
    except (OSError, subprocess.SubprocessError, IndexError, ValueError):
        return None, None

def detect_hardware() -> HardwareProfile:
    """Reference floor: 4 cores/8 threads, 16 GB RAM, GTX 1660 Ti 6 GB."""
    threads = max(1, os.cpu_count() or 1)
    memory = _memory_gb()
    gpu_name, vram = _nvidia_gpu()
    gpu_baseline = None if gpu_name is None else bool(vram is not None and vram >= 6.0)
    return HardwareProfile(
        cpu_threads=threads, memory_gb=memory, gpu_name=gpu_name, vram_gb=vram,
        meets_cpu_baseline=threads >= 8,
        meets_memory_baseline=memory is not None and memory >= 16.0,
        meets_gpu_baseline=gpu_baseline,
    )
