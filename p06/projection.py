"""A private orthographic view and source-face IDs rasterized with the same depth test."""
from dataclasses import dataclass
import io
import math
import numpy as np
from PIL import Image
from p05.seal import require
from .colors import BaseColor, sample


@dataclass(frozen=True)
class Camera:
    direction: str
    bounds: tuple
    width: int
    height: int

    def __post_init__(self):
        require(self.direction in ("+X","-X","+Z","-Z"),"CAMERA")
        require(all(type(n) is int and 8<=n<=1600 for n in (self.width,self.height)),"VIEW_SIZE")
        require(len(self.bounds)==4 and all(type(x) in (float,int) and math.isfinite(x) for x in self.bounds),"CAMERA")
        left,bottom,right,top=self.bounds
        require(right-left>1e-12 and top-bottom>1e-12, "CAMERA")

    def project(self, xyz):
        x,y,z=xyz.T
        u,depth={"+X":(-z,x),"-X":(z,-x),"+Z":(x,z),"-Z":(-x,-z)}[self.direction]
        left,bottom,right,top=self.bounds
        return np.stack(((u-left)*self.width/(right-left),(top-y)*self.height/(top-bottom),depth),axis=1)


@dataclass
class Raster:
    rgb: object
    ids: object
    refs: list
    footprint: list
    framed: list


def png(array):
    stream=io.BytesIO()
    Image.fromarray(array).save(stream,format="PNG")
    return stream.getvalue()


def render(parts, materials, camera, *, check=lambda:None):
    w,h=camera.width,camera.height
    image=np.empty((h,w,3),np.uint8)
    image[:]=[32,37,44]
    ids=np.full((h,w),-1,np.int32)
    zbuf=np.full((h,w),-np.inf)
    next_z=np.full((h,w),-np.inf)
    refs,footprint,framed=[],[],[]
    budget=0
    for part in parts:
        projected=camera.project(np.asarray(part["positions"],np.float64))
        uv=None if part.get("uvs") is None else np.asarray(part["uvs"],np.float64)
        material=materials[part["material"]] if part.get("material") is not None else materials.get(None,BaseColor())
        require(material.texture is None or uv is not None,"TEXTURE_UV")
        for f,indices in enumerate(part["triangles"]):
            if f%128==0:
                check()
            key=len(refs)
            refs.append((part["id"],f))
            footprint.append(0)
            index=np.asarray(indices)
            px,py,pz=projected[index].T
            x0,x1=max(0,math.ceil(px.min()-.5)),min(w-1,math.floor(px.max()-.5))
            y0,y1=max(0,math.ceil(py.min()-.5)),min(h-1,math.floor(py.max()-.5))
            framed.append(bool(px.min()>=0 and py.min()>=0 and px.max()<=w and py.max()<=h))
            if x0>x1 or y0>y1:
                continue
            ax,bx,cx=px
            ay,by,cy=py
            den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
            if abs(den)<1e-12 or (not material.double_sided and (den>0)!=bool(part.get("is_reflected",False))):
                continue
            budget+=(x1-x0+1)*(y1-y0+1)
            require(budget<=65_000_000,"RASTER_WORK_LIMIT")
            xx=np.arange(x0,x1+1)[None,:]+.5
            yy=np.arange(y0,y1+1)[:,None]+.5
            a=((by-cy)*(xx-cx)+(cx-bx)*(yy-cy))/den
            b=((cy-ay)*(xx-cx)+(ax-cx)*(yy-cy))/den
            c=1-a-b
            inside=(a>=-1e-10)&(b>=-1e-10)&(c>=-1e-10)
            footprint[key]=int(np.count_nonzero(inside))
            sl=np.s_[y0:y1+1,x0:x1+1]
            prev=zbuf[sl]
            zz=a*pz[0]+b*pz[1]+c*pz[2]
            # Keep the true first and second depths even when the gap is very small.
            # Otherwise the outcome of three nearly coincident layers depends on iteration order.
            nearer=inside&(zz>prev)
            runner_up=next_z[sl]
            runner_up[nearer]=prev[nearer]
            other=inside&~nearer
            runner_up[other]=np.maximum(runner_up[other],zz[other])
            if not np.any(nearer):
                continue
            coords=np.zeros((int(nearer.sum()),2)) if uv is None else (
                a[nearer,None]*uv[index[0]]+b[nearer,None]*uv[index[1]]+c[nearer,None]*uv[index[2]])
            image[sl][nearer]=sample(material,coords)
            ids[sl][nearer]=key
            prev[nearer]=zz[nearer]
    check()
    both=np.isfinite(next_z)
    gap=zbuf[both]-next_z[both]
    ids[both]=np.where(gap<=1e-10+2e-14*np.maximum(1.,abs(zbuf[both])),-2,ids[both])
    return Raster(image,ids,refs,footprint,framed)


