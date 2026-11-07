"""Trusted local configuration; the browser cannot select any of these paths."""
import os
from pathlib import Path
from uuid import uuid4

from adapter import canonical, digest, local, pin, read_file, require, strict_json
from pins import verify_release
from process_tree import execute


class PinnedForge:
    def __init__(self, *, release_root, import_root, config, config_sha256, python, python_sha256, qa_output, timeout=1020):
        self.release = local(release_root)
        self.import_root, self.config = local(import_root), local(config)
        self.config_pin, self.python_pin = pin(config_sha256), pin(python_sha256)
        self.python, self.qa_output = local(python), local(qa_output)
        require(1 <= timeout <= 1020, 'HOLD_TIMEOUT_CONFIG')
        self.timeout = timeout
        require(self.qa_output.is_dir() and not self.qa_output.is_relative_to(self.import_root)
                and not self.import_root.is_relative_to(self.qa_output)
                and not self.qa_output.is_relative_to(self.release), 'HOLD_QA_ROOT')

    def __call__(self, binding, cancel):
        verify_release(self.release)
        require(digest(read_file(self.python, 256 * 1024 * 1024)) == self.python_pin, 'HOLD_PYTHON_PIN')
        raw_config = read_file(self.config, 128 * 1024)
        require(digest(raw_config) == self.config_pin, 'HOLD_HOST_CONFIG_PIN')
        cfg = strict_json(raw_config)
        require(local(cfg['mesh_scout']) == self.release / 'mesh-scout', 'HOLD_RC_SCOUT')
        jobs = local(cfg['jobs'])
        require(jobs.is_relative_to(self.qa_output) and jobs != self.qa_output, 'HOLD_QA_JOBS')
        run = self.qa_output / ('p04-' + uuid4().hex)
        run.mkdir()
        source_receipt = read_file(self.import_root / binding['job_uuid'] / 'receipt.json', 1024 * 1024)
        require(digest(source_receipt) == binding['receipt_sha256'], 'HOLD_CHANGED_RECEIPT')
        (run / 'Receiver.json').write_bytes(source_receipt)
        request = dict(release=str(self.release), imports_root=str(self.import_root), binding=binding,
                       config=str(self.config), config_sha256=self.config_pin, run=str(run))
        request_path = run / 'request.json'
        request_path.write_bytes(canonical(request))
        # Ignore ambient Python/Maya hooks; FORGE's native Host owns all disposable DCC profiles.
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('PYTHON', 'MAYA', 'MTOA', 'ARNOLD', 'OCIO', 'QT_', 'MESHSCOUT', 'BLENDER'))}
        env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
        argv = [str(self.python), '-I', '-B', str(Path(__file__).with_name('worker.py')),
                str(request_path), digest(request_path.read_bytes())]
        code, raw = execute(argv, cwd=run, env=env, cancel=cancel, timeout=self.timeout)
        result = strict_json(raw)
        require(code == 0 and result.get('status') == 'DIAGNOSTIC_VERIFIED', result.get('reason', 'HOLD_FORGE_DIAGNOSTIC'))
        return result
