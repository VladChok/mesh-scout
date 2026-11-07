"""Build an unpacked source QA overlay in a NEW directory. Never installs it."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

try:
    from .qa.preview_compat import rebuild as rebuild_preview_compat, IMAGE16_COHORT_SHA, LEGACY_COHORT_SHA
except ImportError:
    from qa.preview_compat import rebuild as rebuild_preview_compat, IMAGE16_COHORT_SHA, LEGACY_COHORT_SHA

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent / 'p09' / 'payload' / 'extension'
BASE_COMMIT = '05b11c68058aa7dd78a948417041cc1b5f502fda'


def inventory(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def build(destination, *, source_root=None, source_inventory=None, source_label=None):
    # A working installation can contain accepted P03 updates beyond BASE.
    # Use its explicit pinned snapshot, preserve every neighbor byte-for-byte,
    # and do not mislabel that observed snapshot as the older Git commit.
    external = source_root is not None
    if external:
        if not isinstance(source_inventory, dict) or not isinstance(source_label, str) or not source_label:
            raise ValueError('HOLD_SOURCE_SNAPSHOT')
        base = Path(source_root).absolute()
    else:
        if source_inventory is not None or source_label is not None:
            raise ValueError('HOLD_SOURCE_SNAPSHOT')
        base = BASE
    destination = Path(destination).absolute()
    if destination.exists() or destination == base or destination.is_relative_to(base) or base.is_relative_to(destination):
        raise ValueError('HOLD_OUTPUT_DIRECTORY')
    before = inventory(base)
    if external and before != source_inventory:
        raise ValueError('HOLD_SOURCE_SNAPSHOT')
    if any(p.is_symlink() or (getattr(p.lstat(),'st_file_attributes',0)&0x400) for p in [base,*base.rglob('*')]):
        raise ValueError('HOLD_SOURCE_REPARSE')
    if any((base/name).exists() for name in ('forge-controller.js','forge-background.js','forge-ui.js','P04_Overlay.json')):
        raise ValueError('HOLD_OVERLAY_ALREADY_PRESENT')
    shutil.copytree(base, destination)
    for source in (ROOT / 'extension').glob('*.js'):
        shutil.copyfile(source, destination / source.name)
    # New capture only: retain inert provenance where RC02 already supports it.
    # No geometry/BIN changes and no rewrite of any staged or imported GLB.
    vendor = destination / 'vendor/webglripper/webglripper.js'
    content = vendor.read_text(encoding='utf8')
    old_asset = "asset: { version: '2.0', generator: `WebGL Ripper ${engineVersion}`, extras },"
    old_scene = "scenes: [{ name: 'WebGL Ripper', nodes: [] }],"
    if content.count(old_asset) != 1 or content.count(old_scene) != 1:
        raise ValueError('HOLD_PRODUCER_LAYOUT')
    content = content.replace(old_asset, "asset: { version: '2.0', generator: `WebGL Ripper ${engineVersion}` },")
    content = content.replace(old_scene, "scenes: [{ name: 'WebGL Ripper', nodes: [], extras }],")
    vendor.write_text(content, encoding='utf8', newline='\n')
    background = destination / 'background.js'
    text = background.read_text(encoding='utf8')
    anchor = "  if (sender.id!==chrome.runtime.id) return false;"
    if text.count(anchor) != 1:
        raise ValueError('HOLD_SOURCE_LAYOUT')
    text = text.replace(anchor, anchor + "\n  if(String(message?.type).startsWith('P04_FORGE_')){void P04Forge.handle(message,sender).then(sendResponse);return true;}")
    text += "\nimportScripts('forge-controller.js','forge-background.js');\n"
    background.write_text(text, encoding='utf8', newline='\n')
    html = destination / 'review.html'
    text = html.read_text(encoding='utf8')
    section = '''<section class="quick-flow" aria-labelledby="forge-heading"><h2 id="forge-heading">Проверка в FORGE</h2>
<p>После завершённого Clean или Raw можно отдельно проверить тот же исходный GLB.</p>
<button id="forge-inspect" class="secondary full" disabled>Проверить в FORGE</button>
<button id="forge-cancel" class="quiet" disabled>Отменить проверку FORGE</button>
<p id="forge-status" role="status" aria-live="polite">HOLD · Ожидание подтверждённого локального receipt</p>
<pre id="forge-report" style="font-size:13px;line-height:1.5;white-space:pre-wrap;overflow-wrap:anywhere" aria-label="Диагностический отчёт FORGE"></pre>
<details id="forge-details"><summary>Технические сведения и контрольные суммы</summary>
<pre id="forge-binding" style="font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere"></pre>
<pre id="forge-proof" style="font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere"></pre></details>
<p id="forge-scope">Только диагностика. Приёмка ассета и топологии: NOT_VERIFIED.</p></section>'''
    if text.count('<footer>') != 1 or text.count('</body>') != 1:
        raise ValueError('HOLD_SOURCE_LAYOUT')
    text = text.replace('<footer>', section + '<footer>').replace('</body>', '<script src="forge-ui.js"></script></body>')
    html.write_text(text, encoding='utf8', newline='\n')
    recovery_profile='LEGACY_QA_ONLY_NOT_OPERATOR_HISTORY_SUPPORT'
    recovery_proof=None
    cohort_path=base/'recovery-machine-cohort.json'
    if cohort_path.is_file():
        original_cohort=json.loads(cohort_path.read_bytes())
        if len(original_cohort.get('extensionFiles',{}))==13:
            if hashlib.sha256(cohort_path.read_bytes()).hexdigest()!=IMAGE16_COHORT_SHA:
                raise ValueError('HOLD_PREVIEW_UNKNOWN_COHORT')
            recovery_proof=rebuild_preview_compat(destination)
            recovery_profile='IMAGE16_CLOSED13_P04'
        elif len(original_cohort.get('extensionFiles',{}))!=9 or hashlib.sha256(cohort_path.read_bytes()).hexdigest()!=LEGACY_COHORT_SHA:
            raise ValueError('HOLD_PREVIEW_UNKNOWN_COHORT')
    if inventory(base) != before:
        raise ValueError('HOLD_BASE_CHANGED')
    record = dict(schema='mesh-scout-p04-overlay/v1', base_commit=None if external else BASE_COMMIT, source_only=True,
                  producer_metadata_profile='p04-scene-provenance/v1',
                  original_files=before, overlay_files=inventory(destination),
                  original_product_changes=[], production_install='NOT_AUTHORIZED')
    record['recovery_compatibility']=recovery_profile
    record['historySupport']='VERIFIED_IMAGE16_COMPLETED_HISTORY' if recovery_proof else 'ISOLATED_EMPTY_HISTORY_ONLY'
    if recovery_proof is not None:record['recovery_proof']=recovery_proof
    if external:
        record['observed_source_profile'] = source_label
    (destination / 'P04_Overlay.json').write_text(json.dumps(record, indent=2), encoding='utf8')
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('new_directory', type=Path)
    build(parser.parse_args().new_directory)
