"""P04 source-only companion. SHA binds bytes; the live receiver grants authority.

Importing this module never starts a listener, process or Maya operation.
Only attach() in a separately authorized isolated host activates it.
"""
import copy
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import stat
import threading
import time
import types
from uuid import UUID

LIMIT = 32 * 1024 * 1024
WIRE = {'session_id', 'job_uuid', 'source_glb_sha256'}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf8')


def uuid(value):
    require(isinstance(value, str) and str(UUID(value)) == value, 'HOLD_IDENTITY')
    return value


def pin(value):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value), 'HOLD_IDENTITY')
    return value


def local(path):
    """Check every ancestor, including existing junctions above the configured root."""
    path = Path(path).absolute()
    require(not str(path).startswith(('\\\\', '//')) and '..' not in path.parts, 'HOLD_LOCAL_PATH')
    for part in [*reversed(path.parents), path]:
        info = part.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not (getattr(info, 'st_file_attributes', 0) & 0x400), 'HOLD_LOCAL_PATH')
    require(path.resolve() == path, 'HOLD_LOCAL_PATH')
    return path


def read_file(path, limit):
    path = local(path)
    before = path.stat()
    require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, 'HOLD_FILE_LIMIT')
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino), 'HOLD_CHANGED_FILE')
        if os.name == 'nt':
            import ctypes
            from ctypes import wintypes
            import msvcrt
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
            kernel.GetFinalPathNameByHandleW.restype = wintypes.DWORD
            value = ctypes.create_unicode_buffer(32768)
            count = kernel.GetFinalPathNameByHandleW(msvcrt.get_osfhandle(stream.fileno()), value, len(value), 0)
            require(0 < count < len(value), 'HOLD_LOCAL_PATH')
            actual = value.value
            require(actual.startswith('\\\\?\\') and not actual.startswith('\\\\?\\UNC\\')
                    and Path(actual[4:]) == path, 'HOLD_LOCAL_PATH')
        elif Path('/proc/self/fd').is_dir():
            require(Path(os.readlink('/proc/self/fd/' + str(stream.fileno()))) == path, 'HOLD_LOCAL_PATH')
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) <= limit and (opened.st_size, opened.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
            and local(path).stat().st_ino == after.st_ino, 'HOLD_CHANGED_FILE')
    return raw


def strict_json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            require(key not in out, 'HOLD_JSON')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('HOLD_JSON')))


def identity(request, *, receipt=False):
    require(isinstance(request, dict) and set(request) == WIRE | ({'receipt_sha256'} if receipt else set()), 'HOLD_WIRE')
    uuid(request['session_id']); uuid(request['job_uuid']); pin(request['source_glb_sha256'])
    if receipt:
        pin(request['receipt_sha256'])


def terminal(receipt):
    require(receipt.get('status') == 'done' and receipt.get('rollback', {}).get('status') == 'NOT_REQUIRED', 'HOLD_TERMINAL')
    if receipt.get('maya_mode') == 'raw_preserve':
        require(receipt.get('raw_status') == 'RAW_IMPORTED_WITH_WARNINGS' and receipt.get('raw_delivered') is True
                and receipt.get('clean_maya') is not True, 'HOLD_TERMINAL')
        return 'raw_preserve', 'RAW_IMPORTED_WITH_WARNINGS'
    require(receipt.get('clean_maya') is True and receipt.get('clean_status') == 'CLEAN_PASS'
            and receipt.get('clean_delivered') is True and not receipt.get('raw_status'), 'HOLD_TERMINAL')
    return 'clean', 'CLEAN_PASS'


