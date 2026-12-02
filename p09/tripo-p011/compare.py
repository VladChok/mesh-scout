"""Read and compare two owner-selected static GLBs without modifying them."""
import argparse
from collections import Counter, defaultdict
import hashlib
from itertools import permutations, product
import json
import math
from pathlib import Path
import struct
import sys


HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent / 'tripo-p01/dependencies'),
                str(HERE.parent / 'payload/maya')]
from mesh_scout_clean_topology import metrics
from p05.geometry_input import MAX_BYTES, read_parts
from p05.seal import decode


ANALYSIS_EXTENSIONS = {'FB_ngon_encoding', 'KHR_materials_volume'}


def glb_document(raw):
    if len(raw) < 28 or struct.unpack_from('<4sII', raw) != (b'glTF', 2, len(raw)):
        raise ValueError('Некорректный GLB')
    size, kind = struct.unpack_from('<I4s', raw, 12)
    if kind != b'JSON' or not 0 < size <= 1024 * 1024 or size % 4 or size + 28 > len(raw):
        raise ValueError('Некорректная секция JSON')
    binary = memoryview(raw)[28 + size:]
    if struct.unpack_from('<I4s', raw, 20 + size) != (len(binary), b'BIN\0'):
        raise ValueError('Некорректная секция BIN')
    return decode(raw[20:20 + size].decode('utf-8')), binary


def read_profile(raw, doc, binary):
    """Measure the core triangle data without treating optional metadata as geometry."""
    if not doc.get('extensionsUsed'):
        return read_parts(raw)

    def base(item, scope):
        if isinstance(item, dict):
            permitted = {'primitives': {'FB_ngon_encoding'}, 'materials': {'KHR_materials_volume'}}.get(scope, set())
            ext = item.get('extensions', {})
            if not isinstance(ext, dict) or ext.keys() - permitted:
                raise ValueError('GLB содержит неподдерживаемое расширение')
            return {key: base(value, key) for key, value in item.items() if key != 'extensions'}
        if isinstance(item, list):
            return [base(value, scope) for value in item]
        return item

    if set(doc['extensionsUsed']) - ANALYSIS_EXTENSIONS or doc.get('extensionsRequired'):
        raise ValueError('GLB содержит неподдерживаемое обязательное расширение')
    core = base({k: v for k, v in doc.items() if k != 'extensionsUsed'}, '')
    body = json.dumps(core, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    body += b' ' * (-len(body) % 4)
    normalized = struct.pack('<4sIII4s', b'glTF', 2, 28 + len(body) + len(binary), len(body), b'JSON')
    normalized += body + struct.pack('<I4s', len(binary), b'BIN\0') + binary.tobytes()
    return read_parts(normalized)


def inspect(path):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('Статический GLB для анализа должен быть не больше 32 МиБ')
    raw = path.read_bytes()
    doc, binary = glb_document(raw)
    parts = read_profile(raw, doc, binary)
    images = []
    for image in doc.get('images', []):
        view = doc['bufferViews'][image['bufferView']]
        start = view.get('byteOffset', 0)
        data = binary[start:start + view['byteLength']]
        if not data or len(data) != view['byteLength']:
            raise ValueError('Некорректный диапазон встроенной текстуры')
        images.append({'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data),
                       'mime': image.get('mimeType')})
    summaries = []
    for part in parts:
        points, faces, uv = part['positions'], part['triangles'], part['uvs']
        row = metrics(points, faces, [[uv[v] for v in face] for face in faces] if uv else None)
        row.update(part=part['id'], uv_corners=3 * len(faces) if uv else 0,
                   normal_corners=3 * len(faces) if part['normals'] else 0, material=part['material'])
        summaries.append(row)
    points = [p for part in parts for p in part['positions']]
    min_xyz = [min(p[i] for p in points) for i in range(3)]
    max_xyz = [max(p[i] for p in points) for i in range(3)]
    summary = totals(summaries)
    summary.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw), bounds=[min_xyz, max_xyz],
                   uv_corners=sum(row['uv_corners'] for row in summaries),
                   normal_corners=sum(row['normal_corners'] for row in summaries), textures=len(images),
                   image_sha256=images, per_primitive=summaries, extensions=doc.get('extensionsUsed', []))
    return summary, parts


def totals(rows):
    keys = ('vertices', 'triangles', 'boundary_edges', 'uv_shells', 'nonmanifold_edges')
    return {'parts': len(rows), **{key: sum(row.get(key) or 0 for row in rows) for key in keys}}


def signatures(parts, channel, *, normalize_scale=False):
    """A multiset of wound triangles. Either work in world units or report a centered uniform-scale comparison."""
    union = [p for part in parts for p in part['positions']]
    lo = [min(p[k] for p in union) for k in range(3)]
    hi = [max(p[k] for p in union) for k in range(3)]
    center = [(a + b) / 2 for a, b in zip(lo, hi)] if normalize_scale else [0] * 3
    scale = math.dist(lo, hi) if normalize_scale else 1
    result = Counter()
    if not scale:
        return result
    for part in parts:
        values = part.get(channel)
        if values is None:
            continue
        if channel == 'positions':
            rounded = [tuple(round((x - c) / scale, 6) for x, c in zip(row, center)) for row in values]
        else:
            rounded = [tuple(round(x, 6) for x in row) for row in values]
        for face in part['triangles']:
            a, b, c = [rounded[index] for index in face]
            result[min((a, b, c), (b, c, a), (c, a, b))] += 1
    return result


