"""Read static triangle occurrences from one immutable, embedded glTF 2.0 GLB.

The chunk/view/accessor checks adapt Mesh Scout RC02's `_read_embedded_glb`
(mesh_scout_preserve.py, SHA-256 d12c0adacc41bf6e4a489e2edc1d78a2973f1042b542afd5e5eaab9b6c2e40d4).
This byte-only variant uses struct in place of NumPy and never opens a URI or a file.
Selection, custody and FORGE diagnostic reports belong to the caller.
"""

import math
import struct
from dataclasses import dataclass

from .seal import decode


MAX_BYTES = 32 * 1024 * 1024
MAX_VERTICES = 100_000
MAX_TRIANGLES = 150_000
MAX_PARTS = 512
_MAX_JSON = 1024 * 1024
_MAX_NODES = 2000
_MAX_COMPONENT = 1e12  # Supported scene coordinates, UVs and transform coefficients.
_IDENTITY = ((1., 0., 0., 0.), (0., 1., 0., 0.), (0., 0., 1., 0.))
_COMPONENTS = {5121: 'B', 5123: 'H', 5125: 'I', 5126: 'f'}
_ATTRIBUTES = {'POSITION', 'NORMAL', 'TEXCOORD_0', 'TANGENT', 'COLOR_0'}


def _require(condition, code):
    if not condition:
        raise ValueError('HOLD_GLB_' + code)


def _at(items, index, code):
    _require(type(items) is list and type(index) is int and 0 <= index < len(items), code)
    return items[index]


def _strict_json(raw):
    try:
        return decode(raw.decode('utf-8'))
    except (ValueError, RecursionError) as error:
        raise ValueError('HOLD_GLB_JSON') from error


def _embedded(raw, check):
    _require(type(raw) is bytes and 28 <= len(raw) <= MAX_BYTES, 'SIZE')
    _require(struct.unpack_from('<4sII', raw) == (b'glTF', 2, len(raw)), 'HEADER')
    size, kind = struct.unpack_from('<I4s', raw, 12)
    _require(kind == b'JSON' and 0 < size <= _MAX_JSON and size % 4 == 0
             and 28 + size <= len(raw), 'JSON_CHUNK')
    doc = _strict_json(raw[20:20 + size])
    _require(type(doc) is dict and type(doc.get('asset')) is dict
             and doc['asset'].get('version') == '2.0'
             and doc['asset'].get('minVersion', '2.0') == '2.0', 'VERSION')
    length, kind = struct.unpack_from('<I4s', raw, 20 + size)
    binary = memoryview(raw)[28 + size:]
    _require(kind == b'BIN\x00' and length == len(binary) and length % 4 == 0, 'BIN_CHUNK')
    buffers = doc.get('buffers')
    _require(type(buffers) is list and len(buffers) == 1 and type(buffers[0]) is dict, 'BUFFER')
    limit = buffers[0].get('byteLength')
    _require(type(limit) is int and 0 < limit <= length <= limit + 3
             and not any(binary[limit:]), 'BUFFER')

    # extras may contain arbitrary inert capture metadata (including a source URL).
    # Only semantic glTF fields are walked. No declared or hidden extension is interpreted.
    pending = [doc]
    visits = 0
    while pending:
        value = pending.pop()
        if visits % 512 == 0:
            check()
        visits += 1
        if type(value) is dict:
            _require('uri' not in value, 'URI')
            _require('extensions' not in value, 'EXTENSION')
            pending.extend(item for key, item in value.items() if key != 'extras')
        elif type(value) is list:
            pending.extend(value)
    for key in ('extensionsUsed', 'extensionsRequired', 'animations'):
        _require(doc.get(key, []) == [], 'ANIMATION' if key == 'animations' else 'EXTENSION')
    for key, cap in (('nodes', _MAX_NODES), ('scenes', _MAX_NODES), ('meshes', _MAX_NODES),
                     ('accessors', 10_000), ('bufferViews', 10_000), ('materials', 2048)):
        table = doc.get(key, [])
        _require(type(table) is list and len(table) <= cap, 'TABLE')
    return doc, binary[:limit]


