"""Read-only audit of standard glTF index identity within one mesh instance."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct


def _glb(stream, size):
    header = stream.read(20)
    if len(header) != 20:
        raise ValueError('GLB_HEADER')
    magic, version, total, n, kind = struct.unpack('<5I', header)
    if (magic, version, total, kind) != (0x46546C67, 2, size, 0x4E4F534A) or not 0 < n <= min(size - 20, 8 << 20) or n % 4:
        raise ValueError('GLB_JSON_CHUNK')
    info = json.loads(stream.read(n))
    bin_header = stream.read(8)
    if len(bin_header) != 8 or struct.unpack('<2I', bin_header) != (size - n - 28, 0x004E4942):
        raise ValueError('GLB_BIN_CHUNK')
    return info, stream.tell()


def _used_indices(stream, info, binary, binary_size, primitive, position):
    accessor = info['accessors'][primitive['indices']]
    buffer_view = info['bufferViews'][accessor['bufferView']]
    kind = {5121: 'B', 5123: 'H', 5125: 'I'}.get(accessor['componentType'])
    if (not kind or accessor['type'] != 'SCALAR' or accessor.get('normalized') or 'sparse' in accessor
            or buffer_view['buffer'] != 0 or 'byteStride' in buffer_view or buffer_view.get('extensions')):
        raise ValueError('CAPTURE_INDEX_LAYOUT_UNSUPPORTED')
    size = struct.calcsize('<' + kind)
    count, offset = accessor['count'], accessor.get('byteOffset', 0)
    start, available = buffer_view.get('byteOffset', 0), buffer_view['byteLength']
    if (type(count) is not int or not 0 < count <= 3_000_000 or count % 3 or min(start, offset) < 0
            or offset + count * size > available or start + available > binary_size):
        raise ValueError('CAPTURE_INDEX_RANGE_UNSUPPORTED')
    stream.seek(binary + start + offset)
    indices = {i for i, in struct.iter_unpack('<' + kind, stream.read(count * size))}
    if not indices or max(indices) >= position['count']:
        raise ValueError('CAPTURE_OUT_OF_RANGE')
    return indices


def index_audit(path):
    size = path.stat().st_size
    with path.open('rb') as stream:
        info, binary = _glb(stream, size)
        position_accessors = set()
        primitives = 0
        sharing = []
        static_meshes = defaultdict(list)
        for node in info.get('nodes', []):
            if 'mesh' in node:
                static_meshes[node['mesh']].append('skin' not in node and not node.get('extensions'))
        for mesh_index, mesh in enumerate(info['meshes']):
            candidates = defaultdict(list)
            for i, primitive in enumerate(mesh['primitives']):
                primitives += 1
                position_id = primitive['attributes'].get('POSITION')
                if position_id is None:
                    continue
                position_accessors.add(position_id)
                if (primitive.get('mode', 4) == 4 and 'indices' in primitive and 'targets' not in primitive
                        and not primitive.get('extensions')):
                    candidates[position_id].append((i, primitive))
            if not static_meshes[mesh_index] or not all(static_meshes[mesh_index]):
                continue
            for position_id, group in candidates.items():
                if len(group) < 2:
                    continue
                position = info['accessors'][position_id]
                if position['type'] != 'VEC3' or 'sparse' in position or 'bufferView' not in position:
                    continue
                shared = Counter(index for _, primitive in group
                                 for index in _used_indices(stream, info, binary, size - binary, primitive, position))
                sharing.append({'mesh': mesh_index, 'position_accessor': position_id,
                                'primitives': [i for i, _ in group],
                                'reused_source_indices': sum(uses > 1 for uses in shared.values())})
        stream.seek(0)
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'file': path.name, 'sha256': digest, 'meshes': len(info['meshes']), 'primitives': primitives,
            'position_accessors': len(position_accessors), 'shared_index_domains': sharing}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb', nargs='+', type=Path)
    args = parser.parse_args()
    print(json.dumps([index_audit(path) for path in args.glb], indent=2))