class Ledger:
    """Volatile, bounded ledger populated only by the live receiver terminal callback.

    Disk discovery/adoption is deliberately absent. Restart, absent callback, ambiguous
    session, expiry, mutated receipt, queued/unknown delivery all HOLD.
    """
    def __init__(self, receiver, *, now=time.monotonic, ttl=1200):
        self.receiver = receiver
        self.root = local(receiver.import_root)
        self.now, self.ttl = now, ttl
        self.rows, self.sessions, self.revoked = {}, {}, set()
        self.lock = threading.RLock()

    def _snapshot(self, jid):
        uuid(jid)
        with self.receiver.lock:
            record = copy.deepcopy(self.receiver.jobs.get(jid))
        require(isinstance(record, dict), 'HOLD_NO_RECEIVER_JOB')
        mode, status = terminal(record)
        raw = read_file(self.root / jid / 'receipt.json', 1024 * 1024)
        receipt = strict_json(raw)
        require(receipt == record and receipt.get('job_id') == jid, 'HOLD_RECEIVER_RECEIPT')
        # Reuse P03's bounded metadata validator; declarative names/counts are not auth.
        from mesh_scout_receiver import review_provenance
        selected = review_provenance(receipt.get('review_provenance'))
        source_sha = pin(receipt.get('payload_sha256'))
        job = self.root / jid
        require(receipt.get('originals_dir') == str(job) and receipt.get('model_path') == str(job / 'payload.glb'), 'HOLD_ORIGINAL_ROOT')
        source = read_file(job / 'payload.glb', LIMIT)
        require(digest(source) == source_sha and receipt.get('files') == [dict(path='payload.glb', size=len(source), sha256=source_sha)], 'HOLD_ORIGINAL_SHA')
        return dict(session_id=selected['session_id'], job_uuid=jid, source_glb_sha256=source_sha,
                    receipt_sha256=digest(raw), selected=selected, maya_mode=mode, import_status=status,
                    topology_acceptance='NOT_VERIFIED', import_result=receipt.get('result', 'NOT_VERIFIED'))

    def observe_terminal(self, jid):
        """Called after the receiver actually wrote receipt.json, never from HTTP input."""
        with self.lock:
            require(len(self.rows) < 200 or jid in self.rows, 'HOLD_LEDGER_LIMIT')
            binding = self._snapshot(jid)
            session = binding['session_id']
            old = self.sessions.get(session)
            if old is not None and old != jid:
                self.revoked.add(session)
                raise ValueError('HOLD_DUPLICATE_SESSION')
            if jid in self.rows:
                require(self.rows[jid]['binding'] == binding, 'HOLD_CHANGED_RECEIPT')
                return  # Repeated callback cannot extend the original lifetime.
            self.sessions[session] = jid
            self.rows[jid] = dict(binding=binding, expires=self.now() + self.ttl)

    def resolve(self, request, *, receipt=False):
        identity(request, receipt=receipt)
        with self.lock:
            row = self.rows.get(request['job_uuid'])
            require(row is not None, 'HOLD_NO_LOCAL_LEDGER')
            require(row['expires'] > self.now(), 'HOLD_EXPIRED_RECEIPT')
            binding = row['binding']
            require(binding['session_id'] not in self.revoked and self.sessions.get(binding['session_id']) == binding['job_uuid'], 'HOLD_DUPLICATE_SESSION')
            require(all(hmac.compare_digest(request[k], binding[k]) for k in request), 'HOLD_IDENTITY')
            require(self._snapshot(binding['job_uuid']) == binding, 'HOLD_CHANGED_RECEIPT')
            return copy.deepcopy(binding)


