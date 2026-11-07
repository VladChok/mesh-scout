"""A detached editable annulus on one artist-approved, camera-visible eyelid band."""

from collections import Counter, defaultdict
import math

import numpy as np
from scipy.ndimage import gaussian_filter1d

from p05.seal import require
from p06_guides.fit import simple_periodic_outline, to_world
from p06_guides.path import band_path
from p06_guides.surface import CELL_PX, RaySurface, evaluate_periodic


DISTANCE_LIMIT_M = 0.0005
MAX_QUADS = 1536
AREA_ABS_PX2 = 1e-9
AREA_REL = 2e-8
DIAGONALS = {"02": ((0, 1, 2), (0, 2, 3)), "13": ((0, 1, 3), (1, 2, 3))}


def _cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _area(poly):
    if len(poly) < 3:
        return 0.0
    a = poly[0]
    return abs(sum(_cross(a, poly[i-1], poly[i]) for i in range(2, len(poly)))) * .5


def _lines(tri):
    orientation = 1 if _cross(*tri) > 0 else -1
    lines = []
    for a, b in zip(tri, (tri[1], tri[2], tri[0])):
        dx, dy = (b[0]-a[0])*orientation, (b[1]-a[1])*orientation
        lines.append((-dy, dx, a[0], a[1], 0.0))
    return lines


def _value(line, p):
    a, b, x, y, h = line
    return a*(p[0]-x) + b*(p[1]-y) + h


def _clip(poly, line, positive=True):
    if not poly:
        return []
    values = [_value(line, p) for p in poly]
    if not positive:
        values = [-v for v in values]
    if min(values) >= 0:
        return poly
    if max(values) <= 0:
        return []
    out = []
    previous, u = poly[-1], values[-1]
    for point, v in zip(poly, values):
        if (u < 0 < v) or (v < 0 < u):
            f = u/(u-v)
            out.append((previous[0]+f*(point[0]-previous[0]), previous[1]+f*(point[1]-previous[1])))
        if v >= 0:
            out.append(point)
        previous, u = point, v
    return out


def _intersection(poly, lines):
    for line in lines:
        poly = _clip(poly, line)
        if len(poly) < 3:
            return []
    return poly


def _subtract(poly, lines):
    """Disjoint convex pieces outside a convex half-plane intersection."""
    if _area(_intersection(poly, lines)) <= 1e-13:
        return [poly]
    remainder = []
    for line in lines:
        if min(_value(line,p) for p in poly)>=0:
            continue
        exterior = _clip(poly, line, False)
        if _area(exterior) > 1e-13:
            remainder.append(exterior)
        poly = _clip(poly, line)
        if len(poly) < 3:
            break
    return remainder


def _depth(screen):
    (x, y, z), b, c = screen
    bx, by, bz = b[0]-x, b[1]-y, b[2]-z
    cx, cy, cz = c[0]-x, c[1]-y, c[2]-z
    den = bx*cy - by*cx
    require(abs(den) > 1e-13, "ZERO_PROJECTED_FACET")
    return ((bz*cy-by*cz)/den, (bx*cz-bz*cx)/den, x, y, z)


def _normal(points):
    v = np.cross(points[1]-points[0], points[2]-points[0])
    n = float(np.linalg.norm(v))
    require(n > 0 and math.isfinite(n), "ZERO_FACET")
    return v/n


