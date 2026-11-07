"""Compare a read-back native quad patch with the corresponding part of the original surface."""
from collections import defaultdict
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from scipy.spatial import cKDTree

from p05.seal import require
from p06.colors import BaseColor
from p06.projection import Camera, render


def native_diagonals(quads, triangulations):
    require(len(quads) == len(triangulations) > 0, "NATIVE_TRIANGLE_COUNT")
    result = []
    for q, ts in zip(quads, triangulations):
        require(len(q) == len(set(q)) == 4 and len(ts) == 2 and
                all(len(t) == len(set(t)) == 3 for t in ts), "NATIVE_TRIANGLE")
        common = set(ts[0]).intersection(ts[1])
        require(set(ts[0]).union(ts[1]) == set(q), "NATIVE_TRIANGLE_VERTICES")
        if common == {q[0], q[2]}:
            result.append("02")
        elif common == {q[1], q[3]}:
            result.append("13")
        else:
            raise ValueError("NATIVE_DIAGONAL")
    return result


def rotate(points, degrees):
    """View from +X at zero, moving towards +Z at 90 degrees. This is a proper rotation."""
    x, y, z = np.asarray(points, float).T
    a = math.radians(degrees)
    s, c = math.sin(a), math.cos(a)
    return np.column_stack((s*x-c*z, y, c*x+s*z))


def camera_for(points, width, height, margin):
    points = np.asarray(points)
    center = (points[:, :2].min(axis=0) + points[:, :2].max(axis=0))/2
    pitch = margin*max(np.ptp(points[:, 0])/width, np.ptp(points[:, 1])/height)
    require(pitch > 0, "COMPARISON_SCALE")
    dx, dy = pitch*width/2, pitch*height/2
    bounds = center[0]-dx, center[1]-dy, center[0]+dx, center[1]+dy
    return Camera("+Z", tuple(map(float, bounds)), width, height)


def triangle_mask(triangles, camera):
    """Union at orthographic pixel centres, independent of winding and draw order."""
    triangles = np.asarray(triangles, float).reshape(-1, 3, 3)
    points = camera.project(triangles.reshape(-1, 3)).reshape(-1, 3, 3)
    mask = np.zeros((camera.height, camera.width), bool)
    bounds = [camera.width-1, camera.height-1]
    for t in points[:, :, :2]:
        low = np.maximum(0, np.ceil(t.min(axis=0)-.5).astype(int))
        high = np.minimum(bounds, np.floor(t.max(axis=0)-.5).astype(int))
        if (high < low).any():
            continue
        x0, y0 = low
        x1, y1 = high
        x = np.arange(x0, x1+1)[None, :] + .5
        y = np.arange(y0, y1+1)[:, None] + .5
        a,b,c = t
        def side(p,q,x,y):
            return (q[0]-p[0])*(y-p[1]) - (q[1]-p[1])*(x-p[0])
        area = side(a,b,*c)
        if abs(area) > 1e-12:
            s = 1 if area>0 else -1
            mask[y0:y1+1, x0:x1+1] |= ((s*side(a,b,x,y) >= -1e-9) &
                    (s*side(b,c,x,y) >= -1e-9) & (s*side(c,a,x,y) >= -1e-9))
    return mask


