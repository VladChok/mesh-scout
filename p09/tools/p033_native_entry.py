"""Build one local, owner-selected MEL entry. Never execute Maya or install files.

Use Maya Script Editor > File > Source Script; not File > Open Scene.
Generated wrappers are owner-private because they bind local paths and identity.
"""
import hashlib
import json
from pathlib import Path


def render_entry(probe, config, probe_sha, config_sha, pid, created):
    probe, config = Path(probe), Path(config)
    if not probe.is_absolute() or not config.is_absolute():
        raise ValueError('ABSOLUTE_LOCAL_PATH_REQUIRED')
    if config != probe.parent / 'private/primary-pair/config.private.json':
        raise ValueError('CONFIG_LOCATION_REQUIRED')
    if any(len(v) != 64 or any(c not in '0123456789abcdef' for c in v) for v in (probe_sha, config_sha)):
        raise ValueError('SHA_REQUIRED')
    if type(pid) is not int or pid <= 0 or not isinstance(created, str) or not created.isdecimal():
        raise ValueError('EXACT_PROCESS_IDENTITY_REQUIRED')
    # Only literal, reviewed local bindings. No external arguments or remote data.
    body = f'''from pathlib import Path
import ctypes, hashlib, os, runpy, threading
assert os.name == 'nt', 'P033_WINDOWS_REQUIRED'
assert os.getpid() == {pid!r}, 'P033_WRONG_PROCESS_HOLD'
assert threading.current_thread() is threading.main_thread(), 'P033_MAIN_THREAD_HOLD'
class FT(ctypes.Structure):
    _fields_ = [('low', ctypes.c_uint32), ('high', ctypes.c_uint32)]
k = ctypes.WinDLL('kernel32', use_last_error=True)
k.GetCurrentProcess.restype = ctypes.c_void_p
k.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(FT)] * 4
v = [FT() for _ in range(4)]
assert k.GetProcessTimes(k.GetCurrentProcess(), *[ctypes.byref(x) for x in v]), 'P033_PROCESS_TIME_HOLD'
assert str((v[0].high << 32) | v[0].low) == {created!r}, 'P033_PROCESS_CREATION_HOLD'
probe = Path({str(probe)!r})
config = Path({str(config)!r})
assert hashlib.sha256(probe.read_bytes()).hexdigest() == {probe_sha!r}, 'P033_PROBE_SHA_HOLD'
assert hashlib.sha256(config.read_bytes()).hexdigest() == {config_sha!r}, 'P033_CONFIG_SHA_HOLD'
assert not (config.parent / 'attempt-started.private.json').exists(), 'P033_SINGLE_USE_HOLD'
runpy.run_path(str(probe))
'''
    # Explicit Maya-owned MEL -> Python entry, with an isolated Python namespace.
    # JSON quoting is used as a MEL string literal, never as shell escaping.
    command = 'exec(' + repr(body) + ', {})'
    return ('// Mesh Scout: one read-only timer pair; no import, archive or Send.\n'
            '// Select through Script Editor > File > Source Script exactly once.\n'
            'python(' + json.dumps(command, ensure_ascii=True) + ');\n').encode('utf8')


def write_entry(destination, **bindings):
    raw = render_entry(**bindings)
    destination = Path(destination)
    with destination.open('xb') as stream:
        stream.write(raw)
    return {'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
