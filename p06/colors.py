"""Bounded BaseColor sampling for an offline orthographic artist sheet."""
from dataclasses import dataclass
import io
import struct

import numpy as np
from PIL import Image
from p05.seal import decode, require


@dataclass
class BaseColor:
    texture: object = None
    factor: tuple = (1., 1., 1.)
    wrap_s: int = 10497
    wrap_t: int = 10497
    linear_filter: bool = True
    double_sided: bool = False


def _element(seq, idx):
    require(isinstance(seq, list) and type(idx) is int and 0 <= idx < len(seq), "MATERIAL_REFERENCE")
    return seq[idx]


def read_colors(glb, parts):
    """Use after the shared static GLB decoder. Open only an embedded, bounded PNG."""
    size = struct.unpack_from("<I", glb, 12)[0]
    doc = decode(glb[20:20 + size])
    binary = memoryview(glb)[28 + size:]
    materials = {None: BaseColor()}
    cache = {}
    pixels = 0
    for p in parts:
        mesh = _element(doc["meshes"],p["mesh_index"])
        prim = _element(mesh["primitives"],p["primitive_index"])
        require("COLOR_0" not in prim["attributes"], "VERTEX_COLOR_PREVIEW")
    for idx in sorted({p["material"] for p in parts if p["material"] is not None}):
        obj = _element(doc["materials"], idx)
        require(obj.get("alphaMode", "OPAQUE") == "OPAQUE", "TRANSPARENT_OCCLUSION")
        require(type(obj.get("doubleSided",False)) is bool, "MATERIAL")
        pbr = obj.get("pbrMetallicRoughness", {})
        factor = pbr.get("baseColorFactor", [1.,1.,1.,1.])
        require(isinstance(factor,list) and len(factor)==4 and all(type(v) in (float,int) and 0<=v<=1 for v in factor), "BASECOLOR")
        mat = BaseColor(factor=tuple(factor[:3]),double_sided=obj.get("doubleSided",False))
        slot = pbr.get("baseColorTexture")
        if slot is not None:
            require(slot.get("texCoord",0)==0, "UV_SET")
            tex = _element(doc["textures"],slot["index"])
            if "sampler" in tex:
                sampler = _element(doc["samplers"],tex["sampler"])
                mat.wrap_s,mat.wrap_t = sampler.get("wrapS",10497),sampler.get("wrapT",10497)
                require(mat.wrap_s in (10497,33648,33071) and mat.wrap_t in (10497,33648,33071), "SAMPLER")
                require(sampler.get("magFilter",9729) in (9728,9729), "SAMPLER")
                mat.linear_filter = sampler.get("magFilter",9729)==9729
            image_idx = tex["source"]
            image = _element(doc["images"],image_idx)
            require(image.get("mimeType")=="image/png" and "uri" not in image, "EMBEDDED_PNG")
            if image_idx not in cache:
                view = _element(doc["bufferViews"],image["bufferView"])
                lo, length = view.get("byteOffset",0), view["byteLength"]
                require(view.get("buffer")==0 and type(lo) is int and type(length) is int and
                        lo>=0 and 0<length<=32<<20 and lo+length<=len(binary), "IMAGE_VIEW")
                with Image.open(io.BytesIO(binary[lo:lo+length])) as pil:
                    pixels += pil.width*pil.height
                    require(pil.format=="PNG" and getattr(pil,"n_frames",1)==1 and 0<pixels<=16_777_216, "IMAGE_LIMIT")
                    cache[image_idx]=np.asarray(pil.convert("RGB"))
            mat.texture=cache[image_idx]
        materials[idx]=mat
    return materials


def _wrap(i, size, kind):
    if kind == 33071:
        return np.clip(i,0,size-1)
    if kind == 33648:
        t=i % (2*size)
        return np.where(t<size,t,2*size-1-t)
    return i % size


_srgb=np.arange(256)/255.
_to_linear=np.where(_srgb<=.04045,_srgb/12.92,((_srgb+.055)/1.055)**2.4)


def sample(mat, uvs):
    if mat.texture is None:
        linear=np.broadcast_to(np.asarray(mat.factor), (len(uvs),3))
    else:
        tex=mat.texture
        h,w=tex.shape[:2]
        # Keep coordinates bounded before converting to integer, including tiled UVs.
        u,v=uvs[:,0],uvs[:,1]
        def bounded(t,wrap):
            return np.clip(t,0.,1.) if wrap==33071 else np.remainder(t,2. if wrap==33648 else 1.)
        x=bounded(u,mat.wrap_s)*w-.5
        y=bounded(v,mat.wrap_t)*h-.5
        def get(ix,iy):
            return _to_linear[tex[_wrap(iy,h,mat.wrap_t),_wrap(ix,w,mat.wrap_s)]]
        if mat.linear_filter:
            ix,iy=np.floor(x).astype(int),np.floor(y).astype(int)
            fx,fy=(x-ix)[:,None],(y-iy)[:,None]
            linear=((1-fx)*(1-fy)*get(ix,iy)+fx*(1-fy)*get(ix+1,iy)
                    +(1-fx)*fy*get(ix,iy+1)+fx*fy*get(ix+1,iy+1))
        else:
            linear=get(np.floor(x+.5).astype(int),np.floor(y+.5).astype(int))
        linear=linear*mat.factor
    srgb=np.where(linear<=.0031308,12.92*linear,1.055*np.maximum(linear,0.)**(1/2.4)-.055)
    return np.rint(np.clip(srgb,0,1)*255).astype(np.uint8)