def boundary_error(original, patched, pitch):
    require(original.shape==patched.shape and original.ndim==2 and pitch>0, "SILHOUETTE_INPUT")
    counts={"raster_mm_per_pixel":1000*pitch,"reference_pixels":int(original.sum()),
            "patch_pixels":int(patched.sum()),"changed_pixels":int((original^patched).sum())}
    if not (original.any() and patched.any()):
        return {**counts,"status":"EDGE_ON_OR_SUBPIXEL" if not (original.any() or patched.any()) else "ONE_MASK_EMPTY",
                "intersection_over_union":None,"bidirectional_boundary_max_mm":None,"bidirectional_boundary_p95_mm":None}
    # Count the eye opening along with the outside contour. Distances are between cell centres.
    def outline(mask):
        return mask & ~ndimage.binary_erosion(mask, structure=np.ones((3,3),bool))
    a,b = outline(original),outline(patched)
    distances = np.r_[ndimage.distance_transform_edt(~a)[b], ndimage.distance_transform_edt(~b)[a]]
    return {**counts,"status":"MEASURED",
            "intersection_over_union": float((original & patched).sum()/(original | patched).sum()),
            "bidirectional_boundary_max_mm": float(distances.max()*pitch*1000),
            "bidirectional_boundary_p95_mm": float(np.percentile(distances,95)*pitch*1000)}


def fan(points):
    return [[points[0], points[i], points[i+1]] for i in range(1,len(points)-1)]


def _wire(base, camera, points, polygons, owners, ids, color, width):
    """Only draw an edge near a pixel owned by one of its visible incident faces."""
    xy = camera.project(np.asarray(points))[:, :2]
    edge_owners = defaultdict(set)
    for face,keys in zip(polygons,owners):
        for a,b in zip(face, list(face[1:])+[face[0]]):
            edge_owners[tuple(sorted((int(a),int(b))))].update(keys)
    for (a,b),keys in edge_owners.items():
        p,q = xy[a],xy[b]
        lo = np.maximum(0, np.floor(np.minimum(p,q)-width-2).astype(int))
        hi = np.minimum([camera.width-1,camera.height-1], np.ceil(np.maximum(p,q)+width+2).astype(int))
        if (hi<lo).any():
            continue
        x,y=lo
        right,bottom=hi+1
        region=np.isin(ids[y:bottom,x:right], list(keys))
        if not region.any():
            continue
        pixels=Image.new("L",(int(right-x),int(bottom-y)))
        ImageDraw.Draw(pixels).line([tuple(p-lo),tuple(q-lo)],fill=255,width=width)
        paint=(np.asarray(pixels)>0) & ndimage.binary_dilation(region,iterations=width)
        base[y:bottom,x:right][paint]=color


