"""Independent topology, surface and texture audit of the optional eyelid quad patch."""
from collections import Counter, defaultdict

import numpy as np


def _unit(points):
    lengths=np.linalg.norm(points,axis=-1,keepdims=True)
    if np.any(lengths<1e-18):
        raise ValueError("degenerate direction")
    return points/lengths


def _cross(a,b):
    return a[...,0]*b[...,1]-a[...,1]*b[...,0]


def _components(adj):
    todo=set(adj)
    result=[]
    while todo:
        seed=todo.pop(); stack=[seed]; comp={seed}
        while stack:
            v=stack.pop()
            for w in adj[v]:
                if w not in comp:
                    comp.add(w);todo.discard(w);stack.append(w)
        result.append(comp)
    return result


def topology(points, faces, screen):
    pts=np.asarray(points,float);faces=np.asarray(faces);uv=np.asarray(screen,float)
    if pts.shape!=(len(uv),3) or uv.shape[1:]!=(2,) or faces.ndim!=2 or faces.shape[1]!=4:
        raise ValueError("must be an indexed quad mesh")
    if not (np.isfinite(pts).all() and np.isfinite(uv).all()) or faces.dtype.kind not in 'iu':
        raise ValueError("invalid mesh number")
    if not len(faces) or faces.min()<0 or faces.max()>=len(pts) or len({tuple(p) for p in pts})!=len(pts):
        raise ValueError("repeated position or out of range")
    incidence=defaultdict(list);neigh=defaultdict(set);links=defaultdict(lambda:defaultdict(set))
    seen=set()
    for fi,quad in enumerate(faces.tolist()):
        if len(set(quad))!=4 or tuple(sorted(quad)) in seen:
            raise ValueError("repeated face/vertex")
        seen.add(tuple(sorted(quad)))
        for i,v in enumerate(quad):
            u,w=quad[i-1],quad[(i+1)%4]
            incidence[tuple(sorted((v,w)))].append((v,w,fi))
            neigh[v].update((u,w))
            links[v][u].add(w);links[v][w].add(u)
    if set(neigh)!=set(range(len(pts))) or len(_components(neigh))!=1: raise ValueError("disconnected shell")
    boundary=defaultdict(set)
    for (a,b),entries in incidence.items():
        if len(entries)==1: boundary[a].add(b);boundary[b].add(a)
        elif len(entries)!=2 or entries[0][:2]!=entries[1][:2][::-1]:
            raise ValueError("nonmanifold or inconsistent edge")
    cycles=_components(boundary)
    if len(cycles)!=2 or len(pts)-len(incidence)+len(faces)!=0 or any(len(row)!=2 for row in boundary.values()):
        raise ValueError("incorrect annular boundary")
    for v,row in neigh.items():
        link=links[v]
        if len(_components(link))!=1: raise ValueError("invalid vertex fan")
        degrees=sorted(map(len,link.values()))
        expected=[1,1,2] if v in boundary else [2,2,2,2]
        if degrees!=expected or len(row)!=(3 if v in boundary else 4):
            raise ValueError("invalid annular valence")
    # A consistently strictly convex projection supplies a common plane against which to test folds.
    shape=uv[faces]
    directions=np.roll(shape,-1,axis=1)-shape
    turns=_cross(directions,np.roll(directions,-1,axis=1))
    if not np.all(turns< -1e-9):raise ValueError("inverted, folded or zero-area quad")
    e=np.asarray(list(incidence),int)
    a,b=uv[e[:,0]],uv[e[:,1]]
    lo=np.minimum(a,b);hi=np.maximum(a,b)
    eps=1e-9
    for i in range(len(e)):
        others=np.flatnonzero((np.arange(len(e))>i)&np.all(hi>=lo[i]-eps,axis=1)&np.all(lo<=hi[i]+eps,axis=1))
        for j in others:
            common=set(e[i])&set(e[j])
            if common:
                shared,=common
                v=uv[e[i][int(e[i][0]==shared)]]-uv[shared]
                w=uv[e[j][int(e[j][0]==shared)]]-uv[shared]
                if abs(_cross(v,w))<=eps and np.dot(v,w)>0:raise ValueError("overlapping outgoing edges")
                continue
            s1=_cross(b[i]-a[i],a[j]-a[i]);s2=_cross(b[i]-a[i],b[j]-a[i])
            t1=_cross(b[j]-a[j],a[i]-a[j]);t2=_cross(b[j]-a[j],b[i]-a[j])
            if min(s1,s2)<=eps and max(s1,s2)>=-eps and min(t1,t2)<=eps and max(t1,t2)>=-eps:
                raise ValueError("intersecting nonadjacent edges")
    for i,p in enumerate(shape):
        center=p.mean(axis=0)
        candidates=np.flatnonzero(np.all(shape.min(axis=1)<center,axis=1)&np.all(shape.max(axis=1)>center,axis=1))
        for j in candidates:
            if j!=i and np.all(_cross(np.roll(shape[j],-1,axis=0)-shape[j],center-shape[j]) < -eps):
                raise ValueError("nested overlapping projected faces")
    tris=[]
    for q in faces:
        tris.extend([q[[0,1,2]],q[[0,2,3]],q[[0,1,3]],q[[1,2,3]]])
    tri=pts[np.asarray(tris)]
    triangle_area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)/2
    if np.min(triangle_area)<=1e-15:raise ValueError("zero-area world triangle")
    unit=_unit(pts[faces]-np.roll(pts[faces],1,axis=1))
    corners=np.rad2deg(np.arccos(np.clip(np.sum(-unit*np.roll(unit,-1,axis=1),axis=-1),-1,1)))
    return {'vertices':len(pts),'edges':len(incidence),'quads':len(faces),'euler_characteristic':0,
            'boundary_cycle_lengths':sorted(map(len,cycles)),'valence_3':len(boundary),'valence_4':len(pts)-len(boundary),
            'world_corner_angle_min_deg':float(corners.min()),'world_corner_angle_max_deg':float(corners.max()),
            'minimum_both_diagonal_triangle_area_mm2':float(triangle_area.min()*1e6),'projected_self_intersections':0}


