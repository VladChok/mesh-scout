"""Fit editable periodic cubics through the visible interiors of approved source face bands."""
from math import atan2, comb, pi

import numpy as np
from scipy import ndimage
from scipy.optimize import linprog
from p05.seal import require
from .path import band_path, pixel_margin
from .surface import basis_matrix, evaluate_periodic, fit_periodic


def to_world(camera, uv, depths):
    left,bottom,right,top=camera.bounds
    u=left+uv[:,0]*(right-left)/camera.width
    y=top-uv[:,1]*(top-bottom)/camera.height
    if camera.direction=="+X":
        return np.column_stack((depths,y,-u))
    if camera.direction=="-X":
        return np.column_stack((-depths,y,u))
    if camera.direction=="+Z":
        return np.column_stack((u,y,depths))
    return np.column_stack((-u,y,-depths))


def _cross(a,b):
    return a[0]*b[1]-a[1]*b[0]


def simple_periodic_outline(cvs,center):
    """Certify positive angular velocity on every cubic Bezier span about the excluded interior."""
    minimum=float("inf")
    turn=0.
    for start in range(len(cvs)):
        a,b,c,d=(cvs[(start+i)%len(cvs)]-center for i in range(4))
        points=np.asarray([(a+4*b+c)/6,(2*b+c)/3,(b+2*c)/3,(b+4*c+d)/6])
        # One half-plane for the entire span, so its net rotation is the endpoint angle.
        axis=points[0]+points[-1]
        if np.any(points@axis<=0):
            return None
        derivative=3*np.diff(points,axis=0)
        coeffs=np.zeros(6)
        for i,r in enumerate(points):
            for j,tangent in enumerate(derivative):
                coeffs[i+j]+=comb(3,i)*comb(2,j)/comb(5,i+j)*_cross(r,tangent)
        if min(coeffs)<=1e-9:
            return None
        minimum=min(minimum,float(min(coeffs)))
        turn+=atan2(_cross(points[0],points[-1]),float(points[0]@points[-1]))
    if abs(turn-2*pi)>1e-8:
        return None
    return {"winding":1,"positive_angular_cross_lower_px2_per_span":minimum}


def depth_fit(B,depth):
    """Fit the surface from both sides. Maya draws the guide on top for editing."""
    n=B.shape[1]
    base=float(np.median(depth))
    h=(depth-base)*1000.
    ones=np.ones((len(B),1))
    A=np.vstack((np.hstack((-B,-ones)),np.hstack((B,-ones))))
    rhs=np.r_[-h,h]
    result=linprog(np.r_[np.zeros(n),1.],A_ub=A,b_ub=rhs,
                   bounds=[(None,None)]*n+[(0.,None)],method="highs")
    require(result.success, "DEPTH_FIT")
    return result.x[:n]/1000.+base


def _hits(surface, xy, allowed, check):
    rows=[]
    for i,p in enumerate(xy):
        if not i%256:
            check()
        hit=surface.hit(p,allowed)
        if hit["status"]!="HIT":
            return None
        rows.append(hit)
    return rows


def _surface_phase(surface,xy,approved,check):
    """Distribute editable spans by surface travel and changes of direction, including lip corners."""
    witnesses=_hits(surface,xy,approved,check)
    require(witnesses is not None,"UNSUPPORTED_CENTERLINE")
    lifted=np.asarray([w["world_m"] for w in witnesses])
    edge=np.roll(lifted,-1,axis=0)-lifted
    length=np.linalg.norm(edge,axis=1)
    require(length.min()>1e-10,"ZERO_CENTERLINE_STEP")
    direction=edge/length[:,None]
    previous=np.roll(direction,1,axis=0)
    angle=np.arctan2(np.linalg.norm(np.cross(previous,direction),axis=1),
                     np.sum(previous*direction,axis=1))
    turns=ndimage.gaussian_filter1d(.5*(angle+np.roll(angle,-1)),2.,mode="wrap")
    travel=ndimage.gaussian_filter1d(length,1.,mode="wrap")
    weight=.22+.39*travel/travel.mean()+.39*turns/max(1e-9,turns.mean())
    return np.r_[0.,np.cumsum(weight[:-1])]/weight.sum()