def compare(parts, materials, approved, cold_patch, bake_rgb, fragments, *, size=(620,310)):
    """Return same-camera private review panels plus measured local and whole-character silhouettes."""
    positions=np.asarray(cold_patch["positions_m"])
    quads=cold_patch["quads"]
    tess=cold_patch["triangles_by_quad"]
    native_diagonals(quads,tess)
    triangles=np.asarray(tess,int).reshape(-1,3)
    source_crop=np.asarray([t for f in fragments for t in fan(f["source_m"])],float)
    require(len(source_crop)>0, "EMPTY_LOCAL_REFERENCE")
    source_tris=np.concatenate([np.asarray(p["positions"])[np.asarray(p["triangles"])] for p in parts])
    source_vertices=np.concatenate([np.asarray(p["positions"]) for p in parts])
    near=cKDTree(source_vertices).query(positions)[0]
    native_part="__P06C_NATIVE_PATCH__"
    require(native_part not in {p["id"] for p in parts} and native_part not in materials, "COMPARISON_ID")
    materials={**materials,native_part:BaseColor(bake_rgb,wrap_s=33071,wrap_t=33071,double_sided=True)}
    panels=[]; measurements=[]
    for angle in (0,45,90):
        xyz=rotate(positions,angle)
        ref=rotate(source_crop.reshape(-1,3),angle).reshape(-1,3,3)
        original=rotate(source_tris.reshape(-1,3),angle).reshape(-1,3,3)
        cam=camera_for(np.vstack((xyz,ref.reshape(-1,3))),size[0],size[1],1.38)
        pitch=(cam.bounds[2]-cam.bounds[0])/cam.width
        patch_mask=triangle_mask(xyz[triangles],cam)
        local=boundary_error(triangle_mask(ref,cam),patch_mask,pitch)
        whole_cam=camera_for(original.reshape(-1,3),448,640,1.035)
        whole=triangle_mask(original,whole_cam)
        combined=whole|triangle_mask(xyz[triangles],whole_cam)
        whole_audit=boundary_error(whole,combined,(whole_cam.bounds[2]-whole_cam.bounds[0])/whole_cam.width)
        rotated=[{**p,"positions":rotate(p["positions"],angle)} for p in parts]
        full=render(rotated,materials,cam)
        # Exclude only the approved source faces in the local visual composite so coincident skin
        # never z-fights. Eyeballs, nose, and every other original occluder keep their true depth.
        context=[{**p,"triangles":[f for i,f in enumerate(p["triangles"]) if (p["id"],i) not in approved]} for p in rotated]
        added={"id":native_part,"material":native_part,"positions":xyz,"triangles":triangles,"uvs":cold_patch["uvs_gltf"]}
        with_patch=render([*context,added],materials,cam)
        patch_keys=[i for i,(pid,_) in enumerate(with_patch.refs) if pid==native_part]
        visible=np.isin(with_patch.ids,patch_keys)
        before=full.rgb.copy()
        after=full.rgb.copy()
        after[visible]=with_patch.rgb[visible]
        by_ref={ref:i for i,ref in enumerate(full.refs)}
        for p in rotated:
            indices=[f for pid,f in sorted(approved) if pid==p["id"]]
            _wire(before,cam,p["positions"],[p["triangles"][i] for i in indices],
                  [[by_ref[(p["id"],i)]] for i in indices],full.ids,(255,205,117),1)
        owners=[patch_keys[i*2:i*2+2] for i in range(len(quads))]
        _wire(after,cam,xyz,quads,owners,with_patch.ids,(78,244,223),1)
        projected=int(patch_mask.sum())
        context_visibility="VISIBLE" if visible.any() else "OCCLUDED" if projected else "EDGE_ON_OR_SUBPIXEL"
        measurements.append({"yaw_deg":angle,"local_clipped_reference":local,"whole_character":whole_audit,
                             "context_visibility":context_visibility,
                             "patch_visible_pixels_in_context":int(visible.sum()),
                             "visible_fraction_of_projected_patch":float((visible&patch_mask).sum()/projected) if projected else None})
        panels.append((Image.fromarray(before),Image.fromarray(after)))
    return panels,{"scope":"SEPARATE_MESH_UNSTITCHED","views":measurements,
            "source_vertices":len(source_vertices),"source_triangles":len(source_tris),
            "native_vertices_over_10um_from_nearest_source_vertex":int((near>1e-5).sum()),
            "native_nearest_source_vertex_max_distance_mm":float(1000*near.max())}


def sheet(panels, rows, columns, font_path=None):
    """Create a comparison of actual topology on matching orthographic views."""
    w,h=panels[0][0].size
    pad,gap,header,caption=22,12,74,34
    canvas=Image.new("RGB",(2*w+2*pad+gap,header+3*(h+caption)+pad),(22,29,35))
    draw=ImageDraw.Draw(canvas)
    def font(size):
        return ImageFont.truetype(str(font_path),size) if font_path else ImageFont.load_default(size=size)
    draw.text((pad,12),"P06C   /   Image-left eyelid",font=font(21),fill=(245,248,251))
    draw.text((pad,46),"Original triangle edges",font=font(17),fill=(255,205,117))
    draw.text((pad+w+gap,46),f"Editable patch   /   {rows} rows  x  {columns} columns",font=font(17),fill=(78,244,223))
    for i,(a,b) in enumerate(panels):
        y=header+(h+caption)*i
        draw.text((pad,y+2),("Front","Three-quarter  /  45 deg","Profile  /  90 deg")[i],font=font(15),fill=(206,215,222))
        canvas.paste(a,(pad,y+caption))
        canvas.paste(b,(pad+w+gap,y+caption))
    return canvas