def _tri_grid(n):
    return np.asarray([(i/n,j/n,1-(i+j)/n) for i in range(n+1) for j in range(n+1-i)])


def _project(points,camera):
    xyz=np.asarray(points);x,y,z=xyz[...,0],xyz[...,1],xyz[...,2]
    u,d={'+X':(-z,x),'-X':(z,-x),'+Z':(x,z),'-Z':(-x,-z)}[camera['direction']]
    u0,v0,u1,v1=camera['bounds']
    return np.stack(((u-u0)*camera['width']/(u1-u0),(v1-y)*camera['height']/(v1-v0),d),axis=-1)


def _true_distance(points,source_triangles):
    # Euclidean distance to each closed triangle independently via face plane and all three segments.
    from p06_guides.tests.test_independent import triangle_distances
    return triangle_distances(points,source_triangles)


def _linearize(s):
    return np.where(s<=.04045,s/12.92,((s+.055)/1.055)**2.4)


def _display(l):
    return np.where(l<=.0031308,l*12.92,1.055*np.maximum(l,0)**(1/2.4)-.055)


def image_sample(image,coords,*,repeat,factor=(1.,1.,1.)):
    tex=np.asarray(image,dtype=float)/255; uv=np.asarray(coords,float)
    height,width=tex.shape[:2]
    p=uv*np.array([width,height])-.5;lo=np.floor(p).astype(int);frac=p-lo
    value=np.zeros((len(uv),3))
    for dx,dy in ((0,0),(1,0),(0,1),(1,1)):
        xy=lo+[dx,dy];xy=xy%[width,height] if repeat else np.clip(xy,[0,0],[width-1,height-1])
        rgb=_linearize(tex[xy[:,1],xy[:,0],:3])
        weight=(frac[:,0] if dx else 1-frac[:,0])*(frac[:,1] if dy else 1-frac[:,1])
        value+=weight[:,None]*rgb
    return np.clip(_display(value*np.asarray(factor)),0,1)*255


def _area(poly):
    if len(poly)<3:return 0.
    rel=poly-poly[0]
    return float(_cross(rel,np.roll(rel,-1,axis=0)).sum()*.5)


