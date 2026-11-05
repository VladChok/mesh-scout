"""Local owner intake. Convert embedded resources only after the complete URI plan is validated."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import struct
import tempfile

from mesh_scout_receiver import relative, validate_gltf, validate_glb, LIMIT
from mesh_scout_preserve import require, strict_json


def _references(doc):
    """Collect only standard glTF buffer/image references. Never resolve extension-defined paths."""
    allowed=set('asset scene scenes nodes meshes materials textures images buffers bufferViews accessors samplers'.split())
    require(isinstance(doc,dict) and doc.keys()<=allowed,'LOCAL_GLTF_PROFILE')
    buffers=doc['buffers']
    require(len(buffers)==1 and set(buffers[0])=={'byteLength','uri'},'ONE_LOCAL_BIN_REQUIRED')
    images=doc.get('images',[])
    require(0<len(images)<=64,'IMAGE_COUNT')
    require(type(buffers[0]['byteLength']) is int and 0<buffers[0]['byteLength']<=LIMIT,'BUFFER_LIMIT')
    allowed_uri={id(buffers[0]),*(id(i) for i in images)}
    pending=[doc]
    while pending:
        obj=pending.pop()
        if isinstance(obj,dict):
            require(not ({'extensions','extras'} & obj.keys()) and
                    ('uri' not in obj or id(obj) in allowed_uri),'UNSUPPORTED_REFERENCE')
            pending.extend(obj.values())
        elif isinstance(obj,list):
            pending.extend(obj)
    refs=[(buffers[0]['uri'],'.bin')]
    for image in images:
        require(isinstance(image,dict) and image.keys()<={'name','bufferView','mimeType','uri'} and
                ('bufferView' in image)!=('uri' in image) and image.get('mimeType','image/png')=='image/png',
                'PNG_REFERENCE')
        if 'uri' in image:
            refs.append((image['uri'],'.png'))
        else:
            require(image.get('mimeType')=='image/png','PNG_REFERENCE')
    unique={}
    names={}
    for uri,suffix in refs:
        require(isinstance(uri,str) and re.fullmatch(r'[A-Za-z0-9_./-]{1,200}',uri) and
                all(part not in ('.','..','') for part in uri.split('/')),'LOCAL_URI')
        name=relative(uri)
        require(name.as_posix()==uri and name.suffix.lower()==suffix,'LOCAL_RESOURCE_TYPE')
        require(names.setdefault(uri.casefold(),uri)==uri,'ALIASED_RESOURCE')
        unique[uri]=None
    validate_gltf(doc,PurePosixPath('.'),set(unique))
    return unique


def _physical_file(stream):
    """Inspect the OS handle before consuming bytes, including parent-link substitution races."""
    if os.name=='nt':
        import ctypes
        import msvcrt
        query=ctypes.windll.kernel32.GetFinalPathNameByHandleW
        buf=ctypes.create_unicode_buffer(32768)
        n=query(ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno())),buf,len(buf),0)
        require(0<n<len(buf),'RESOURCE_HANDLE')
        value=buf.value
        require(value.startswith('\\\\?\\') and not value.lower().startswith('\\\\?\\unc\\'),'NETWORK_RESOURCE')
        return Path(value[4:])
    fd=Path('/proc/self/fd')/str(stream.fileno())
    require(fd.exists(),'RESOURCE_HANDLE')
    return Path(os.readlink(fd))


def _read_local(path,baseline,limit):
    from maya_toolkit.asset_paths import local_file_path
    require(local_file_path(str(path),baseline,literal=True)==path and path.is_file(),'RESOURCE_LOCATION')
    with path.open('rb') as f:
        require(_physical_file(f)==path,'RESOURCE_SUBSTITUTED')
        length=os.fstat(f.fileno()).st_size
        require(0<length<=limit,'RESOURCE_BUDGET')
        raw=f.read(length+1)
        require(len(raw)==length,'RESOURCE_CHANGED')
    return raw


def check_pngs(images):
    """Use the paired Toolkit's bounded decoder before passing images to Blender."""
    from maya_toolkit.mirror_texture_transfer.files import read_png
    from maya_toolkit.mirror_texture_transfer.geometry import Diagnostic
    verified=set()
    with tempfile.TemporaryDirectory(prefix='forge-png-') as temp:
        for data in images:
            digest=hashlib.sha256(data).hexdigest()
            if digest in verified:
                continue
            path=Path(temp)/(digest+'.png')
            path.write_bytes(data)
            try:
                require(read_png(path,allow_indexed=True)[2]==digest,'SOURCE_BITMAP')
            except (Diagnostic,OSError,SyntaxError) as exc:
                raise ValueError('HOLD_INVALID_PNG') from exc
            verified.add(digest)
    return verified