class _Overlay:
    def __init__(self, surface, approved, check):
        self.surface = surface
        self.approved = approved
        self.cache = {}
        self.operations = 0
        self.check = check

    def candidates(self, poly):
        xmin, xmax = min(p[0] for p in poly), max(p[0] for p in poly)
        ymin, ymax = min(p[1] for p in poly), max(p[1] for p in poly)
        cam = self.surface.camera
        require(0 <= xmin <= xmax <= cam.width and 0 <= ymin <= ymax <= cam.height, "QUAD_OUTSIDE_VIEW")
        keys = set()
        for y in range(int(ymin//CELL_PX), int(ymax//CELL_PX)+1):
            for x in range(int(xmin//CELL_PX), int(xmax//CELL_PX)+1):
                keys.update(self.surface.bins.get((x,y), ()))
        require(len(keys) <= 4096, "FACET_VISIBILITY_LIMIT")
        rows = []
        for key in sorted(keys):
            if key not in self.cache:
                screen = self.surface.screen[key].tolist()
                points = [p[:2] for p in screen]
                self.cache[key] = (_lines(points), _depth(screen), _normal(self.surface.world[key]),
                                   self.surface.refs[key], self.surface.refs[key] in self.approved)
            lines, depth, normal, ref, owned = self.cache[key]
            clip = _intersection(poly, lines)
            if _area(clip) > 1e-13:
                rows.append((clip, lines, depth, normal, ref, owned))
        return rows

    def visible(self, poly):
        rows = self.candidates(poly)
        out = []
        for i, (clip, _, depth, normal, ref, owned) in enumerate(rows):
            pieces = [clip]
            for j, (_, other_lines, other_depth, _, _, _) in enumerate(rows):
                if not j%128:
                    self.check()
                if i == j:
                    continue
                self.operations += len(pieces)
                require(self.operations <= 4_000_000, "FACET_OVERLAY_LIMIT")
                p = clip[0]
                z = _value(depth,p)
                gap = _value(other_depth,p)-z
                # Conservatively remove positive-area depth ties as well as nearer opaque geometry.
                tie = 1e-10 + 2e-14 * max(1., *(abs(_value(depth,q)) for q in clip),
                                          *(abs(_value(other_depth,q)) for q in clip))
                relation = (other_depth[0]-depth[0], other_depth[1]-depth[1], p[0], p[1], gap+tie)
                if max(_value(relation,q) for q in clip) < 0:
                    continue
                occlusion = [*other_lines, relation]
                pieces = [q for subject in pieces for q in _subtract(subject, occlusion)]
                require(len(pieces) <= 512, "FACET_OVERLAY_LIMIT")
                if not pieces:
                    break
            for piece in pieces:
                out.append((piece, depth, normal, ref, owned))
        return out, [r[1] for r in rows if r[5]]


def assess_facets(surface, approved, positions_m, quads, *, diagonals=None, include_fragments=False, check=lambda:None):
    """Measure complete visible facet footprints for both diagonals or the selected native diagonals.

    Each reported convex fragment has a single unique front source triangle. Source and reconstructed
    depth on a fragment are affine, so the extremal absolute difference occurs at a fragment vertex.
    """
    check()
    xyz = np.asarray(positions_m,dtype=float)
    faces = np.asarray(quads)
    require(xyz.ndim==2 and xyz.shape[1]==3 and np.isfinite(xyz).all() and faces.ndim==2 and faces.shape[1]==4
            and 0<len(faces)<=MAX_QUADS and faces.dtype.kind in "iu" and faces.min()>=0 and faces.max()<len(xyz),
            "QUAD_INPUT")
    require(diagonals is None or (len(diagonals)==len(faces) and all(k in DIAGONALS for k in diagonals)), "NATIVE_DIAGONALS")
    screen=surface.camera.project(xyz)
    overlay=_Overlay(surface,surface.approved_faces(approved,check=check),check)
    fragments=[]
    errors=np.zeros(len(faces))
    missing=np.zeros(len(faces))
    worst_angles=np.zeros(len(faces))
    normal_angles=[]
    totals=defaultdict(float)
    facet_count=fragment_count=bad_facets=0
    oriented_axis={"+X":(1,0,0),"-X":(-1,0,0),"+Z":(0,0,1),"-Z":(0,0,-1)}[surface.camera.direction]
    reverse_refs=set()
    reversed_overlaps=0
    reversed_area=0.
    for fi,quad in enumerate(faces):
        if fi%16==0:
            check()
        for diagonal in (DIAGONALS if diagonals is None else (diagonals[fi],)):
            for local_ids in DIAGONALS[diagonal]:
                ids=quad[list(local_ids)]
                tri=screen[ids].tolist()
                poly=[v[:2] for v in tri]
                require(_cross(*poly)<-1e-12, "QUAD_PROJECTED_FOLD")
                size=_area(poly)
                patch_depth=_depth(tri)
                patch_normal=_normal(xyz[ids])
                require(patch_normal@oriented_axis>0,"QUAD_BACK_FACING")
                visible, owned_lines=overlay.visible(poly)
                owned_area=foreign_area=occluding_area=0.
                facet_count+=1
                for piece,source_depth,normal,ref,owned in visible:
                    area=_area(piece)
                    if not owned:
                        foreign_area+=area
                        outside=[piece]
                        for lines in owned_lines:
                            outside=[r for sub in outside for r in _subtract(sub,lines)]
                        occluding_area+=max(0.,area-sum(_area(r) for r in outside))
                        continue
                    owned_area+=area
                    fragment_count+=1
                    hz=[_value(source_depth,p) for p in piece]
                    hp=[_value(patch_depth,p) for p in piece]
                    loss=max(abs(s-p) for s,p in zip(hz,hp))
                    errors[fi]=max(errors[fi],loss)
                    reverse_source=normal@oriented_axis<0
                    if reverse_source:
                        reverse_refs.add(ref)
                        reversed_overlaps+=1
                        reversed_area+=area
                    dot=float(np.clip(patch_normal@(-normal if reverse_source else normal),-1.,1.))
                    angle=math.degrees(math.acos(dot))
                    worst_angles[fi]=max(worst_angles[fi],angle)
                    normal_angles.append((angle,area))
                    if include_fragments:
                        require(fragment_count<=200_000,"FRAGMENT_LIMIT")
                        xy=np.asarray(piece)
                        fragments.append({"quad":fi,"diagonal":diagonal,"patch_triangle":ids.tolist(),
                                          "source_ref":list(ref),"view_px":xy.tolist(),"normal_dot":dot,"area_px2":area,
                                          "source_m":to_world(surface.camera,xy,np.asarray(hz)).tolist(),
                                          "patch_m":to_world(surface.camera,xy,np.asarray(hp)).tolist()})
                deficit=max(0.,size-owned_area)
                missing[fi]=max(missing[fi],deficit)
                tolerance=max(AREA_ABS_PX2,AREA_REL*size)
                bad_facets+=int(deficit>tolerance or owned_area+foreign_area>size+tolerance)
                totals["tested_area_px2"]+=size
                totals["visible_approved_area_px2"]+=owned_area
                totals["visible_unapproved_area_px2"]+=foreign_area
                totals["unapproved_occluding_approved_area_px2"]+=occluding_area
                totals["ambiguous_or_empty_area_px2"]+=max(0.,size-owned_area-foreign_area)
    total=sum(w for _,w in normal_angles)
    acc=p95=0.
    for angle,w in sorted(normal_angles):
        acc+=w
        if acc>=total*.95:
            p95=angle
            break
    metrics={**totals,"facets_tested":facet_count,"visible_fragments":fragment_count,"uncovered_facets":bad_facets,
             "max_surface_depth_error_m":float(errors.max()),"max_facet_uncovered_area_px2":float(missing.max()),
             "area_tolerance_abs_px2":AREA_ABS_PX2,"area_tolerance_relative":AREA_REL,
             "normal_angle_area_p95_deg":p95 if total else None,
             "normal_angle_max_deg":max((a for a,_ in normal_angles),default=None),
             "raw_back_facing_source_faces":len(reverse_refs),"raw_back_facing_source_fragments":reversed_overlaps,
             "raw_back_facing_source_area_px2":reversed_area}
    result={"metrics":metrics,"quad_errors_m":errors.tolist(),"quad_uncovered_px2":missing.tolist(),
            "quad_max_normal_deg":worst_angles.tolist()}
    if include_fragments:
        result["source_fragments"]=fragments
    check()
    return result


def validate_annulus(positions_m, quads, view_px, rows, columns, center):
    """Prove an oriented mesh annulus and a one-to-one polar projection of all four-corner cells."""
    xyz=np.asarray(positions_m,dtype=float)
    xy=np.asarray(view_px,dtype=float)
    faces=np.asarray(quads)
    require(type(rows) is int and type(columns) is int and rows>=1 and columns>=3 and rows*columns<=MAX_QUADS
            and xyz.shape==((rows+1)*columns,3) and xy.shape==(len(xyz),2) and np.isfinite(xyz).all()
            and np.isfinite(xy).all() and faces.shape==(rows*columns,4) and faces.dtype.kind in "iu", "ANNULUS_SIZE")
    offsets=xy.reshape(rows+1,columns,2)-center
    radius=np.linalg.norm(offsets,axis=2)
    require(radius.min()>1e-6,"QUAD_RADIAL_ORDER")
    unit=offsets/radius[:,:,None]
    a=unit[0]
    b=np.roll(a,-1,axis=0)
    turns=np.arctan2(a[:,0]*b[:,1]-a[:,1]*b[:,0],np.sum(a*b,axis=1))
    require(np.max(abs(turns))<math.pi and abs(turns.sum()-2*math.pi)<1e-7,"QUAD_WINDING")
    edges=Counter()
    balance=Counter()
    areas=[]
    min_corner=1.
    for fi,quad in enumerate(faces):
        r,j=divmod(fi,columns)
        k=(j+1)%columns
        require(quad.tolist()==[r*columns+j,r*columns+k,(r+1)*columns+k,(r+1)*columns+j], "QUAD_CONNECTIVITY")
        for i in range(4):
            u,v=int(quad[i]),int(quad[(i+1)%4])
            edge=tuple(sorted((u,v)))
            edges[edge]+=1
            balance[edge]+=1 if u<v else -1
            p,q,t=xy[quad[(i-1)%4]],xy[u],xy[v]
            signed=-_cross(p,q,t)
            lengths=np.linalg.norm(p-q)*np.linalg.norm(t-q)
            require(signed>1e-10 and lengths>0,"QUAD_PROJECTED_FOLD")
            min_corner=min(min_corner,signed/lengths)
        areas.append(_area(xy[quad]))
    cycles=[list(range(columns)),list(range(rows*columns,(rows+1)*columns))]
    expected={tuple(sorted((cycle[i-1],cycle[i]))) for cycle in cycles for i in range(columns)}
    require({e for e,n in edges.items() if n==1}==expected and all(n==1 or (n==2 and balance[e]==0) for e,n in edges.items())
            and len(xyz)-len(edges)+len(faces)==0,"ANNULUS_MANIFOLD")
    # A conforming map with positive facet orientation has covering degree one inside the
    # outer boundary and zero inside the hole when its two boundary polygons are simple,
    # nested and disjoint. This excludes interior overlap for either diagonal and the
    # positive-Jacobian bilinear interpolation of each projected convex quadrilateral.
    contours=[xy[c] for c in cycles]
    require(_contains(contours[0],center) and _contains(contours[1],contours[0][0])
            and not _contains(contours[0],contours[1][0]),"QUAD_BOUNDARY_NESTING")
    for r,contour in enumerate(contours):
        for i,(p,q) in enumerate(zip(contour,np.roll(contour,-1,axis=0))):
            for other in range(r,len(contours)):
                for j,(s,t) in enumerate(zip(contours[other],np.roll(contours[other],-1,axis=0))):
                    if r==other and (j<=i or j==(i+1)%columns or i==(j+1)%columns):
                        continue
                    require(not _crosses(p,q,s,t),"QUAD_BOUNDARY_CROSSING")
    return {"euler_characteristic":0,"boundary_cycles":2,"boundary_edges":2*columns,"nonmanifold_edges":0,
            "source_camera_winding":1,"min_projected_corner_sine":float(min_corner),
            "projected_area_px2":float(sum(areas)),"min_quad_area_px2":float(min(areas)),
            "self_intersection":"EXCLUDED_BY_NESTED_SIMPLE_BOUNDARIES_AND_POSITIVE_PROJECTED_FACET_DEGREE"}


def _guide_sampling(camera,cvs,columns):
    n=len(cvs)
    ts=np.arange(768)*n/768
    world=evaluate_periodic(cvs,ts)
    xy=camera.project(world)[:,:2]
    edges=np.roll(xy,-1,axis=0)-xy
    lengths=np.linalg.norm(edges,axis=1)
    require(lengths.min()>1e-9,"ZERO_GUIDE_STEP")
    direction=edges/lengths[:,None]
    before=np.roll(direction,1,axis=0)
    turn=np.abs(np.arctan2(before[:,0]*direction[:,1]-before[:,1]*direction[:,0],np.sum(before*direction,axis=1)))
    turns=gaussian_filter1d(.5*(turn+np.roll(turn,-1)),4.,mode="wrap")
    travel=np.linalg.norm(np.roll(world,-1,axis=0)-world,axis=1)
    weights=.11+.40*lengths/lengths.mean()+.24*travel/travel.mean()+.25*turns/max(turns.mean(),1e-9)
    cumulative=np.r_[0.,np.cumsum(weights)]
    return np.interp(np.arange(columns)*cumulative[-1]/columns,cumulative,np.r_[ts,n])


def _widths(xy,center,distance,unit=None):
    if unit is None:
        unit=xy-center
        unit=unit/np.linalg.norm(unit,axis=1)[:,None]
    # Sample the contiguous radial corridor; ports into disconnected material never widen a row.
    stop=np.max(np.ptp(xy,axis=0))*1.25+4.
    steps=np.arange(0,stop,.25)
    h,w=distance.shape
    widths=[]
    for sign in (-1,1):
        sample=xy[:,None,:]+sign*unit[:,None,:]*steps[None,:,None]
        ij=np.floor(sample).astype(int)
        valid=(ij[:,:,0]>=0)&(ij[:,:,0]<w)&(ij[:,:,1]>=0)&(ij[:,:,1]<h)
        val=distance[np.clip(ij[:,:,1],0,h-1),np.clip(ij[:,:,0],0,w-1)]
        valid &= val>0
        require(valid[:,0].all() and (~valid).any(axis=1).all(),"GUIDE_CORRIDOR")
        raw=steps[np.argmax(~valid,axis=1)]-.55
        smooth=gaussian_filter1d(raw,1.,mode="wrap")
        widths.append(np.minimum(smooth,raw)*.91)
    require(min(np.min(v) for v in widths)>.8,"NARROW_QUAD_CORRIDOR")
    return unit,widths


def _contains(polygon,p):
    x,y=p
    inside=False
    for a,b in zip(polygon,np.roll(polygon,-1,axis=0)):
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            inside=not inside
    return inside


def _crosses(a,b,c,d):
    if any(max(a[k],b[k])<min(c[k],d[k]) or max(c[k],d[k])<min(a[k],b[k]) for k in (0,1)):
        return False
    return _cross(a,b,c)*_cross(a,b,d)<=0 and _cross(c,d,a)*_cross(c,d,b)<=0


def _mark_edges_clear(xy,mark):
    outer=np.asarray(mark["polygon"],float)
    hole=np.asarray(mark["holes"][0],float)
    for ring in (xy[0],xy[-1]):
        for a,b in zip(ring,np.roll(ring,-1,axis=0)):
            if not _contains(outer,a) or _contains(hole,a):
                return False
            for contour in (outer,hole):
                if any(_crosses(a,b,c,d) for c,d in zip(contour,np.roll(contour,-1,axis=0))):
                    return False
    return True


def _face_crossings(surface,scope,cvs,check):
    """Partition the actual curve at projected source edges, then identify the front face on every interval."""
    camera=surface.camera
    n=len(cvs)
    ts=np.linspace(0,n,1025)
    path=camera.project(evaluate_periodic(cvs,ts))[:,:2]
    lookup={ref:i for i,ref in enumerate(surface.refs) if ref in scope}
    edges={}
    for ref,key in lookup.items():
        for ia,ib in ((0,1),(1,2),(2,0)):
            ends=tuple(sorted((tuple(surface.screen[key,ia,:2]),tuple(surface.screen[key,ib,:2]))))
            edges[ends]=None
    candidates=[0.]
    for k,(a,b) in enumerate(edges):
        if not k%32:
            check()
        a,b=np.array(a),np.array(b)
        d=b-a
        l2=d@d
        if l2<1e-12:
            continue
        val=d[0]*(path[:,1]-a[1])-d[1]*(path[:,0]-a[0])
        for i in np.flatnonzero((val[:-1]<0)!=(val[1:]<0)):
            frac=val[i]/(val[i]-val[i+1])
            approximate=path[i]+frac*(path[i+1]-path[i])
            if not -.002<=((approximate-a)@d/l2)<=1.002:
                continue
            lo,hi=ts[i:i+2]
            for _ in range(45):
                m=(lo+hi)*.5
                p=camera.project(evaluate_periodic(cvs,[m]))[0,:2]
                if (_cross(a,b,p)<0)==(val[i]<0):
                    lo=m
                else:
                    hi=m
            t=(lo+hi)*.5
            if -1e-8<=(p-a)@d/l2<=1.+1e-8 and 1e-8<t<n-1e-8:
                candidates.append(t)
    knots=[]
    for t in sorted(candidates):
        if not knots or t-knots[-1]>1e-7:
            knots.append(t)
    mids=(np.array(knots)+np.r_[knots[1:],n])*.5
    owners=[]
    for p in camera.project(evaluate_periodic(cvs,mids))[:,:2]:
        h=surface.hit(p,scope,check=check)
        require(h["status"]=="HIT","CENTER_ROW_UNSUPPORTED")
        e=h["evidence"][0]
        owners.append((e["part"],e["face"]))
    changes=[]
    for i,t in enumerate(knots):
        l,r=owners[i-1],owners[i]
        if l==r:
            continue
        lk,rk=lookup[l],lookup[r]
        shared=set(map(tuple,surface.world[lk]))&set(map(tuple,surface.world[rk]))
        require(len(shared)==2,"GUIDE_DISCONTINUOUS_SOURCE_EDGE")
        p,q=sorted(shared)
        a,b=camera.project(np.asarray([p,q]))[:,:2]
        direction=b-a
        direction/=np.linalg.norm(direction)
        tangent=np.diff(camera.project(evaluate_periodic(cvs,[t-1e-6,t+1e-6]))[:,:2],axis=0)[0]
        if direction[0]*tangent[1]-direction[1]*tangent[0]<0:
            direction=-direction
        changes.append((t,lk,rk,direction))
    require(len(changes)<=160,"GUIDE_FACE_CROSSING_LIMIT")
    return changes


def _source_grid(camera,cvs,center,base,surface,transitions,scope,feature_threshold):
    n=len(cvs)
    view={"+X":(1,0,0),"-X":(-1,0,0),"+Z":(0,0,1),"-Z":(0,0,-1)}[camera.direction]
    features=[]
    for t,lk,rk,d in transitions:
        u,v=_normal(surface.world[lk]),_normal(surface.world[rk])
        u*=np.sign(u@view)
        v*=np.sign(v@view)
        angle=math.degrees(math.acos(float(np.clip(u@v,-1.,1.))))
        if angle>=feature_threshold:
            tangent=np.diff(camera.project(evaluate_periodic(cvs,[t-1e-6,t+1e-6]))[:,:2],axis=0)[0]
            natural=np.array([tangent[1],-tangent[0]])/np.linalg.norm(tangent)
            strength=1. if feature_threshold==0 else np.clip((angle-20.)/35.,0.,1.)
            directed=strength*d+(1-strength)*natural
            features.append((t,lk,rk,directed/np.linalg.norm(directed)))
    transitions=features
    if not transitions:
        ts=base
        xy=camera.project(evaluate_periodic(cvs,ts))[:,:2]
        ds=xy-center
        ds/=np.linalg.norm(ds,axis=1)[:,None]
        return ts,ds,[[] for _ in ts],[]
    base=np.r_[base,n]
    ph=np.arange(len(base),dtype=float)
    phase=lambda t:np.interp(t%n,base,ph)+(len(base)-1)*math.floor(t/n)
    param=lambda t:np.interp(t%(len(base)-1),ph,base)+n*math.floor(t/(len(base)-1))
    samples=[]
    for i,(lo,left,right,d0) in enumerate(transitions):
        hi=transitions[(i+1)%len(transitions)][0]+(n if i+1==len(transitions) else 0)
        d1=transitions[(i+1)%len(transitions)][3]
        start,end=phase(lo),phase(hi)
        divisions=max(1,int(round(end-start)))
        for k in range(divisions):
            f=k/divisions
            t=lo if k==0 else param(start+f*(end-start))%n
            tangent=np.diff(camera.project(evaluate_periodic(cvs,[t-1e-6,t+1e-6]))[:,:2],axis=0)[0]
            perpendicular=np.array([tangent[1],-tangent[0]])/np.linalg.norm(tangent)
            d=(1-f)*d0+f*d1+math.sin(math.pi*f)*perpendicular
            d=d/np.linalg.norm(d)
            samples.append((t,d,[left,right] if k==0 else [],k==0))
    samples.sort(key=lambda a:a[0])
    ts=np.asarray([s[0] for s in samples])
    directions=np.asarray([s[1] for s in samples])
    owners=[s[2] for s in samples]
    refs={ref:k for k,ref in enumerate(surface.refs) if ref in scope}
    for i,p in enumerate(camera.project(evaluate_periodic(cvs,ts))[:,:2]):
        if not owners[i]:
            h=surface.hit(p,scope)
            require(h["status"]=="HIT","CENTER_ROW_UNSUPPORTED")
            owners[i]=[refs[e["part"],e["face"]] for e in h["evidence"]]
    anchors=[{"guide_parameter":float(s[0]),"source_faces":[list(surface.refs[k]) for k in s[2]]}
             for s in samples if s[3]]
    return ts,directions,owners,anchors


def _width_limits(xy,directions,owners,surface,wishes):
    broad=np.asarray(wishes).copy()
    local=broad.copy()
    count=len(xy)
    for j,(p,d) in enumerate(zip(xy,directions)):
        for neighbor in ((j-1)%count,(j+1)%count):
            s=directions[neighbor]
            delta=p-xy[neighbor]
            side=s[0]*delta[1]-s[1]*delta[0]
            required_sign=1 if neighbor==(j-1)%count else -1
            require(side*required_sign>1e-9,"TANGENT_SOURCE_COLUMN")
            change=s[0]*d[1]-s[1]*d[0]
            if abs(change)>1e-12:
                point=-side/change
                side_index=int(point>0)
                broad[side_index,j]=min(broad[side_index,j],abs(point)*.74)
        for key in owners[j]:
            for line in _lines(surface.screen[key,:,:2].tolist()):
                magnitude=math.hypot(line[0],line[1])
                gap=_value(line,p)/magnitude
                step=(line[0]*d[0]+line[1]*d[1])/magnitude
                # A source-edge column lies along the common segment of both adjacent faces.
                if abs(step)<1e-8 or gap<1e-6 and len(owners[j])==2:
                    continue
                side_index=int(step<0)
                local[side_index,j]=min(local[side_index,j],max(0.,gap/abs(step))*.84)
    safe=np.minimum(broad,local)
    require(broad.min()>.025, "COLLAPSED_EYELID_COLUMN")
    return broad,np.minimum(broad,np.maximum(safe,.025))


def _smooth_widths(camera,cvs,center,xy,directions,width,slope=.65):
    """Contract each side to a smooth lower envelope, parameterized by projected guide arclength."""
    curve=camera.project(evaluate_periodic(cvs,np.arange(2048)*len(cvs)/2048))[:,:2]
    relative=curve-center
    angle=np.unwrap(np.arctan2(relative[:,1],relative[:,0]))
    require(np.diff(angle).min()>0,"GUIDE_WINDING")
    radius=np.r_[np.linalg.norm(relative,axis=1),np.linalg.norm(relative[0])]
    arc=np.r_[0.,np.cumsum(np.linalg.norm(np.roll(curve,-1,axis=0)-curve,axis=1))]
    angle=np.r_[angle,angle[0]+2*math.pi]
    def coordinates(points):
        rel=points-center
        theta=angle[0]+np.remainder(np.arctan2(rel[:,1],rel[:,0])-angle[0],2*math.pi)
        return np.interp(theta,angle,arc),np.linalg.norm(rel,axis=1)-np.interp(theta,angle,radius)
    result=width.copy()
    for side,sign in enumerate((-1,1)):
        original=xy+sign*directions*width[side,:,None]
        knots,radial=coordinates(original)
        height=np.maximum(.10,sign*radial)
        def above(distance):
            points=xy+sign*directions*distance[:,None]
            s,h=coordinates(points)
            delta=np.abs((s[:,None]-knots[None,:]+arc[-1]/2)%arc[-1]-arc[-1]/2)
            # Each smooth distance cone bounds the local thickness. Smooth minimum retains
            # narrow features and suppresses single-column peaks independently on each side.
            ceilings=height[None,:]+slope*(np.sqrt(delta*delta+2.25)-1.5)
            low=ceilings.min(axis=1)
            envelope=low-.18*np.log(np.exp(-(ceilings-low[:,None])/.18).sum(axis=1))
            return sign*h>np.maximum(.10,envelope)
        lo=np.zeros(len(xy))
        hi=width[side].copy()
        for _ in range(28):
            middle=(lo+hi)/2
            beyond=above(middle)
            hi=np.where(beyond,middle,hi)
            lo=np.where(beyond,lo,middle)
        result[side]=np.minimum(width[side],(lo+hi)/2)
    return result


def _boundary_turns(xyg):
    turns=[]
    for ring in (xyg[0],xyg[-1]):
        edges=np.roll(ring,-1,axis=0)-ring
        forward=edges/np.linalg.norm(edges,axis=1)[:,None]
        before=np.roll(forward,1,axis=0)
        angles=np.degrees(np.abs(np.arctan2(before[:,0]*forward[:,1]-before[:,1]*forward[:,0],
                                           np.sum(before*forward,axis=1))))
        turns.append((float(angles.max()),float(np.percentile(angles,95))))
    return turns


def _smoothed_candidate(camera,cvs,center,xyg,faces,mark,surface,scope,raw_area,check):
    rows,columns=len(xyg)-1,xyg.shape[1]
    xy=xyg[rows//2]
    direction=xyg[-1]-xy
    direction=direction/np.linalg.norm(direction,axis=1)[:,None]
    width=np.array([np.linalg.norm(xyg[0]-xy,axis=1),np.linalg.norm(xyg[-1]-xy,axis=1)])
    width=_smooth_widths(camera,cvs,center,xy,direction,width,slope=.35)
    f=np.linspace(-1,1,rows+1)[:,None]
    grid=xy[None,:,:]+direction[None,:,:]*(np.where(f<0,width[0],width[1])*f)[:,:,None]
    if not _mark_edges_clear(grid,mark):
        return None
    hits=[surface.hit(p,scope,check=check) for p in grid.reshape(-1,2)]
    if any(h["status"]!="HIT" for h in hits):
        return None
    world=np.asarray([h["world_m"] for h in hits])
    try:
        metrics=validate_annulus(world,faces,grid.reshape(-1,2),rows,columns,center)
    except ValueError:
        return None
    q=assess_facets(surface,scope,world,faces,check=check)["metrics"]
    if (q["uncovered_facets"] or q["max_surface_depth_error_m"]>DISTANCE_LIMIT_M or
            q["normal_angle_area_p95_deg"] is None or q["normal_angle_area_p95_deg"]>35.
            or q["normal_angle_max_deg"]>75. or metrics["projected_area_px2"]<.75*raw_area):
        return None
    return grid,width,world,hits,metrics,q


def build_strip(parts,materials,camera,raster,mark,curve,approved,*,check=lambda:None):
    check()
    require(mark.get("id")==curve.get("id") and mark.get("id") in ("eye_a","eye_b")
            and curve.get("form")=="periodic" and curve.get("degree")==3 and len(mark["holes"])==1,"EYELID_GUIDE")
    cvs=np.asarray(curve["cvs_m"],float)
    surface=RaySurface(parts,materials,camera,check=check)
    scope=surface.approved_faces(approved,check=check)
    _,center,distance=band_path(raster,scope,mark,surface=surface,check=check)
    require(simple_periodic_outline(camera.project(cvs)[:,:2],center) is not None,"GUIDE_WINDING")
    crossings=_face_crossings(surface,scope,cvs,check)
    last="QUAD_FIT"
    for rows,base_count,feature_threshold in ((4,64,19.),(6,80,16.),(8,96,12.),(4,64,0.),(6,80,0.)):
        base=_guide_sampling(camera,cvs,base_count)
        ts,dirs,owners,anchors=_source_grid(camera,cvs,center,base,surface,crossings,scope,feature_threshold)
        columns=len(ts)
        guide=evaluate_periodic(cvs,ts)
        xy=camera.project(guide)[:,:2]
        _,wishes=_widths(xy,center,distance,dirs)
        try:
            broad,safe=_width_limits(xy,dirs,owners,surface,wishes)
        except ValueError as exc:
            if str(exc) not in ("HOLD_TANGENT_SOURCE_COLUMN","HOLD_COLLAPSED_EYELID_COLUMN"):
                raise
            last=str(exc)[5:]
            continue
        blend=np.ones_like(broad)
        shrink=np.ones_like(broad)
        j=np.arange(columns)
        k=np.roll(j,-1)
        faces=np.concatenate([np.column_stack((r*columns+j,r*columns+k,(r+1)*columns+k,(r+1)*columns+j))
                              for r in range(rows)])
        for attempt in range(16):
            check()
            width=shrink*(safe+(broad-safe)*blend)
            r=np.linspace(-1,1,rows+1)
            lengths=np.where(r[:,None]<0,width[0],width[1])*r[:,None]
            xyg=xy[None,:,:]+dirs[None,:,:]*lengths[:,:,None]
            if not _mark_edges_clear(xyg,mark):
                shrink*=.91
                last="MARK_BOUNDARY"
                continue
            hits=[surface.hit(p,scope,check=check) for p in xyg.reshape(-1,2)]
            misses=[i for i,h in enumerate(hits) if h["status"]!="HIT"]
            if misses:
                for i in misses:
                    r0,c=divmod(i,columns)
                    require(r0!=rows//2,"CENTER_ROW_UNSUPPORTED")
                    side=int(r0>rows//2)
                    blend[side,c]*=.4
                    shrink[side,c]*=.94
                last="VERTEX_OWNERSHIP"
                continue
            world=np.asarray([h["world_m"] for h in hits])
            try:
                metrics=validate_annulus(world,faces,xyg.reshape(-1,2),rows,columns,center)
            except ValueError as exc:
                if str(exc) not in ("HOLD_QUAD_BOUNDARY_CROSSING","HOLD_QUAD_PROJECTED_FOLD","HOLD_QUAD_BOUNDARY_NESTING"):
                    raise
                last=str(exc)[5:]
                bad_columns=set()
                for side,r0 in enumerate((0,rows)):
                    loop=xyg[r0]
                    for i,(a,b) in enumerate(zip(loop,np.roll(loop,-1,axis=0))):
                        for side2 in range(side,2):
                            other=xyg[(0,rows)[side2]]
                            for j,(c,d) in enumerate(zip(other,np.roll(other,-1,axis=0))):
                                if side==side2 and (j<=i or (j-i)%columns==1 or (i-j)%columns==1):
                                    continue
                                if _crosses(a,b,c,d):
                                    bad_columns.update(((side,i),(side,(i+1)%columns),(side2,j),(side2,(j+1)%columns)))
                if bad_columns:
                    for side,c in bad_columns:
                        shrink[side,c]*=.75
                else:
                    shrink*=.84
                continue
            result=assess_facets(surface,scope,world,faces,check=check)
            q=result["metrics"]
            bad=(np.asarray(result["quad_errors_m"])>DISTANCE_LIMIT_M)|(np.asarray(result["quad_max_normal_deg"])>75.)
            if q["uncovered_facets"]:
                bad|=np.asarray(result["quad_uncovered_px2"])>AREA_ABS_PX2
            if q["normal_angle_area_p95_deg"] is not None and q["normal_angle_area_p95_deg"]>35.:
                bad|=np.asarray(result["quad_max_normal_deg"])>35.
            if bad.any():
                cells=set()
                for fi in np.flatnonzero(bad):
                    row,col=divmod(int(fi),columns)
                    cells.update(((int(row>=rows//2),col),(int(row>=rows//2),(col+1)%columns)))
                for side,c in cells:
                    if blend[side,c]<.015:
                        blend[side,c]=0
                        shrink[side,c]*=.92
                    else:
                        blend[side,c]*=.42
                last="SOURCE_FIT"
                continue
            previous_turns=_boundary_turns(xyg)
            raw_area=metrics["projected_area_px2"]
            smoother=_smoothed_candidate(camera,cvs,center,xyg,faces,mark,surface,scope,raw_area,check)
            if smoother is not None:
                xyg,width,world,hits,metrics,q=smoother
            final_turns=_boundary_turns(xyg)
            center_error=np.linalg.norm(world.reshape(rows+1,columns,3)[rows//2]-guide,axis=1)
            require(float(center_error.max())<=DISTANCE_LIMIT_M,"GUIDE_CENTER_DISTANCE")
            metrics.update(q)
            metrics.update(max_center_guide_error_m=float(center_error.max()),surface_distance_limit_m=DISTANCE_LIMIT_M,
                           band_mask_pixels=int(np.count_nonzero(distance)),min_inner_width_px=float(width[0].min()),
                           min_outer_width_px=float(width[1].min()),mean_inner_width_px=float(width[0].mean()),
                           mean_outer_width_px=float(width[1].mean()), source_crease_columns=len(anchors))
            metrics.update(boundary_smoothing="ARCLENGTH_SMOOTH_MINORANT" if smoother is not None else "ORIGINAL_VERIFIED",
                           unsmoothed_projected_area_px2=raw_area,unsmoothed_boundary_turn_max_deg=[a[0] for a in previous_turns],
                           boundary_turn_max_deg=[a[0] for a in final_turns],boundary_turn_p95_deg=[a[1] for a in final_turns],
                           normal_area_p95_limit_deg=35.,normal_worst_limit_deg=75.)
            return {"id":mark["id"],"rows":rows,"columns":columns,"center_row":rows//2,"center_px":center.tolist(),
                    "positions_m":world.tolist(),"quads":faces.tolist(),"view_px":xyg.reshape(-1,2).tolist(),
                    "vertex_hits":hits,"column_parameters":ts.tolist(),"source_crease_constraints":anchors,
                    "boundary_cycles":{"inner":list(range(columns)),"outer":list(range(rows*columns,(rows+1)*columns))},
                    "metrics":metrics}
    raise ValueError("HOLD_"+last)
