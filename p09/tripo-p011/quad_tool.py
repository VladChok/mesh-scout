"""Decode authored GLB polygon fans into an independent editable OBJ copy."""
import argparse
from collections import Counter
import hashlib
from itertools import groupby
import json
from pathlib import Path

from compare import MAX_BYTES, glb_document, read_profile


def authored_polygons(triangles, partial=False):
    polygons = []
    rejected = 0
    for _, sequence in groupby(triangles, key=lambda face: face[0]):
        group = list(sequence)
        polygon = list(group[0])
        for _, b, c in group[1:]:
            if polygon[-1] != b or c in polygon:
                if not partial:
                    raise ValueError('Маркированная группа треугольников расходится с исходным контуром')
                polygons.extend(group)
                rejected += len(group)
                break
            polygon.append(c)
        else:
            polygons.append(polygon)
    return polygons, rejected


def source_materials(doc, binary, folder):
    lines = []
    for index, material in enumerate(doc.get('materials', [])):
        lines.extend((f'newmtl Material_{index}', 'illum 2'))
        pbr = material.get('pbrMetallicRoughness', {})
        rgba = pbr.get('baseColorFactor', [1, 1, 1, 1])
        lines.extend(('Kd ' + ' '.join(str(v) for v in rgba[:3]), f'd {rgba[3]}'))
        texture = pbr.get('baseColorTexture')
        if texture and texture.get('texCoord', 0) == 0:
            image = doc['images'][doc['textures'][texture['index']]['source']]
            view = doc['bufferViews'][image['bufferView']]
            start = view.get('byteOffset', 0)
            payload = binary[start:start + view['byteLength']]
            suffix = {'image/png': '.png', 'image/jpeg': '.jpg'}.get(image['mimeType'])
            if not suffix or len(payload) != view['byteLength']:
                raise ValueError('Формат вложенной BaseColor не поддерживается в OBJ')
            name = hashlib.sha256(payload).hexdigest() + suffix
            destination = folder / name
            if not destination.exists():
                destination.write_bytes(payload)
            lines.append('map_Kd ' + name)
        lines.append('')
    (folder / 'model.mtl').write_text('\n'.join(lines), encoding='utf-8')