class Companion:
    def __init__(self, ledger, runner):
        self.ledger, self.runner = ledger, runner
        self.lock = threading.RLock()
        self.results, self.active = {}, None
        self.interrupted = False

    def handle(self, operation, request):
        require(operation in ('status', 'inspect', 'cancel'), 'HOLD_OPERATION')
        identity(request, receipt=operation != 'status')
        # Expiry/tampering must stop a new inspect or final PASS, never revoke the
        # exact active operation's cancellation capability.
        with self.lock:
            if operation in ('status', 'cancel') and self.active is not None:
                active = self.active['binding']
                if all(hmac.compare_digest(request[k], active[k]) for k in request):
                    if operation == 'cancel':
                        self.active['cancel'].set()
                        return dict(status='HOLD', reason='HOLD_CANCEL_PENDING', **active)
                    return copy.deepcopy(self.results[active['job_uuid']])
        binding = self.ledger.resolve(request, receipt=operation != 'status')
        jid = binding['job_uuid']
        with self.lock:
            if operation == 'cancel':
                require(self.active is not None and self.active['job_uuid'] == jid, 'HOLD_NOT_RUNNING')
                self.active['cancel'].set()
                return dict(status='HOLD', reason='HOLD_CANCEL_PENDING', **binding)
            if operation == 'inspect':
                require(not self.interrupted, 'HOLD_TREE_UNCONFIRMED')
                require(self.active is None, 'HOLD_BUSY')
                require(jid not in self.results, 'HOLD_ALREADY_ATTEMPTED')
                event = threading.Event()
                self.active = dict(job_uuid=jid, binding=binding, cancel=event)
                self.results[jid] = dict(status='RUNNING', **binding)
                threading.Thread(target=self._run, args=(binding, event), daemon=True).start()
            return copy.deepcopy(self.results.get(jid, dict(status='READY', **binding)))

    def _run(self, binding, cancel):
        result = dict(status='HOLD', reason='HOLD_FORGE_UNCONFIRMED', **binding)
        try:
            proof = self.runner(binding, cancel)
            # Revalidate original/receipt after native work, even on a claimed PASS.
            self.ledger.resolve({k: binding[k] for k in WIRE | {'receipt_sha256'}}, receipt=True)
            require(not cancel.is_set(), 'HOLD_CANCELLED')
            require(proof.get('status') == 'DIAGNOSTIC_VERIFIED' and proof.get('source_sha256') == binding['source_glb_sha256']
                    and proof.get('asset_acceptance') == 'NOT_VERIFIED' and proof.get('eligible_repairs') == [], 'HOLD_DIAGNOSTIC_PROOF')
            for key in ('inspection_sha256', 'diagnostic_sha256', 'manifest_sha256'):
                pin(proof.get(key))
            require(type(proof.get('images')) is int and proof['images'] in (30, 31), 'HOLD_DIAGNOSTIC_PROOF')
            require(isinstance(proof.get('job_id'), str) and re.fullmatch('[0-9a-f]{32}', proof['job_id']), 'HOLD_DIAGNOSTIC_PROOF')
            from summary import validate_summary
            summary = validate_summary(proof.get('summary'))
            # No local filenames, repair approvals or arbitrary report strings in browser output.
            result.update(status='PASS', diagnostic_status='DIAGNOSTIC_VERIFIED', scope='READ_ONLY_DIAGNOSTIC_ONLY',
                          asset_acceptance='NOT_VERIFIED', artistic_acceptance='NOT_VERIFIED',
                          forge_job_id=proof['job_id'], images=proof['images'],
                          summary=summary,
                          unavailable_domains=[key for key in proof.get('unavailable', {}) if re.fullmatch('[a-z_]{1,64}', key)],
                          **{key: proof[key] for key in ('inspection_sha256', 'diagnostic_sha256', 'manifest_sha256')})
            result.pop('reason', None)
        except Exception as exc:
            code = str(exc)
            result['reason'] = code if re.fullmatch('HOLD_[A-Z0-9_]{1,96}', code) else 'HOLD_FORGE_UNCONFIRMED'
            if code == 'HOLD_TREE_UNCONFIRMED':
                self.interrupted = True
        finally:
            with self.lock:
                self.results[binding['job_uuid']] = result
                self.active = None


def attach(receiver, runner, *, port=17557):
    """Explicit isolated-host activation. Does not start/alter Maya or adopt old receipts.

    Reuses the receiver's existing exact origin+bearer. No pairing/ACL mutation.
    Call before any QA imports; close returned service before stopping receiver.
    """
    from server import Service
    require(not hasattr(receiver, '_p04_companion'), 'HOLD_ALREADY_ATTACHED')
    ledger = Ledger(receiver)
    companion = Companion(ledger, runner)
    service = Service(receiver.origin, receiver.token, companion, port=port)
    original = receiver.write_receipt

    def write_receipt(_self, jid):
        original(jid)
        try:
            ledger.observe_terminal(jid)
        except Exception:
            pass  # Invalid/missing terminal can never enable P04 or break P03 import.

    receiver.write_receipt = types.MethodType(write_receipt, receiver)
    receiver._p04_companion = service
    def restore():
        # Detach only this observer. A later local owner may have replaced the
        # callback or marker; closing our service must not overwrite that work.
        current = receiver.write_receipt
        if getattr(current, '__func__', None) is write_receipt and getattr(current, '__self__', None) is receiver:
            receiver.write_receipt = original
        if getattr(receiver, '_p04_companion', None) is service:
            del receiver._p04_companion
    service.restore = restore
    return service
