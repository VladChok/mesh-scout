"""Conservative, provenance-free triangle pairing by shared edge and interpolation."""
import math

from compare import metrics  # Loads the established topology helpers.
from mesh_scout_clean_topology import edges


def _subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _cross2(a, b):
    return a[0]*b[1] - a[1]*b[0]


def _quad_ok(ring, points, uv, normals):
    a, b, c, d = [points[i] for i in ring]
    first, latter = _subtract(b, a), _subtract(c, a)
    normal = _cross(first, latter)
    size = max(math.dist(u, v) for u in (a, b, c, d) for v in (a, b, c, d))
    area = math.hypot(*normal)
    if not size or area < size**2 * 1e-4:
        return False
    if abs(sum(x*y for x, y in zip(normal, _subtract(d, a)))) / area > size * 1e-6:
        return False
    ignore = max(range(3), key=lambda k: abs(normal[k]))
    projected = [tuple(v for i, v in enumerate(p) if i != ignore) for p in (a, b, c, d)]
    ac, bd = _subtract(projected[2], projected[0]), _subtract(projected[3], projected[1])
    gap = _subtract(projected[1], projected[0])
    determinant = _cross2(ac, bd)
    if abs(determinant) < size**2 * 1e-4:
        return False
    t, s = _cross2(gap, bd)/determinant, _cross2(gap, ac)/determinant
    if not (0.05 < t < 0.95 and 0.05 < s < 0.95):
        return False
    # Agreement at the intersection and all four corners means the alternate
    # triangulation retains the same piecewise-linear corner interpolation.
    for attribute, limit in ((uv, 1e-6), (normals, 1e-4)):
        va, vb, vc, vd = [attribute[i] for i in ring]
        ac_value = [x + t*(y-x) for x, y in zip(va, vc)]
        bd_value = [x + s*(y-x) for x, y in zip(vb, vd)]
        if math.dist(ac_value, bd_value) > limit:
            return False
    return True


def pairs(part):
    """Pair within one indexed primitive. Uncertain alternatives remain triangles."""
    faces, points, uv, normals = (part[key] for key in ('triangles','positions','uvs','normals'))
    if uv is None or normals is None:
        return list(faces), 0
    choices = [[] for _ in faces]
    for uses in edges(faces).values():
        if len(uses) != 2:
            continue
        (i, a, b), (j, c, d) = uses
        if a != d or b != c or len(set(faces[i])) != 3 or len(set(faces[j])) != 3:
            continue
        u = next(v for v in faces[i] if v not in (a,b))
        v = next(w for w in faces[j] if w not in (a,b))
        ring = (a, v, b, u)
        if len(set(ring)) == 4 and _quad_ok(ring, points, uv, normals):
            choices[i].append((j, ring))
            choices[j].append((i, ring))
    output, consumed = [], set()
    for i, face in enumerate(faces):
        if i in consumed:
            continue
        if len(choices[i]) == 1:
            j, ring = choices[i][0]
            if len(choices[j]) == 1:
                output.append(ring)
                consumed.add(j)
                continue
        output.append(face)
    return output, len(consumed)
