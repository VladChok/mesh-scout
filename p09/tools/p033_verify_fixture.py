"""Read a generated GLB back independently; no DCC application or Send."""
from pathlib import Path
import hashlib,json,math,struct,sys,zlib

def verify(root):
    root=Path(root);raw=(root/'first-cube.glb').read_bytes();expected=json.loads((root/'manifest.json').read_text())
    assert struct.unpack_from('<III',raw)==(0x46546c67,2,len(raw))
    cursor=12;chunks=[]
    while cursor<len(raw):
        size,kind=struct.unpack_from('<II',raw,cursor);cursor+=8
        assert size%4==0 and cursor+size<=len(raw)
        chunks.append((kind,raw[cursor:cursor+size]));cursor+=size
    assert cursor==len(raw) and [x[0] for x in chunks]==[0x4e4f534a,0x004e4942]
    d=json.loads(chunks[0][1]);binary=chunks[1][1]
    assert d['asset']['version']=='2.0' and len(d['meshes'])==len(d['nodes'])==len(d['materials'])==1
    assert len(binary)-3<=d['buffers'][0]['byteLength']<=len(binary)
    assert all('uri' not in x for x in d['buffers']+d['images'])
    for view in d['bufferViews']:
        assert view['buffer']==0 and view['byteOffset']%4==0 and view['byteOffset']+view['byteLength']<=len(binary)
    def decode(index):
        a=d['accessors'][index];v=d['bufferViews'][a['bufferView']];dim={'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']];fmt={5126:'f',5123:'H'}[a['componentType']]
        size=struct.calcsize('<'+fmt)*dim
        assert v['byteLength']==a['count']*size
        return [struct.unpack_from('<'+fmt*dim,binary,v['byteOffset']+n*size) for n in range(a['count'])]
    positions=decode(0);normals=decode(1);uv=decode(2);indices=[x[0] for x in decode(3)]
    assert len(positions)==len(normals)==len(uv)==24 and len(set(positions))==8 and len(indices)==36
    assert all(0<=i<24 for i in indices) and all(math.isfinite(x) for rows in (positions,normals,uv) for row in rows for x in row)
    assert all(0<=x<=1 for row in uv for x in row)
    for j in range(0,len(indices),3):
        a,b,c=[positions[x] for x in indices[j:j+3]];u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
        cross=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
        assert sum(cross[k]*normals[indices[j]][k] for k in range(3))>0
    view=d['bufferViews'][d['images'][0]['bufferView']];png=binary[view['byteOffset']:view['byteOffset']+view['byteLength']]
    assert png==(root/'source-basecolor.png').read_bytes() and png[:8]==b'\x89PNG\r\n\x1a\n'
    cursor=8;idat=b'';kinds=[]
    while cursor<len(png):
        n=struct.unpack_from('>I',png,cursor)[0];kind=png[cursor+4:cursor+8];data=png[cursor+8:cursor+8+n];crc=struct.unpack_from('>I',png,cursor+8+n)[0]
        assert zlib.crc32(kind+data)&0xffffffff==crc
        if kind==b'IHDR':assert struct.unpack('>IIBBBBB',data)==(2,2,8,2,0,0,0)
        if kind==b'IDAT':idat+=data
        kinds.append(kind.decode());cursor+=12+n
    assert cursor==len(png) and kinds==['IHDR','IDAT','IEND'] and len(zlib.decompress(idat))==14
    assert hashlib.sha256(raw).hexdigest()==expected['GLB_SHA256'] and hashlib.sha256(png).hexdigest()==expected['PNG_SHA256']
    assert d['extras']['fixtureId']==expected['fixture_id']!='fc90f416-1e6f-4eb9-a528-48b7774ccc6f'
    return {'status':'PASS_BINARY_STRUCTURE_ONLY','fixture_id':expected['fixture_id'],'GLB_SHA256':expected['GLB_SHA256'],'PNG_SHA256':expected['PNG_SHA256'],'mesh_count':1,'geometric_positions':8,'uv_vertices':24,'triangles':12,'outward_winding':True,'embedded_png_crc_sha_match':True,'external_asset_URIs':0,'Maya_import':'NOT_RUN','Send':'NOT_RUN'}

if __name__=='__main__':
    result=verify(sys.argv[1]);(Path(__file__).parent/'fixture-check.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8');print(json.dumps(result))
