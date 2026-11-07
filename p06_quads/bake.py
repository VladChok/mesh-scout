"""Build a new seam-free planar UV chart for one visible eyelid and bake its original BaseColor."""
from collections import defaultdict
from math import ceil
import numpy as np
from scipy import ndimage
from p05.seal import require, sha
from p06.colors import BaseColor, sample
from p06.projection import Camera, png, render
from p06_guides.surface import RaySurface


def chart_for(xy, camera, resolution=1024, gutter=16, phase=(0.,0.)):
    """Chart coordinates are glTF UV0 (top-left origin). Pixel (i,j) is sampled at (i+.5,j+.5)."""
    xy = np.asarray(xy, dtype=float)
    require(xy.ndim == 2 and xy.shape[1] == 2 and len(xy) > 3 and np.isfinite(xy).all(), "UV_POSITIONS")
    require(type(resolution) is int and 128 <= resolution <= 4096 and resolution%8==0 and type(gutter) is int
            and 4 <= gutter <= resolution//8, "UV_RESOLUTION")
    low, high = xy.min(axis=0), xy.max(axis=0)
    extent = high-low
    require(np.all(extent>1), "UV_EXTENT")
    pitch = max(extent)/(resolution-2*gutter)
    dims = [min(resolution, 8*ceil((s/pitch + 2*gutter - 1e-9)/8)) for s in extent]
    lo = (low+high)/2 - np.asarray(dims)*pitch/2 + np.asarray(phase)*pitch
    uv=(xy-lo)/(pitch*np.asarray(dims))
    return uv, {"schema":"frontal-planar-uv/v1","origin":"top_left","dimensions":dims,
                     "review_origin_px":lo.tolist(),"review_px_per_texel":float(pitch),"gutter_texels":gutter,
                     "material":"sRGB BaseColor","camera":camera.direction}


def coverage(uvs, quads, width, height):
    """Rasterize full convex UV polygons. A shared edge has no area overlap."""
    xy=np.asarray(uvs,float)*[width,height]
    require(np.isfinite(xy).all() and np.all(xy>0) and np.all(xy<[width,height]), "UV_MARGIN")
    mask=np.zeros((height,width),bool)
    interior=np.zeros_like(mask)
    texels=[]
    for ids in quads:
        pts=xy[ids]
        low=np.maximum(0,np.ceil(pts.min(axis=0)-.5).astype(int))
        high=np.minimum([width-1,height-1],np.floor(pts.max(axis=0)-.5).astype(int))
        require(np.all(low<=high),"UV_QUAD_TOO_SMALL")
        x0,y0=low; x1,y1=high
        xx=np.arange(x0,x1+1)[None,:]+.5
        yy=np.arange(y0,y1+1)[:,None]+.5
        sides=[]
        for a,b in zip(pts,np.roll(pts,-1,axis=0)):
            sides.append((b[0]-a[0])*(yy-a[1])-(b[1]-a[1])*(xx-a[0]))
        v=np.stack(sides)
        orient=np.sign(np.sum(pts[:,0]*np.roll(pts[:,1],-1)-pts[:,1]*np.roll(pts[:,0],-1)))
        require(orient!=0,"UV_ORIENTATION")
        signed=orient*v
        closed=np.all(signed>=-1e-9,axis=0)
        strict=np.all(signed>1e-9,axis=0)
        sl=np.s_[y0:y1+1,x0:x1+1]
        require(not (interior[sl]&strict).any(),"UV_OVERLAP")
        require(strict.any(),"UV_QUAD_NO_INTERIOR_TEXELS")
        interior[sl]|=strict
        mask[sl]|=closed
        texels.append(int(strict.sum()))
    return mask,texels


def _hit_colors(hits, by_id, materials):
    """Sample the original material in its own indexed UVs, including across source UV cuts."""
    result=np.empty((len(hits),3),np.uint8)
    groups=defaultdict(list)
    for i,h in enumerate(hits):
        e=h["evidence"][0]
        groups[e["part"]].append((i,e))
    for pid,rows in groups.items():
        part=by_id[pid]
        vertices=np.asarray([e["vertex_indices"] for _,e in rows],int)
        bary=np.asarray([e["barycentric"] for _,e in rows])
        mat=materials[part["material"]]
        if part["uvs"] is None:
            require(mat.texture is None,"SOURCE_UV")
            uv=np.zeros((len(rows),2))
        else:
            uv=np.einsum("ij,ijk->ik",bary,np.asarray(part["uvs"])[vertices])
        result[[i for i,_ in rows]]=sample(mat,uv)
    return result


def compare_colors(parts, materials, surface, approved, xy, uvs, quads, image, *, check=lambda:None):
    """Separate sub-texel queries include each face interior and the cyclic seam closure."""
    src={p["id"]:p for p in parts}
    xy=np.asarray(xy,float); uvs=np.asarray(uvs,float)
    probes=[]; target=[]; seam=[]; edges=[]
    for index, ids in enumerate(quads):
        quad_xy=xy[ids]; quad_uv=uvs[ids]
        closure=(max(ids)-min(ids)>2 and ids[0]>ids[1])
        for u,v in ((.073,.29),(.31,.081),(.489,.503),(.79,.174),(.645,.86),(.234,.733),(.895,.667),
                    (0.,.313),(1.,.687),(.377,0.),(.623,1.)):
            weight=np.asarray([(1-u)*(1-v),u*(1-v),u*v,(1-u)*v])
            probes.append(weight@quad_xy); target.append(weight@quad_uv)
            seam.append(closure); edges.append(u in (0.,1.) or v in (0.,1.))
    hits=[]
    for i,p in enumerate(probes):
        if i%256==0:check()
        h=surface.hit(p,approved)
        require(h["status"]=="HIT","UNSUPPORTED_COLOR_SAMPLE")
        hits.append(h)
    original=_hit_colors(hits,src,materials)
    rebaked=sample(BaseColor(image,wrap_s=33071,wrap_t=33071),np.asarray(target))
    diff=np.abs(rebaked.astype(int)-original)
    def stats(mask):
        d=diff[mask]
        require(len(d)>0,"COLOR_PROBE_SET")
        peak=d.max(axis=1)
        return {"samples":len(d),"mean_absolute_channel":float(d.mean()),"p95_peak_channel":float(np.quantile(peak,.95)),
                "p99_peak_channel":float(np.quantile(peak,.99)),"worst_peak_channel":int(peak.max())}
    return {"all":stats(slice(None)),"quad_edges":stats(np.asarray(edges)),"cyclic_closure":stats(np.asarray(seam)),
            "encoding":"absolute 8-bit sRGB; independent sub-texel positions","source_uv_interpolated":True}


def bake(parts, materials, camera, surface, approved, positions, quads, *, resolution=1024, check=lambda:None):
    """Only original colors on the new chart are authoritative; pad unused chart space for filtering."""
    xy=camera.project(np.asarray(positions,float))[:,:2]
    uv,chart,mask,per_face=_bounded_atlas(xy,camera,quads,resolution,check)
    width,height=chart["dimensions"]
    nearby=ndimage.distance_transform_edt(~mask)<=chart["gutter_texels"]+1
    image=np.zeros((height,width,3),np.uint8)
    visible=np.zeros((height,width),bool)
    left,bottom,right,top=camera.bounds
    ux,vy=(right-left)/camera.width,(top-bottom)/camera.height
    x0,y0=chart["review_origin_px"]
    pitch=chart["review_px_per_texel"]
    # The P06 raster budget and camera dimensions apply to every tile. Tile boundaries land
    # on exactly the same texel centres as one global atlas; thin curved lids can use 4K.
    for y in range(0,height,1024):
        for x in range(0,width,1024):
            check()
            w,h=min(1024,width-x),min(1024,height-y)
            sl=np.s_[y:y+h,x:x+w]
            if not nearby[sl].any():
                continue
            bounds=(left+ux*(x0+x*pitch),top-vy*(y0+(y+h)*pitch),
                    left+ux*(x0+(x+w)*pitch),top-vy*(y0+y*pitch))
            sub=Camera(camera.direction,tuple(map(float,bounds)),w,h)
            r=render(parts,materials,sub,check=check)
            owned=np.array([i for i,ref in enumerate(r.refs) if ref in approved],dtype=int)
            visible[sl]=np.isin(r.ids,owned)
            image[sl]=r.rgb
    tie_count=0
    unknown=np.argwhere(mask&~visible)
    require(len(unknown)<=16384,"UNRESOLVED_BAKE_COVERAGE")
    if len(unknown):
        witnesses=[]
        for i,(y,x) in enumerate(unknown):
            if i%128==0:check()
            probe=np.asarray(chart["review_origin_px"])+chart["review_px_per_texel"]*np.array([x+.5,y+.5])
            h=surface.hit(probe,approved,check=check)
            require(h["status"]=="HIT","UNAPPROVED_BAKE_TEXEL")
            witnesses.append(h)
            tie_count+=int(h["shared_edge"])
        image[unknown[:,0],unknown[:,1]]=_hit_colors(witnesses,{p["id"]:p for p in parts},materials)
    # Derive padding from the same visible source where possible; extend nearest valid colors elsewhere.
    valid=mask | (nearby & visible)
    nearest=ndimage.distance_transform_edt(~valid,return_distances=False,return_indices=True)
    image=image[nearest[0],nearest[1]]
    check()
    metrics=compare_colors(parts,materials,surface,approved,xy,uv,quads,image,check=check)
    all_samples=metrics["all"]
    require(all_samples["mean_absolute_channel"]<=3 and all_samples["p95_peak_channel"]<=12
            and all_samples["p99_peak_channel"]<=32, "BAKE_COLOR_ERROR")
    raw=png(image)
    metrics.update({"covered_texels":int(mask.sum()),"verified_source_texel_fraction":1.0,
                    "resolved_shared_edge_texels":tie_count,"exact_hit_rechecks":len(unknown),
                    "min_interior_texels_per_face":min(per_face),"texture_sha256":sha(raw),
                    "padding":"approved source in gutter, nearest supported texel beyond it"})
    return uv.tolist(),chart,raw,metrics


def _bounded_atlas(xy,camera,quads,resolution,check):
    """Verify all quad interiors contain texel centres; try a finer grid for subpixel corner cells."""
    sizes=[resolution]+[n for n in (1536,2048,3072,4096) if n>resolution]
    for size in sizes:
        for phase in ((0.,0.),(.5,.5),(.25,.75),(.75,.25)):
            check()
            uv,chart=chart_for(xy,camera,size,phase=phase)
            try:
                mask,counts=coverage(uv,quads,*chart["dimensions"])
            except ValueError as error:
                if str(error) in ("HOLD_UV_QUAD_TOO_SMALL","HOLD_UV_QUAD_NO_INTERIOR_TEXELS"):
                    continue
                raise
            return uv,chart,mask,counts
    raise ValueError("HOLD_UV_QUAD_NO_INTERIOR_TEXELS")
