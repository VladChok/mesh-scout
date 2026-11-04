"""Mesh Scout converter, executed by Blender's bundled Python.

Usage:
 blender --background --factory-startup --disable-autoexec --python converter.py -- \
    --input capture.glb --out-dir converted --formats BLEND,FBX,OBJ,GLB
No pip, external binaries, or third-party libraries are needed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import traceback
import uuid
import zipfile
from datetime import datetime, timezone

try:
    from .watch_core import safe_slug, FORMATS
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from watch_core import safe_slug, FORMATS

ALLOWED_FORMATS = ('BLEND', 'GLB', 'FBX', 'OBJ', 'STL', 'USD')
IMPORTABLE = {'.glb', '.gltf', '.fbx', '.obj', '.stl', '.ply', '.dae', '.usd', '.usdc', '.usdz'}
ZIP_LIMIT_FILES = 180
ZIP_LIMIT_BYTES = 400 * 1024 * 1024
ZIP_MEMBER_LIMIT = 350 * 1024 * 1024


def parse_formats(raw: str) -> list[str]:
    choices = list(dict.fromkeys(s.strip().upper() for s in raw.split(',') if s.strip()))
    if not choices or any(c not in ALLOWED_FORMATS for c in choices):
        raise ValueError('Форматы: BLEND,GLB,FBX,OBJ,STL,USD. Нужен хотя бы один.')
    return choices


def safe_zip_member(name: str) -> Path:
    if not name or '\\' in name or ':' in name or name.startswith('/'):
        raise ValueError('Недопустимый путь в ZIP.')
    pure = PurePosixPath(name)
    if not pure.parts or any(p in ('..', '.', '') for p in pure.parts):
        raise ValueError('Выход из директории ZIP запрещён.')
    if len(str(pure)) > 230 or len(pure.parts) > 12:
        raise ValueError('Слишком длинный путь внутри ZIP.')
    return Path(*pure.parts)


def unpack_bundle(archive: Path, destination: Path) -> tuple[Path, dict]:
    """Extract an untrusted Mesh Scout asset bundle with traversal and size checks."""
    metadata: dict = {}
    entries: list[tuple[zipfile.ZipInfo, Path]] = []
    with zipfile.ZipFile(archive) as zf:
        infos = zf.infolist()
        if not infos or len(infos) > ZIP_LIMIT_FILES:
            raise ValueError('ZIP: слишком много файлов или пустой архив.')
        total = 0
        for info in infos:
            rel = safe_zip_member(info.orig_filename)
            if info.is_dir():
                continue
            if stat.S_IFMT(info.external_attr >> 16) == stat.S_IFLNK:
                raise ValueError('ZIP: символические ссылки запрещены.')
            total += info.file_size
            if info.file_size > ZIP_MEMBER_LIMIT or total > ZIP_LIMIT_BYTES:
                raise ValueError('ZIP: превышен лимит распакованного объёма.')
            entries.append((info, rel))
        destination.mkdir(parents=True, exist_ok=True)
        base = destination.resolve()
        for info, rel in entries:
            target = (destination / rel).resolve()
            if not target.is_relative_to(base):
                raise ValueError('ZIP: небезопасный путь.')
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open('wb') as dst:
                while part := src.read(1024 * 1024):
                    dst.write(part)
    manifest = destination / 'mesh-scout-manifest.json'
    if manifest.is_file():
        try:
            content = json.loads(manifest.read_text(encoding='utf-8'))
            if isinstance(content, dict):
                metadata = {k: content.get(k) for k in ('generator', 'page', 'source', 'partial', 'failures')}
                files = content.get('files') or []
                if isinstance(files, list) and files:
                    main = safe_zip_member(str(files[0].get('name', '')))
                    candidate = destination / main
                    if candidate.is_file() and candidate.suffix.lower() in IMPORTABLE:
                        return candidate, metadata
        except (ValueError, KeyError, TypeError, IndexError, UnicodeError):
            pass
    priorities = {'.glb': 0, '.gltf': 1, '.obj': 2, '.fbx': 3, '.usd': 4,
                  '.usdc': 5, '.usdz': 6, '.dae': 7, '.ply': 8, '.stl': 9}
    candidates = [p for p in destination.rglob('*') if p.is_file() and p.suffix.lower() in IMPORTABLE]
    if not candidates:
        raise ValueError('В ZIP нет подходящей 3D-модели.')
    return min(candidates, key=lambda p: (priorities[p.suffix.lower()], len(p.parts), p.name)), metadata


def import_model(bpy, input_path: Path, pack_images=True) -> None:
    suffix = input_path.suffix.lower()
    filepath = str(input_path)
    if suffix in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=filepath, import_pack_images=pack_images)
    elif suffix == '.fbx':
        bpy.ops.import_scene.fbx(filepath=filepath)
    elif suffix == '.obj':
        if hasattr(bpy.ops.wm, 'obj_import'):
            bpy.ops.wm.obj_import(filepath=filepath)
        else:
            bpy.ops.import_scene.obj(filepath=filepath)
    elif suffix == '.stl':
        if hasattr(bpy.ops.wm, 'stl_import'):
            bpy.ops.wm.stl_import(filepath=filepath)
        else:
            bpy.ops.import_mesh.stl(filepath=filepath)
    elif suffix == '.ply':
        if hasattr(bpy.ops.wm, 'ply_import'):
            bpy.ops.wm.ply_import(filepath=filepath)
        else:
            bpy.ops.import_mesh.ply(filepath=filepath)
    elif suffix == '.dae':
        bpy.ops.wm.collada_import(filepath=filepath)
    elif suffix in ('.usd', '.usdc', '.usdz'):
        bpy.ops.wm.usd_import(filepath=filepath)
    else:
        raise ValueError('Неподдерживаемый входной формат: ' + suffix)


def export_model(bpy, output: Path, fmt: str) -> None:
    filepath = str(output)
    if fmt == 'BLEND':
        # Store texture data inside .blend where Blender supports packing it.
        try:
            bpy.ops.file.pack_all()
        except Exception as exc:
            print('MESH_SCOUT_WARNING: texture packing:', exc)
        bpy.ops.wm.save_as_mainfile(filepath=filepath, compress=True)
    elif fmt == 'GLB':
        bpy.ops.export_scene.gltf(filepath=filepath, export_format='GLB')
    elif fmt == 'FBX':
        bpy.ops.export_scene.fbx(filepath=filepath, path_mode='COPY', embed_textures=True)
    elif fmt == 'OBJ':
        if hasattr(bpy.ops.wm, 'obj_export'):
            bpy.ops.wm.obj_export(filepath=filepath)
        else:
            bpy.ops.export_scene.obj(filepath=filepath, use_materials=True)
    elif fmt == 'STL':
        if hasattr(bpy.ops.wm, 'stl_export'):
            bpy.ops.wm.stl_export(filepath=filepath)
        else:
            bpy.ops.export_mesh.stl(filepath=filepath)
    elif fmt == 'USD':
        bpy.ops.wm.usd_export(filepath=filepath)
    else:
        raise ValueError('Неизвестный формат экспорта: ' + fmt)


def scene_stats(bpy) -> dict:
    objects = list(bpy.data.objects)
    meshes = [obj for obj in objects if obj.type == 'MESH']
    return {'objects': len(objects), 'meshes': len(meshes),
            'vertices': sum(len(obj.data.vertices) for obj in meshes),
            'faces': sum(len(obj.data.polygons) for obj in meshes),
            'materials': len(bpy.data.materials), 'images': len(bpy.data.images)}


def sha256_file(path: Path) -> str:
    hash_obj = hashlib.sha256()
    with path.open('rb') as f:
        while part := f.read(4 * 1024 * 1024):
            hash_obj.update(part)
    return hash_obj.hexdigest()


def convert(bpy, source: str | Path, destination: str | Path,
            formats: list[str]) -> dict:
    source = Path(source).expanduser().resolve()
    out_root = Path(destination).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() not in FORMATS:
        raise ValueError('Выбери существующую модель или Mesh Scout ZIP.')
    if not all(fmt in ALLOWED_FORMATS for fmt in formats) or not formats:
        raise ValueError('Неподдерживаемые форматы выхода.')
    if source.stat().st_size > ZIP_LIMIT_BYTES:
        raise ValueError('Размер входного файла больше 400 МБ.')
    out_root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    stem = source.stem
    if source.name.lower().startswith('mesh-scout-gpu-'):
        stem = stem.removeprefix('mesh-scout-gpu-')
    out_dir = out_root / (safe_slug(stem) + '-' + stamp + '-' + uuid.uuid4().hex[:6])
    out_dir.mkdir(parents=True, exist_ok=False)
    imported_path = source
    meta: dict = {}
    if source.suffix.lower() == '.zip':
        imported_path, meta = unpack_bundle(source, out_dir / 'source_files')
    # Each background conversion starts with a completely empty scene. Never touch
    # the user's open GUI .blend; no startup add-ons or Python autorun.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import_model(bpy, imported_path)
    stats = scene_stats(bpy)
    if not stats['meshes']:
        raise ValueError('Импорт завершился, но сетки не обнаружены.')
    try:
        bpy.context.scene['mesh_scout_source_file'] = source.name[:230]
        bpy.context.scene['mesh_scout_sha256'] = sha256_file(source)
        if isinstance(meta.get('source'), str):
            bpy.context.scene['mesh_scout_original_url'] = meta['source'][:500]
    except Exception:
        pass
    result = {'status': 'ok', 'source_file': source.name, 'sha256': sha256_file(source),
              'source_format': imported_path.suffix.lstrip('.').upper(),
              'blender_version': getattr(bpy.app, 'version_string', 'unknown'),
              'created_at': datetime.now(timezone.utc).isoformat(),
              'folder': str(out_dir), 'stats': stats, 'manifest': meta, 'files': {}, 'warnings': []}
    for fmt in formats:
        name = safe_slug(stem) + '.' + fmt.lower()
        output = out_dir / name
        try:
            export_model(bpy, output, fmt)
            if not output.exists() or output.stat().st_size == 0:
                raise RuntimeError('Экспортёр не создал файл.')
            result['files'][fmt] = str(output)
        except Exception as exc:
            result['warnings'].append(f'{fmt}: {str(exc)[:350]}')
            if output.exists() and output.stat().st_size == 0:
                output.unlink()
    (out_dir / 'mesh-scout-report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    if not result['files']:
        raise RuntimeError('Ни один формат не экспортирован: ' + '; '.join(result['warnings']))
    return result


def main(argv: list[str] | None = None) -> int:
    arg = argparse.ArgumentParser(description='Mesh Scout → Blender conversion')
    arg.add_argument('--input', required=True)
    arg.add_argument('--out-dir', required=True)
    arg.add_argument('--formats', default='BLEND,FBX')
    arg.add_argument('--report', default='')
    opts = arg.parse_args(argv)
    report_path = Path(opts.report) if opts.report else None
    try:
        import bpy  # only present in real Blender
        results = convert(bpy, opts.input, opts.out_dir, parse_formats(opts.formats))
        print('MESH_SCOUT_RESULT=' + json.dumps(results, ensure_ascii=False))
        if report_path:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
        return 0
    except Exception as exc:
        msg = {'status': 'error', 'message': str(exc), 'traceback': traceback.format_exc()[-4500:]}
        print('MESH_SCOUT_ERROR=' + json.dumps(msg, ensure_ascii=False), file=sys.stderr)
        if report_path:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(json.dumps(msg, ensure_ascii=False, indent=2), encoding='utf-8')
        return 1


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    sys.exit(main(args))
