"""Only the newly spawned QA child and its descendants enter a kill-on-close job.

The worker waits for GO on stdin until containment is established. No process
enumeration, taskkill, existing Maya attach or production PID is accepted.
"""
import os
import signal
import subprocess
import time

from adapter import require


class Tree:
    def __init__(self, child, *, memory_limit=4 * 1024**3, process_limit=8):
        require(type(memory_limit) is int and 128 * 1024**2 <= memory_limit <= 16 * 1024**3
                and type(process_limit) is int and 1 <= process_limit <= 32, 'HOLD_PROCESS_LIMITS')
        self.child, self.handle = child, None
        if os.name != 'nt':
            return
        import ctypes
        from ctypes import wintypes as w
        k = ctypes.WinDLL('kernel32', use_last_error=True)

        class Basic(ctypes.Structure):
            _fields_ = [('ProcessTime', ctypes.c_int64), ('JobTime', ctypes.c_int64), ('Flags', w.DWORD),
                        ('MinWorking', ctypes.c_size_t), ('MaxWorking', ctypes.c_size_t),
                        ('ActiveProcessLimit', w.DWORD), ('Affinity', ctypes.c_size_t),
                        ('Priority', w.DWORD), ('Scheduling', w.DWORD)]

        class Counters(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in ('ReadOps', 'WriteOps', 'OtherOps', 'ReadBytes', 'WriteBytes', 'OtherBytes')]

        class Extended(ctypes.Structure):
            _fields_ = [('Basic', Basic), ('IO', Counters), ('ProcessMemory', ctypes.c_size_t),
                        ('JobMemory', ctypes.c_size_t), ('PeakProcess', ctypes.c_size_t), ('PeakJob', ctypes.c_size_t)]

        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]; k.CreateJobObjectW.restype = w.HANDLE
        k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]; k.SetInformationJobObject.restype = w.BOOL
        k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]; k.AssignProcessToJobObject.restype = w.BOOL
        k.CloseHandle.argtypes = [w.HANDLE]; k.CloseHandle.restype = w.BOOL
        k.TerminateJobObject.argtypes = [w.HANDLE, w.UINT]; k.TerminateJobObject.restype = w.BOOL
        k.QueryInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.c_void_p]; k.QueryInformationJobObject.restype = w.BOOL
        self.kernel = k
        self.handle = k.CreateJobObjectW(None, None)
        require(bool(self.handle), 'HOLD_PROCESS_CONTAINMENT')
        limits = Extended()
        limits.Basic.Flags = 0x2000 | 0x200 | 0x8  # KILL_ON_JOB_CLOSE | JOB_MEMORY | ACTIVE_PROCESS
        limits.Basic.ActiveProcessLimit = process_limit
        limits.JobMemory = memory_limit
        try:
            require(k.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits))
                    and k.AssignProcessToJobObject(self.handle, int(child._handle)), 'HOLD_PROCESS_CONTAINMENT')
        except BaseException:
            self.close()
            raise

    def close(self):
        if os.name == 'nt':
            if self.handle:
                import ctypes
                from ctypes import wintypes as w
                class Accounting(ctypes.Structure):
                    _fields_ = [('User', ctypes.c_int64), ('Kernel', ctypes.c_int64),
                                ('PeriodUser', ctypes.c_int64), ('PeriodKernel', ctypes.c_int64),
                                ('Faults', w.DWORD), ('Total', w.DWORD), ('Active', w.DWORD), ('Terminated', w.DWORD)]
                try:
                    require(self.kernel.TerminateJobObject(self.handle, 2), 'HOLD_TREE_UNCONFIRMED')
                    deadline = time.monotonic() + 5
                    while True:
                        info = Accounting()
                        require(self.kernel.QueryInformationJobObject(self.handle, 1, ctypes.byref(info), ctypes.sizeof(info), None), 'HOLD_TREE_UNCONFIRMED')
                        if not info.Active:
                            break
                        require(time.monotonic() < deadline, 'HOLD_TREE_UNCONFIRMED')
                        time.sleep(0.02)
                finally:
                    self.kernel.CloseHandle(self.handle)
                    self.handle = None
        else:
            try:
                os.killpg(self.child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def execute(argv, *, cwd, env, cancel, timeout=1020, memory_limit=4 * 1024**3, process_limit=8):
    require(not cancel.is_set(), 'HOLD_CANCELLED')
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    child = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, creationflags=flags, start_new_session=os.name != 'nt')
    tree = None
    try:
        tree = Tree(child, memory_limit=memory_limit, process_limit=process_limit)
        # Worker cannot import FORGE or spawn children until this exact token.
        child.stdin.write(b'P04_GO\n'); child.stdin.flush(); child.stdin.close(); child.stdin = None
        deadline = time.monotonic() + timeout
        while child.poll() is None:
            require(not cancel.wait(0.05), 'HOLD_CANCELLED')
            require(time.monotonic() < deadline, 'HOLD_TIMEOUT')
        raw = child.stdout.read(65537)
        require(len(raw) <= 65536, 'HOLD_WORKER_OUTPUT')
        return child.returncode, raw
    finally:
        try:
            if tree:
                tree.close()
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)
            if child.stdin:
                child.stdin.close()
            child.stdout.close()
