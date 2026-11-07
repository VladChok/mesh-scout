"""Conservative single-object, opposite-boundary-edge seam reconstruction.

No DCC dependencies. Position clusters discover edge candidates, never merge
vertices by themselves. Repair requires a unique complete closed boundary cover.
Open/ambiguous repair candidates are held, with no partial remap returned.
"""
from collections import defaultdict
from itertools import product
from fractions import Fraction
import math

MAX_VERTICES = 500_000
MAX_CORNERS = 1_500_000


class TopologyHold(ValueError):
    pass


def _exact_zero_triangle(points, face):
    """Exact represented-coordinate arithmetic: no underflow/overflow epsilon."""
    # Float multiplication/subtraction can underflow or overflow even for
    # finite positions. Fractions preserve the actual finite float values.
    p, q, r = ([Fraction(x) for x in points[i]] for i in face)
    a = [x-y for x,y in zip(q,p)]; b = [x-y for x,y in zip(r,p)]
    return all(value == 0 for value in
               (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]))


def filter_zero_area_triangles(points, faces):
    """Plan a working-copy face filter; retain points and original corner IDs.

    Validate every coordinate/index before dropping anything. Only triangles
    whose represented coordinates have exactly zero area may be omitted.
    The independent conservative seam validator still runs on retained faces.
    """
    report = {'algorithm':'exact_zero_area_triangle_filter_v1'}
    try:
        if not points or not faces or len(points)>MAX_VERTICES or sum(map(len,faces))>MAX_CORNERS:
            raise TopologyHold('MESH_SIZE_LIMIT')
        points = [tuple(map(float,p)) for p in points]
        faces = [list(face) for face in faces]
        if any(len(p)!=3 or not all(math.isfinite(x) for x in p) for p in points):
            raise TopologyHold('NONFINITE_POSITION')
        for face in faces:
            if len(face)<3 or any(type(v) is not int or v<0 or v>=len(points) for v in face):
                raise TopologyHold('INVALID_FACE_INDEX_OR_LENGTH')
        kept=[]; corners=[]; removed=[]; offset=0
        for index,face in enumerate(faces):
            if len(face)==3 and _exact_zero_triangle(points,face):
                removed.append(index)
            else:
                kept.append(index); corners.extend(range(offset,offset+len(face)))
            offset += len(face)
        retained = [faces[i] for i in kept]
        report.update(original_faces=len(faces),original_triangles=sum(len(f)-2 for f in faces),
                      removed_zero_area_triangles=len(removed),removed_face_indices=removed,
                      retained_faces=len(retained),retained_triangles=sum(len(f)-2 for f in retained),
                      points_preserved=True,unused_vertices_after_filter=len(points)-len({v for f in retained for v in f}))
        if not retained:
            raise TopologyHold('NO_RETAINED_FACES_AFTER_ZERO_AREA_FILTER')
        return {'faces':retained,'kept_face_indices':kept,'kept_corner_indices':corners},dict(report,status='PASS')
    except (TopologyHold,TypeError,ValueError,OverflowError) as error:
        reason=str(error) if isinstance(error,TopologyHold) else 'INVALID_ARRAY_DATA'
        return None,dict(report,status='HOLD',reason='CLEAN_DEGENERATE_FILTER_HOLD: '+reason)


def edges(faces):
    result = defaultdict(list)
    for face_id, face in enumerate(faces):
        for a, b in zip(face, face[1:] + face[:1]):
            result[tuple(sorted((a, b)))].append((face_id, a, b))
    return result


def components(faces):
    neighbors = defaultdict(set)
    for face in faces:
        for a, b in zip(face, face[1:] + face[:1]):
            neighbors[a].add(b); neighbors[b].add(a)
    pending = set(neighbors)
    count = 0
    while pending:
        count += 1
        stack = [pending.pop()]
        while stack:
            for n in neighbors[stack.pop()]:
                if n in pending:
                    pending.remove(n); stack.append(n)
    return count


def metrics(points, faces, corner_uvs=None):
    emap = edges(faces)
    out = {'vertices': len(points), 'triangles': sum(len(f)-2 for f in faces),
           'faces': len(faces), 'connected_components': components(faces),
           'boundary_edges': sum(len(v)==1 for v in emap.values()),
           'nonmanifold_edges': sum(len(v)>2 for v in emap.values())}
    if corner_uvs is not None:
        # Face adjacency is allowed only if both UV endpoints match across edge.
        lookup = {}
        for fi, (face, uv) in enumerate(zip(faces, corner_uvs)):
            for i,(a,b) in enumerate(zip(face,face[1:]+face[:1])):
                lookup[(fi,a,b)] = (tuple(uv[i]),tuple(uv[(i+1)%len(face)]))
        graph = defaultdict(set)
        for paired in emap.values():
            if len(paired)!=2:
                continue
            (f,a,b),(g,c,d)=paired
            first,last=lookup[(f,a,b)],lookup[(g,c,d)]
            if a==d and b==c and first==last[::-1]:
                graph[f].add(g); graph[g].add(f)
        pending=set(range(len(faces))); shells=0
        while pending:
            shells+=1; stack=[pending.pop()]
            while stack:
                for other in graph[stack.pop()]:
                    if other in pending:
                        pending.remove(other); stack.append(other)
        out['uv_shells']=shells
    return out