def compare(official, capture):
    a, original = inspect(official)
    b, webgl = inspect(capture)
    matches = {}
    for key, channel, scale in [('world_positions', 'positions', False),
                                ('centered_scaled_positions', 'positions', True),
                                ('uvs', 'uvs', False), ('normals', 'normals', False)]:
        left, right = [signatures(p, channel, normalize_scale=scale) for p in (original, webgl)]
        matches[key] = {'shared_triangles': (left & right).total(),
                        'official_triangles': left.total(), 'webgl_triangles': right.total()}
    matches['identical_encoded_images'] = sorted({row['sha256'] for row in a['image_sha256']} &
                                                 {row['sha256'] for row in b['image_sha256']})
    matches['axis_aligned'] = align(original, webgl)
    return {'official': a, 'webgl': b, 'comparison': matches,
            'method': 'Cyclic-order canonicalization and rounding to 6 digits. UVs and normals compare each channel independently.'}


def align(original, capture, *, return_mappings=False):
    """Look for one global signed axis permutation, centering and uniform scale."""
    tolerance = 2e-5
    offsets = tuple(product((-1, 0, 1), repeat=3))

    def unique(parts):
        return list(dict.fromkeys(p for part in parts for p in part['positions']))

    def normalization(points):
        lo = [min(p[k] for p in points) for k in range(3)]
        hi = [max(p[k] for p in points) for k in range(3)]
        scale = math.dist(lo, hi)
        center = [(a + b) / 2 for a, b in zip(lo, hi)]
        return {p: tuple((x - c) / scale for x, c in zip(p, center)) for p in points}, scale, center

    def cell(point):
        return tuple(math.floor(p / tolerance) for p in point)

    ref, ref_scale, ref_center = normalization(unique(original))
    sample, capture_scale, capture_center = normalization(unique(capture))
    grid = defaultdict(list)
    for point in ref.values():
        grid[cell(point)].append(point)

    def near(point):
        key = cell(point)
        gap, closest = tolerance, None
        for offset in offsets:
            for option in grid.get(tuple(a + b for a, b in zip(key, offset)), []):
                measured = math.dist(point, option)
                if measured < gap:
                    gap, closest = measured, option
        return gap, closest

    def transform(point, axis, sign):
        return tuple(sign[i] * point[axis[i]] for i in range(3))

    subsample = list(sample.values())[::max(1, len(sample) // 160)]
    frames = []
    for axis in permutations(range(3)):
        for sign in product((-1, 1), repeat=3):
            observations = [near(transform(p, axis, sign)) for p in subsample]
            frames.append((sum(p is not None for _, p in observations),
                           -sum(d for d, _ in observations), axis, sign))
    inliers, _cost, axis, sign = max(frames)
    if not inliers:
        if return_mappings:
            raise ValueError('HOLD_NORMAL_REFERENCE_ALIGNMENT')
        return {'status': 'NO_GLOBAL_AXIS_MATCH', 'subsample': len(subsample)}
    corresponding = {p: near(transform(q, axis, sign)) for p, q in sample.items()}

    def triangle_keys(parts, mapping):
        output = Counter()
        normals = defaultdict(list)
        for part in parts:
            for face in part['triangles']:
                xyz = [mapping[part['positions'][v]] for v in face]
                if any(p is None for p in xyz):
                    continue
                triples = tuple(xyz)
                winding = min((triples[i:] + triples[:i], i) for i in range(3))
                output[winding[0]] += 1
                if part['normals'] and part['uvs']:
                    i = winding[1]
                    normalized_order = face[i:] + face[:i]
                    key = (winding[0], tuple(tuple(round(x, 6) for x in part['uvs'][v]) for v in normalized_order))
                    normals[key].append([part['normals'][v] for v in normalized_order])
        return output, normals

    a, na = triangle_keys(original, ref)
    b, nb = triangle_keys(capture, {p: x for p, (_, x) in corresponding.items()})
    angles = []
    for key in na.keys() & nb.keys():
        if len(na[key]) != 1 or len(nb[key]) != 1:
            continue
        for v, u in zip(na[key][0], nb[key][0]):
            u = transform(u, axis, sign)
            dot = sum(x * y for x, y in zip(v, u))
            angles.append(math.degrees(math.acos(max(-1.0, min(1.0, dot)))))
    angles.sort()
    report = {'status': 'ALIGNED', 'capture_axis_order': axis, 'capture_axis_sign': sign,
            'official_center': ref_center, 'capture_center': capture_center,
            'capture_to_official_scale': ref_scale / capture_scale,
            'captured_positions_matched': sum(p is not None for _, p in corresponding.values()),
            'captured_distinct_positions': len(corresponding),
            'max_matched_position_delta_m': max((d * ref_scale for d, p in corresponding.values() if p is not None), default=0),
            'matched_wound_triangles': (a & b).total(), 'normal_corner_pairs': len(angles),
            'max_normal_delta_degrees': angles[-1] if angles else None,
            'p95_normal_delta_degrees': angles[int((len(angles) - 1) * .95)] if angles else None}
    if return_mappings:
        return report, ref, {p: x for p, (_gap, x) in corresponding.items()}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('official', type=Path)
    parser.add_argument('webgl', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    with args.out.open('x', encoding='utf-8') as report:
        json.dump(compare(args.official, args.webgl), report, ensure_ascii=False, indent=2)
