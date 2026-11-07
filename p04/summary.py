"""Bounded display projection of existing, SHA-bound FORGE reports. No analysis."""
import copy
import math
from pathlib import Path
import re

from adapter import digest, read_file, require, strict_json

SCHEMA = 'mesh-scout-forge-summary/v1'
COUNTS = {'vertices': 100000000, 'triangles': 2000000, 'texture_count': 150}
METRICS = {'world_corner_error_cm': (0, 1e9), 'max_uv_error': (0, 1e9), 'min_normal_dot': (-1.0002, 1.0002)}
UV = {'VERIFIED_CORNERS', 'ABSENT_IN_SOURCE_AND_MAYA'}


def validate_summary(value):
    require(isinstance(value, dict) and set(value) <= {'schema', 'source', 'comparison', 'issues'}
            and {'schema', 'source', 'comparison'} <= set(value) and value['schema'] == SCHEMA, 'HOLD_REPORT_SUMMARY')
    source, comparison = value['source'], value['comparison']
    require(isinstance(source, dict) and set(source) <= set(COUNTS)
            and isinstance(comparison, dict) and set(comparison) <= set(METRICS) | {'uv'}, 'HOLD_REPORT_SUMMARY')
    for key, count in source.items():
        require(type(count) is int and 0 <= count <= COUNTS[key], 'HOLD_REPORT_SUMMARY')
    for key, number in comparison.items():
        if key == 'uv':
            require(isinstance(number, str) and number in UV, 'HOLD_REPORT_SUMMARY')
        else:
            require(type(number) in (int, float) and math.isfinite(number)
                    and METRICS[key][0] <= number <= METRICS[key][1], 'HOLD_REPORT_SUMMARY')
    if 'issues' in value:
        issues = value['issues']
        require(isinstance(issues, dict) and set(issues) == {'count', 'codes', 'codes_complete'}, 'HOLD_REPORT_SUMMARY')
        require(type(issues['count']) is int and 0 <= issues['count'] <= 100000
                and isinstance(issues['codes'], list) and len(issues['codes']) <= 32
                and all(isinstance(code, str) and re.fullmatch('[A-Z][A-Z0-9_]{0,63}', code) for code in issues['codes'])
                and len(set(issues['codes'])) == len(issues['codes']) and len(issues['codes']) <= issues['count']
                and type(issues['codes_complete']) is bool, 'HOLD_REPORT_SUMMARY')
    return copy.deepcopy(value)


def from_reports(proof):
    """Read actual pinned bytes, never a report reserialization or browser fields."""
    diagnostic_raw = read_file(Path(proof['diagnostic']), 4 * 1024 * 1024)
    inspection_raw = read_file(Path(proof['inspection']), 4 * 1024 * 1024)
    require(digest(diagnostic_raw) == proof['diagnostic_sha256']
            and digest(inspection_raw) == proof['inspection_sha256'], 'HOLD_REPORT_BYTES')
    diagnostic, inspection = strict_json(diagnostic_raw), strict_json(inspection_raw)
    require(diagnostic.get('schema') == 'forge-project-diagnostic/1'
            and diagnostic.get('status') == 'DIAGNOSTIC_VERIFIED'
            and diagnostic.get('source_sha256') == inspection.get('inputs', {}).get('project_source') == proof['source_sha256']
            and diagnostic.get('report_sha256') == proof['inspection_sha256']
            and diagnostic.get('manifest_sha256') == proof['manifest_sha256']
            and inspection.get('status') == 'INSPECTION_ONLY' and inspection.get('actions') == []
            and diagnostic.get('actions') == [], 'HOLD_REPORT_BINDING')
    source, comparison = diagnostic.get('source', {}), diagnostic.get('comparison', {})
    require(isinstance(source, dict) and isinstance(comparison, dict), 'HOLD_REPORT_SUMMARY')
    value = dict(schema=SCHEMA, source={key: source[key] for key in COUNTS if key in source},
                 comparison={key: comparison[key] for key in [*METRICS, 'uv'] if key in comparison})
    # An absent scan is unknown. An actual empty issues array is a measured zero.
    issues = inspection.get('issues_before')
    if issues is None:
        scan = inspection.get('model_scan')
        issues = scan.get('issues') if isinstance(scan, dict) else None
    if issues is not None:
        require(isinstance(issues, list) and len(issues) <= 100000, 'HOLD_REPORT_SUMMARY')
        safe = [item['code'] for item in issues if isinstance(item, dict)
                and isinstance(item.get('code'), str) and re.fullmatch('[A-Z][A-Z0-9_]{0,63}', item['code'])]
        codes = sorted(set(safe))
        value['issues'] = dict(count=len(issues), codes=codes[:32],
                               codes_complete=len(safe) == len(issues) and len(codes) <= 32)
    return validate_summary(value)
