"""Build one owned GLB for a future separately approved P03.3 smoke. No Send."""
from pathlib import Path
import hashlib,json,struct,uuid,zlib

def build(parent):
    identifier=str(uuid.uuid4())
    root=Path(parent)/identifier
    root.mkdir(parents=True,exist_ok=False)
    name='P033_FirstCube_'+identifier.replace('-','')[:8]
    faces=[
        ((0,0,1),[(-.5,0,.5),(.5,0,.5),(.5,1,.5),(-.5,1,.5)]),
        ((0,0,-1),[(.5,0,-.5),(-.5,0,-.5),(-.5,1,-.5),(.5,1,-.5)]),
        ((1,0,0),[(.5,0,.5),(.5,0,-.5),(.5,1,-.5),(.5,1,.5)]),
        ((-1,0,0),[(-.5,0,-.5),(-.5,0,.5),(-.5,1,.5),(-.5,1,-.5)]),
        ((0,1,0),[(-.5,1,.5),(.5,1,.5),(.5,1,-.5),(-.5,1,-.5)]),
        ((0,-1,0),[(-.5,0,-.5),(.5,0,-.5),(.5,0,.5),(-.5,0,.5)]),
    ]
    positions=[p for _,points in faces for p in points]
    normals=[n for n,_ in faces for _ in range(4)]
    uv=[(0,0),(1,0),(1,1),(0,1)]*6
    indices=[4*f+i for f in range(6) for i in (0,1,2,0,2,3)]
    def png_chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    pixels=bytes([0,255,96,32,255,210,48,0,48,120,255,240,64,160])
    png=b'\x89PNG\r\n\x1a\n'+png_chunk(b'IHDR',struct.pack('>IIBBBBB',2,2,8,2,0,0,0))+png_chunk(b'IDAT',zlib.compress(pixels))+png_chunk(b'IEND',b'')
    binary=bytearray();views=[]
    def append(data,target=None):
        binary.extend(b'\0'*((-len(binary))%4))
        view={'buffer':0,'byteOffset':len(binary),'byteLength':len(data)}
        if target is not None:view['target']=target
        views.append(view);binary.extend(data)
        return len(views)-1
    def floats(values):return struct.pack('<'+'f'*sum(map(len,values)),*[x for v in values for x in v])
    p=append(floats(positions),34962);n=append(floats(normals),34962);u=append(floats(uv),34962)
    i=append(struct.pack('<36H',*indices),34963);image=append(png)
    accessors=[{'bufferView':p,'componentType':5126,'count':24,'type':'VEC3','min':[-.5,0,-.5],'max':[.5,1,.5]},
               {'bufferView':n,'componentType':5126,'count':24,'type':'VEC3'},
               {'bufferView':u,'componentType':5126,'count':24,'type':'VEC2'},
               {'bufferView':i,'componentType':5123,'count':36,'type':'SCALAR'}]
    document={'asset':{'version':'2.0','generator':'Mesh Scout P03.3 owned smoke fixture'},
      'extras':{'fixtureId':identifier,'purpose':'Future owner-approved new import; never replay the protected historical session'},
      'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':name,'mesh':0}],
      'meshes':[{'name':name,'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'TEXCOORD_0':2},'indices':3,'material':0,'mode':4}]}],
      'materials':[{'name':name+'_MAT','pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicFactor':0,'roughnessFactor':.6}}],
      'textures':[{'source':0}],'images':[{'bufferView':image,'mimeType':'image/png','name':name+'_BaseColor'}],
      'buffers':[{'byteLength':len(binary)}],'bufferViews':views,'accessors':accessors}
    encoded=json.dumps(document,separators=(',',':')).encode();encoded+=b' '*((-len(encoded))%4)
    binary.extend(b'\0'*((-len(binary))%4))
    glb=struct.pack('<III',0x46546c67,2,12+8+len(encoded)+8+len(binary))+struct.pack('<II',len(encoded),0x4e4f534a)+encoded+struct.pack('<II',len(binary),0x004e4942)+binary
    (root/'first-cube.glb').write_bytes(glb)
    (root/'source-basecolor.png').write_bytes(png)
    manifest={'fixture_id':identifier,'asset_name':name,'GLB_SHA256':hashlib.sha256(glb).hexdigest(),'PNG_SHA256':hashlib.sha256(png).hexdigest(),'glb_bytes':len(glb),'png_bytes':len(png),'mesh_count':1,'positions':24,'geometric_positions':8,'triangles':12,'uv_coordinates':24,'materials':1,'embedded_png':1,'bounds_m':[-.5,0,-.5,.5,1,.5],'Send':'NOT_RUN','primary_scene_actions':0}
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8')
    return root,manifest

if __name__=='__main__':
    root,manifest=build(Path(__file__).resolve().parent/'artifacts')
    print(json.dumps({'relative_root':str(root.relative_to(Path(__file__).resolve().parent)),**manifest}))
