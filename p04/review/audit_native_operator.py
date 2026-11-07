"""Read disposable native operator evidence; never launch/control Maya."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
P04 = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(attempt):
    report = attempt/'gui-result.json'
    result = json.loads(report.read_bytes())
    work = Path((attempt/'private-root.txt').read_text())
    cfg_path = work/'operator.json'
    cfg_raw = cfg_path.read_bytes()
    cfg = json.loads(cfg_raw)
    assert result['status'] == 'PASS' and result['isolated'] is True
    assert result['primary_modified'] is False
    assert result['actual_generated_entry'] and result['actual_generated_shelf']
    assert result['shelf_loaded_via_mel'] and not result['ordinary_entry_imported']
    assert set(result['shelf_button_labels']) == {'FORGE', 'Disconnect'}
    assert result['forge_shelf_clicks'] == result['disconnect_shelf_clicks'] == 2
    assert result['shelf_buttons_visible'] and result['fixed_ports'] == [17556, 17557]
    assert result['actual_maya_api'] == 20260300 and result['actual_p03_image16_cohort']
    for key in ('new_terminal_ready', 'no_auto_inspect', 'disconnect_restored_writer',
                'reattach_dropped_ledger', 'old_callback_not_adopted'):
        assert result[key] is True
    assert len(cfg['runtime_code']) == 14 and cfg['runtime_code'] == result['runtime_code']
    assert all(sha(Path(cfg['runtime_root'])/name) == pin == sha(P04/name)
               for name, pin in result['runtime_code'].items())
    source = list((work/'originals').rglob('payload.glb'))
    receipts = list((work/'originals').rglob('receipt.json'))
    assert len(source) == len(receipts) == 1
    assert sha(source[0]) == result['source_sha256']
    assert sha(receipts[0]) == result['receipt_sha256']
    receipt = json.loads(receipts[0].read_bytes())
    assert receipt['status'] == 'done'
    entry = Path(cfg['scripts_root'])/'mesh_scout_forge_p04.py'
    shelf = work/'profile/2026/scripts/shelf_MeshScout_FORGE.mel'
    assert sha(entry) == result['entry_sha256'] and sha(shelf) == result['shelf_sha256']
    sys.path.insert(0, str(P04))
    from operator_host.prepare import render
    generated = render(cfg_path, sha(cfg_path), Path(cfg['runtime_root']), cfg['runtime_code'], config_bytes=cfg_raw)
    assert generated[entry.name] == entry.read_bytes()
    assert generated[shelf.name] == shelf.read_bytes()
    from PIL import Image
    pngs = list(attempt.glob('*.png'))
    assert {'operator-shelf.png', 'operator-ready.png'} <= {p.name for p in pngs}
    for png in pngs:
        with Image.open(png) as image:
            image.load()
            assert image.width > 0 and image.height > 0
    return dict(
        schema='p04-independent-operator-native-shelf-audit/v1',
        attempt=attempt.name, status='PASS', report_sha256=sha(report),
        current_runtime14_match=True, actual_runtime14_bytes_match=True,
        generated_entry_and_shelf_reproduced_exactly=True,
        actual_shelf_loader=True, ordinary_entry_import=False,
        forge_shelf_clicks=2, disconnect_shelf_clicks=2,
        visible_shelf_reported=True,
        shelf_style=result.get('shelf_style'),
        source_sha256=result['source_sha256'], receipt_sha256=result['receipt_sha256'],
        preserved_source_receipt_bytes_match=True,
        png_sha256={p.name: sha(p) for p in pngs},
        reviewer_launched_native=False, primary_modified=False,
        actual_guarded_inspect='NOT_RUN',
        scene_preservation='HARNESS_ASSERTION_NOT_INDEPENDENT_LIVE_OBSERVATION',
    )


if __name__ == '__main__':
    result = audit(Path(sys.argv[1]).resolve())
    text = json.dumps(result, indent=2)+'\n'
    Path(sys.argv[2]).write_text(text, encoding='utf8')
    print(text)
