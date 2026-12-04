"""Draw the authored and saved native topology at one common view and scale."""
from pathlib import Path
import json
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_trial import edges


PALETTE = ('#18295d', '#98484a', '#007b75', '#835c19', '#703798', '#24657c')


def capture(maya, path, names=None):
    maya.load(path)
    parts = []
    for name in names or maya.objects():
        fn = maya._fn(name)
        points = fn.getPoints(maya.om.MSpace.kWorld)
        projected = [(0.8944 * p.x - 0.4472 * p.z, 0.950 * p.y + 0.140 * p.x + 0.280 * p.z) for p in points]
        parts.append((projected, edges(maya.state(name)['faces'])))
    return parts


def main(runtime, root, output):
    sys.path[:0] = [str(runtime / n) for n in ('tripo-p01', 'tripo-p01/dependencies')]
    import repair_maya as maya
    from maya import standalone
    try:
        job = root / 'tri-split'
        v1 = json.loads((job / 'report.json').read_bytes())['quads']
        v2 = json.loads((job / 'v2.json').read_bytes())['STRICT']
        panels = [('Авторская сетка', capture(maya, root / 'Author.mb')),
                  ('Треугольники после Repair', capture(maya, job / 'Repair.mb'))]
        if v1['status'] == 'PASS':
            panels.append(('Результат V1', capture(maya, job / 'Smart Quads.mb', list(v1['parts'].values()))))
        panels.append(('Результат V2 Strict', capture(maya, job / v2['scene'],
                                                       [row['output'] for row in v2['parts'].values()])))
        points = [p for _, parts in panels for xy, _ in parts for p in xy]
        x0, x1 = min(x for x, _ in points), max(x for x, _ in points)
        y0, y1 = min(y for _, y in points), max(y for _, y in points)
        scale = min(550 / max(x1-x0, 1e-9), 395 / max(y1-y0, 1e-9))
        svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="925" viewBox="0 0 1200 925">',
               '<rect width="1200" height="925" fill="#f8fafc"/>',
               '<style>text {font: 600 17px system-ui; fill: #17213b}</style>']
        for i, (title, parts) in enumerate(panels):
            left, top = (i % 2) * 600, (i // 2) * 460
            svg.append(f'<text x="{left+22}" y="{top+27}">{escape(title)}</text>')
            for piece, (xy, connections) in enumerate(parts):
                line = []
                for a, b in connections:
                    xa, ya = xy[a]
                    xb, yb = xy[b]
                    line.append(f'M{left+300+(xa-(x0+x1)/2)*scale:.2f},{top+238-(ya-(y0+y1)/2)*scale:.2f}'
                                f'L{left+300+(xb-(x0+x1)/2)*scale:.2f},{top+238-(yb-(y0+y1)/2)*scale:.2f}')
                svg.append(f'<path fill="none" stroke="{PALETTE[piece % len(PALETTE)]}" stroke-width="0.44" '
                           f'stroke-opacity="0.60" d="{" ".join(line)}"/>')
        svg.append('</svg>')
        with output.open('x', encoding='utf-8') as stream:
            stream.write('\n'.join(svg))
    finally:
        standalone.uninitialize()


if __name__ == '__main__':
    main(*(Path(arg).resolve() for arg in sys.argv[1:4]))