@dataclass(frozen=True)
class _Accessor:
    count: int
    row: struct.Struct
    start: int
    stride: int
    divisor: int

    def values(self, binary, check):
        for index in range(self.count):
            if index % 1024 == 0:
                check()
            value = self.row.unpack_from(binary, self.start + index * self.stride)
            if self.divisor != 1:
                value = tuple(component / self.divisor for component in value)
            yield value


def _layout(doc, binary, index, semantic):
    accessor = _at(doc.get('accessors'), index, 'ACCESSOR')
    _require(type(accessor) is dict and 'sparse' not in accessor, 'ACCESSOR')
    view = _at(doc.get('bufferViews'), accessor.get('bufferView'), 'VIEW')
    _require(type(view) is dict and type(view.get('buffer')) is int and view['buffer'] == 0, 'VIEW')
    start, size = view.get('byteOffset', 0), view.get('byteLength')
    _require(type(start) is int and type(size) is int and 0 <= start < start + size <= len(binary), 'VIEW')
    component, kind = accessor.get('componentType'), accessor.get('type')
    normal = accessor.get('normalized', False)
    _require(type(component) is int and component in _COMPONENTS and type(normal) is bool, 'ACCESSOR')
    divisor = 1
    indexed = semantic == 'indices'
    if indexed:
        _require(kind == 'SCALAR' and component in (5121, 5123, 5125) and not normal
                 and 'byteStride' not in view, 'INDICES')
        width = 1
    elif semantic in ('POSITION', 'NORMAL', 'TANGENT'):
        width = 4 if semantic == 'TANGENT' else 3
        _require(kind == 'VEC' + str(width) and component == 5126 and not normal, 'ATTRIBUTE')
    elif semantic in ('TEXCOORD_0', 'COLOR_0'):
        width = 2 if semantic == 'TEXCOORD_0' else (4 if kind == 'VEC4' else 3)
        _require(kind == 'VEC' + str(width) and ((component == 5126 and not normal)
                 or (component in (5121, 5123) and normal)), 'ATTRIBUTE')
        divisor = {5121: 255, 5123: 65535, 5126: 1}[component]
    else:
        raise ValueError('HOLD_GLB_ATTRIBUTE')
    target = 34963 if indexed else 34962
    _require(type(view.get('target', target)) is int and view.get('target', target) == target, 'VIEW')
    row = struct.Struct('<' + str(width) + _COMPONENTS[component])
    item = row.size // width
    count, offset = accessor.get('count'), accessor.get('byteOffset', 0)
    cap = 3 * MAX_TRIANGLES if indexed else MAX_VERTICES
    _require(type(count) is int and 0 < count <= cap, 'LIMIT')
    stride = view.get('byteStride', row.size)
    _require(type(stride) is int and row.size <= stride <= 252 and stride % item == 0
             and type(offset) is int and offset >= 0 and offset % item == 0
             and (start + offset) % item == 0 and offset + (count - 1) * stride + row.size <= size,
             'ACCESSOR_RANGE')
    if not indexed:
        _require((start + offset) % 4 == 0 and offset % 4 == 0 and stride % 4 == 0, 'VERTEX_ALIGNMENT')
    return _Accessor(count, row, start + offset, stride, divisor)


def _bounded(value):
    return type(value) in (int, float) and abs(value) <= _MAX_COMPONENT


def _vector(values, width):
    _require(type(values) in (list, tuple) and len(values) == width and all(map(_bounded, values)), 'TRANSFORM')
    return tuple(map(float, values))


