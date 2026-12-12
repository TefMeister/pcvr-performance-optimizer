"""pcinfo.py - the PC's parts in plain words (processor, graphics card, memory, Windows), for a shared tour report and
for comparing results across PCs. Names only: never a serial number, a login, the PC's name or a path.
OPTIMIZER_PCINFO (a JSON object) replaces the reading in tests."""
import ctypes
import json
import os
import platform
import shutil
import subprocess


def _cpu():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
    except (ImportError, OSError):
        return platform.processor() or "unknown"


def _gpu():
    exe = shutil.which("nvidia-smi") or (r"C:\Windows\System32\nvidia-smi.exe"
                                         if os.path.isfile(r"C:\Windows\System32\nvidia-smi.exe") else None)
    if exe:
        try:
            out = subprocess.run([exe, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                                 capture_output=True, text=True, timeout=10).stdout.strip().splitlines()
            if out:
                name, mem, drv = [x.strip() for x in out[0].split(",")]
                return f"{name} ({mem}), driver {drv}"
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    try:
        import winreg
        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0000"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
            return str(winreg.QueryValueEx(k, "DriverDesc")[0])
    except (ImportError, OSError):
        return "unknown"


def _ram_gb():
    class MEM(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                    ("avail", ctypes.c_ulonglong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                    ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ae", ctypes.c_ulonglong)]
    try:
        m = MEM()
        m.len = ctypes.sizeof(MEM)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.total / 1024 ** 3)
    except (AttributeError, OSError):
        return None


def info():
    if os.environ.get("OPTIMIZER_PCINFO"):
        return json.loads(os.environ["OPTIMIZER_PCINFO"])
    return {"processor": _cpu(), "graphics": _gpu(), "memory_gb": _ram_gb(),
            "windows": f"{platform.system()} {platform.release()} ({platform.version()})"}


def lines():
    i = info()
    return [f"  processor: {i.get('processor')}", f"  graphics card: {i.get('graphics')}",
            f"  memory: {i.get('memory_gb')} GB", f"  Windows: {i.get('windows')}"]
