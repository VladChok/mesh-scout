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
    if args.count('--clean-maya') > 1 or args.count('--raw-preserve') > 1 or ('--clean-maya' in args and '--raw-preserve' in args):
        raise ValueError('Repeated clean option')
    args = [a for a in args if a not in ('--clean-maya', '--raw-preserve')]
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


def _upstream_images(tree, socket, seen=None, depth=0):
    if depth > 5 or not socket:
        return {}
    seen = set() if seen is None else seen
    found = {}
    for link in tree.links:
        if link.to_socket != socket or not getattr(link, 'is_valid', True):
            continue
        n = link.from_node
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.type == 'TEX_IMAGE' and n.image:
            found[id(n.image)] = (n.image, getattr(link.from_socket, 'name', 'Color'))
        if n.type in ('NORMAL_MAP', 'SEPARATE_COLOR', 'MIX_RGB', 'MIX', 'RGBTOBW', 'REROUTE', 'MAPPING'):
            for inp in n.inputs:
                found.update(_upstream_images(tree, inp, seen, depth + 1))
    return found


def upstream_image(tree, socket, seen=None, depth=0):
    """One identifiable encoded image only, including modern glTF Mix nodes."""
    images = _upstream_images(tree, socket, seen, depth)
    return next(iter(images.values())) if len(images) == 1 else None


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


def omit_fbx_normal_connections(materials):
    """RAW retains verified image bytes but does not build a Maya bump graph."""
    for material in materials:
        if not material.use_nodes:
            continue
        tree = material.node_tree
        for node in tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                for link in tuple(node.inputs['Normal'].links):
                    tree.links.remove(link)


def fbx_material_alias(index, source_name):
    """Lossless manifest identity: ASCII-only FBX-safe name for this material slot.

    Do not rely on FBX's locale/version-specific FBXASC escape sequences.
    The original user-facing material name is retained separately in the sidecar.
    """
    if index < 0 or index > 9999:
        raise ValueError('FBX material slot count outside supported range')
    digest = hashlib.sha256(source_name.encode('utf-8')).hexdigest()[:12].upper()
    return f'MSMATP09{index:04d}{digest}'


def clean_source_attributes(src):
    """Do not call Blender-generated normals/UVs source-fidelity evidence."""
    if src.suffix.lower()=='.obj':
        faces=[line.split()[1:] for line in src.read_text('utf-8',errors='replace').splitlines()
               if line.startswith('f ')]
        return bool(faces) and all(len(v.split('/'))==3 and all(v.split('/')) for f in faces for v in f)
    raw=src.read_bytes()
    if src.suffix.lower()=='.glb':
        import struct
        if len(raw)<20 or raw[:4]!=b'glTF':
            return False
        size,kind=struct.unpack_from('<II',raw,12)
        if kind!=0x4e4f534a:
            return False
        raw=raw[20:20+size]
    doc=json.loads(raw)
    primitives=[p for m in doc.get('meshes',[]) for p in m.get('primitives',[])]
    return bool(primitives) and all(p.get('mode',4)==4 and
        {'POSITION','NORMAL','TEXCOORD_0'}.issubset(p.get('attributes',{})) for p in primitives)


def import_gltf_material_identities(bpy, src):
    """Capture glTF slot/label before Blender uniquifies duplicate/long names.

    Use the glTF importer's material hook, not a guess from Blender's '.001'
    suffix. The transient hook registration lives only in this headless process;
    no preferences are saved and registration is removed even if import fails.
    """
    import types
    identities = {}

    class MaterialIdentity:
        is_critical = True

        def gather_import_material_after_hook(self, source, vertex_color, material, gltf):
            index = next(i for i, item in enumerate(gltf.data.materials) if item is source)
            identities[material.as_pointer()] = {
                'name': source.name if source.name is not None else material.name,
                'source_material_index': index, 'blender_name': material.name,
            }

    key = '_mesh_scout_material_identity'
    if key in sys.modules or key in bpy.context.preferences.addons:
        raise RuntimeError('Material identity hook already registered')
    module = types.ModuleType(key)
    module.glTF2ImportUserExtension = MaterialIdentity
    sys.modules[key] = module
    addon = None
    try:
        addon = bpy.context.preferences.addons.new()
        addon.module = key
        bpy.ops.import_scene.gltf(filepath=str(src), import_pack_images=True)
    finally:
        if addon is not None:
            bpy.context.preferences.addons.remove(addon)
        sys.modules.pop(key, None)
    return identities