def _cut(poly,line):
    """Keep the positive side of a*x+b*y+c. Crossing values use the unrounded line."""
    if len(poly)<3:return np.empty((0,2))
    d=poly@line[:2]+line[2]
    keep=d>=0
    if keep.all():return poly
    if not keep.any():return np.empty((0,2))
    out=[]
    for j in range(len(poly)):
        i=(j-1)%len(poly)
        if keep[i]!=keep[j]:out.append(poly[i]+d[i]/(d[i]-d[j])*(poly[j]-poly[i]))
        if keep[j]:out.append(poly[j])
    return np.asarray(out).reshape(-1,2)


def _lines(poly):
    ab=np.roll(poly,-1,axis=0)-poly
    norm=np.column_stack((-ab[:,1],ab[:,0]))*np.sign(_area(poly))
    return np.column_stack((norm,-np.sum(norm*poly,axis=1)))


def _intersect(poly,lines):
    for line in lines:
        poly=_cut(poly,line)
        if len(poly)<3:break
    return poly


def _subtract(poly,lines):
    """Disjoint union of convex parts of poly outside every halfspace intersection."""
    overlap=_intersect(poly,lines)
    if abs(_area(overlap))<1e-10:return [poly]
    if abs(_area(overlap))>abs(_area(poly))-1e-10:return []
    remainder=poly
    outside=[]
    for line in lines:
        piece=_cut(remainder,-line)
        if abs(_area(piece))>1e-10:outside.append(piece)
        remainder=_cut(remainder,line)
        if len(remainder)<3:break
    return outside


def _depth_plane(screens):
    xy=screens[:,:,:2];z=screens[:,:,2]
    ab=xy[:,1]-xy[:,0];ac=xy[:,2]-xy[:,0]
    det=_cross(ab,ac)
    dz1=z[:,1]-z[:,0];dz2=z[:,2]-z[:,0]
    m=(dz1*ac[:,1]-dz2*ab[:,1])/det;n=(ab[:,0]*dz2-ac[:,0]*dz1)/det
    return np.column_stack((m,n,z[:,0]-m*xy[:,0,0]-n*xy[:,0,1]))


def _qweighted(values,weights,fraction):
    rows=np.argsort(values);weights=np.asarray(weights)[rows]
    at=np.searchsorted(np.cumsum(weights),weights.sum()*fraction,side='left')
    return float(np.asarray(values)[rows[min(at,len(rows)-1)]])