def export(source, output, partial=False, smart=False):
    if source.stat().st_size > MAX_BYTES:
        raise ValueError('Максимальный размер GLB 32 МиБ')
    raw = source.read_bytes()
    doc, binary = glb_document(raw)
    parts = read_profile(raw, doc, binary)
    if smart and partial:
        raise ValueError('Выберите Smart Quads или частичное чтение авторских контуров')
    from smart_quads import pairs
    prepared, skipped, smart_count = [], 0, 0
    for part in parts:
        primitive = doc['meshes'][part['mesh_index']]['primitives'][part['primitive_index']]
        marker = primitive.get('extensions', {}).get('FB_ngon_encoding')
        if smart:
            polys, count = pairs(part)
            smart_count += count
            rejected = 0
        else:
            polys, rejected = authored_polygons(part['triangles'], partial) if marker == {} else (part['triangles'], 0)
        skipped += rejected
        prepared.append((part, polys, marker == {}))
    if not smart and not any(marked for _, _, marked in prepared):
        raise ValueError('В GLB нет маркера исходных полигонов FB_ngon_encoding')
    output.mkdir()
    source_materials(doc, binary, output)
    counts = Counter()
    with (output / 'model.obj').open('x', encoding='utf-8', newline='\n') as stream:
        print('# Mesh Scout · authored polygons in glTF metres', 'mtllib model.mtl', sep='\n', file=stream)
        v_offset = uv_offset = n_offset = 1
        for index, (part, polygons, _marked) in enumerate(prepared, 1):
            pos, uv, normals = (part[key] for key in ('positions', 'uvs', 'normals'))
            print(f'o Part_{index}', f'g Part_{index}', sep='\n', file=stream)
            obj_uv = [(u, 1.0-v) for u,v in uv] if uv is not None else None
            for prefix, values in (('v', pos), ('vt', obj_uv), ('vn', normals)):
                for value in values or []:
                    print(prefix, ' '.join(format(n, '.10g') for n in value), file=stream)
            if part['material'] is not None:
                print(f'usemtl Material_{part["material"]}', file=stream)
            for face in polygons:
                counts[len(face)] += 1
                ordered = list(reversed(face)) if part['is_reflected'] else face
                if uv or normals:
                    entries = ['/'.join([str(v_offset + i), str(uv_offset + i) if uv else '',
                                         str(n_offset + i) if normals else '']).rstrip('/') for i in ordered]
                else:
                    entries = [str(v_offset + i) for i in ordered]
                print('f', ' '.join(entries), file=stream)
            v_offset += len(pos)
            uv_offset += len(uv or [])
            n_offset += len(normals or [])
    report = {'source_sha256': hashlib.sha256(raw).hexdigest(),
              'mode': 'SMART_COMPATIBLE_PAIRS' if smart else 'PARTIAL_AUTHORED_FAN_CONTOURS' if skipped else 'AUTHORED_FAN_CONTOURS',
              'parts': len(prepared), 'triangles': counts[3], 'quads': counts[4],
              'unverified_fan_triangles_preserved': skipped,
              'smart_pairs': smart_count,
              'other_polygons': sum(count for sides, count in counts.items() if sides > 4),
              'rendered_triangles_in_source': sum(len(p['triangles']) for p, _, _ in prepared),
              'obj_sha256': hashlib.sha256((output / 'model.obj').read_bytes()).hexdigest(),
              'material_scope': 'BaseColor PNG/JPEG, UV0 and corner normals. Renderer triangulation is DCC-specific.'}
    (output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


def gui():
    import os
    import tkinter as tk
    from tkinter import filedialog, messagebox
    from uuid import uuid4

    window = tk.Tk()
    window.withdraw()
    source = filedialog.askopenfilename(title='Исходный GLB или WebGL-захват', filetypes=[('GLB', '*.glb')])
    if source:
        root = Path(os.environ['LOCALAPPDATA']) / 'MeshScout' / 'p011-quads'
        root.mkdir(parents=True, exist_ok=True)
        output = root / str(uuid4())
        smart = messagebox.askyesno('Mesh Scout · Квады', 'Подобрать совместимые пары для захвата?\n\n«Нет» читает авторские контуры GLB.')
        try:
            report = export(Path(source), output, smart=smart)
            messagebox.showinfo('Mesh Scout · Квады', f'{report["quads"]} квадов · {report["triangles"]} треугольников\n{output}')
            os.startfile(output)
        except ValueError as error:
            if not smart and not output.exists() and messagebox.askyesno('Mesh Scout · HOLD',
                    str(error) + '\n\nЭкспортировать PARTIAL и сохранить сомнительные группы треугольниками?'):
                try:
                    report = export(Path(source), output, partial=True)
                    messagebox.showinfo('Mesh Scout · PARTIAL', f'{report["quads"]} квадов\n{output}')
                    os.startfile(output)
                except (ValueError, OSError, KeyError, IndexError) as failure:
                    messagebox.showerror('Mesh Scout · HOLD', str(failure))
        except (OSError, KeyError, IndexError) as error:
            messagebox.showerror('Mesh Scout · HOLD', str(error))
    window.destroy()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', nargs='?', type=Path)
    parser.add_argument('output', nargs='?', type=Path)
    parser.add_argument('--partial', action='store_true')
    parser.add_argument('--smart', action='store_true')
    args = parser.parse_args()
    if args.source and args.output:
        print(json.dumps(export(args.source, args.output, args.partial, args.smart), indent=2))
    elif not (args.source or args.output):
        gui()
    else:
        parser.error('Supply both source and output')
