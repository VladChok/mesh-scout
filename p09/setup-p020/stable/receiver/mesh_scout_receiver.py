"""Bounded loopback transport. No bpy, URL fetching, or subprocesses here."""
import hashlib
import base64
import hmac
import json
import queue
import re
import secrets
import socket
import shutil
import stat
import struct
import tempfile
import threading
import time
import zipfile
import uuid
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

LIMIT = 32 * 1024 * 1024
GLB_LIMIT = 128 * 1024 * 1024
IMAGE_BYTES_LIMIT = 64 * 1024 * 1024
IMAGE_AXIS_LIMIT = 8192
IMAGE_MEMORY_LIMIT = 256 * 1024 * 1024
CHUNK = 256 * 1024
MAX_FILES = 150

# Closed vocabulary: only deterministic image-validation refusals can become
# proof of a rejected upload. Network/checksum/storage/runtime errors stay HOLD.
PAYLOAD_REJECTION_CODES = {
    'Image dimension/memory limit': 'PAYLOAD_IMAGE_LIMIT',
    'Decoded image memory budget': 'PAYLOAD_IMAGE_BUDGET',
    'Encoded image reference budget': 'PAYLOAD_IMAGE_BUDGET',
    'Embedded image size limit': 'PAYLOAD_IMAGE_BYTES_LIMIT',
}


def review_provenance(value):
    """Closed, bounded *untrusted* selection metadata; never authorization."""
    fields = {'schema', 'session_id', 'engine', 'selected_indices', 'selected_names',
              'selected_count', 'triangles', 'texture_count'}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError('Invalid review provenance fields')
    if len(json.dumps(value, ensure_ascii=False).encode('utf-8')) > 8192:
        raise ValueError('Review provenance size limit')
    if value['schema'] != 'mesh-scout-review/v1' or value['engine'] != 'webglripper-1.3.2':
        raise ValueError('Unsupported review provenance')
    try:
        session = str(uuid.UUID(value['session_id']))
    except (ValueError, TypeError, AttributeError):
        raise ValueError('Invalid review session') from None
    if session != value['session_id']:
        raise ValueError('Noncanonical review session')
    indices, names = value['selected_indices'], value['selected_names']
    if (not isinstance(indices, list) or not 1 <= len(indices) <= 128 or
        any(type(i) is not int or not 0 <= i <= 2**31-1 for i in indices) or
        len(set(indices)) != len(indices)):
        raise ValueError('Invalid review selection')
    if not isinstance(names, list) or len(names) != len(indices):
        raise ValueError('Invalid review names')
    for name in names:
        if (not isinstance(name, str) or not 1 <= len(name) <= 96 or
            any(unicodedata.category(c).startswith('C') or c in '/\\:' for c in name)):
            raise ValueError('Unsafe review name')
    for key, low, high in [('selected_count', 1, 128), ('triangles', 1, 2000000), ('texture_count', 0, 150)]:
        if type(value[key]) is not int or not low <= value[key] <= high:
            raise ValueError('Invalid review count')
    if value['selected_count'] != len(indices):
        raise ValueError('Inconsistent review selection count')
    return json.loads(json.dumps(value))


def import_options(meta):
    options = {}
    if 'clean_maya' in meta:
        if type(meta['clean_maya']) is not bool:
            raise ValueError('clean_maya must be boolean')
        options['clean_maya'] = meta['clean_maya']
    if 'maya_mode' in meta:
        if meta['maya_mode'] != 'raw_preserve' or meta.get('clean_maya') is True:
            raise ValueError('Invalid or contradictory Maya mode')
        if meta.get('kind') != 'glb':
            raise ValueError('Raw preserve requires GLB')
        options['maya_mode'] = 'raw_preserve'
    if 'asset_name' in meta:
        if not isinstance(meta['asset_name'], str) or not 1 <= len(meta['asset_name']) <= 160:
            raise ValueError('Invalid asset name')
        options['asset_name'] = meta['asset_name']
    if 'review_provenance' in meta:
        options['review_provenance'] = review_provenance(meta['review_provenance'])
        options['review_provenance_trust'] = 'UNTRUSTED_SELECTION_METADATA_NOT_AUTHORIZATION'
    return options


