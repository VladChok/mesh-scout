"""Build a self-contained review of producer-rendered RGB evidence and aligned RGBA masks."""

import base64
import hashlib
import html
import json
import re
import struct
import zlib
from pathlib import Path


_LABELS = {'eye_a': 'EYE', 'eye_b': 'EYE', 'mouth': 'MOUTH'}
_REGION = re.compile(r'(n(?:0|[1-9][0-9]{0,4}):m(?:0|[1-9][0-9]{0,4}):p(?:0|[1-9][0-9]{0,4})):c(?:0|[1-9][0-9]{0,4})')
_PIN = re.compile(r'[0-9a-f]{64}')


def _require(ok, reason):
    if not ok:
        raise ValueError('HOLD_REVIEW_' + reason)


def _b64(raw):
    return base64.b64encode(raw).decode('ascii')


def _paeth(left, up, corner):
    p = left + up - corner
    distances = (abs(p - left), abs(p - up), abs(p - corner))
    return (left, up, corner)[distances.index(min(distances))]


def _mixed_alpha(rows, width, height):
    # Reconstruct only the alpha channel. PNG's byte predictors do not mix RGBA channels.
    previous = bytes(width)
    has_clear = has_ink = False
    stride = 1 + 4 * width
    for y in range(height):
        start = y * stride
        method = rows[start]
        alpha = bytearray(rows[start + 4:start + stride:4])
        if method and (any(alpha) or any(previous)):
            for x, residual in enumerate(alpha):
                left = alpha[x - 1] if x else 0
                up = previous[x]
                if method == 1:
                    predict = left
                elif method == 2:
                    predict = up
                elif method == 3:
                    predict = (left + up) // 2
                else:
                    predict = _paeth(left, up, previous[x - 1] if x else 0)
                alpha[x] = (residual + predict) & 255
        has_clear = has_clear or 0 in alpha
        has_ink = has_ink or any(alpha)
        if has_clear and has_ink:
            return True
        previous = alpha
    return False


def _png(raw, color_type):
    _require(type(raw) is bytes and 45 <= len(raw) <= 20 << 20 and raw.startswith(b'\x89PNG\r\n\x1a\n'), 'PNG')
    offset = 8
    size = None
    compressed = bytearray()
    ended = False
    while offset + 12 <= len(raw):
        length, kind = struct.unpack_from('>I4s', raw, offset)
        following = offset + 12 + length
        _require(following <= len(raw), 'PNG_CHUNK')
        block = memoryview(raw)[offset + 8:following - 4]
        crc, = struct.unpack_from('>I', raw, following - 4)
        _require(zlib.crc32(block, zlib.crc32(kind)) == crc, 'PNG_CRC')
        if size is None:
            _require(kind == b'IHDR' and length == 13, 'PNG_HEADER')
            width, height, depth, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', block)
            _require(0 < width <= 4096 and 0 < height <= 4096 and width * height <= 4194304
                     and (depth, color, compression, filtering, interlace) == (8, color_type, 0, 0, 0), 'PNG_PROFILE')
            size = width, height
        elif kind == b'IDAT':
            compressed.extend(block)
        elif kind == b'IEND':
            _require(length == 0 and following == len(raw), 'PNG_END')
            ended = True
            break
        else:
            # The local producer emits static PNGs. Permit common bounded display metadata only.
            _require(not compressed and {b'gAMA': 4, b'cHRM': 32, b'sRGB': 1, b'pHYs': 9}.get(kind) == length,
                     'PNG_CHUNK')
        offset = following
    _require(ended and compressed, 'PNG_END')
    stride = 1 + size[0] * (3 if color_type == 2 else 4)
    expected = stride * size[1]
    stream = zlib.decompressobj()
    try:
        rows = stream.decompress(compressed, expected + 1)
    except zlib.error as error:
        raise ValueError('HOLD_REVIEW_PNG_DATA') from error
    _require(len(rows) == expected and stream.eof and not stream.unused_data and not stream.unconsumed_tail
             and max(rows[::stride]) <= 4, 'PNG_DATA')
    if color_type == 6:
        _require(_mixed_alpha(rows, *size), 'EMPTY_OR_OPAQUE_MASK')
    return size


