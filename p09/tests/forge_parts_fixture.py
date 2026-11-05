"""Small original static two-panel asset with two BaseColor materials and separate pivots."""
import json
import struct
import zlib
from pathlib import Path


def asset(*, solid=False):
    binary = bytearray()
    views, accessors, meshes, materials, images = [], [], [], [], []

    def put(raw):
        binary.extend(b'\x00' * (-len(binary) % 4))
        views.append(dict(buffer=0, byteOffset=len(binary), byteLength=len(raw)))
        binary.extend(raw)
        return len(views) - 1

    def accessor(values, fmt, kind, width, limits=False):
        index = put(struct.pack('<' + fmt * len(values), *values))
        desc = dict(bufferView=index, componentType=5126 if fmt == 'f' else 5123,
                    type=kind, count=len(values) // width)
        if limits:
            desc.update(min=[min(values[i::width]) for i in range(width)],
                        max=[max(values[i::width]) for i in range(width)])
        accessors.append(desc)
        return len(accessors) - 1

    def png(rgb):
        def chunk(tag, data):
            return struct.pack('>I', len(data))+tag+data+struct.pack('>I', zlib.crc32(tag+data))
        return (bytes.fromhex('89504e470d0a1a0a')+chunk(b'IHDR',struct.pack('>IIBBBBB',2,2,8,2,0,0,0))
                +chunk(b'IDAT',zlib.compress((b'\x00'+bytes(rgb)*2)*2))+chunk(b'IEND',b''))
    for i,(center,rgb) in enumerate(((-2,(198,106,43)),(2,(38,164,147)))):
        u=i*.5+.02
        if solid:
            vectors=[(-1,-1,-1),(1,-1,1),(-1,1,1),(1,1,-1)]
            positions=[v for x,y,z in vectors for v in (center+.5*x,.5+.5*y,.5*z)]
            normals=[v/(3**.5) for point in vectors for v in point]
            texcoords=[u,.04,u+.43,.04,u+.43,.94,u,.94]
            faces=[0,1,2,0,3,1,0,2,3,1,3,2]
        else:
            positions=[center-0.5,0,0,center+0.5,0,0,center,1,0]
            normals=[0,0,1]*3
            texcoords=[u,.04,u+.43,.04,u+.2,.94]
            faces=[0,1,2]
        pos=accessor(positions,'f','VEC3',3,True)
        normal=accessor(normals,'f','VEC3',3)
        uv=accessor(texcoords,'f','VEC2',2)
        ids=accessor(faces,'H','SCALAR',1)
        prim=dict(attributes=dict(POSITION=pos,NORMAL=normal,TEXCOORD_0=uv),indices=ids,material=i)
        meshes.append(dict(name='Panel'+str(i+1),primitives=[prim]))
        materials.append(dict(name='PanelMat'+str(i+1),doubleSided=True,pbrMetallicRoughness=
                              dict(baseColorTexture={'index':i},metallicFactor=0,roughnessFactor=.2)))
        images.append(dict(bufferView=put(png(rgb)),mimeType='image/png'))
    doc=dict(asset={'version':'2.0'},scene=0,scenes=[{'nodes':[0,1]}],
             nodes=[dict(name=m['name'],mesh=i) for i,m in enumerate(meshes)],meshes=meshes,
             materials=materials,images=images,textures=[dict(source=i) for i in range(2)],
             accessors=accessors,bufferViews=views,buffers=[dict(byteLength=len(binary))])
    desc=json.dumps(doc,separators=(',',':')).encode()
    desc+=b' '*(-len(desc)%4)
    binary.extend(b'\x00'*(-len(binary)%4))
    return (struct.pack('<4sIII4s',b'glTF',2,28+len(desc)+len(binary),len(desc),b'JSON')+desc+
            struct.pack('<I4s',len(binary),b'BIN\0')+binary)


def external_fixture(folder):
    """Generate the same 3D model using one relative BIN and two relative PNGs."""
    folder=Path(folder)
    folder.mkdir(exist_ok=False)
    (folder/'maps').mkdir()
    raw=asset(solid=True)
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    original=raw[28+size:]
    views=doc['bufferViews']
    def extract(view):
        offset=view.get('byteOffset',0)
        return original[offset:offset+view['byteLength']]
    for i,img in enumerate(doc['images']):
        name='maps/panel'+str(i+1)+'.png'
        (folder/name).write_bytes(extract(views[img.pop('bufferView')]))
        img['uri']=name
    buffer=bytearray()
    compact=[]
    for a in doc['accessors']:
        v=views[a['bufferView']]
        buffer.extend(b'\x00'*(-len(buffer)%4))
        a['bufferView']=len(compact)
        compact.append(dict(buffer=0,byteOffset=len(buffer),byteLength=v['byteLength']))
        buffer.extend(extract(v))
    doc['bufferViews']=compact
    doc['buffers']=[dict(byteLength=len(buffer),uri='geometry.bin')]
    (folder/'geometry.bin').write_bytes(buffer)
    path=folder/'ForgeBrackets.gltf'
    path.write_text(json.dumps(doc,separators=(',',':')),encoding='utf8')
    return path


if __name__=='__main__':
    import sys
    if '--external' in sys.argv[2:]:
        print(external_fixture(sys.argv[1]))
    else:
        with Path(sys.argv[1]).open('xb') as f:
            f.write(asset(solid='--solid' in sys.argv[2:]))