def validate_image(data):
    if len(data) > IMAGE_BYTES_LIMIT:
        raise ValueError('Embedded image size limit')
    pixel_bytes = 4  # RGBA8 minimum for the incoming raster, not peak importer memory.
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        if len(data) < 33 or data[8:16] != b'\x00\x00\x00\rIHDR':
            raise ValueError('Malformed PNG header')
        width, height = struct.unpack('>II', data[16:24])
        depth, color, compression, filtering, interlace = data[24:29]
        depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
        if depth not in depths.get(color, ()) or compression or filtering or interlace > 1:
            raise ValueError('Malformed PNG header')
        channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
        pixel_bytes = max(pixel_bytes, (depth * channels + 7) // 8)
    elif data.startswith(b'\xff\xd8'):
        at = 2
        width = height = 0
        while at + 9 < len(data):
            if data[at] != 255:
                break
            marker = data[at+1]
            if marker == 255:
                at += 1
                continue
            size = struct.unpack('>H', data[at+2:at+4])[0]
            if marker in (0xc0, 0xc1, 0xc2):
                depth, channels = data[at+4], data[at+9]
                if not depth or not channels or size != 8 + 3 * channels or at + 2 + size > len(data):
                    raise ValueError('Malformed JPEG frame header')
                height, width = struct.unpack('>HH', data[at+5:at+9])
                pixel_bytes = max(pixel_bytes, ((depth + 7) // 8) * channels)
                break
            if size < 2:
                break
            at += 2 + size
    else:
        raise ValueError('Unsupported image: only PNG/JPEG supported by direct bridge')
    image_memory = width * height * pixel_bytes
    if not width or not height or width > IMAGE_AXIS_LIMIT or height > IMAGE_AXIS_LIMIT or image_memory > IMAGE_MEMORY_LIMIT:
        raise ValueError('Image dimension/memory limit')
    return image_memory


class _ImageBudget:
    def __init__(self):
        self.encoded = 0
        self.decoded = 0

    def reserve(self, size):
        if size > IMAGE_BYTES_LIMIT:
            raise ValueError('Embedded image size limit')
        self.encoded += size
        if self.encoded > GLB_LIMIT:
            raise ValueError('Encoded image reference budget')

    def inspect(self, data):
        self.decoded += validate_image(data)
        if self.decoded > IMAGE_MEMORY_LIMIT:
            raise ValueError('Decoded image memory budget')


def relative(name):
    if not isinstance(name, str) or not name or len(name) > 200 or '\\' in name or ':' in name:
        raise ValueError('Unsafe asset path')
    name = unquote(name)
    if ':' in name or '\\' in name:
        raise ValueError('Unsafe encoded path')
    p = PurePosixPath(name)
    if p.is_absolute() or '..' in p.parts or name.endswith('/'):
        raise ValueError('Unsafe asset path')
    for part in p.parts:
        if part.rstrip(' .') != part or re.search(r'[\x00-\x1f<>"|?*]', part) or re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?', part, re.I):
            raise ValueError('Unsafe Windows asset path')
    return p


def _validate_accessor_counts(doc):
    """Keep 2M vertex elements; triangle-only unsigned indices may need 3x that count."""
    accessors = doc.get('accessors', [])
    other_refs, triangle_refs = set(), set()
    triangles = 0
    def reference(value):
        if type(value) is not int or not 0 <= value < len(accessors):
            raise ValueError('Invalid accessor reference')
        return value
    for mesh in doc.get('meshes', []):
        for primitive in mesh.get('primitives', []):
            attributes = primitive.get('attributes', {})
            if not isinstance(attributes, dict):
                raise ValueError('Invalid primitive attributes')
            other_refs.update(reference(v) for v in attributes.values())
            for target in primitive.get('targets', []):
                other_refs.update(reference(v) for v in target.values())
            if primitive.get('mode', 4) != 4:
                if 'indices' in primitive:
                    other_refs.add(reference(primitive['indices']))
                continue
            if 'indices' in primitive:
                index = reference(primitive['indices'])
                triangle_refs.add(index)
            elif 'POSITION' in attributes:
                index = reference(attributes['POSITION'])
            else:
                continue
            count = accessors[index].get('count')
            if type(count) is not int or count < 0 or count % 3:
                raise ValueError('Invalid triangle element count')
            triangles += count // 3
            if triangles > 2000000:
                raise ValueError('Triangle count limit')
    for animation in doc.get('animations', []):
        for sampler in animation.get('samplers', []):
            for name in ('input', 'output'):
                if name in sampler:
                    other_refs.add(reference(sampler[name]))
    for skin in doc.get('skins', []):
        if 'inverseBindMatrices' in skin:
            other_refs.add(reference(skin['inverseBindMatrices']))
    for index, accessor in enumerate(accessors):
        triangle_indices = (index in triangle_refs and index not in other_refs
                            and accessor.get('type') == 'SCALAR'
                            and accessor.get('componentType') in (5121, 5123, 5125)
                            and 'bufferView' in accessor and 'sparse' not in accessor)
        count = accessor.get('count')
        if type(count) is not int or count < 0 or count > (6000000 if triangle_indices else 2000000):
            raise ValueError('Accessor count limit')


def validate_gltf(doc, base, resources, budget=None, *, embedded_bin=False, inspect_external=None):
    if not isinstance(doc, dict) or doc.get('asset', {}).get('version') != '2.0':
        raise ValueError('Invalid glTF 2.0')
    for field, cap in [('meshes', 320), ('images', 150), ('textures', 150), ('materials', 512), ('buffers', 150), ('nodes', 2000), ('accessors', 10000), ('bufferViews', 10000)]:
        if len(doc.get(field, [])) > cap:
            raise ValueError('Too many ' + field)
    unsupported = {'KHR_draco_mesh_compression', 'EXT_meshopt_compression', 'KHR_texture_basisu'}
    used = set(doc.get('extensionsUsed', [])) | set(doc.get('extensionsRequired', []))
    for extension in unsupported:
        if extension in used or ('"' + extension + '"') in json.dumps(doc):
            raise ValueError('HOLD: unsupported/unverified codec ' + extension)
    for view in doc.get('bufferViews', []):
        index = view.get('buffer')
        if not isinstance(index, int) or index < 0 or index >= len(doc.get('buffers', [])):
            raise ValueError('Invalid buffer index')
        start, length = view.get('byteOffset', 0), view.get('byteLength')
        if not isinstance(start, int) or not isinstance(length, int) or start < 0 or length < 1 or start + length > doc['buffers'][index].get('byteLength', 0):
            raise ValueError('Buffer view outside declared buffer')
    for accessor in doc.get('accessors', []):
        if 'bufferView' not in accessor:
            continue  # Sparse/zero-initialized accessors are delegated to Blender.
        index = accessor['bufferView']
        if not isinstance(index, int) or index < 0 or index >= len(doc.get('bufferViews', [])):
            raise ValueError('Invalid accessor bufferView')
        component = {5120:1,5121:1,5122:2,5123:2,5125:4,5126:4}.get(accessor.get('componentType'))
        dims = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT2':4,'MAT3':9,'MAT4':16}.get(accessor.get('type'))
        if not component or not dims:
            raise ValueError('Invalid accessor layout')
        element = component * dims
        if accessor['type'] in ('MAT2','MAT3'):
            columns = 2 if accessor['type']=='MAT2' else 3
            element = ((component*columns+3)//4)*4*columns
        view = doc['bufferViews'][index]
        offset, count = accessor.get('byteOffset',0), accessor.get('count',0)
        stride = view.get('byteStride',element)
        if not all(isinstance(x,int) for x in (offset,count,stride)) or offset<0 or count<0 or stride<element or offset + max(0,count-1)*stride + (element if count else 0)>view['byteLength']:
            raise ValueError('Accessor outside bufferView')
    _validate_accessor_counts(doc)
    missing = []
    if budget is None:
        budget = _ImageBudget()
    previous_image_memory = budget.decoded
    inline_buffers = {}
    for field in ('buffers', 'images'):
        for index, item in enumerate(doc.get(field, [])):
            uri = item.get('uri')
            if uri and uri.startswith('data:'):
                if ';base64,' not in uri or len(uri) > LIMIT * 1.4:
                    raise ValueError('Unsupported data URI')
                raw = base64.b64decode(uri.split(',', 1)[1], validate=True)
                if field == 'buffers':
                    if len(raw) < item.get('byteLength', 0):
                        raise ValueError('Truncated data URI buffer')
                    inline_buffers[index] = raw
                else:
                    budget.reserve(len(raw))
                    budget.inspect(raw)
            elif uri:
                name = str(base / relative(uri))
                if name not in resources:
                    missing.append(name)
    # Never allow Blender's importer to fetch external URLs or resolve local paths.
    if missing:
        raise ValueError('Missing dependency: ' + missing[0][:100])
    views = doc.get('bufferViews', [])
    for image in doc.get('images', []):
        uri = image.get('uri')
        if 'bufferView' not in image:
            if uri and not uri.startswith('data:') and inspect_external:
                inspect_external(str(base / relative(uri)), 0, None)
            continue
        index = image['bufferView']
        if uri is not None or type(index) is not int or not 0 <= index < len(views):
            raise ValueError('Invalid image bufferView')
        view = views[index]
        owner, start, size = view['buffer'], view.get('byteOffset', 0), view['byteLength']
        if any(type(v) is not int for v in (owner, start, size)):
            raise ValueError('Invalid image bufferView')
        if owner in inline_buffers:
            budget.reserve(size)
            budget.inspect(inline_buffers[owner][start:start + size])
        else:
            resource = doc['buffers'][owner].get('uri')
            if resource and inspect_external:
                inspect_external(str(base / relative(resource)), start, size)
            elif resource or owner != 0 or not embedded_bin:
                raise ValueError('Missing image buffer')
    return budget.decoded - previous_image_memory


def validate_glb(path, budget=None):
    size = path.stat().st_size
    if size > GLB_LIMIT:
        raise ValueError('GLB payload size limit')
    with path.open('rb') as f:
        header = f.read(20)
        if len(header) != 20:
            raise ValueError('Malformed GLB header')
        magic, version, length, jsonlen, kind = struct.unpack('<5I', header)
        if magic != 0x46546C67 or version != 2 or length != size or kind != 0x4E4F534A or jsonlen > min(size - 20, 4 * 1024 * 1024) or jsonlen % 4:
            raise ValueError('Malformed GLB length/chunk')
        doc = json.loads(f.read(jsonlen))
        if budget is None:
            budget = _ImageBudget()
        remaining = size - 20 - jsonlen
        validate_gltf(doc, PurePosixPath('.'), set(), budget, embedded_bin=bool(remaining))
        if remaining:
            chunk = f.read(8)
            if len(chunk) != 8:
                raise ValueError('Malformed BIN chunk')
            n, kind = struct.unpack('<2I', chunk)
            if kind != 0x004E4942 or n != remaining - 8 or n % 4:
                raise ValueError('Malformed BIN length')
            declared = doc.get('buffers',[{}])[0].get('byteLength',0)
            if not isinstance(declared,int) or not declared<=n<=declared+3:
                raise ValueError('BIN size differs from glTF metadata')
            bin_at = f.tell()
            for view in doc.get('bufferViews', []):
                if doc['buffers'][view['buffer']].get('uri'):
                    continue
                start, length = view.get('byteOffset', 0), view.get('byteLength', 0)
                if not isinstance(start, int) or not isinstance(length, int) or min(start, length) < 0 or start + length > n:
                    raise ValueError('Buffer view outside BIN')
            for image in doc.get('images', []):
                if 'bufferView' in image:
                    view = doc['bufferViews'][image['bufferView']]
                    if doc['buffers'][view['buffer']].get('uri'):
                        continue
                    budget.reserve(view['byteLength'])
                    f.seek(bin_at + view.get('byteOffset', 0))
                    budget.inspect(f.read(view['byteLength']))
    return doc


def validate_payload(path, kind, folder):
    if kind == 'glb':
        doc = validate_glb(path)
        return path, [str(w)[:180] for w in doc.get('extras', {}).get('meshScoutWarnings', [])[:20]]
    if kind != 'zip':
        raise ValueError('Unsupported payload')
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        if not infos or len(infos) > MAX_FILES:
            raise ValueError('ZIP file count')
        total = 0
        names = set()
        folded_names = set()
        budget = _ImageBudget()
        for i in infos:
            name = str(relative(i.orig_filename))
            if name.casefold() in folded_names or stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG) or i.flag_bits & 1:
                raise ValueError('ZIP duplicate/link/encrypted file')
            names.add(name)
            folded_names.add(name.casefold())
            total += i.file_size
            if total > LIMIT or i.file_size > LIMIT or i.file_size > max(i.compress_size, 1) * 100:
                raise ValueError('ZIP expanded size/ratio')
        if 'mesh-scout-manifest.json' not in names:
            raise ValueError('Missing manifest')
        if z.getinfo('mesh-scout-manifest.json').file_size > 65536:
            raise ValueError('Manifest size')
        manifest = json.loads(z.read('mesh-scout-manifest.json'))
        root = str(relative(manifest.get('root_asset')))
        if root not in names:
            raise ValueError('Missing root asset')
        # ZIP expansion is bounded at 32 MiB. Cache backing buffers to avoid repeated decompression
        # of large prefixes for multiple image views. Charge each semantic image independently.
        cached_buffers, checked_images, referenced_images = {}, set(), set()
        def inspect_external(name, start, size):
            info = z.getinfo(name)
            if size is None:
                if name in checked_images and name not in referenced_images:
                    referenced_images.add(name)
                    return
                referenced_images.add(name)
                checked_images.add(name)
                size = info.file_size
            if start + size > info.file_size:
                raise ValueError('Truncated image buffer')
            budget.reserve(size)
            if name not in cached_buffers:
                cached_buffers[name] = z.read(info)
            budget.inspect(cached_buffers[name][start:start + size])
        # Inspect before extracting; permit only passive model dependencies.
        for i in infos:
            suffix = PurePosixPath(i.filename).suffix.lower()
            if suffix not in {'.json', '.gltf', '.glb', '.bin', '.obj', '.mtl', '.png', '.jpg', '.jpeg', '.webp', '.source'}:
                raise ValueError('Unsupported bundle entry')
            if suffix in ('.png', '.jpg', '.jpeg', '.webp') and i.filename not in checked_images:
                budget.reserve(i.file_size)
            data = z.read(i)
            if suffix == '.gltf':
                doc = json.loads(data)
                base = PurePosixPath(i.filename).parent
                validate_gltf(doc, base, names, budget, inspect_external=inspect_external)
                for buffer in doc.get('buffers',[]):
                    uri = buffer.get('uri','')
                    if uri and not uri.startswith('data:') and z.getinfo(str(base/relative(uri))).file_size<buffer.get('byteLength',0):
                        raise ValueError('Truncated BIN dependency')
            elif suffix in ('.obj', '.mtl'):
                for line in data.decode('utf-8').splitlines():
                    bits = line.strip().split()
                    if bits and (bits[0].lower() == 'mtllib' or bits[0].lower().startswith('map_') or bits[0].lower() in ('bump', 'disp', 'norm', 'refl')):
                        # Resolve ../textures from materials, but never outside package.
                        from posixpath import normpath
                        raw = bits[-1]
                        if ':' in raw or '\\' in raw or raw.startswith('/'):
                            raise ValueError('Unsafe material reference')
                        ref = normpath(str(PurePosixPath(i.filename).parent / raw))
                        relative(ref)
                        if ref not in names:
                            raise ValueError('Missing material dependency')
            elif suffix in ('.png', '.jpg', '.jpeg', '.webp') and i.filename not in checked_images:
                budget.inspect(data)
                checked_images.add(i.filename)
            target = (folder / i.filename).resolve()
            if not target.is_relative_to(folder.resolve()):
                raise ValueError('ZIP path escapes destination')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        model = folder / root
        if model.suffix == '.glb':
            validate_glb(model, budget)
        elif model.suffix not in ('.gltf', '.obj'):
            raise ValueError('Unsupported root asset')
        return model, [str(w)[:160] for w in manifest.get('warnings', [])[:20]]


class Receiver:
    def __init__(self, origin, token, port=17553, import_root=None):
        if not re.fullmatch(r'chrome-extension://[a-p]{32}', origin) or len(token) < 32:
            raise ValueError('Pair the exact Chrome extension ID first')
        self.origin, self.token = origin, token
        self.root = Path(tempfile.mkdtemp(prefix='mesh-scout-bridge-'))
        self.import_root = Path(import_root).expanduser().resolve() if import_root else None
        self.jobs, self.uploads = {}, {}
        self.queue = queue.Queue(maxsize=5)
        self.lock = threading.RLock()
        self.attempts = []
        self.recovery_instance = str(uuid.uuid4())
        self.recovery_activity_epoch = 0
        self.recovery_mailbox = queue.Queue(maxsize=1)
        self.recovery_seen = set()
        self.recovery_attempt = None
        self.recovery_phases = set()
        self.retirement_v2 = {}
        self.retirement_v2_seen = set()
        self.retirement_seen = set()
        self.retirement_attempt = None
        self.retirement_phases = set()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass  # Never log auth headers, payloads or query strings.

            def setup(self):
                super().setup()
                self.connection.settimeout(10)

            def reply(self, code, value):
                raw = json.dumps(value).encode()
                self.send_response(code)
                if self.headers.get('Origin') == owner.origin:
                    self.send_header('Access-Control-Allow-Origin', owner.origin)
                    self.send_header('Vary', 'Origin')
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                self.wfile.write(raw)

            def do_OPTIONS(self):
                if self.headers.get('Origin') != owner.origin:
                    return self.reply(403, {'error': 'Origin rejected'})
                self.send_response(204)
                self.send_header('Access-Control-Allow-Origin', owner.origin)
                self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT')
                self.send_header('Access-Control-Allow-Headers', 'Authorization, Content-Type, X-Offset')
                self.end_headers()

            def dispatch(self):
                # This exact capability never falls through to expire(), job routes or scripts.
                if self.path.startswith('/v1/recovery'):
                    if self.path != '/v1/recovery/idle-witness':return self.reply(404, {'error':'MACHINE_ENDPOINT_HOLD'})
                    if any(len(self.headers.get_all(n,[]))!=1 for n in ('Host','Origin','Authorization')) or self.headers.get('Host') != f'127.0.0.1:{owner.server.server_port}' or self.headers.get('Origin') != owner.origin or not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + owner.token):
                        return self.reply(403, {'error':'MACHINE_AUTH_HOLD'})
                    if self.command != 'POST':return self.reply(405, {'error':'MACHINE_METHOD_HOLD'})
                    try:
                        def unique(pairs):
                            out={}
                            for key,value in pairs:
                                if key in out:raise ValueError('MACHINE_CHALLENGE_HOLD')
                                out[key]=value
                            return out
                        if len(self.headers.get_all('Content-Length',[]))!=1 or self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('MACHINE_BODY_HOLD')
                        c=json.loads(self.body(12288),object_pairs_hook=unique)
                        result=owner.request_recovery_witness(c)
                        return self.reply(200,result)
                    except (ValueError,TypeError,KeyError):
                        with owner.lock:owner.recovery_activity_epoch += 1
                        return self.reply(409,{'error':'MACHINE_WITNESS_HOLD'})
                    except Exception:
                        return self.reply(503,{'error':'MACHINE_WITNESS_UNAVAILABLE_HOLD'})
                now = time.monotonic()
                owner.attempts = [t for t in owner.attempts if now-t < 60]
                if self.headers.get('Host') != f'127.0.0.1:{owner.server.server_port}' or self.headers.get('Origin') != owner.origin or not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + owner.token):
                    owner.attempts.append(now)
                    return self.reply(429 if len(owner.attempts) > 30 else 403, {'error': 'Origin/token rejected; pair again'})
                if len(owner.attempts) > 30:
                    return self.reply(429, {'error': 'Retry after 60 seconds'})
                with owner.lock:
                    owner.recovery_activity_epoch += 1
                    owner.expire()
                    try:
                        self.route()
                    except (ValueError, KeyError, TypeError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
                        if self.path.startswith('/v1/commit/') and self.path.split('/')[-1] in owner.uploads:
                            jid = self.path.split('/')[-1]
                            owner.uploads.pop(jid, None)
                            owner.jobs[jid] = {'status': 'error', 'error': str(exc)[:180]}
                            owner.release(jid)
                        self.reply(400, {'error': str(exc)[:180]})
                    except Exception:
                        self.reply(500, {'error': 'Receiver failed'})

            def body(self, limit):
                if self.headers.get('Transfer-Encoding'):
                    raise ValueError('Transfer-Encoding unsupported')
                n = int(self.headers.get('Content-Length', '-1'))
                if n < 0 or n > limit:
                    # Windows can reset a socket with unread request bytes,
                    # hiding the JSON rejection from Chrome. Drain only a
                    # bounded, nearly-valid chunk; never consume a huge body.
                    self.close_connection = True
                    if 0 < n <= CHUNK + 1:
                        self.rfile.read(n)
                    raise ValueError('Payload too large or missing length')
                data = self.rfile.read(n)
                if len(data) != n:
                    raise ValueError('Truncated request')
                return data

            def route(self):
                parts = self.path.split('/')
                if self.command == 'POST' and self.path == '/v1/health':
                    return self.reply(200, {'version': '0.6.0', 'running': True, 'protocol': 'mesh-scout/v1',
                        'features': ['maya_raw_preserve_v1', 'review_provenance_v1', 'review_retirement_no_job_v1']})
                if len(parts) != 4 or not re.fullmatch('[a-f0-9-]{36}', parts[3]):
                    raise ValueError('Invalid endpoint/job ID')
                group, jid = parts[2:]
                if group == 'jobs' and self.command == 'POST':
                    return self.reply(200, owner.jobs[jid])
                if group == 'cancel' and self.command == 'POST':
                    if jid not in owner.jobs or owner.jobs[jid]['status'] not in ('receiving', 'queued'):
                        raise ValueError('Job is not cancellable')
                    if owner.jobs.get(jid, {}).get('status') == 'importing':
                        raise ValueError('Import already started')
                    owner.jobs[jid] = {'status': 'cancelled'}
                    upload = owner.uploads.pop(jid, None)
                    if upload:
                        shutil.rmtree(upload['folder'], ignore_errors=True)
                    owner.release(jid)
                    return self.reply(200, owner.jobs[jid])
                if group == 'uploads' and self.command == 'POST':
                    if jid in owner.jobs or len(owner.jobs) >= 200 or sum(j['status'] in ('receiving', 'queued', 'importing') for j in owner.jobs.values()) >= 5:
                        raise ValueError('Repeated job ID or session/queue limit')
                    meta = json.loads(self.body(12288))
                    if meta.get('kind') not in ('glb', 'zip') or not re.fullmatch(r'[a-zA-Z0-9._-]{1,100}', meta.get('source_host', '')):
                        raise ValueError('Invalid source metadata')
                    options = import_options(meta)
                    folder = owner.root / jid
                    folder.mkdir()
                    path = folder / ('payload.' + meta['kind'])
                    path.touch()
                    owner.uploads[jid] = {'path': path, 'folder': folder, 'size': 0, 'time': time.monotonic(),
                                          'kind': meta['kind'], 'source_host': meta['source_host'], 'import_options': options}
                    owner.jobs[jid] = {'status': 'receiving'}
                    return self.reply(201, {'job_id': jid})
                upload = owner.uploads[jid]
                if group == 'uploads' and self.command == 'PUT':
                    data = self.body(CHUNK)
                    limit = GLB_LIMIT if upload['kind'] == 'glb' else LIMIT
                    if int(self.headers.get('X-Offset', '-1')) != upload['size'] or upload['size'] + len(data) > limit:
                        raise ValueError('Offset or payload size limit')
                    with upload['path'].open('ab') as f:
                        f.write(data)
                    upload['size'] += len(data)
                    return self.reply(200, {'received': upload['size']})
                if group == 'commit' and self.command == 'POST':
                    if owner.jobs[jid]['status'] != 'receiving' or owner.queue.full():
                        raise ValueError('Repeated commit or full queue')
                    check = json.loads(self.body(256))
                    with upload['path'].open('rb') as source:
                        digest = hashlib.file_digest(source, 'sha256').hexdigest()
                    if check.get('sha256') != digest:
                        raise ValueError('Checksum mismatch')
                    try:
                        model, warnings = validate_payload(upload['path'], upload['kind'], upload['folder'] / 'assets')
                    except ValueError as exc:
                        code = PAYLOAD_REJECTION_CODES.get(str(exc))
                        options = upload.get('import_options', {})
                        mode = ('clean' if options.get('clean_maya') is True else
                                'raw_preserve' if options.get('maya_mode') == 'raw_preserve' else None)
                        if (code is None or owner.uploads.get(jid) is not upload or
                            mode is None or owner.jobs.get(jid, {}).get('status') != 'receiving'):
                            raise
                        # The receiving state and this control-flow point precede
                        # preserve/enqueue. Never issue this proof for a queued job.
                        with owner.queue.mutex:
                            if any(item[0] == jid for item in owner.queue.queue):
                                raise
                        receipt = {
                            **options,
                            'proofschema': 'mesh-scout-prequeue-rejection/v1',
                            'requested_mode': mode,
                            'review_provenance': options.get('review_provenance'),
                            'status': 'error', 'result': 'REJECTED', 'job_id': jid,
                            'payload_sha256': digest, 'error': str(exc), 'error_code': code,
                            'failure_stage': 'payload_validation',
                            'import_outcome': 'REJECTED_BEFORE_QUEUE',
                            'scene_import_started': False, 'no_scene_changes': True,
                            'no_scene_changes_scope': 'this_job',
                            'clean_delivered': False, 'raw_delivered': False,
                        }
                        owner.jobs[jid] = receipt
                        del owner.uploads[jid]
                        owner.release(jid)
                        # HTTP success acknowledges a processed commit, not import
                        # success. The terminal receipt explicitly says rejection.
                        return self.reply(200, receipt)
                    saved = owner.preserve(jid, model, digest, upload['source_host'])
                    if saved:
                        model = Path(saved['model_path'])
                    owner.jobs[jid] = {'status': 'queued', 'job_id': jid, 'warnings': warnings, 'payload_sha256': digest, **saved, **upload.get('import_options', {})}
                    owner.queue.put_nowait((jid, model, upload['source_host']))
                    del owner.uploads[jid]
                    return self.reply(202, {'job_id': jid})
                raise ValueError('Unsupported endpoint')

            do_GET = dispatch
            do_POST = dispatch
            do_PUT = dispatch

        class Server(ThreadingHTTPServer):
            # Linux SO_REUSEADDR allows immediate restart after TIME_WAIT, not two live listeners.
            # On Windows retain SO_EXCLUSIVEADDRUSE below to prevent port takeover.
            allow_reuse_address = not hasattr(socket, 'SO_EXCLUSIVEADDRUSE')
            daemon_threads = True
            block_on_close = False
            slots = threading.BoundedSemaphore(8)

            def server_bind(self):
                if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                    self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                super().server_bind()

            def process_request(self, request, address):
                if not self.slots.acquire(blocking=False):
                    self.shutdown_request(request)
                    return
                try:
                    super().process_request(request, address)
                except Exception:
                    self.slots.release()
                    raise

            def process_request_thread(self, request, address):
                try:
                    super().process_request_thread(request, address)
                finally:
                    self.slots.release()

        try:
            self.server = Server(('127.0.0.1', port), Handler)
        except Exception:
            shutil.rmtree(self.root, ignore_errors=True)
            raise
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        try:
            self.thread.start()
        except BaseException:
            self.server.server_close()
            shutil.rmtree(self.root, ignore_errors=True)
            raise

    def request_recovery_witness(self, challenge):
        from mesh_scout_recovery import validate_challenge
        validate_challenge(challenge)
        with self.lock:
            if challenge['format'] in ('mesh-scout-review-retirement-idle-challenge/v2','mesh-scout-review-retirement-idle-challenge/v3'):
                key=(challenge['sessionId'],challenge['jobId'])
                identity=(challenge['requestId'],challenge['nonce'])
                attempt=json.dumps({k:v for k,v in challenge.items() if k not in ('requestId','nonce','phase')},sort_keys=True,separators=(',',':'))
                prior=self.retirement_v2.get(key)
                if prior is None and len(self.retirement_v2)>=64:raise ValueError('MACHINE_ATTEMPT_LIMIT_HOLD')
                if prior is not None and prior['attempt']!=attempt:raise ValueError('MACHINE_DIFFERENT_ATTEMPT_HOLD')
                phases=prior['phases'] if prior is not None else set()
                if challenge['phase'] in phases or challenge['phase']=='final' and 'initial' not in phases:raise ValueError('MACHINE_STAGE_REPLAY_HOLD')
                if len(self.retirement_v2_seen)>=128 or any(x[0]==identity[0] or x[1]==identity[1] for x in self.retirement_v2_seen) or not self.recovery_mailbox.empty():raise ValueError('MACHINE_REPLAY_OR_BUSY_HOLD')
                self.retirement_v2_seen.add(identity)
                self.retirement_v2[key]={'attempt':attempt,'phases':phases|{challenge['phase']}}
            elif challenge['format']=='mesh-scout-review-retirement-idle-challenge/v1':
                identity=(challenge['requestId'],challenge['nonce'])
                attempt=json.dumps({k:v for k,v in challenge.items() if k not in ('requestId','nonce','phase')},sort_keys=True,separators=(',',':'))
                if self.retirement_attempt is not None and self.retirement_attempt!=attempt:raise ValueError('MACHINE_DIFFERENT_ATTEMPT_HOLD')
                if challenge['phase'] in self.retirement_phases or challenge['phase']=='final' and 'initial' not in self.retirement_phases:raise ValueError('MACHINE_STAGE_REPLAY_HOLD')
                if len(self.retirement_seen)>=8 or any(x[0]==identity[0] or x[1]==identity[1] for x in self.retirement_seen) or not self.recovery_mailbox.empty():raise ValueError('MACHINE_REPLAY_OR_BUSY_HOLD')
                self.retirement_seen.add(identity)
                self.retirement_attempt=attempt
                self.retirement_phases.add(challenge['phase'])
            else:
                identity=(challenge['requestId'],challenge['nonce'])
                attempt=(challenge['attemptId'],challenge['operation'],challenge['preparedDBSHA'],challenge['candidateSHA'])
                if self.recovery_attempt is not None and self.recovery_attempt!=attempt:raise ValueError('MACHINE_DIFFERENT_ATTEMPT_HOLD')
                if challenge['phase'] in self.recovery_phases or challenge['phase']=='final' and 'initial' not in self.recovery_phases:raise ValueError('MACHINE_STAGE_REPLAY_HOLD')
                if len(self.recovery_seen)>=8 or any(x[0]==identity[0] or x[1]==identity[1] for x in self.recovery_seen) or not self.recovery_mailbox.empty():raise ValueError('MACHINE_REPLAY_OR_BUSY_HOLD')
                self.recovery_seen.add(identity)
                self.recovery_attempt=attempt
                self.recovery_phases.add(challenge['phase'])
            item={'challenge':challenge,'event':threading.Event(),'result':None,'cancelled':False}
            self.recovery_mailbox.put_nowait(item)
        if not item['event'].wait(3.0):
            with self.lock:item['cancelled']=True
            raise ValueError('MACHINE_MAIN_THREAD_TIMEOUT_HOLD')
        if item['result'] is None:raise ValueError('MACHINE_WITNESS_HOLD')
        return item['result']

    def service_recovery_witness(self, collector):
        # Called FIRST by Maya _tick. A witness tick performs no expiry or import.
        try:item=self.recovery_mailbox.get_nowait()
        except queue.Empty:return False
        try:
            if not item['cancelled']:
                item['result']=collector(item['challenge'])
        except Exception:
            item['result']=None
        finally:item['event'].set()
        return True

    def preserve(self, jid, model, digest, host):
        if self.import_root is None:
            return {}
        root = self.import_root
        root.mkdir(parents=True, exist_ok=True)
        source = (self.root / jid).resolve()
        target = (root / jid).resolve()
        if not source.is_relative_to(self.root.resolve()) or not target.is_relative_to(root) or target.exists():
            raise ValueError('Invalid originals destination')
        relative_model = model.resolve().relative_to(source)
        incoming = sum(p.stat().st_size for p in source.rglob('*') if p.is_file())
        stored = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        if stored + incoming > 2*1024**3 or shutil.disk_usage(root).free < incoming + 100*1024**2:
            raise ValueError('Local originals storage budget/free space limit')
        shutil.copytree(source, target)
        files = []
        for path in sorted(target.rglob('*')):
            if path.is_file():
                with path.open('rb') as f:
                    files.append(dict(path=path.relative_to(target).as_posix(), size=path.stat().st_size,
                                      sha256=hashlib.file_digest(f, 'sha256').hexdigest()))
        return dict(originals_dir=str(target), model_path=str(target/relative_model),
                    source_host=host, files=files)

    def write_receipt(self, jid):
        receipt = self.jobs[jid]
        if self.import_root and receipt.get('originals_dir'):
            folder = Path(receipt['originals_dir']).resolve()
            if folder.is_relative_to(self.import_root):
                (folder/'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')

    def expire(self):
        for jid, up in list(self.uploads.items()):
            if time.monotonic() - up['time'] > 120:
                self.uploads.pop(jid)
                self.jobs[jid] = {'status': 'error', 'error': 'Upload timed out'}
                shutil.rmtree(up['folder'], ignore_errors=True)

    def release(self, jid):
        if re.fullmatch('[a-f0-9-]{36}', jid):
            shutil.rmtree(self.root / jid, ignore_errors=True)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        with self.lock:
            shutil.rmtree(self.root, ignore_errors=True)