def _validate(points, faces):
    if not points or not faces or len(points)>MAX_VERTICES or sum(map(len,faces))>MAX_CORNERS:
        raise TopologyHold('MESH_SIZE_LIMIT')
    if any(len(p)!=3 or not all(math.isfinite(x) for x in p) for p in points):
        raise TopologyHold('NONFINITE_POSITION')
    for f in faces:
        if len(f)<3 or len(set(f))!=len(f) or any(type(v) is not int or v<0 or v>=len(points) for v in f):
            raise TopologyHold('INVALID_OR_DEGENERATE_FACE')
        p=points[f[0]];area=0.0
        for i in range(1,len(f)-1):
            a=[x-y for x,y in zip(points[f[i]],p)];b=[x-y for x,y in zip(points[f[i+1]],p)]
            cross=(a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
            area+=sum(x*x for x in cross)
        if area<=1e-28:
            raise TopologyHold('ZERO_AREA_FACE')
    for pair in edges(faces).values():
        if len(pair)>2:
            raise TopologyHold('SOURCE_NONMANIFOLD_EDGE')
        if len(pair)==2 and pair[0][1:]==pair[1][1:]:
            raise TopologyHold('SOURCE_INCONSISTENT_WINDING')


def _closed_vertex_links(faces):
    links=defaultdict(lambda:defaultdict(set))
    for face in faces:
        for i,v in enumerate(face):
            a,b=face[i-1],face[(i+1)%len(face)]
            links[v][a].add(b); links[v][b].add(a)
    for graph in links.values():
        if any(len(v)!=2 for v in graph.values()):
            return False
        visited=set(); stack=[next(iter(graph))]
        while stack:
            n=stack.pop()
            if n not in visited:
                visited.add(n); stack.extend(graph[n]-visited)
        if len(visited)!=len(graph):
            return False
    return True


def seam_plan(points, faces):
    """Return vertex remap only after validating the whole candidate object.

    Scope is a single imported source object, never scene-wide or cross-draw-call.
    Nonclosed mixed boundaries deliberately HOLD instead of guessing provenance.
    """
    report={'algorithm':'unique_opposite_closed_boundary_cover_v1'}
    initial={}
    try:
        if len(points)>MAX_VERTICES or sum(map(len,faces))>MAX_CORNERS:
            raise TopologyHold('MESH_SIZE_LIMIT')
        points=[tuple(map(float,p)) for p in points]
        faces=[list(f) for f in faces]
        _validate(points,faces)
        initial=metrics(points,faces);report['before']=initial
        boundary=[p[0] for p in edges(faces).values() if len(p)==1]
        if not boundary:
            if not _closed_vertex_links(faces):
                raise TopologyHold('SOURCE_NONMANIFOLD_VERTEX')
            return list(range(len(points))),dict(report,status='PASS',merges=0,after=initial)
        diagonal=math.sqrt(sum((max(p[k] for p in points)-min(p[k] for p in points))**2 for k in range(3)))
        epsilon=max(diagonal*1e-7,1e-10)
        report['local_position_tolerance']=epsilon
        clusters=[]; cells=defaultdict(list); ids=[]
        for p in points:
            cell=tuple(math.floor(x/epsilon) for x in p)
            matches=[]
            for delta in product((-1,0,1),repeat=3):
                for group in cells.get(tuple(a+b for a,b in zip(cell,delta)),()):
                    if sum((a-b)**2 for a,b in zip(p,clusters[group]))<=epsilon**2:
                        matches.append(group)
            if len(matches)>1:
                raise TopologyHold('AMBIGUOUS_POSITION_CLUSTER')
            if not matches:
                matches=[len(clusters)]; clusters.append(p); cells[cell].append(matches[0])
            ids.append(matches[0])
        groups=defaultdict(list)
        for f,a,b in boundary:
            if ids[a]==ids[b]:
                raise TopologyHold('ZERO_LENGTH_BOUNDARY')
            groups[tuple(sorted((ids[a],ids[b])))].append((f,a,b))
        pairs=[]; unmatched=0
        for group in groups.values():
            if len(group)==1:
                unmatched+=1; continue
            if len(group)!=2:
                raise TopologyHold('AMBIGUOUS_BOUNDARY_EDGE')
            first,other=group
            if first[0]==other[0] or ids[first[1]]!=ids[other[2]] or ids[first[2]]!=ids[other[1]]:
                raise TopologyHold('NON_OPPOSITE_BOUNDARY_EDGE')
            if any(sum((x-y)**2 for x,y in zip(points[a],points[b]))>epsilon**2
                   for a,b in ((first[1],other[2]),(first[2],other[1]))):
                raise TopologyHold('INEXACT_EDGE_PAIR')
            pairs.append((first,other))
        if not pairs:
            return list(range(len(points))),dict(report,status='PASS',merges=0,after=initial)
        if unmatched:
            raise TopologyHold('OPEN_BOUNDARY_WITH_SEAM_CANDIDATES')
        parent=list(range(len(points)))
        def find(n):
            while parent[n]!=n:
                parent[n]=parent[parent[n]]; n=parent[n]
            return n
        for (_,a,b),(_,c,d) in pairs:
            for x,y in ((a,d),(b,c)):
                x,y=find(x),find(y); parent[max(x,y)]=min(x,y)
        remap=[find(i) for i in range(len(points))]
        repaired=[[remap[v] for v in face] for face in faces]
        _validate(points,repaired)
        result=metrics(points,repaired)
        if result['boundary_edges'] or result['nonmanifold_edges'] or not _closed_vertex_links(repaired):
            raise TopologyHold('RESULT_NOT_CLOSED_VERTEX_MANIFOLD')
        merges=len(points)-len(set(remap))
        result['vertices']=len(set(remap))
        return remap,dict(report,status='PASS',merges=merges,paired_edges=len(pairs),after=result)
    except (TopologyHold,TypeError,ValueError,OverflowError) as exc:
        if not isinstance(exc,TopologyHold):
            exc=TopologyHold('INVALID_ARRAY_DATA')
        return None,dict(report,status='HOLD',merges=0,reason='TOPOLOGY_WELD_HOLD: '+str(exc),after=initial)
