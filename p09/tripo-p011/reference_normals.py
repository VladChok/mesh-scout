"""Restore authored corner normals on a copy of a matching WebGL GLB."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from compare import MAX_BYTES, align, glb_document, read_profile


def _indexed_faces(parts, positions):
    for part in parts:
        if not part['uvs']:
            raise ValueError('HOLD_NORMAL_REFERENCE_UV_REQUIRED')
        keys = [(positions[point], tuple(round(v, 6) for v in uv))
                for point, uv in zip(part['positions'], part['uvs'])]
        if any(position is None for position, _uv in keys):
            raise ValueError('HOLD_NORMAL_REFERENCE_POSITION_MISMATCH')
        for face in part['triangles']:
            ordered = tuple(keys[v] for v in face)
            rotations = [(ordered[i:] + ordered[:i], face[i:] + face[:i]) for i in range(3)]
            yield part, *min(rotations)


def _document_bytes(doc, binary):
    body = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode('utf-8')
    body += b' ' * (-len(body) % 4)
    return (struct.pack('<4sIII4s', b'glTF', 2, 28 + len(body) + len(binary), len(body), b'JSON') + body
            + struct.pack('<I4s', len(binary), b'BIN\0') + binary)


def restore(reference, capture, output):
    if max(reference.stat().st_size, capture.stat().st_size) > MAX_BYTES:
        raise ValueError('HOLD_NORMAL_REFERENCE_SIZE_LIMIT')
    source, raw = reference.read_bytes(), capture.read_bytes()
    ref_doc, ref_bin = glb_document(source)
    doc, binary = glb_document(raw)
    if not doc['asset'].get('generator', '').startswith('WebGL Ripper'):
        raise ValueError('HOLD_NORMAL_REFERENCE_CAPTURE_REQUIRED')
    ref = read_profile(source, ref_doc, ref_bin)
    captured = read_profile(raw, doc, binary)
    if len(ref) != len(captured) or len(captured) != len({p['mesh_index'] for p in captured}):
        raise ValueError('HOLD_NORMAL_REFERENCE_PART_MISMATCH')
    if any(set(n) & {'matrix', 'translation', 'rotation', 'scale', 'children'} for n in doc['nodes']):
        raise ValueError('HOLD_NORMAL_REFERENCE_CAPTURE_MUST_HAVE_BAKED_TRANSFORMS')
    aligned, ref_xyz, capture_xyz = align(ref, captured, return_mappings=True)
    matched_positions = set(capture_xyz.values())
    if None in matched_positions or len(matched_positions) != len(ref_xyz) or len(matched_positions) != len(capture_xyz):
        raise ValueError('HOLD_NORMAL_REFERENCE_POSITION_MISMATCH')
    expected_triangles = sum(len(part['triangles']) for part in ref)
    if (aligned['matched_wound_triangles'] != expected_triangles or
            expected_triangles != sum(len(part['triangles']) for part in captured)):
        raise ValueError('HOLD_NORMAL_REFERENCE_TRIANGLE_MISMATCH')
    axis, signs = aligned['capture_axis_order'], aligned['capture_axis_sign']
    # A reflection changes handedness. Require a proper rotation to transfer vectors.
    inversions = sum(axis[i] > axis[j] for i in range(3) for j in range(i+1, 3))
    if (-1 if inversions % 2 else 1) * signs[0] * signs[1] * signs[2] != 1:
        raise ValueError('HOLD_NORMAL_REFERENCE_REFLECTED_FRAME')

    def to_capture(vector):
        result = [0.0, 0.0, 0.0]
        for i, j in enumerate(axis):
            result[j] = signs[i] * vector[i]
        return tuple(result)

    lookup = {}
    for part, key, corners in _indexed_faces(ref, ref_xyz):
        if key in lookup or not part['normals']:
            raise ValueError('HOLD_NORMAL_REFERENCE_CORNER_AMBIGUITY')
        lookup[key] = (part['id'], [to_capture(part['normals'][i]) for i in corners])
    output_rows = {p['id']: [] for p in captured}
    part_sources = {p['id']: set() for p in captured}
    for part, key, corners in _indexed_faces(captured, capture_xyz):
        if key not in lookup:
            raise ValueError('HOLD_NORMAL_REFERENCE_CORNER_MISMATCH')
        ref_id, normals = lookup.pop(key)
        part_sources[part['id']].add(ref_id)
        output_rows[part['id']].append(dict(zip(corners, normals)))
    sources = list(part_sources.values())
    if lookup or any(len(ids) != 1 for ids in sources) or len({next(iter(ids)) for ids in sources}) != len(sources):
        raise ValueError('HOLD_NORMAL_REFERENCE_PART_MISMATCH')

    data = bytearray(binary)

    def add(values, width, component, target):
        data.extend(b'\0' * (-len(data) % 4))
        start = len(data)
        fmt, code = ('f', 5126) if component == 'float' else ('I', 5125)
        data.extend(struct.pack('<' + str(len(values)) + fmt, *values))
        doc['bufferViews'].append({'buffer': 0, 'byteOffset': start, 'byteLength': len(data)-start, 'target': target})
        accessor = {'bufferView': len(doc['bufferViews'])-1, 'componentType': code,
                    'count': len(values)//width, 'type': 'SCALAR' if width == 1 else f'VEC{width}'}
        doc['accessors'].append(accessor)
        return len(doc['accessors'])-1

    for part in captured:
        mesh = doc['meshes'][part['mesh_index']]
        prim = mesh['primitives'][part['primitive_index']]
        if set(prim['attributes']) - {'POSITION','NORMAL','TEXCOORD_0'}:
            raise ValueError('HOLD_NORMAL_REFERENCE_UNSUPPORTED_ATTRIBUTES')
        indices, unique = [], {}
        for face, corner_lookup in zip(part['triangles'], output_rows[part['id']]):
            for v in face:
                row = (v, corner_lookup[v])
                indices.append(unique.setdefault(row, len(unique)))
        position = [part['positions'][i] for i, _ in unique]
        uv = [part['uvs'][i] for i, _ in unique]
        normal = [n for _, n in unique]
        attrs = {semantic: add([v for row in values for v in row], width, 'float', 34962)
                 for (semantic, values, width) in [('POSITION', position, 3), ('NORMAL', normal, 3), ('TEXCOORD_0', uv, 2)]}
        accessor = doc['accessors'][attrs['POSITION']]
        for key, func in [('min', min), ('max', max)]:
            accessor[key] = [func(row[i] for row in position) for i in range(3)]
        prim.update(attributes=attrs, indices=add(indices, 1, 'indices', 34963))
    extras = doc['scenes'][doc.get('scene', 0)].setdefault('extras', {})
    extras['meshScoutNormals'] = [{'source':'official-reference', 'reason':'matching-position-uv-winding'}
                                  for _ in doc['meshes']]
    extras['meshScoutNormalReference'] = {
        'sha256': hashlib.sha256(source).hexdigest(), 'inputSha256': hashlib.sha256(raw).hexdigest()}
    doc['buffers'][0]['byteLength'] = len(data)
    candidate = _document_bytes(doc, data)
    if len(candidate) > MAX_BYTES:
        raise ValueError('HOLD_NORMAL_REFERENCE_OUTPUT_LIMIT')
    fixed_doc, fixed_bin = glb_document(candidate)
    new = read_profile(candidate, fixed_doc, fixed_bin)
    proof = align(ref, new)
    if (proof['matched_wound_triangles'] != expected_triangles or proof['normal_corner_pairs'] != expected_triangles * 3 or
            proof['max_normal_delta_degrees'] is None or proof['max_normal_delta_degrees'] > 0.02):
        raise ValueError('HOLD_NORMAL_REFERENCE_READBACK')
    with output.open('xb') as stream:
        stream.write(candidate)
    return proof


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('capture', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(json.dumps(restore(args.reference, args.capture, args.output), indent=2))
