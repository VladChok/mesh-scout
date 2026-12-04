"""Run pinned FORGE geometry QA on one completed Mesh Scout Maya job."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess


FORGE_COMMIT = '60e134fba443c7ed08cc28ef03afd10bab408b97'
FORGE_TOOL = 'tools/harness/roblox_character.py'
SCHEMA = 'forge.roblox-character-preflight/1'
STAGES = {'import': 'source.mb', 'repair': 'Repair.mb', 'quads': 'Smart Quads.mb'}


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def pin_harness(root):
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()

    if git('rev-parse', 'HEAD') != FORGE_COMMIT or git(
            'status', '--porcelain', '--untracked-files=all', '--', 'tools/harness', 'scripts/VIIDPainter'):
        raise ValueError('FORGE_CHECKOUT_PIN_MISMATCH')
    return root / FORGE_TOOL


def run_harness(mayapy, tool, scene, out, stage):
    paths = {suffix: out / f'{stage}.{suffix}' for suffix in ('json', 'html')}
    exits = {}
    for suffix, path in paths.items():
        result = subprocess.run([str(mayapy), '-I', '-B', str(tool), str(scene),
                                 '--profile', 'geometry', '--report', str(path)],
                                capture_output=True, timeout=120)
        (out / f'{stage}.{suffix}.log').write_bytes(result.stdout + result.stderr)
        if result.returncode not in (0, 1) or not path.is_file():
            raise ValueError(f'FORGE_EXECUTION_ERROR: {stage}.{suffix} ({result.returncode})')
        exits[suffix] = result.returncode
    report = read(paths['json'])
    status = report.get('status')
    if (report.get('schema'), report.get('profile'), report.get('scene')) != (
            SCHEMA, 'geometry', scene.name) or status not in ('PASS', 'WARN', 'FAIL') or any(
            code != int(status == 'FAIL') for code in exits.values()):
        raise ValueError(f'FORGE_REPORT_MISMATCH: {stage}')
    return report


def index_rows(report):
    rows = {row['path']: row for row in report['meshes']}
    if len(rows) != report['mesh_instances'] or sum(row['triangles'] for row in rows.values()) != report['triangles']:
        raise ValueError('FORGE_MESH_INVENTORY_MISMATCH')
    return rows


def issue_counts(row):
    return {issue['code']: issue['count'] for issue in row['issues']}


def materials(row):
    return {(item['group'], tuple(item['shaders'])) for item in row['materials']}


def metrics(row):
    fields = ('path', 'part', 'vertices', 'faces', 'triangles', 'face_sizes', 'border_edges',
              'active_uv', 'uv_sets', 'materials', 'local_matrix', 'world_axis_lengths', 'world_determinant')
    return {key: row[key] for key in fields} | {'issues': issue_counts(row)}


def compare(before, after, source, stage):
    old, new = issue_counts(before), issue_counts(after)
    introduced = {key: count - old.get(key, 0) for key, count in new.items() if count > old.get(key, 0)}
    remaining = {key: min(old[key], new[key]) for key in old.keys() & new.keys()}
    changes = []
    for key in ('triangles', 'active_uv'):
        if before[key] != after[key]:
            changes.append(key)
    for key in ('local_matrix', 'world_axis_lengths'):
        if len(before[key]) != len(after[key]) or any(
                not math.isclose(x, y, rel_tol=1e-12, abs_tol=1e-12) for x, y in zip(before[key], after[key])):
            changes.append(key)
    if not math.isclose(before['world_determinant'], after['world_determinant'], rel_tol=1e-12, abs_tol=1e-12):
        changes.append('world_determinant')
    if (before['uv_sets'].keys() != after['uv_sets'].keys() or any(
            after['uv_sets'][name]['coordinates'] != row['coordinates'] or any(
                after['uv_sets'][name][key] > row[key] for key in ('unmapped_faces', 'nonfinite'))
            for name, row in before['uv_sets'].items())):
        changes.append('uv_sets')
    if materials(before) != materials(after):
        changes.append('materials')
    if after['vertices'] > before['vertices'] or (stage == 'quads' and after['vertices'] != before['vertices']):
        changes.append('vertices')
    if after['border_edges'] > before['border_edges'] or (stage == 'quads' and (
            after['border_edges'] != before['border_edges'])):
        changes.append('border_edges')
    return {'source_part': source, 'stage': stage, 'before': metrics(before), 'after': metrics(after),
            'existing_issues': remaining, 'introduced_issues': introduced, 'unexpected_changes': changes}


def pair_reports(reports, quad_map):
    before = index_rows(reports['import'])
    repair = index_rows(reports['repair'])
    quads = index_rows(reports['quads'])
    delivered = set(quad_map.values())
    if (not before or set(before) != set(repair) or set(quad_map) != set(repair) or len(delivered) != len(repair)
            or delivered & repair.keys() or quads.keys() != repair.keys() | delivered):
        raise ValueError('PART_CORRESPONDENCE_HOLD')
    if any(metrics(repair[path]) != metrics(quads[path]) for path in repair):
        raise ValueError('RETAINED_SOURCE_CHANGED_IN_QUADS_SCENE')
    return [row for path in sorted(before) for row in (
        compare(before[path], repair[path], path, 'repair'),
        compare(repair[path], quads[quad_map[path]], path, 'quads'))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--forge', required=True, type=Path, help='Clean FORGE checkout at the pinned commit')
    parser.add_argument('--mayapy', required=True, type=Path)
    parser.add_argument('--source-glb', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    parser.add_argument('--job-dir', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path, help='New directory for JSON, HTML, logs and comparison')
    parser.add_argument('--quad-map', type=Path, help='Explicit source to V1 output shape map for legacy jobs')
    args = parser.parse_args()

    tool = pin_harness(args.forge.resolve())
    before_glb = sha(args.source_glb)
    job = args.job_dir.resolve()
    request, worker, receipt = (read(path) for path in (
        job / 'request.json', job / 'report.json', args.receipt))
    if (worker['status'] != 'PASS' or worker['quads']['status'] != 'PASS' or receipt['status'] != 'done'
            or request['job'] != worker['job'] or receipt['job_id'] != worker['job']
            or receipt['payload_sha256'] != before_glb):
        raise ValueError('MESH_SCOUT_JOB_OR_SOURCE_HOLD')
    quad_map = read(args.quad_map) if args.quad_map else worker['quads']['parts']
    expected = worker['scene_sha256'] | {'source.mb': request['source_sha256']}
    args.out.mkdir()
    out = args.out.resolve()
    reports = {}
    scene_pins = {}
    for stage, name in STAGES.items():
        path = job / name
        if sha(path) != expected[name]:
            raise ValueError(f'MESH_SCOUT_SCENE_PIN_MISMATCH: {stage}')
        reports[stage] = run_harness(args.mayapy.resolve(), tool, path, out, stage)
        scene_pins[stage] = {'file': name, 'sha256': expected[name], 'forge_status': reports[stage]['status']}
    if sha(args.source_glb) != before_glb or any(sha(job / name) != expected[name] for name in STAGES.values()):
        raise ValueError('SOURCE_CHANGED_DURING_QA')
    if {report['maya_api'] for report in reports.values()} != {20260300}:
        raise ValueError('MAYA_2026_3_REQUIRED')

    rows = pair_reports(reports, quad_map)
    regression = any(row['introduced_issues'] or row['unexpected_changes'] for row in rows)
    warning = worker['held_parts'] or worker.get('partial_parts') or any(row['existing_issues'] for row in rows) or any(
        report['issues'] for report in reports.values()) or receipt.get('raw_status') == 'RAW_IMPORTED_WITH_WARNINGS'
    status = 'HOLD' if regression else 'WARN' if warning else 'PASS'
    result = {'status': status, 'source_glb_sha256': before_glb, 'job': worker['job'],
              'receipt_sha256': sha(args.receipt), 'mesh_scout_report_sha256': sha(job / 'report.json'),
              'forge_commit': FORGE_COMMIT, 'harness_sha256': sha(tool), 'maya_api': 20260300,
              'clean_status': receipt.get('clean_status'), 'raw_status': receipt.get('raw_status'),
              'mesh_scout_held_parts': worker['held_parts'], 'mesh_scout_partial_parts': worker.get('partial_parts', 0),
              'scenes': scene_pins, 'parts': rows}
    (out / 'comparison.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'{status} | {len(quad_map)} delivered parts | {out}')
    return int(status == 'HOLD')


if __name__ == '__main__':
    raise SystemExit(main())
