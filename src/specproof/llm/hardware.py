"""A short description of the machine, recorded once per run with live local-model calls."""

from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess
from functools import lru_cache


def _ram_gb() -> float | None:
    try:
        if os.name == "nt":

            class MemStatus(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MemStatus()
            stat.dwLength = ctypes.sizeof(MemStatus)
            kernel32 = getattr(ctypes, "windll").kernel32  # noqa: B009 - Windows only
            kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return round(float(stat.ullTotalPhys) / 2**30, 1)
        names = getattr(os, "sysconf_names", {})
        if "SC_PHYS_PAGES" in names:
            sysconf = getattr(os, "sysconf")  # noqa: B009 - POSIX only
            total = float(sysconf("SC_PAGE_SIZE")) * float(sysconf("SC_PHYS_PAGES"))
            return round(total / 2**30, 1)
    except (OSError, ValueError, AttributeError):
        return None
    return None


def _gpu() -> str | None:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    line = out.stdout.strip().splitlines()[0] if out.stdout.strip() else ""
    return line or None


@lru_cache(maxsize=1)
def hardware_summary() -> str:
    cpu = platform.processor() or platform.machine()
    parts = [f"{platform.system()} {platform.release()}", f"CPU {cpu} ({os.cpu_count()} threads)"]
    ram = _ram_gb()
    if ram:
        parts.append(f"RAM {ram} GB")
    gpu = _gpu()
    parts.append(f"GPU {gpu}" if gpu else "GPU none detected")
    return "; ".join(parts)
