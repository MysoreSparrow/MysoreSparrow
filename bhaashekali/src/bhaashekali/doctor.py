"""Environment checker: `uv run python -m bhaashekali.doctor`.

Reports what this computer can do before any model is chosen. It only reads: it installs and
downloads nothing, and the only network call is to Ollama on this same machine.
"""

import ctypes
import os
import platform
import shutil
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

GB = 1024**3


def _ram_bytes() -> int | None:
    try:
        if sys.platform.startswith("linux"):
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024
        if sys.platform == "win32":

            class Status(ctypes.Structure):
                _fields_ = [
                    ("length", ctypes.c_ulong),
                    ("load", ctypes.c_ulong),
                    ("total_phys", ctypes.c_ulonglong),
                    ("avail_phys", ctypes.c_ulonglong),
                    ("total_page", ctypes.c_ulonglong),
                    ("avail_page", ctypes.c_ulonglong),
                    ("total_virtual", ctypes.c_ulonglong),
                    ("avail_virtual", ctypes.c_ulonglong),
                    ("avail_ext", ctypes.c_ulonglong),
                ]

            status = Status()
            status.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))  # type: ignore[attr-defined]
            return int(status.total_phys)
        if sys.platform == "darwin":
            return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (OSError, ValueError):
        return None
    return None


def _ollama_reachable() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as response:
            return bool(response.status == 200)
    except OSError:
        return False


def checks() -> list[tuple[str, str, str]]:
    """(status, name, message) with status one of ok / warn / fail."""
    out: list[tuple[str, str, str]] = []

    def add(status: str, name: str, message: str) -> None:
        out.append((status, name, message))

    version = sys.version_info
    add(
        "ok" if version >= (3, 11) else "fail",
        "python",
        f"{version.major}.{version.minor}.{version.micro} (3.11+ needed)",
    )
    add("ok", "system", f"{platform.system()} {platform.release()}, {os.cpu_count()} CPU threads")

    ram = _ram_bytes()
    if ram is None:
        add("warn", "memory", "could not read installed memory")
    else:
        gb = ram / GB
        add(
            "ok" if gb >= 15 else "warn",
            "memory",
            f"{gb:.1f} GB RAM (16 GB advised for local models)",
        )

    free = shutil.disk_usage(Path.cwd()).free / GB
    add("ok" if free >= 20 else "warn", "disk", f"{free:.0f} GB free here (models need ~5-15 GB)")

    nvidia = shutil.which("nvidia-smi")
    add(
        "ok" if nvidia else "warn",
        "gpu",
        "NVIDIA GPU tools found" if nvidia else "no NVIDIA GPU tools found: models will run on CPU",
    )

    try:
        ZoneInfo("Europe/Zurich")
        add("ok", "timezone", "Europe/Zurich is available")
    except Exception:
        add("fail", "timezone", "timezone data missing: reinstall dependencies (tzdata)")

    add(
        "ok" if shutil.which("ollama") else "warn",
        "ollama",
        "installed"
        if shutil.which("ollama")
        else "not installed yet (needed for a local language model)",
    )
    if shutil.which("ollama"):
        add(
            "ok" if _ollama_reachable() else "warn",
            "ollama service",
            "answering on this computer" if _ollama_reachable() else "installed but not running",
        )
    add(
        "ok" if shutil.which("ffmpeg") else "warn",
        "ffmpeg",
        "installed"
        if shutil.which("ffmpeg")
        else "not installed (needed later for audio handling)",
    )
    add(
        "ok" if Path(".env").exists() else "warn",
        ".env",
        "present"
        if Path(".env").exists()
        else "not found: defaults apply (copy .env.example to .env)",
    )
    return out


def main() -> int:
    results = checks()
    marks = {"ok": "[ ok ]", "warn": "[warn]", "fail": "[FAIL]"}
    for status, name, message in results:
        print(f"{marks[status]} {name:<15} {message}")
    fails = sum(1 for s, _, _ in results if s == "fail")
    warns = sum(1 for s, _, _ in results if s == "warn")
    print(f"\n{len(results) - fails - warns} ok, {warns} warnings, {fails} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
