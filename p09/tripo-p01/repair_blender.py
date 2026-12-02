"""Snapshot and rebuild static Blender meshes with separate face-corner data."""
from pathlib import Path

import bpy

from mesh_scout_clean_blender import snapshot
from p05.geometry_input import MAX_BYTES, read_parts


def _texture_hashes():
    from repair_scene import file_hash

    result = {}
    for image in sorted(bpy.data.images, key=lambda item: item.name):
        if not image.users or image.type in {'RENDER_RESULT', 'COMPOSITING'}:
            continue
        if image.source != 'FILE' or len(image.packed_files) > 1:
            raise ValueError('UNSUPPORTED_TEXTURE_SOURCE')
        if image.packed_file:
            from hashlib import sha256
            digest = sha256(image.packed_file.data).hexdigest()
        else:
            path = Path(bpy.path.abspath(image.filepath, library=image.library))
            digest = file_hash(path)
        result[image.name] = digest
    return result


def load(path):
    source_stage = None
    if path.suffix.lower() == '.glb':
        from mesh_scout_receiver import validate_glb
        from maya_convert import import_gltf_material_identities, raw_source_preflight

        if path.stat().st_size > MAX_BYTES:
            raise ValueError('GLB_SIZE_LIMIT')
        validate_glb(path)
        parts = read_parts(path.read_bytes())
        source_stage = [{'part': p['id'], 'vertices': len(p['positions']), 'triangles': len(p['triangles']),
                         'material': p['material'], 'reflected': p['is_reflected']} for p in parts]
        doc = raw_source_preflight(path)
        # Blender merges primitives into one mesh. A shared material alone
        # cannot recover original primitive boundaries after import.
        for mesh in doc.get('meshes', []):
            materials = [p.get('material') for p in mesh['primitives']]
            if len(set(materials)) != len(materials):
                raise ValueError('AMBIGUOUS_GLTF_PRIMITIVE_BOUNDARIES')
        bpy.ops.wm.read_factory_settings(use_empty=True)
        import_gltf_material_identities(bpy, path)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    if bpy.data.libraries:
        raise ValueError('LINKED_LIBRARIES_HOLD')
    if bpy.data.actions or any(o.type == 'ARMATURE' for o in bpy.data.objects):
        raise ValueError('ANIMATED_OR_RIGGED_SCENE_HOLD')
    return source_stage


def objects():
    return sorted((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: o.name)


def state(obj):
    result = snapshot(obj.data)
    # Normalize point colors to face-corner order for readback after reindexing.
    for color in result['colors'].values():
        if color['domain'] == 'POINT':
            values = color['values']
            color['values'] = [values[loop.vertex_index] for loop in obj.data.loops]
    result.update(matrix=[list(row) for row in obj.matrix_world],
                  slots=[slot.material.name if slot.material else None for slot in obj.material_slots],
                  smooth=[polygon.use_smooth for polygon in obj.data.polygons],
                  sharp=sorted(tuple(sorted(edge.vertices)) for edge in obj.data.edges if edge.use_edge_sharp),
                  seam=sorted(edge.key for edge in obj.data.edges if edge.use_seam),
                  mesh_name=obj.data.name,
                  uv_settings={'active': obj.data.uv_layers.active_index, 'layers': {
                      layer.name: [layer.active_render, [corner.pin_uv for corner in layer.data]]
                      for layer in obj.data.uv_layers}})
    return result


def check_writable(obj):
    mesh = obj.data
    if (mesh.users != 1 or mesh.keys() or obj.modifiers or obj.constraints or obj.vertex_groups or
            mesh.shape_keys or any(slot.link != 'DATA' for slot in obj.material_slots)):
        raise ValueError('BLENDER_MESH_HAS_NONSTATIC_DATA')
    allowed = {'position', 'material_index', 'sharp_edge', 'sharp_face', 'custom_normal'} | set(mesh.uv_layers.keys())
    colors = {attr.name for attr in mesh.color_attributes
              if attr.domain in {'POINT', 'CORNER'} and attr.data_type in {'FLOAT_COLOR', 'BYTE_COLOR'}}
    allowed.update(colors)
    if any(not attr.is_internal and attr.name not in allowed for attr in mesh.attributes):
        raise ValueError('BLENDER_CUSTOM_VERTEX_OR_EDGE_DATA_HOLD')
    used_edges = {key for polygon in mesh.polygons for key in polygon.edge_keys}
    if any(edge.key not in used_edges for edge in mesh.edges):
        raise ValueError('BLENDER_LOOSE_EDGES_HOLD')


def write(obj, before, representatives, faces, remap):
    old = obj.data
    mesh = bpy.data.meshes.new(old.name + '_GeometryRepair')
    mesh.from_pydata([before['points'][v] for v in representatives], [], faces)
    mesh.update()
    for old_layer in old.uv_layers:
        layer = mesh.uv_layers.new(name=old_layer.name, do_init=False)
        for corner, value, old_corner in zip(layer.data, before['uvs'][old_layer.name], old_layer.data):
            corner.uv = value
            corner.pin_uv = old_corner.pin_uv
        layer.active_render = old_layer.active_render
    if old.uv_layers:
        mesh.uv_layers.active_index = old.uv_layers.active_index
    for material in old.materials:
        mesh.materials.append(material)
    for source in old.color_attributes:
        layer = mesh.color_attributes.new(name=source.name, type=source.data_type, domain=source.domain)
        if source.domain == 'POINT':
            values = [tuple(color.color) for color in source.data]
            if any(values[i] != values[representatives[dest]] for i, dest in enumerate(remap)):
                raise ValueError('BLENDER_VERTEX_COLOR_SEAM_HOLD')
            for dest, src in zip(layer.data, representatives):
                dest.color = values[src]
        else:
            for dest, src in zip(layer.data, source.data):
                dest.color = src.color
    for polygon, slot, smooth in zip(mesh.polygons, before['materials'], before['smooth']):
        polygon.material_index = slot
        polygon.use_smooth = smooth
    sharp = {tuple(sorted((remap[a], remap[b]))) for a, b in before['sharp']}
    seams = {tuple(sorted((remap[a], remap[b]))) for a, b in before['seam']}
    for edge in mesh.edges:
        edge.use_edge_sharp = edge.key in sharp
        edge.use_seam = edge.key in seams
    mesh.normals_split_custom_set(before['normals'])
    obj.data = mesh
    bpy.data.meshes.remove(old)
    mesh.name = before['mesh_name']


def save(path):
    for image in bpy.data.images:
        if image.source == 'FILE' and image.users and not image.packed_file:
            image.filepath = bpy.path.abspath(image.filepath, library=image.library)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), relative_remap=False, compress=True)


texture_hashes = _texture_hashes
version = bpy.app.version_string
suffix = '.blend'
