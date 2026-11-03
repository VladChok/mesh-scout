"""Mesh Scout P09: headless *trusted* Blender -> Maya FBX adapter.

GLB/glTF isn't a built-in Maya 2026 import format. The bridge preserves all original
source files separately and writes a temporary FBX for geometry plus a sidecar
mapping of original PNG/JPEG bytes to PBR material slots. This is NOT a lossless
geometry or material conversion and must be reported PARTIAL until real Maya QA.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path


def options(argv):
    if '--' not in argv:
        raise ValueError('Missing -- input/output')
    args = argv[argv.index('--') + 1:]
    if len(args) != 2:
        raise ValueError('Expected exactly <source> <output-dir>')
    src, out = Path(args[0]).resolve(), Path(args[1]).resolve()
    if not src.is_file() or src.suffix.lower() not in ('.glb', '.gltf', '.obj'):
        raise ValueError('Unsupported source file')
    out.mkdir(parents=True, exist_ok=True)
    return src, out


def image_bytes(image):
    """Copy encoded image bytes verbatim; never call save_render() / transcode()."""
    packed = getattr(image, 'packed_file', None)
    if packed and getattr(packed, 'data', None):
        return bytes(packed.data)
    import bpy
    file = Path(bpy.path.abspath(image.filepath)) if getattr(image, 'filepath', '') else None
    if file and file.is_file():
        return file.read_bytes()
    return None


def encoded_format(raw):
    if raw.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if raw.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    return None


def upstream_image(tree, socket, seen=None, depth=0):
    """Conservative graph walk: identifiable Image Texture only; no shader guessing."""
    if depth > 5 or not socket:
        return None
    seen = set() if seen is None else seen
    for link in tree.links:
        if link.to_socket != socket or not getattr(link, 'is_valid', True):
            continue
        n = link.from_node
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.type == 'TEX_IMAGE' and n.image:
            return n.image, getattr(link.from_socket, 'name', 'Color')
        if n.type in ('NORMAL_MAP', 'SEPARATE_COLOR', 'MIX_RGB', 'RGBTOBW', 'REROUTE', 'MAPPING'):
            for inp in n.inputs:
                result = upstream_image(tree, inp, seen, depth + 1)
                if result:
                    return result
    return None


def material_maps(mat):
    mapping = {}
    if not mat.use_nodes:
        return mapping
    tree = mat.node_tree
    for node in tree.nodes:
        if node.type != 'BSDF_PRINCIPLED':
            continue
        keys = {'Base Color': 'baseColor', 'Roughness': 'roughness',
                'Metallic': 'metallic', 'Normal': 'normal',
                'Emission Color': 'emissive', 'Alpha': 'opacity'}
        for socket_name, role in keys.items():
            port = node.inputs.get(socket_name)
            if port:
                image_info = upstream_image(tree, port)
                if image_info:
                    mapping[role] = image_info[0]
        break
    return mapping


def fbx_material_alias(index, source_name):
    """Lossless manifest identity: ASCII-only FBX-safe name for this material slot.

    Do not rely on FBX's locale/version-specific FBXASC escape sequences.
    The original user-facing material name is retained separately in the sidecar.
    """
    if index < 0 or index > 9999:
        raise ValueError('FBX material slot count outside supported range')
    digest = hashlib.sha256(source_name.encode('utf-8')).hexdigest()[:12].upper()
    return f'MSMATP09{index:04d}{digest}'


def main():
    src, output = options(sys.argv)
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if src.suffix.lower() in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=str(src), import_pack_images=True)
    else:
        bpy.ops.wm.obj_import(filepath=str(src))
    textures = output / 'textures'
    textures.mkdir(exist_ok=True)
    warnings = []
    mats = []
    saved = {}
    # Allocate aliases before renaming anything so pre-existing material names
    # cannot collide with new names. This process runs only in headless Blender.
    originals = [(mat, mat.name) for mat in bpy.data.materials]
    occupied = {name for _, name in originals}
    aliases = []
    for index, (_mat, original_name) in enumerate(originals):
        alias = fbx_material_alias(index, original_name)
        # Collision is unlikely, but exact user material names take precedence.
        while alias in occupied:
            alias = fbx_material_alias(index, original_name + '#' + alias)
        occupied.add(alias)
        aliases.append(alias)
    for (mat, original_name), alias in zip(originals, aliases):
        links = {}
        for role, img in material_maps(mat).items():
            raw = image_bytes(img)
            ext = encoded_format(raw) if raw else None
            if not ext:
                warnings.append(f'NO_ORIGINAL_IMAGE_BYTES: {original_name} / {role}')
                continue
            sha = hashlib.sha256(raw).hexdigest()
            file = textures / (sha[:24] + ext)
            if not file.exists():
                file.write_bytes(raw)
            saved[sha] = {'name': file.name, 'sha256': sha, 'size': len(raw)}
            links[role] = file.name
        mats.append({'name': original_name, 'fbx_name': alias, 'textures': links})
    # Stable temporary FBX labels preserve the exact sidecar map even for
    # Unicode, spaces, Maya-reserved characters, or FBXASC escape sequences.
    for (mat, _original_name), alias in zip(originals, aliases):
        mat.name = alias
        if mat.name != alias:
            raise RuntimeError('FBX material alias collision: cannot remap safely')
    fbx = output / 'import.fbx'
    bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=False, path_mode='STRIP',
                             embed_textures=False, add_leaf_bones=False, bake_anim=False,
                             use_mesh_modifiers=True)
    result = {
        'format': 'maya-fbx-bridge-v2', 'source': src.name, 'generated_fbx': fbx.name,
        'source_sha256': hashlib.sha256(src.read_bytes()).hexdigest(),
        'images': list(saved.values()), 'materials': mats,
        'warnings': ['FBX intermediary: topology/shader fidelity not guaranteed'] + warnings,
        'conversion': 'PARTIAL',
    }
    (output / 'material_manifest.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('MESH_SCOUT_MAYA_CONVERT_OK ' + json.dumps({
        'materials': len(mats), 'images': len(saved), 'warnings': len(warnings)
    }))


if __name__ == '__main__':
    main()
