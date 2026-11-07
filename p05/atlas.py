"""A private, self-contained view of captured geometry. No texture or original names are copied."""
import base64
import hashlib
import math
from pathlib import Path
from .seal import encode, read


def render(parts, analysis, maps, analysis_sha, profile, check):
    by_id = {p["id"]:p for p in parts}
    chunks, regions, masks = [], [], []
    stride = max(1, math.ceil(analysis["measurements"]["indexed_triangles"] / 50000))
    for i, reg in enumerate(analysis["structure"]["regions"]):
        check()
        loc = maps["regions"][reg["id"]]
        mesh = by_id[reg["part"]]
        ids = loc["face_indices"]
        reflected = [{v[0] for v in maps["symmetry"][a]["regions"][reg["id"]]["face_pairs"]}
                     for a in "XYZ"]
        for k in range(0, len(ids), stride):
            if not k % 512:
                check()
            f = ids[k]
            tri = mesh["triangles"][f]
            chunks.append([i, f, *[mesh["positions"][n] for n in tri]])
            masks.append(sum((1 << n) for n, faces in enumerate(reflected) if f in faces))
        regions.append(dict(id=reg["id"], faces=len(ids), boundary=len(loc["boundary_edges"]),
                            nonmanifold=len(loc["nonmanifold_edges"]), hints=reg["hypotheses"],
                            uv=mesh.get("uvs") is not None, material=mesh.get("material"),
                            symmetry={a:v["classification"] for a,v in reg["symmetry"].items()}))
    # Normalize the drawing only; on-disk analysis indices and measured coordinates are unchanged.
    if chunks:
        bounds = [(min(p[a] for t in chunks for p in t[2:]),max(p[a] for t in chunks for p in t[2:])) for a in range(3)]
        mid = [(lo+hi)*0.5 for lo,hi in bounds]
        scale = max([hi-lo for lo,hi in bounds]+[1e-16])
        for j,t in enumerate(chunks):
            if not j % 1024: check()
            t[2:] = [[round((p[a]-mid[a])/scale,6) for a in range(3)] for p in t[2:]]
    facts = dict(analysis_sha256=analysis_sha,snapshot_sha256=analysis["snapshot_sha256"],
                 stats=analysis["measurements"],regions=regions,draw=chunks,stride=stride,face_masks=masks,
                 axes=[dict(axis=x["axis"],pairs=x["region_pairs"],offset=x["plane_offset_m"],
                            tolerance=x["tolerance_m"]) for x in analysis["structure"]["symmetry"]],
                 surface=analysis["structure"]["surface_support"], labels=profile["labels"],
                 loops=profile["loop_labels"],issues=analysis["forge"]["issue_codes"])
    payload = base64.b64encode(encode(facts)).decode("ascii")
    js = read(Path(__file__).with_name("viewer.js"), 512 << 10).decode("utf8").replace("\r\n", "\n")
    script_hash = base64.b64encode(hashlib.sha256(js.encode("utf8")).digest()).decode()
    return (PAGE.replace("PAYLOAD_BASE64", payload).replace("SCRIPT_HASH",script_hash).replace("VIEWER_JS", js)).encode("utf8")


PAGE = """<!DOCTYPE html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-SCRIPT_HASH'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; connect-src 'none'">
<title>P05 · Карта модели</title>
<style>
:root{color-scheme:dark;font:16px/1.45 system-ui,sans-serif;background:#101b22;color:#eef5f2}
*{box-sizing:border-box}body{margin:0 auto;max-width:1400px;padding:1.25rem}h1{font-size:clamp(1.6rem,3vw,2.45rem);margin:.15rem 0}h2{font-size:1.1rem;margin:.3rem 0}
.over{color:#9be3c8;font-size:.78rem;letter-spacing:.12em;font-weight:bold}.sub,small{color:#c1d0d0}
main{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(280px,1fr);gap:1rem;margin:1rem 0}
.panel{border:1px solid #40545b;background:#17272d;border-radius:12px;padding:1rem;min-width:0}
button,select{font:inherit;background:#223a43;color:#effaf7;border:1px solid #64808a;border-radius:6px;padding:.35rem .65rem;max-width:100%}
button{cursor:pointer}button:disabled{opacity:.5;cursor:default}button:focus-visible,select:focus-visible{outline:3px solid #87e8cc}
label{display:inline-block;margin:.25rem .3rem .25rem 0}canvas{background:#101d23;border:1px solid #40545b;border-radius:6px;width:100%;display:block;aspect-ratio:4/3;touch-action:manipulation}
p{margin:.6rem 0}.key{color:#a8ead5}.stat{min-height:3rem}#msg{min-height:1.4rem;color:#f6d39a}details{margin:.6rem 0}summary{cursor:pointer}
@media(max-width:780px){main{grid-template-columns:1fr}body{padding:.7rem}}</style>
<span class="over">MESH SCOUT / FORGE · P05</span><h1>Карта модели</h1><p class="sub" id="stats"></p>
<main><section class="panel"><h2>Геометрия по областям</h2>
<label>Вид <select id="view"><option value="front">Спереди</option><option value="back">Сзади</option><option value="side">Сбоку</option><option value="left">С другой стороны</option><option value="top">Сверху</option></select></label>
<label><input type="checkbox" id="edges"> Рёбра</label> <label><input type="checkbox" id="isolate"> Только выбранная область</label>
<label>Соответствия <select id="overlay"><option value="">По областям</option><option>X</option><option>Y</option><option>Z</option></select></label>
<small id="legend"></small>
<canvas id="mesh" width="800" height="600" aria-label="Проекция треугольников с выбором области"></canvas>
<small id="drawnote"></small></section>
<aside class="panel"><h2>Выбранная область</h2><label>Компонент <select id="region"></select></label>
<p id="measure" class="stat"></p><p id="hyp"></p><p id="sym" class="key"></p>
<details open><summary>Что показывает симметрия</summary><p>Пары сетки требуют взаимного совпадения треугольников. У формы отдельно проверены отражения координат с учётом разрезов по UV. Это две разные проверки.</p><div id="axes"></div><p id="surface"></p></details>
<details id="artist"><summary>Моя разметка</summary>
<p>Выбери компонент целиком или отметь отдельные видимые треугольники кликом в разных проекциях.</p>
<label><input id="faceMode" type="checkbox"> Отдельные треугольники</label> <span id="picked"></span><br>
<label>Что это <select id="label"></select></label><label>Решение <select id="choice"><option value="confirm">Подтверждаю</option><option value="reject">Отклоняю гипотезу</option></select></label><label><input id="protect" type="checkbox"> Защитить</label>
<label><input id="asym" type="checkbox"> Намеренная асимметрия</label>
<label><input id="loop" type="checkbox"> Запланировать петлю для этой зоны</label><br>
<button id="add">Добавить решение</button>
<p><label>Пара по сетке <select id="pair"></select></label><label>Решение <select id="pairChoice"><option value="confirm">Подтверждаю пару</option><option value="reject">Отклоняю пару</option></select></label>
<button id="addPair">Записать решение о паре</button></p><button id="undo" disabled>Убрать последнее</button>
<p id="msg" role="status"></p><button id="save" disabled>Сохранить мою разметку</button></details></aside></main>
<p class="sub">Анализ локальной копии. Границы UV, материалы и уникальные детали защищены по умолчанию. Проверка пересечений UV и деформации здесь не выполняется. Сохранение разметки не меняет модель.</p>
<template id="data">PAYLOAD_BASE64</template><script>VIEWER_JS</script></html>"""