def pack_local_gltf(source,output):
    """Return original relative file hashes plus derived GLB SHA. Publish exclusively to a new path."""
    from maya_toolkit.asset_paths import local_file_path
    source,output=Path(source).absolute(),Path(output).absolute()
    require(source.suffix.lower()=='.gltf' and output.suffix.lower()=='.glb','LOCAL_GLTF_EXTENSION')
    require(local_file_path(str(output),literal=True)==output and not output.exists(),'EXISTING_OR_UNSAFE_OUTPUT')
    hashes={}
    try:
        raw=_read_local(source,source.parent,1024*1024)
        hashes[source.name]=hashlib.sha256(raw).hexdigest()
        doc=strict_json(raw)
        refs=_references(doc)
        # Precheck every URI before opening even the first related resource.
        for uri in refs:
            path=source.parent/uri
            require(local_file_path(uri,source.parent)==path and path.is_file(),'RESOURCE_LOCATION')
        data={}
        budget=LIMIT
        for uri in refs:
            b=_read_local(source.parent/uri,source.parent,min(budget,8*1024*1024 if uri.lower().endswith('.png') else LIMIT))
            data[uri]=b
            hashes[uri]=hashlib.sha256(b).hexdigest()
            budget-=len(b)
        buffer=doc['buffers'][0]
        binary=bytearray(data[buffer.pop('uri')])
        require(len(binary)==buffer['byteLength'],'BIN_LENGTH')
        views=doc['bufferViews']
        appended={}
        for image in doc['images']:
            if 'uri' not in image:
                continue
            uri=image.pop('uri')
            if uri not in appended:
                binary.extend(b'\0'*(-len(binary)%4))
                appended[uri]=len(views)
                views.append(dict(buffer=0,byteOffset=len(binary),byteLength=len(data[uri])))
                binary.extend(data[uri])
            image['bufferView']=appended[uri]
            image['mimeType']='image/png'
        buffer['byteLength']=len(binary)
        desc=json.dumps(doc,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
        desc+=b' '*(-len(desc)%4)
        binary.extend(b'\0'*(-len(binary)%4))
        length=28+len(desc)+len(binary)
        require(len(desc)<=1024*1024 and length<=LIMIT,'PACKAGE_LIMIT')
        with tempfile.TemporaryDirectory(dir=output.parent,prefix='.forge-gltf-') as tmp:
            stage=Path(tmp)/'payload.glb'
            with stage.open('xb') as f:
                f.write(struct.pack('<4sIII4s',b'glTF',2,length,len(desc),b'JSON'))
                f.write(desc)
                f.write(struct.pack('<I4s',len(binary),b'BIN\0'))
                f.write(binary)
            validate_glb(stage)
            def embedded(image):
                index=image['bufferView']
                require(type(index) is int and 0<=index<len(views),'IMAGE_VIEW')
                view=views[index]
                at=view.get('byteOffset',0)
                return memoryview(binary)[at:at+view['byteLength']]
            check_pngs(embedded(image) for image in doc['images'])
            generated=hashlib.sha256(stage.read_bytes()).hexdigest()
            for name,sha in hashes.items():
                require(hashlib.sha256(_read_local(source.parent/name,source.parent,LIMIT)).hexdigest()==sha,
                        'SOURCE_CHANGED')
            os.link(stage,output)
        return dict(files=hashes,glb_sha256=generated)
    except (OSError,TypeError,ValueError,IndexError,KeyError,OverflowError,RecursionError) as exc:
        if str(exc).startswith('HOLD_'):
            raise
        raise ValueError('HOLD_LOCAL_GLTF') from exc
