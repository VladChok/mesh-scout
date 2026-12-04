"""Read the lab trace alongside its GLB accessors without interpreting page claims as proof."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tripo-p018'))
from capture_indices import _glb


def read(path, pin=None):
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        if pin is not None and sha != pin:
            raise ValueError('PROVENANCE_GLB_DIGEST_MISMATCH')
        stream.seek(0)
        size = path.stat().st_size
        doc, bin_start = _glb(stream, size)

        def rows(view_id, fmt, count, offset=0):
            view = doc['bufferViews'][view_id]
            start = view.get('byteOffset', 0)
            width = struct.calcsize(fmt)
            length = count * width
            if (view.get('buffer') != 0 or view.get('byteStride') or view.get('extensions') or
                    min(start, count, offset) < 0 or count > 1_000_000 or
                    offset + length > view['byteLength'] or bin_start + start + view['byteLength'] > size):
                raise ValueError('PROVENANCE_GLB_VIEW')
            stream.seek(bin_start + start + offset)
            return list(struct.iter_unpack(fmt, stream.read(length)))

        def accessor(index, form, kind):
            value = doc['accessors'][index]
            if (value['type'] != form or value['componentType'] not in kind or value.get('sparse') or
                    value.get('normalized') or value.get('extensions')):
                raise ValueError('PROVENANCE_GLB_ACCESSOR')
            return rows(value['bufferView'], kind[value['componentType']], value['count'], value.get('byteOffset', 0))

        def load_values(primitive):
            attr = primitive['attributes']
            values = {key: accessor(attr[key], form, {5126: fmt}) for key, form, fmt in (
                ('POSITION', 'VEC3', '<3f'), ('NORMAL', 'VEC3', '<3f'), ('TEXCOORD_0', 'VEC2', '<2f'))}
            indices = [i for i, in accessor(primitive['indices'], 'SCALAR', {5123: '<H', 5125: '<I'})]
            if not indices or len(indices) % 3 or max(indices) >= len(values['POSITION']):
                raise ValueError('PROVENANCE_GLB_TOPOLOGY')
            return values, [indices[i:i+3] for i in range(0, len(indices), 3)]

        occurrences = []
        for node in doc['nodes']:
            if 'mesh' not in node:
                continue
            for primitive in doc['meshes'][node['mesh']]['primitives']:
                trace = primitive.get('extras', {}).get('meshScoutLabProvenance')
                indices = []
                if trace:
                    if trace['schema'] != 1 or trace['count'] != doc['accessors'][primitive['attributes']['POSITION']]['count']:
                        raise ValueError('PROVENANCE_GLB_VERTEX_COUNT')
                    indices = [i for i, in rows(trace['indexView'], '<I', trace['count'])]
                    if len(set(indices)) != len(indices):
                        raise ValueError('PROVENANCE_GLB_REPEATED_LOCAL_SOURCE_ID')
                values, faces = load_values(primitive) if pin else (None, None)
                occurrences.append({'node': node, 'primitive': primitive, 'trace': trace,
                                    'source_indices': indices, 'values': values, 'faces': faces})
    return sha, doc, occurrences


def summarize(path):
    sha, _, occurrences = read(path)
    domains = defaultdict(Counter)
    for row in occurrences:
        if row['trace']:
            label = json.dumps(row['trace']['domain'], separators=(',', ':'))
            domains[label].update(row['source_indices'])
    return {'file': path.name, 'sha256': sha, 'primitives': len(occurrences), 'observed_domains': len(domains),
            'traced_primitives': sum(row['trace'] is not None for row in occurrences),
            'controlled_primitives': sum(bool(row['trace'] and row['trace']['fixtureContract']) for row in occurrences),
            'overlapping_source_ids': sum(sum(n > 1 for n in counts.values()) for counts in domains.values())}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('glb', type=Path, nargs='+')
    options = parser.parse_args()
    print(json.dumps([summarize(path) for path in options.glb], indent=2))