class SurfaceReference:
    def __init__(self,positions,faces,camera,*,two_sided=True,reflected=False):
        self.camera=camera;self.positions=np.asarray(positions,float);self.faces=np.asarray(faces,int)
        tris=self.positions[self.faces]
        self.xyz=_project(tris,camera);self.xy=self.xyz[:,:,:2]
        self.source_direction={'+X':[1,0,0],'-X':[-1,0,0],'+Z':[0,0,1],'-Z':[0,0,-1]}[camera['direction']]
        determinant=_cross(self.xy[:,1]-self.xy[:,0],self.xy[:,2]-self.xy[:,0])
        active=np.abs(determinant)>1e-12
        if not two_sided:active&=(determinant>0)==reflected
        self.active=active;self.lo=self.xy.min(axis=1);self.hi=self.xy.max(axis=1)
        self.normals=np.zeros((len(tris),3));self.planes=np.zeros((len(tris),3))
        self.planes[active]=_depth_plane(self.xyz[active])
        normals=_unit(np.cross(tris[active,1]-tris[active,0],tris[active,2]-tris[active,0]))
        self.normals[active]=np.where((normals@self.source_direction<0)[:,None],-normals,normals)
        self.lines={}
        self.bin={}
        # The front eyelid camera is very tight, so only index the displayed view.
        w,h=camera['width'],camera['height']
        drawable=active&(self.hi[:,0]>=0)&(self.hi[:,1]>=0)&(self.lo[:,0]<=w)&(self.lo[:,1]<=h)
        for idx in np.flatnonzero(drawable):
            x0,y0=(np.maximum(self.lo[idx],[0,0])//12).astype(int)
            x1,y1=(np.minimum(self.hi[idx],[w,h])//12).astype(int)
            for yy in range(y0,y1+1):
                for xx in range(x0,x1+1):self.bin.setdefault((xx,yy),[]).append(idx)

    def contenders(self,lo,hi):
        a=np.floor(lo/12).astype(int);b=np.floor(hi/12).astype(int)
        keys=set()
        for y in range(a[1],b[1]+1):
            for x in range(a[0],b[0]+1):keys.update(self.bin.get((x,y),()))
        return [j for j in sorted(keys) if np.all(self.hi[j]>=lo) and np.all(self.lo[j]<=hi)]

    def bounds(self,patch_points,patch_tris,allowed,*,with_fragments=False):
        points=np.asarray(patch_points,float);tris=np.asarray(patch_tris,int)
        screen=_project(points[tris],self.camera)
        planes=_depth_plane(screen)
        errors=[];angle=[];weights=[];area_total=0.;covered=0.;max_gap=0.;min_dot=1.;over=0.;fragments=[]
        for k,s in enumerate(screen):
            p=s[:,:2];total=abs(_area(p));area_total+=total;cell=0.
            candidates=self.contenders(p.min(axis=0),p.max(axis=0))
            base={}
            for j in candidates:
                if j not in self.lines:self.lines[j]=_lines(self.xy[j])
                clipped=_intersect(p,self.lines[j])
                if abs(_area(clipped))>1e-10:base[j]=clipped
            a,b,c=points[tris[k]]
            n=_unit(np.cross(b-a,c-a))
            if np.dot(n,self.source_direction)<0:n=-n
            # For every approved source-face fragment, remove the footprint of each source face
            # at equal or greater depth. The remaining disjoint regions have one visible owner.
            for j,original in base.items():
                if j not in allowed:continue
                polys=[original]
                for other in base:
                    if other==j or not polys:continue
                    near=self.planes[other]-self.planes[j]
                    near=near.copy();near[2]+=1.0003e-10
                    if np.max(original@near[:2]+near[2])<0:continue
                    clip=list(self.lines[other])+[near]
                    polys=[keep for q in polys for keep in _subtract(q,clip)]
                for q in polys:
                    ar=abs(_area(q))
                    if ar<=1e-10:continue
                    change=planes[k]-self.planes[j]
                    errors.append(float(np.max(np.abs(q@change[:2]+change[2]))))
                    dot=float(np.clip(np.dot(n,self.normals[j]),-1,1));min_dot=min(min_dot,dot)
                    angle.append(float(np.degrees(np.arccos(dot))));weights.append(ar)
                    if with_fragments:
                        coordinates=np.column_stack((q,np.ones(len(q))))
                        fragments.append((q,coordinates@self.planes[j],coordinates@planes[k]))
                    cell+=ar
            max_gap=max(max_gap,max(0.,total-cell))
            over+=max(0.,cell-total);covered+=cell
        if not errors:raise ValueError("patch has no verified approved surface coverage")
        weights=np.asarray(weights);angle=np.asarray(angle);area_total=float(area_total)
        result={'projected_area_px2':area_total,'fraction_approved_front':float(covered/area_total),
                'maximum_uncovered_triangle_area_px2':max_gap,'overlap_roundoff_px2':over,
                'analytic_max_ray_distance_mm':1000*max(errors),'minimum_visible_normal_dot':min_dot,
                'normal_area_median_deg':_qweighted(angle,weights,.5),'normal_area_p95_deg':_qweighted(angle,weights,.95),
                'normal_worst_deg':float(angle.max()),'worst_normal_fragment_px2':float(weights[np.argmax(angle)]),
                'normal_area_fraction_over_60deg':float(weights[angle>60].sum()/weights.sum())}
        return (result,fragments) if with_fragments else result

    def sample(self,xy,allowed=None):
        xy=np.asarray(xy,float)
        ids=np.full(len(xy),-1,int); bary=np.zeros((len(xy),3));depth=np.full(len(xy),np.nan)
        bins=defaultdict(list)
        for i,pos in enumerate(np.floor(xy/12).astype(int)):bins[tuple(pos)].append(i)
        for k,rows in bins.items():
            cand=np.asarray(self.bin.get(k,[]),int)
            if not len(cand):continue
            p=xy[rows];s=self.xy[cand];a=s[:,0];b=s[:,1];c=s[:,2]
            det=_cross(b-a,c-a)
            u=_cross(b[None,:]-p[:,None],c[None,:]-p[:,None])/det
            v=_cross(c[None,:]-p[:,None],a[None,:]-p[:,None])/det
            w=1-u-v;inc=(u>=-1e-10)&(v>=-1e-10)&(w>=-1e-10)
            z=p@self.planes[cand,:2].T+self.planes[cand,2];z[~inc]=-np.inf
            winners=np.argmax(z,axis=1);rr=np.arange(len(rows));top=z[rr,winners]
            valid=np.isfinite(top)
            with np.errstate(invalid='ignore'):
                ties=np.sum(np.abs(z-top[:,None])<=1.0003e-10,axis=1)>1
            if allowed is not None:valid &= np.array([j in allowed for j in cand[winners]])
            for k0 in np.flatnonzero(ties&valid):
                close=np.flatnonzero(np.abs(z[k0]-top[k0])<=1.0003e-10)
                if len(close)!=2 or allowed is None or not all(cand[c] in allowed for c in close):
                    valid[k0]=False;continue
                opposite=[];boundaries=[]
                for ci in close:
                    weights=np.array([u[k0,ci],v[k0,ci],w[k0,ci]])
                    near=np.flatnonzero(np.abs(weights)<1e-10)
                    if len(near)!=1:break
                    idx=int(near[0]);corners=self.faces[cand[ci]]
                    ends=sorted(tuple(p) for p in self.positions[corners[[(idx+1)%3,(idx+2)%3]]])
                    boundaries.append(ends);opposite.append(s[ci,idx])
                if len(boundaries)!=2 or boundaries[0]!=boundaries[1]:
                    valid[k0]=False;continue
                se=_project(np.array(boundaries[0]),self.camera)[:,:2]
                turns=[_cross(se[1]-se[0],q-se[0]) for q in opposite]
                if turns[0]*turns[1]>=0:
                    valid[k0]=False;continue
                winners[k0]=close[np.argmin(cand[close])]
            ir=np.asarray(rows)[valid];which=winners[valid];vr=rr[valid]
            ids[ir]=cand[which]
            bary[ir]=np.column_stack((u[vr,which],v[vr,which],w[vr,which]));depth[ir]=top[valid]
        return ids,bary,depth


def chart_mask(uvs,faces,width,height):
    coords=np.asarray(uvs)*[width,height]
    quads=coords[np.asarray(faces)]
    mask=np.zeros((height,width),bool);inter=np.zeros((height,width),np.uint8);counts=[]
    for q in quads:
        lo=np.maximum(np.floor(q.min(axis=0)).astype(int),0)
        hi=np.minimum(np.ceil(q.max(axis=0)).astype(int),[width,height])
        y,x=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]];where=np.stack((x+.5,y+.5),axis=-1)
        inside=np.stack([_cross(b-a,where-a)*np.sign(_area(q)) for a,b in zip(q,np.roll(q,-1,axis=0))])
        strict=np.min(inside,axis=0)>1e-9;inc=np.min(inside,axis=0)>=-1e-9
        mask[lo[1]:hi[1],lo[0]:hi[0]]|=inc
        inter[lo[1]:hi[1],lo[0]:hi[0]]+=strict
        counts.append(int(strict.sum()))
    if inter.max()>1 or min(counts)<1:raise ValueError("invalid per-quad UV coverage")
    return mask,counts