def _prepare(candidates, dimensions):
    _require(type(candidates) is list and len(candidates) <= len(_LABELS), 'CANDIDATES')
    prepared = []
    ids = set()
    owners = set()
    span_count = 0
    for item in candidates:
        _require(type(item) is dict and item.keys() == {'id', 'title', 'label', 'mask_png', 'regions'}, 'CANDIDATE')
        key, title = item['id'], item['title']
        _require(type(key) is str and key in _LABELS and key not in ids and item['label'] == _LABELS[key], 'LABEL')
        _require(type(title) is str and 0 < len(title) <= 96 and title == title.strip() and title.isprintable(), 'TITLE')
        ids.add(key)
        regions = item['regions']
        _require(type(regions) is list and 0 < len(regions) <= 4096 - span_count, 'REGIONS')
        span_count += len(regions)
        seen_regions = set()
        spans = []
        for scope in regions:
            _require(type(scope) is dict and scope.keys() == {'region', 'faces'}, 'REGION')
            rid, faces = scope['region'], scope['faces']
            match = _REGION.fullmatch(rid) if type(rid) is str else None
            _require(match and rid not in seen_regions, 'REGION')
            seen_regions.add(rid)
            _require(type(faces) is list and 0 < len(faces) <= 150000 - len(owners), 'FACES')
            _require(all(type(f) is int and 0 <= f < 150000 for f in faces) and faces == sorted(set(faces)), 'FACES')
            for face in faces:
                triangle = (match.group(1), face)
                _require(triangle not in owners, 'DUPLICATE_TRIANGLE')
                owners.add(triangle)
            spans.append({'region': rid, 'faces': list(faces)})
        _require(_png(item['mask_png'], 6) == dimensions, 'MASK_DIMENSIONS')
        prepared.append((key, html.escape(title, quote=True), _b64(item['mask_png']), spans))
    return prepared


def render_review(front_png, candidates, analysis_sha256, snapshot_sha256):
    """Return local HTML. Records contain only the face spans an artist explicitly accepts or rejects."""
    _require(all(type(pin) is str and _PIN.fullmatch(pin) for pin in (analysis_sha256, snapshot_sha256)), 'BINDING')
    width, height = dimensions = _png(front_png, 2)
    items = _prepare(candidates, dimensions)
    model = {'analysis_sha256': analysis_sha256, 'snapshot_sha256': snapshot_sha256,
             'candidates': [{'id': key, 'label': _LABELS[key], 'regions': spans} for key, _, _, spans in items]}
    encoded = _b64(json.dumps(model, ensure_ascii=True, separators=(',', ':')).encode('ascii'))
    script = Path(__file__).with_name('reviewer.js').read_text(encoding='utf-8').replace('\r\n', '\n')
    script_hash = _b64(hashlib.sha256(script.encode('utf-8')).digest())
    style_hash = _b64(hashlib.sha256(_STYLE.encode('utf-8')).digest())
    views = ''.join(f'<button type="button" data-view="{key}" aria-pressed="false" disabled>{title}</button>'
                    for key, title, _, _ in items)
    masks = ''.join(f'<img data-mask="{key}" src="data:image/png;base64,{png}" width="{width}" height="{height}" alt="" hidden>'
                    for key, _, png, _ in items)
    cards = ''.join(f'''<li class="candidate" data-area="{key}"><div class="rowhead"><h3>{title}</h3>
<button type="button" class="reset" data-choice="clear" aria-label="Сбросить выбор для зоны «{title}»" hidden>Сбросить</button></div>
<div class="choices" role="group" aria-label="Решение для зоны «{title}»"><button type="button" data-choice="confirm" aria-pressed="false" disabled>Принять</button>
<button type="button" data-choice="reject" aria-pressed="false" disabled>Отклонить</button></div></li>'''
                    for key, title, _, _ in items)
    empty = '<p>Для этого вида нет предложенных зон.</p>' if not items else ''
    return f'''<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; script-src 'sha256-{script_hash}'; style-src 'sha256-{style_hash}'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
<title>Проверка зон лица · Mesh Scout</title><style>{_STYLE}</style></head><body>
<header><p class="product">Mesh Scout / FORGE</p><h1>Проверка зон лица</h1>
<p class="intro">Сверьте маски с текстурой. Для принятых зон в плане появится запрос на петлю вокруг глаза или рта.</p></header>
<main><section class="preview" aria-labelledby="view-title"><div class="previewhead"><h2 id="view-title">Вид спереди</h2>
<span id="view-name" aria-live="polite">Текстура</span></div>
<div class="stage"><div class="stack"><img id="front" src="data:image/png;base64,{_b64(front_png)}" width="{width}" height="{height}" alt="Текстурированная модель лица, крупный план спереди">{masks}</div></div>
<div class="views" role="group" aria-label="Видимая маска"><button type="button" data-view="front" aria-pressed="true" disabled>Текстура</button>
<button type="button" data-view="all" aria-pressed="false" disabled>Все зоны</button>{views}</div></section>
<section class="review" aria-labelledby="areas-title"><h2 id="areas-title">Предложенные зоны</h2>
<p class="help">Оставьте зону без решения, если нужен другой ракурс.</p><ul>{cards}</ul>{empty}
<div class="bulk"><button type="button" id="confirm-all" disabled>Принять все</button><button type="button" id="reject-all" disabled>Отклонить все</button></div>
<div class="export"><p id="summary" role="status">Принято 0 · отклонено 0 · без решения {len(items)}</p>
<button type="button" id="save" disabled>Скачать решения</button><span id="feedback" role="status"></span></div></section></main>
<noscript><p>Для переключения масок и сохранения решений нужен JavaScript.</p></noscript>
<template id="payload">{encoded}</template><script>{script}</script></body></html>'''.encode('utf-8')