def _local_matrix(node):
    if 'matrix' in node:
        _require(not any(key in node for key in ('translation', 'rotation', 'scale')), 'TRANSFORM')
        mat = _vector(node['matrix'], 16)
        _require(mat[3::4] == (0., 0., 0., 1.), 'TRANSFORM')
        return tuple(mat[row::4] for row in range(3))  # glTF matrices are column-major.
    tx, ty, tz = _vector(node.get('translation', (0., 0., 0.)), 3)
    sx, sy, sz = _vector(node.get('scale', (1., 1., 1.)), 3)
    q = _vector(node.get('rotation', (0., 0., 0., 1.)), 4)
    length = math.hypot(*q)
    _require(abs(length - 1.) <= 1e-5, 'TRANSFORM')
    x, y, z, w = (v / length for v in q)
    return (((1-2*(y*y+z*z))*sx, 2*(x*y-z*w)*sy, 2*(x*z+y*w)*sz, tx),
            (2*(x*y+z*w)*sx, (1-2*(x*x+z*z))*sy, 2*(y*z-x*w)*sz, ty),
            (2*(x*z-y*w)*sx, 2*(y*z+x*w)*sy, (1-2*(x*x+y*y))*sz, tz))


def _compose(parent, local):
    rows = []
    for x, y, z, shift in parent:
        row = tuple(x * a + y * b + z * c for a, b, c in zip(*local))
        rows.append((*row[:3], row[3] + shift))
    _require(all(_bounded(value) for row in rows for value in row), 'TRANSFORM')
    return tuple(rows)


def _normal_frame(world):
    a, b, c = world[0][:3]
    d, e, f = world[1][:3]
    g, h, i = world[2][:3]
    cofactors = ((e*i-f*h, f*g-d*i, d*h-e*g), (c*h-b*i, a*i-c*g, b*g-a*h), (b*f-c*e, c*d-a*f, a*e-b*d))
    determinant = sum(v * k for v, k in zip((a, b, c), cofactors[0]))
    _require(determinant != 0 and math.isfinite(determinant), 'SINGULAR_TRANSFORM')
    # Normalizing removes the magnitude of the inverse determinant, but its sign is significant.
    sign = -1 if determinant < 0 else 1
    return tuple(tuple(v * sign for v in row) for row in cofactors), determinant < 0


def _active_nodes(doc, check):
    scenes = doc.get('scenes')
    _require(type(scenes) is list and scenes and ('scene' in doc or len(scenes) == 1), 'SCENE')
    scene = _at(scenes, doc.get('scene', 0), 'SCENE')
    _require(type(scene) is dict and type(scene.get('nodes')) is list and scene['nodes'], 'SCENE')
    nodes = doc.get('nodes')
    scheduled = set()
    pending = []
    occurrences = []

    def schedule(indices, parent):
        _require(type(indices) is list and len(indices) <= _MAX_NODES, 'SCENE_GRAPH')
        for index in reversed(indices):
            node = _at(nodes, index, 'SCENE_GRAPH')
            _require(type(node) is dict and index not in scheduled, 'SCENE_GRAPH')
            scheduled.add(index)
            pending.append((index, node, parent))

    schedule(scene['nodes'], _IDENTITY)
    while pending:
        check()
        index, node, parent = pending.pop()
        _require('skin' not in node and 'weights' not in node, 'DEFORMATION')
        world = _compose(parent, _local_matrix(node))
        schedule(node.get('children', []), world)
        if 'mesh' in node:
            occurrences.append((index, node, world))
    # A glTF scene root must be a root of the asset's node forest. An active
    # child must likewise have one parent. Other scenes' meshes are never decoded.
    for index, node in enumerate(nodes):
        if index % 128 == 0:
            check()
        if index not in scheduled and type(node) is dict and type(node.get('children')) is list:
            _require(not any(type(child) is int and child in scheduled for child in node['children']), 'SCENE_GRAPH')
    return occurrences


def _positions(layout, binary, world, check):
    result = []
    for x, y, z in layout.values(binary, check):
        _require(all(map(_bounded, (x, y, z))), 'POSITION')
        point = tuple(a*x + b*y + c*z + offset for a, b, c, offset in world)
        _require(all(map(_bounded, point)), 'POSITION')
        result.append(point)
    return result


def _normals(layout, binary, frame, check):
    result = []
    for x, y, z in layout.values(binary, check):
        _require(abs(math.hypot(x, y, z) - 1.) <= 1e-3, 'NORMAL')
        direction = tuple(a*x + b*y + c*z for a, b, c in frame)
        length = math.hypot(*direction)
        _require(0 < length < math.inf, 'NORMAL')
        result.append(tuple(v / length for v in direction))
    return result


