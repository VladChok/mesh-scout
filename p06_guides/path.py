"""Trace the interior of one reviewed eyelid/lip band in its original orthographic review."""
import math
import numpy as np
from scipy import ndimage
from p05.seal import require
from p06.projection import _polygon_pixels


def _polar_grid(mark, size):
    outer=np.asarray(mark["polygon"],float)
    holes=mark["holes"]
    require(len(holes)==1, "ONE_INNER_CONTOUR_REQUIRED")
    inner=np.asarray(holes[0],float)
    center=(inner.min(axis=0)+inner.max(axis=0))*.5
    scale=np.ptp(outer,axis=0)*.5
    require(np.all(scale>=3.), "BAND_TOO_SMALL")
    theta=2*math.pi*np.arange(size)/size
    directions=np.column_stack((np.cos(theta),np.sin(theta)))*scale
    extent=np.max(np.linalg.norm((outer-center)/scale,axis=1))+.12
    radius=np.linspace(0.,extent,max(80,math.ceil(3.*max(scale)*extent)))
    pixels=center+directions[:,None,:]*radius[None,:,None]
    return center,directions,radius,pixels


def band_path(raster, approved, mark, *, angles=384, surface=None, check=lambda:None):
    """Find a smooth, single-winding trace; a second complete ring or a broken ring needs review."""
    require(96<=angles<=1024,"ANGULAR_RESOLUTION")
    height,width=raster.ids.shape
    indices=[idx for idx,ref in enumerate(raster.refs) if ref in approved]
    require(len(indices)==len(approved) and indices,"APPROVED_SOURCE_FACES")
    outer=_polygon_pixels(width,height,mark["polygon"])
    permitted=outer.copy()
    for hole in mark["holes"]:
        permitted&=~_polygon_pixels(width,height,hole)
    mask=np.isin(raster.ids,indices)&permitted
    if surface is not None:
        # The preview labels a depth tie even on the mathematical edge between
        # two approved triangles. Verify those shared edges at the actual pixel
        # center before tracing; retain all ambiguous overlaps and occlusions.
        seams=np.argwhere((raster.ids==-2)&permitted&ndimage.binary_dilation(mask))
        require(len(seams)<=65536,"SEAM_QUERY_LIMIT")
        for y,x in seams:
            hit=surface.hit((float(x)+.5,float(y)+.5),approved,check=check)
            if hit["status"]=="HIT" and hit.get("shared_edge"):
                mask[y,x]=True
    center,directions,radii,grid=_polar_grid(mark,angles)
    require(0<=int(center[0])<width and 0<=int(center[1])<height
            and _polygon_pixels(width,height,mark["holes"][0])[int(center[1]),int(center[0])],"EXCLUSION_CENTER")
    xs=np.floor(grid[:,:,0]).astype(int)
    ys=np.floor(grid[:,:,1]).astype(int)
    valid=(xs>=0)&(xs<width)&(ys>=0)&(ys<height)
    xs=np.clip(xs,0,width-1)
    ys=np.clip(ys,0,height-1)
    components,count=ndimage.label(mask)  # Four-connected pixels never jump diagonally across a hole.
    require(count<=2048,"COMPONENT_LIMIT")
    at=components[ys,xs]
    common=set(at[0,valid[0]])-{0}
    for i in range(1,angles):
        common.intersection_update(np.unique(at[i,valid[i]]))
    require(len(common)==1,"MISSING_OR_AMBIGUOUS_RING")
    supported=components==common.pop()
    complement,n_holes=ndimage.label(~supported,structure=np.ones((3,3),dtype=int))
    outside=set(np.r_[complement[0,:],complement[-1,:],complement[:,0],complement[:,-1]])
    middle=int(complement[int(center[1]),int(center[0])])
    require(middle>0 and middle not in outside,"INNER_CONTOUR_NOT_ENCLOSED")
    counts=np.bincount(complement.ravel(),minlength=n_holes+1)
    require(all(counts[label]<=2 for label in range(1,n_holes+1) if label!=middle and label not in outside),
            "ADDITIONAL_RING_OR_CAVITY")
    distance=ndimage.distance_transform_edt(supported)
    clearance=np.where(valid & supported[ys,xs],distance[ys,xs],0.)
    selected=np.zeros(angles)
    low=np.zeros(angles)
    high=np.zeros(angles)
    for i,row in enumerate(clearance):
        # Center the trace within the widest connected radial run; local spurs do not steer it.
        legal=row>=1.4
        require(legal.any(),"NARROW_RING")
        boundaries=np.diff(np.r_[False,legal,False].astype(int))
        intervals=list(zip(np.flatnonzero(boundaries>0),np.flatnonzero(boundaries<0)))
        lo,hi=max(intervals,key=lambda s:(s[1]-s[0],float(np.max(row[s[0]:s[1]])),-s[0]))
        high[i],low[i]=radii[hi-1],radii[lo]
        selected[i]=np.average(radii[lo:hi],weights=row[lo:hi]**1.5)
    # Angular smoothing produces an editable outline, while the radial bounds retain narrow corners.
    selected=ndimage.gaussian_filter1d(selected,angles/90.,mode="wrap")
    selected=np.clip(selected,.8*low+.2*high,.2*low+.8*high)
    points=center+directions*selected[:,None]
    return points,center,distance


def pixel_margin(distance, uv):
    """Lower bound to the boundary of the union of supported unit pixel cells, in pixels."""
    xy=np.asarray(uv,float)
    ij=np.floor(xy).astype(int)
    h,w=distance.shape
    if np.any(ij<0) or np.any(ij[:,0]>=w) or np.any(ij[:,1]>=h):
        return -math.inf
    raw=distance[ij[:,1],ij[:,0]]
    interior=float(np.min(raw-np.linalg.norm(xy-(ij+.5),axis=1)-math.sqrt(.5)))
    frame=float(np.min(np.r_[xy[:,0],w-xy[:,0],xy[:,1],h-xy[:,1]]))
    return min(interior,frame)


def winding_evidence(xy,center):
    """Positive angular progression around the exclusion precludes self-crossing in this sampled polygon."""
    relative=np.asarray(xy)-center
    following=np.roll(relative,-1,axis=0)
    cross=relative[:,0]*following[:,1]-relative[:,1]*following[:,0]
    steps=np.arctan2(cross,np.sum(relative*following,axis=1))
    winding=float(steps.sum()/(2*math.pi))
    return {"winding":winding,"min_angular_step_rad":float(steps.min()),"max_angular_step_rad":float(steps.max()),
            "simple_star_polygon":bool(np.all((steps>1e-9)&(steps<math.pi)) and abs(winding-1.)<1e-8)}