_STYLE = '''
:root{color-scheme:dark;--bg:#101b22;--panel:#17272d;--text:#edf5f3;--muted:#b7cacb;--line:#3e535a;--accent:#9be3c8;--deep:#103b30;font:16px/1.45 Inter,"Segoe UI",system-ui,sans-serif;color:var(--text);background:var(--bg)}
*{box-sizing:border-box}[hidden]{display:none!important}body{margin:0 auto;max-width:1280px;padding:clamp(16px,3.4vw,48px)}
header{margin-bottom:26px}.product{font-size:.83rem;color:var(--accent);font-weight:650;margin:0 0 8px}h1,h2,h3,p{margin:0}
h1{font-size:clamp(1.85rem,3.3vw,2.65rem);line-height:1.12;letter-spacing:-.025em}h2{font-size:1.22rem;line-height:1.25}h3{font-size:1rem;font-weight:650;overflow-wrap:anywhere}
.intro,.help{color:var(--muted)}.intro{max-width:64ch;margin-top:10px}.help{margin:6px 0 10px;font-size:.92rem}
main{display:grid;grid-template-columns:minmax(0,1.72fr) minmax(292px,1fr);gap:clamp(14px,2vw,26px);align-items:start}
.preview,.review{min-width:0;border:1px solid var(--line);border-radius:12px;background:var(--panel)}.preview{overflow:hidden}.review{padding:clamp(16px,2vw,24px)}
.previewhead,.rowhead,.bulk,.views,.choices{display:flex;align-items:center;gap:8px}.previewhead,.rowhead{justify-content:space-between}.previewhead{padding:15px 18px}.previewhead span{color:var(--muted);font-size:.84rem;text-align:right;overflow-wrap:anywhere}
.stage{background:#0a1216;border-block:1px solid var(--line)}.stack{display:grid}.stack img{grid-area:1/1;width:100%;height:auto;max-height:67vh;display:block;object-fit:contain;pointer-events:none}
.views{padding:10px 12px;flex-wrap:wrap;gap:6px}button{font:inherit;font-size:.91rem;font-weight:560;line-height:1.2;border:1px solid #587179;border-radius:6px;background:#1c3038;color:var(--text);min-height:40px;padding:8px 13px;cursor:pointer}
button:hover:enabled{border-color:#97b2b6}button:focus-visible{outline:3px solid var(--accent);outline-offset:3px}button:disabled{cursor:default;opacity:.5}.views button{background:transparent;border-color:transparent;padding:8px 10px}
.views button[aria-pressed=true]{color:var(--accent);background:#173a35;border-color:#4c8c78}.previewhead span,.views button{max-width:100%}
.review ul{margin:0;padding:0;list-style:none}.candidate{padding:13px 0 15px;border-bottom:1px solid var(--line)}.rowhead{min-height:30px}.choices{margin-top:6px}.choices button{flex:1;background:transparent}
.choices [data-choice=confirm][aria-pressed=true]{background:var(--accent);color:var(--deep);border-color:var(--accent)}.choices [data-choice=reject][aria-pressed=true]{background:#50363a;color:#ffdbd7;border-color:#c58d88}
.reset,.bulk button{background:transparent;border-color:transparent;text-decoration:underline;text-underline-offset:3px;color:var(--muted);font-weight:500}.reset{min-height:30px;padding:2px 3px;font-size:.8rem}
.bulk{flex-wrap:wrap;margin:8px -5px 14px;gap:4px}.bulk button{font-size:.84rem;padding:4px 6px}.export{border-top:1px solid var(--line);padding-top:16px}.export p{font-size:.88rem;color:var(--muted);margin-bottom:11px}
#save{width:100%;background:var(--accent);border-color:var(--accent);color:var(--deep);font-weight:700;min-height:45px}#save:disabled{background:#304649;border-color:#475f61;color:#b0c1c2;opacity:.8}#feedback:not(:empty){display:block;margin-top:10px;font-size:.85rem;color:var(--accent)}
@media(max-width:760px){body{padding:16px}header{margin-bottom:16px}main{grid-template-columns:1fr}.stack img{max-height:56vh}button,.views button,.bulk button,.reset{min-height:44px}.candidate{padding:8px 0 12px}.review{padding:16px}.views{padding:8px}.rowhead{min-height:30px}}
@media(max-width:380px){body{padding:12px}.views{gap:2px}.views button{padding-inline:8px}}
'''