def _triangles(layout, binary, vertices, check):
    if layout is None:
        indices = iter(range(vertices))
        reserved = vertices
    else:
        indices = (item[0] for item in layout.values(binary, check))
        reserved = (1 << (8 * layout.row.size)) - 1  # glTF reserves the restart index.
    ceiling = min(vertices, reserved)
    result = []
    for face, triangle in enumerate(zip(indices, indices, indices)):
        if face % 1024 == 0:
            check()
        _require(max(triangle) < ceiling, 'INDICES')
        result.append(triangle)
    return result


def read_parts(glb_bytes, *, check=lambda: None):
    """Return active scene occurrences in root/child preorder and primitive source order.

    Positions are in glTF world metres. Triangle, vertex, node, mesh and primitive
    indices are the original source indices. UV0 stays in glTF coordinates. Normals
    are inverse-transpose unit directions. Material is the source material index.
    Indexed and implicit TRIANGLES are supported. Static TANGENT/COLOR_0 may be
    present but are not observations. Sparse accessors, secondary attribute sets,
    extensions, animation, active deformation and singular mesh frames HOLD.
    The caller's check() may abort any stage by raising its own exception.
    """
    check()
    doc, binary = _embedded(glb_bytes, check)
    parts = []
    vertex_total = triangle_total = 0
    for node_index, node, world in _active_nodes(doc, check):
        mesh_index = node['mesh']
        mesh = _at(doc.get('meshes'), mesh_index, 'MESH')
        _require(type(mesh) is dict and 'weights' not in mesh, 'DEFORMATION')
        primitives = mesh.get('primitives')
        _require(type(primitives) is list and primitives and len(primitives) + len(parts) <= MAX_PARTS, 'LIMIT')
        frame, reflected = _normal_frame(world)
        names = [value[:80] for value in (node.get('name'), mesh.get('name')) if type(value) is str and value]
        name_hint = ' '.join(dict.fromkeys(names))[:160]
        for primitive_index, primitive in enumerate(primitives):
            check()
            _require(type(primitive) is dict and 'targets' not in primitive, 'DEFORMATION')
            mode = primitive.get('mode', 4)
            _require(type(mode) is int and mode == 4, 'TOPOLOGY')
            attrs = primitive.get('attributes')
            _require(type(attrs) is dict and 'POSITION' in attrs and attrs.keys() <= _ATTRIBUTES, 'ATTRIBUTE')
            layouts = {key: _layout(doc, binary, idx, key) for key, idx in attrs.items()}
            vertices = layouts['POSITION'].count
            _require(all(layout.count == vertices for layout in layouts.values()), 'ATTRIBUTE_COUNT')
            indices = _layout(doc, binary, primitive['indices'], 'indices') if 'indices' in primitive else None
            corners = indices.count if indices is not None else vertices
            _require(corners % 3 == 0, 'TOPOLOGY')
            vertex_total += vertices
            triangle_total += corners // 3
            _require(vertex_total <= MAX_VERTICES and triangle_total <= MAX_TRIANGLES, 'LIMIT')
            material = primitive.get('material')
            if 'material' in primitive:
                _require(type(_at(doc.get('materials'), material, 'MATERIAL')) is dict, 'MATERIAL')
            normals = _normals(layouts['NORMAL'], binary, frame, check) if 'NORMAL' in attrs else None
            uvs = None
            if 'TEXCOORD_0' in attrs:
                uvs = []
                for uv in layouts['TEXCOORD_0'].values(binary, check):
                    _require(all(map(_bounded, uv)), 'UV')
                    uvs.append(uv)
            part = dict(id=f'n{node_index}:m{mesh_index}:p{primitive_index}', node_index=node_index,
                        mesh_index=mesh_index, primitive_index=primitive_index, is_reflected=reflected,
                        positions=_positions(layouts['POSITION'], binary, world, check),
                        triangles=_triangles(indices, binary, vertices, check),
                        normals=normals, uvs=uvs, material=material)
            if name_hint:
                part['name_hint'] = name_hint
            parts.append(part)
    _require(parts, 'EMPTY_SCENE')
    check()
    return parts