def _stats(ref,actual):
    delta=np.abs(np.asarray(ref,float)-np.asarray(actual,float))
    peak=delta.max(axis=1)
    return {'probes':len(peak),'mean_channel_error':float(delta.mean()),'p95_peak':float(np.quantile(peak,.95)),
            'p99_peak':float(np.quantile(peak,.99)),'worst_peak':float(peak.max())}


def _uv_seams(source_ref,source_uv,allowed):
    sides=defaultdict(list)
    opp={}
    for face in allowed:
        q=source_ref.faces[face]
        for i in range(3):
            a,b=q[(i+1)%3],q[(i+2)%3]
            pa,pb=tuple(source_ref.positions[a]),tuple(source_ref.positions[b])
            if pa>pb:a,b=b,a;pa,pb=pb,pa
            sides[(pa,pb)].append((face,i,np.asarray(source_uv)[[a,b]]))
    for members in sides.values():
        if len(members)<2:continue
        first=members[0][2]
        if any(np.max(np.abs(value-first))>1e-7 for face,idx,value in members[1:]):
            for face,idx,_ in members:opp.setdefault(face,set()).add(idx)
    return opp


def check_chart_in(source_ref,source_uv,source_image,coords,quads,baked_uv,chart,baked,allowed,cols,
                   source_factor=(1.,1.,1.),source_repeat=True):
    dims=np.asarray(chart['dimensions']);origin=np.asarray(chart['review_origin_px']);pitch=chart['review_px_per_texel']
    coords=np.asarray(coords);quads=np.asarray(quads);baked_uv=np.asarray(baked_uv)
    if tuple(dims[::-1])!=np.asarray(baked).shape[:2] or chart['origin']!='top_left':
        raise ValueError("baked dimensions/origin disagree")
    error=float(np.max(np.abs((coords-origin)/(dims*pitch)-baked_uv)))
    if error>2e-6:raise ValueError("geometric UV mapping mismatch")
    scale=dims*baked_uv
    margin=float(np.minimum(scale,dims-scale).min())
    if margin<chart['gutter_texels']-.001:raise ValueError("insufficient recorded outer gutter")
    mask,counts=chart_mask(baked_uv,quads,int(dims[0]),int(dims[1]))
    y,x=np.where(mask)
    # Tens of thousands of independently reconstructed texel centers, never pixels outside the patch.
    stride=max(1,len(x)//120000)
    y,x=y[::stride],x[::stride]
    def reference(pixel_uv):
        face,bary,_=source_ref.sample(pixel_uv,allowed)
        valid=face>=0
        src_uv=np.einsum('ij,ijk->ik',bary[valid],np.asarray(source_uv)[source_ref.faces[face[valid]]])
        return face,bary,valid,image_sample(source_image,src_uv,repeat=source_repeat,factor=source_factor)
    f,bary,valid,original=reference(origin+pitch*np.column_stack((x+.5,y+.5)))
    # Exact seam ties are explicitly excluded from the independent interpolation denominator.
    if valid.mean()<.999:raise ValueError("texel ownership unknown")
    texels=_stats(np.rint(original),np.asarray(baked)[y[valid],x[valid],:3])
    texels['unique_source_fraction']=float(valid.mean())
    t0=(np.arange(8)+.291)/8;t1=(np.arange(8)+.673)/8
    a,b=np.meshgrid(t0,t1);a=a.ravel();b=b.ravel()
    weights=np.column_stack(((1-a)*(1-b),a*(1-b),a*b,(1-a)*b))
    sample_xy=np.einsum('tk,fkd->ftd',weights,coords[quads]).reshape(-1,2)
    atlas=np.einsum('tk,fkd->ftd',weights,baked_uv[quads]).reshape(-1,2)
    face,bary,keep,rgb=reference(sample_xy)
    if keep.mean()<.999:raise ValueError("interior color probes ambiguous")
    measured=image_sample(baked,atlas[keep],repeat=False)
    rgb=np.rint(rgb);measured=np.rint(measured)
    all_stats=_stats(rgb,measured)
    closing=np.repeat(np.arange(len(quads))%cols==cols-1,len(weights))[keep]
    source_seams=_uv_seams(source_ref,source_uv,allowed)
    near=np.array([any(w[i]<.06 for i in source_seams.get(int(f),())) for f,w in zip(face[keep],bary[keep])],bool)
    result={'uv_projection_max_error':error,'margin_texels':margin,'covered_texels':int(mask.sum()),
            'minimum_per_quad_interior_texels':min(counts),'inside_chart_texel_centers':texels,
            'subtexel_interiors':all_stats,'cyclic_closure':_stats(rgb[closing],measured[closing]),
            'active_source_faces_with_uv_seam':len(source_seams),
            'near_source_uv_seam':_stats(rgb[near],measured[near]) if near.any() else {'probes':0}}
    return result