def fit_band(surface,camera,raster,mark,approved,*,max_distance_m=.0005,check=lambda:None,trace=None):
    require(0 < max_distance_m < .01, "GUIDE_TOLERANCE")
    target,center,distance=band_path(raster,approved,mark,surface=surface,check=check)
    target3=np.column_stack((target,np.zeros(len(target))))
    phase=_surface_phase(surface,target,approved,check)
    # Knot placement relative to a lip corner changes the editability of a periodic fit.
    # Try two alignments at the same resolution before adding more control points.
    trials=((n,shift) for n in (12,16,20,24,28,32,36,40,44,48,56,64,72,80) for shift in (0.,.5))
    for n,shift in trials:
        check()
        phase_n=np.remainder(phase*n+shift,n)
        order=np.argsort(phase_n)
        planar=fit_periodic(target3[order],n,parameters=phase_n[order],regularization=.001)[:,:2]
        outline=simple_periodic_outline(planar,center)
        if outline is None:
            if trace: trace(n,"projected winding")
            continue
        screen_speed=float(np.max(np.linalg.norm(np.roll(planar,-1,axis=0)-planar,axis=1)))
        # The derivative is a convex blend of adjacent CV differences, per unit knot span.
        resolution=64
        ts=np.arange(n*resolution)/resolution
        B=basis_matrix(ts,n)
        xy=B@planar
        raster_clearance=pixel_margin(distance,xy)-screen_speed/(2*resolution)
        if raster_clearance<=0:
            if trace: trace(n,("projection clearance",raster_clearance))
            continue
        witnesses=_hits(surface,xy,approved,check)
        if witnesses is None:
            if trace: trace(n,"ray did not reach approved face")
            continue
        h=np.array([w["depth_m"] for w in witnesses])
        depth_cvs=depth_fit(B,h)
        world=to_world(camera,planar,depth_cvs)
        curve=evaluate_periodic(world,ts)
        projected=camera.project(curve)
        require(np.max(np.linalg.norm(projected[:,:2]-xy,axis=1))<1e-7,"BASIS_COORDINATES")
        errors=projected[:,2]-h
        cv_step=float(np.max(np.linalg.norm(np.roll(world,-1,axis=0)-world,axis=1)))
        bound=float(np.max(np.abs(errors)))+cv_step/(2*resolution)
        if bound>max_distance_m:
            if trace: trace(n,("surface bound m",bound))
            continue
        # A separate parameter grid guards against fit-point-only validation.
        extra=2*resolution
        te=np.arange(n*extra)/extra
        curve2=evaluate_periodic(world,te)
        proj2=camera.project(curve2)
        extra_hits=_hits(surface,proj2[1::2,:2],approved,check)
        if extra_hits is None:
            if trace: trace(n,"additional ray did not reach approved face")
            continue
        all_hits=[v for pair in zip(witnesses,extra_hits) for v in pair]
        offset=proj2[:,2]-np.array([v["depth_m"] for v in all_hits])
        bound=float(np.max(np.abs(offset)))+cv_step/(2*extra)
        if bound>max_distance_m or not np.isfinite(world).all():
            if trace: trace(n,("additional bound m",bound))
            continue
        return {"id":mark["id"],"degree":3,"form":"periodic","cvs_m":world.tolist(),
                "profile":{"camera":camera.direction,"max_distance_m":max_distance_m,"samples_per_span":extra,"phase_offset":shift,
                           "depth_fit":"two-sided minimax","source":"approved visible indexed triangles"},
                "verification":{"approved_faces":len(approved),"samples":len(te),"hit_samples":len(all_hits),
                      "max_sample_m":float(np.max(np.abs(offset))),"min_signed_depth_m":float(offset.min()),
                      "max_signed_depth_m":float(offset.max()),
                      "max_cv_step_m":cv_step,"continuous_one_sided_distance_upper_m":bound,
                      "continuous_raster_clearance_lower_px":raster_clearance,"periodic_position_error_m":
                      float(np.linalg.norm(evaluate_periodic(world,[0])[0]-evaluate_periodic(world,[n])[0])),
                      **outline},
                "witnesses":[{"parameter":float(t),"evidence":row["evidence"]} for t,row in zip(te,all_hits)]}
    raise ValueError("HOLD_NO_SUPPORTED_PERIODIC_GUIDE_"+mark["id"].upper())
