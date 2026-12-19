"""Host-level resource limits for the Windows worker process."""
import ctypes as c
from ctypes import wintypes as w
import os


class Basic(c.Structure):
    _fields_ = [
        ("process_time", c.c_longlong), ("job_time", c.c_longlong),
        ("flags", w.DWORD), ("minimum", c.c_size_t), ("maximum", c.c_size_t),
        ("active_processes", w.DWORD), ("affinity", c.c_size_t),
        ("priority", w.DWORD), ("scheduling", w.DWORD),
    ]


class Extended(c.Structure):
    _fields_ = [
        ("limits", Basic), ("io", c.c_ulonglong * 6),
        ("process_memory", c.c_size_t), ("job_memory", c.c_size_t),
        ("peak_process", c.c_size_t), ("peak_job", c.c_size_t),
    ]


ACTIVE_PROCESS = 0x0008
PROCESS_MEMORY = 0x0100
KILL_ON_CLOSE = 0x2000
EXTENDED_INFORMATION = 9
MEMORY_BYTES = 256 * 1024 * 1024


class WorkerLimits:
    """One non-inheritable job per child. The supervisor owns the only handle."""

    def __init__(self, process):
        self.handle = None
        self.process = process
        if os.name != "nt":
            return
        self.kernel = k = c.WinDLL("kernel32", use_last_error=True)
        for name, result, types in [
            ("CreateJobObjectW", w.HANDLE, [w.LPVOID, w.LPCWSTR]),
            ("SetInformationJobObject", w.BOOL, [w.HANDLE, c.c_int, w.LPVOID, w.DWORD]),
            ("QueryInformationJobObject", w.BOOL,
             [w.HANDLE, c.c_int, w.LPVOID, w.DWORD, c.POINTER(w.DWORD)]),
            ("AssignProcessToJobObject", w.BOOL, [w.HANDLE, w.HANDLE]),
            ("IsProcessInJob", w.BOOL, [w.HANDLE, w.HANDLE, c.POINTER(w.BOOL)]),
            ("CloseHandle", w.BOOL, [w.HANDLE]),
        ]:
            fn = getattr(k, name)
            fn.argtypes, fn.restype = types, result
        self.handle = k.CreateJobObjectW(None, None)
        if not self.handle:
            raise c.WinError(c.get_last_error())
        try:
            info = Extended()
            info.limits.flags = ACTIVE_PROCESS | PROCESS_MEMORY | KILL_ON_CLOSE
            info.limits.active_processes = 1
            info.process_memory = MEMORY_BYTES
            if not k.SetInformationJobObject(self.handle, EXTENDED_INFORMATION,
                                             c.byref(info), c.sizeof(info)):
                raise c.WinError(c.get_last_error())
            if not k.AssignProcessToJobObject(self.handle, process.sentinel):
                raise c.WinError(c.get_last_error())
            if not self.verified():
                raise RuntimeError("Missing worker job limits")
        except BaseException:
            self.close()
            raise

    def verified(self):
        if not self.handle:
            return False
        info, member = Extended(), w.BOOL()
        if not self.kernel.QueryInformationJobObject(self.handle, EXTENDED_INFORMATION,
                                                     c.byref(info), c.sizeof(info), None):
            raise c.WinError(c.get_last_error())
        if not self.kernel.IsProcessInJob(self.process.sentinel, self.handle, c.byref(member)):
            raise c.WinError(c.get_last_error())
        required = ACTIVE_PROCESS | PROCESS_MEMORY | KILL_ON_CLOSE
        return bool(member.value and info.limits.flags & required == required
                    and info.limits.active_processes == 1 and info.process_memory == MEMORY_BYTES)

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None