def raw_source_preflight(src):
    import struct
    raw = src.read_bytes()
    if src.suffix.lower() != '.glb' or len(raw) < 20 or raw[:4] != b'glTF':
        raise RuntimeError('RAW_SOURCE_HOLD')
    size, kind = struct.unpack_from('<II', raw, 12)
    doc = json.loads(raw[20:20+size]) if kind == 0x4e4f534a else {}
    primitives = [p for m in doc.get('meshes', []) for p in m.get('primitives', [])]
    if (not primitives or doc.get('skins') or doc.get('animations') or
        any(p.get('mode',4) != 4 or p.get('targets') or 'POSITION' not in p.get('attributes',{}) for p in primitives)):
        raise RuntimeError('RAW_STATIC_TRIANGLES_HOLD')
    # Mixed optional attributes are valid for editing-first import. Blender
    # retains each part's authored data; absence is reported, never invented.
    return doc


def main():
    clean = '--' in sys.argv and '--clean-maya' in sys.argv[sys.argv.index('--')+1:]
    raw_mode = '--' in sys.argv and '--raw-preserve' in sys.argv[sys.argv.index('--')+1:]
    src, output = options(sys.argv)
    source_doc = raw_source_preflight(src) if raw_mode else None
    primitives = [p for m in source_doc.get('meshes', []) for p in m.get('primitives', [])] if source_doc else []
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    identities = {}
    if src.suffix.lower() in ('.glb', '.gltf'):
        identities = import_gltf_material_identities(bpy, src)
    else:
        bpy.ops.wm.obj_import(filepath=str(src))
    clean_report = None
    if clean:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from mesh_scout_clean_blender import apply
        clean_report = apply(bpy) if clean_source_attributes(src) else {
            'status':'HOLD','meshes':[],
            'warnings':['CLEAN_SOURCE_ATTRIBUTES_HOLD: require source triangle positions, normals and UV0']}
        # Capture cameras/empties never enter the clean FBX deliverable.
        if clean_report['status'] == 'PASS':
            for obj in list(bpy.data.objects):
                if obj.type == 'MESH':
                    world = obj.matrix_world.copy()
                    obj.parent = None
                    obj.matrix_world = world
            for obj in list(bpy.data.objects):
                if obj.type != 'MESH':
                    bpy.data.objects.remove(obj, do_unlink=True)
    textures = output / 'textures'
    textures.mkdir(exist_ok=True)
    warnings = []
    mats = []
    saved = {}
    # Allocate aliases before renaming anything so pre-existing material names
    # cannot collide with new names. This process runs only in headless Blender.
    originals = [(mat, identities.get(mat.as_pointer(), {}).get('name', mat.name))
                 for mat in bpy.data.materials]
    occupied = {mat.name for mat, _ in originals}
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
        item = {'name': original_name, 'fbx_name': alias, 'textures': links}
        item.update(identities.get(mat.as_pointer(), {}))
        mats.append(item)
    # Stable temporary FBX labels preserve the exact sidecar map even for
    # Unicode, spaces, Maya-reserved characters, or FBXASC escape sequences.
    for (mat, _original_name), alias in zip(originals, aliases):
        mat.name = alias
        if mat.name != alias:
            raise RuntimeError('FBX material alias collision: cannot remap safely')
    raw_report = None
    if raw_mode:
        # Pre-FBX observations only. No welding, applying transforms, relocation,
        # renaming geometry or derivative GLB is performed in Raw mode.
        meshes = []
        for obj in bpy.context.scene.objects:
            if obj.type not in ('MESH', 'EMPTY') or obj.modifiers:
                raise RuntimeError('RAW_STATIC_TRIANGLES_HOLD')
            if obj.type != 'MESH':
                continue
            mesh = obj.data
            mesh.calc_loop_triangles()
            if any(len(p.vertices) != 3 for p in mesh.polygons) or len(mesh.vertices) > 2000000:
                raise RuntimeError('RAW_STATIC_TRIANGLES_HOLD')
            uv = mesh.uv_layers.active
            normal_matrix = obj.matrix_world.to_3x3().inverted().transposed()
            corners = []
            for tri in mesh.loop_triangles:
                material = obj.material_slots[tri.material_index].material if obj.material_slots else None
                face = []
                for loop_index in tri.loops:
                    point = obj.matrix_world @ mesh.vertices[mesh.loops[loop_index].vertex_index].co
                    normal = (normal_matrix @ mesh.corner_normals[loop_index].vector).normalized()
                    # Blender Z-up to Maya Y-up; centimetre API coordinates.
                    face.append({'p':[point.x*100, point.z*100, -point.y*100],
                        'n':[normal.x, normal.z, -normal.y],
                        'uv':list(uv.data[loop_index].uv) if uv else None})
                corners.append({'corners':face, 'material':material.name if material else None})
            meshes.append({'vertices':len(mesh.vertices),'triangles':corners,
                           'matrix_world_blender':[list(row) for row in obj.matrix_world]})
        raw_report = {'schema':'mesh-scout-raw-fbx-proof/v1','meshes':meshes,
            'source_attribute_coverage':{name:sum(name in p.get('attributes',{}) for p in primitives) for name in ('NORMAL','TEXCOORD_0')},
            'source_placement':[ {k:n[k] for k in ('mesh','children','matrix','translation','rotation','scale') if k in n}
                                for n in source_doc.get('nodes',[])],
            'source_has_normals':all('NORMAL' in p.get('attributes',{}) for p in primitives),
            'source_has_uv0':all('TEXCOORD_0' in p.get('attributes',{}) for p in primitives),
            'policy':'PRESERVE_NO_WELD_NO_WORLD_NORMALIZATION'}
        if any(0<count<len(primitives) for count in raw_report['source_attribute_coverage'].values()):
            warnings.append('RAW_MIXED_OPTIONAL_ATTRIBUTES: individual part attributes retained; complete fidelity not verified')
    if raw_mode:
        # Normal maps have already been extracted and hashed. FBX would turn
        # these edges into bump2d nodes that RAW intentionally rejects.
        omit_fbx_normal_connections(bpy.data.materials)
    fbx = output / 'import.fbx'
    bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=False, path_mode='STRIP',
                             embed_textures=False, add_leaf_bones=False, bake_anim=False,
                             use_mesh_modifiers=True,
                             **({'colors_type': 'LINEAR'} if clean else {}))
    result = {
        'format': 'maya-fbx-bridge-v2', 'source': src.name, 'generated_fbx': fbx.name,
        'source_sha256': hashlib.sha256(src.read_bytes()).hexdigest(), 'source_format': src.suffix.lower(),
        'images': list(saved.values()), 'materials': mats,
        'warnings': ['FBX intermediary: topology/shader fidelity not guaranteed'] + warnings,
        'conversion': 'PARTIAL',
    }
    if clean:
        # Geometry-only derivative. GLB re-splits shared indices at UV/normal
        # discontinuities by design; final connected topology is the FBX/Maya.
        working = output / 'clean_working.glb'
        bpy.ops.export_scene.gltf(filepath=str(working), export_format='GLB',
            export_materials='NONE', export_animations=False, export_cameras=False)
        result['clean_maya'] = clean_report
        result['working_glb_sha256'] = hashlib.sha256(working.read_bytes()).hexdigest()
        result['working_glb_stage'] = 'geometry_only_blender_derivative_uv_tuple_indexed'
        result['warnings'] += clean_report['warnings']
        result['weld_report'] = 'mesh_scout_weld_report.json'
        (output / result['weld_report']).write_text(json.dumps({
            **clean_report, 'source_asset_sha256':result['source_sha256'],
            'source_glb_sha256':result['source_sha256'] if src.suffix.lower()=='.glb' else None,
            'working_glb_sha256':result['working_glb_sha256'],
            'working_glb_stage':result['working_glb_stage']},indent=2),encoding='utf-8')
    if raw_mode:
        result['raw_preserve'] = raw_report
    (output / 'material_manifest.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('MESH_SCOUT_MAYA_CONVERT_OK ' + json.dumps({
        'materials': len(mats), 'images': len(saved), 'warnings': len(warnings)
    }))


if __name__ == '__main__':
    main()