def _polygon_pixels(width,height,polygon):
    require(isinstance(polygon,(tuple,list)) and 3<=len(polygon)<=64,"MARK_POLYGON")
    require(all(isinstance(p,(tuple,list)) and len(p)==2
                and all(type(v) in (float,int) for v in p) for p in polygon),"MARK_POLYGON")
    pts=np.asarray(polygon,dtype=np.float64)
    require(pts.shape==(len(polygon),2) and np.isfinite(pts).all() and np.all(pts>=0)
            and np.all(pts<=[width,height]),"MARK_POLYGON")
    require(len({tuple(p) for p in pts})==len(pts),"REPEATED_MARK_VERTEX")
    def cross(a,b,p):
        return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
    def intersect(a,b,c,d):
        if any(max(a[k],b[k])<min(c[k],d[k]) or max(c[k],d[k])<min(a[k],b[k]) for k in (0,1)):
            return False
        return cross(a,b,c)*cross(a,b,d)<=0 and cross(c,d,a)*cross(c,d,b)<=0
    count=len(pts)
    for i in range(count):
        for j in range(i+2,count):
            if i==0 and j==count-1:
                continue
            require(not intersect(pts[i],pts[(i+1)%count],pts[j],pts[(j+1)%count]),"CROSSED_MARK")
    require(abs(sum(cross((0,0),pts[i-1],pts[i]) for i in range(count)))>1e-8,"MARK_AREA")
    # Pixel centers and the even-odd rule are shared for every view/selection.
    xx=np.arange(width)[None,:]+.5
    yy=np.arange(height)[:,None]+.5
    inside=np.zeros((height,width),bool)
    for i,(x,y) in enumerate(pts):
        u,v=pts[i-1]
        if y!=v:
            inside^=((v>yy)!=(y>yy)) & (xx < (x-u)*(yy-v)/(y-v)+u)
    return inside


def pick(raster, polygon, *, holes=(), min_fraction=.60, min_pixels=3):
    require(type(min_fraction) in (int,float) and math.isfinite(min_fraction) and
            .5<min_fraction<=1 and type(min_pixels) is int and min_pixels>=1,"MARK_THRESHOLD")
    h,w=raster.ids.shape
    inside=_polygon_pixels(w,h,polygon)
    require(inside.any() and isinstance(holes,(list,tuple)) and len(holes)<=4,"MARK_POLYGON")
    exclusions=np.zeros_like(inside)
    for hole in holes:
        pixels=_polygon_pixels(w,h,hole)
        require(pixels.any() and not (pixels & ~inside).any() and not (pixels & exclusions).any(),"MARK_HOLE")
        exclusions |= pixels
    ids=raster.ids[inside & ~exclusions]
    counts=np.bincount(ids[ids>=0],minlength=len(raster.refs))
    keep=np.asarray(raster.framed)&(counts>=min_pixels)&(counts>=min_fraction*np.asarray(raster.footprint))
    hole_ids=raster.ids[exclusions]
    keep[np.unique(hole_ids[hole_ids>=0])]=False
    return {raster.refs[int(i)] for i in np.flatnonzero(keep)}


def mask_for(raster, refs, rgb):
    ids=np.asarray([i for i,t in enumerate(raster.refs) if t in refs],dtype=np.int32)
    require(len(ids)==len(refs),"UNKNOWN_FACE")
    result=np.zeros((*raster.ids.shape,4),np.uint8)
    result[np.isin(raster.ids,ids)]=[*rgb,148]
    return png(result)
