import json,hashlib,math,struct,zlib
from pathlib import Path
from collections import Counter
h=lambda b:hashlib.sha256(b).hexdigest()
j=lambda p:json.loads(p.read_bytes())
q=Path('p09/P02_RIPPER_QA_EVIDENCE'); m=Path('p09/P02_MAYA_QA_EVIDENCE/capture'); ui=Path('p09/P02_UI_QA_EVIDENCE')
outputs={}
for line in (ui/'PNG-SHA256.txt').read_text().splitlines():
    checksum,file=line.split(); assert h((ui/file).read_bytes())==checksum
assert len(list(ui.glob('*.png')))==23
g=j(ui/'chrome-results.json');assert len(g['checks'])==63 and all(x['pass'] for x in g['checks']) and not g['errors']
mrun=j(m/'run.json'); maya=j(m/'maya.json')['cases']; run=j(q/'run.json')
for k,v in mrun['payload_sha256'].items(): assert h((Path('p09/payload/maya')/k).read_bytes())==v
for r in mrun['processes']: assert h((m/(r['stage']+'.txt')).read_bytes())==r['public_log_sha256'] and r['returncode']==0
import subprocess
for k,v in run['unmodified_capture_scripts'].items():
    rel='p09/payload/extension/'+k
    git_bytes=subprocess.check_output(['git','show','06ea26b4fe78ebb3be846f390267589211e29e06:'+rel])
    assert v in (h(git_bytes), h(git_bytes.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')))
def rgb(png):
    assert png[:8]==bytes.fromhex('89504e470d0a1a0a')
    k=8; compressed=b''
    while k<len(png):
        n,t=struct.unpack_from('>I4s',png,k); v=png[k+8:k+8+n]; crc=struct.unpack_from('>I',png,k+n+8)[0];assert crc==zlib.crc32(t+v)&0xffffffff
        if t==b'IHDR':
            w,hh,bits,col,comp,filt,inter=struct.unpack('>IIBBBBB',v);assert (w,hh,bits,comp,filt,inter)==(4,4,8,0,0,0) and col in [2,6]; stride={6:4,2:3}[col]
        if t==b'IDAT':compressed+=v
        k+=12+n
    raw=zlib.decompress(compressed);rows=[];before=bytes(w*stride)
    for y in range(hh):
        b=y*(w*stride+1); f=raw[b];line=bytearray(raw[b+1:b+1+w*stride])
        for i in range(len(line)):
            left=line[i-stride] if i>=stride else 0;up=before[i]; ul=before[i-stride] if i>=stride else 0
            p=left+up-ul; paeth=min([left,up,ul],key=lambda a:abs(p-a))
            line[i]=(line[i]+[0,left,up,(left+up)//2,paeth][f])%256
        rows.append([list(line[i:i+stride])+([255] if stride==3 else []) for i in range(0,len(line),stride)]);before=line
    return rows
for r,mr in zip(mrun['cases'],maya):
    name=r['case']; assert name==mr['case']; side=j(q/(name+'.json')); raw=(q/(name+'.glb')).read_bytes()
    assert h((q/(name+'.json')).read_bytes())==r['handoff_manifest_sha256']
    rc=j(m/(name+'-receipt.json')); snap=j(m/mr['before_snapshot_file'])
    assert h(json.dumps(snap,sort_keys=True).encode())==mr['before_snapshot_sha256']==mr['after_old_subset_sha256'] and len(snap)==mr['old_uuid_count']
    assert h(raw)==r['source_sha256']==side['capture']['sha256']==mr['source_sha256']==rc['clean_maya_receipt']['source_asset_sha256']
    assert raw[:4]==b'glTF' and struct.unpack_from('<II',raw,4)==(2,len(raw)); n,typ=struct.unpack_from('<I4s',raw,12); assert typ==b'JSON'
    doc=json.loads(raw[20:20+n]);b=raw[28+n:];assert doc['asset']['generator']=='WebGL Ripper 1.3.2'
    def acc(i):
        a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']];fmt=struct.Struct('<'+{5126:'f',5123:'H',5125:'I',5121:'B'}[a['componentType']]*{'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']])
        return [fmt.unpack_from(b,v.get('byteOffset',0)+a.get('byteOffset',0)+k*v.get('byteStride',fmt.size)) for k in range(a['count'])]
    imgs=[];pixels=[]
    for i,im in enumerate(doc.get('images',[])):
        assert im['mimeType']=='image/png'; v=doc['bufferViews'][im['bufferView']];o=v.get('byteOffset',0);png=b[o:o+v['byteLength']]
        assert png==(q/f'{name}-image-{i}.png').read_bytes();imgs.append(h(png));pixels.append(rgb(png))
    assert imgs==r['embedded_png_sha256']
    weld=j(m/(name+'-weld.json')); assert weld['source_glb_sha256']==h(raw)
    if (m/(name+'-working.glb')).is_file(): assert h((m/(name+'-working.glb')).read_bytes())==weld['working_glb_sha256']==r['converted_files_sha256']['clean_working.glb']
    partlist=[];gpuerr=0
    for mesh in doc['meshes']:
        prim,=mesh['primitives']; attrs={attr:acc(i) for attr,i in prim['attributes'].items()}; coords=attrs['POSITION'];ids=[k[0] for k in acc(prim['indices'])]
        assert len(coords)==24 and len(set(coords))==8 and len(ids)==36
        part,=[p for p in side['gpu']['parts'] if min(p['attributes']['position'][::3])==min(x[0] for x in coords)]
        assert 'TEXCOORD_0' in attrs if name!='missing-uv' else 'TEXCOORD_0' not in attrs
        assert (len(imgs)>0)==(name!='missing-texture')
        for an,source in [('POSITION','position'),('NORMAL','normal'),('TEXCOORD_0','uv')]:
            if an not in attrs:continue
            dim=len(attrs[an][0]);og=part['attributes'][source]
            for ix,ig in zip(ids,part['indices']):
                want=og[ig*dim:(ig+1)*dim]; want=list(want)
                if an=='TEXCOORD_0':want[1]=1-want[1]
                gpuerr=max(gpuerr,*[abs(u-v) for u,v in zip(want,attrs[an][ix])])
        pbr=doc['materials'][prim['material']]['pbrMetallicRoughness']
        idx=doc['textures'][pbr['baseColorTexture']['index']]['source'] if 'baseColorTexture' in pbr else None
        if idx is not None:
            authored=part['rgba'];actual=[v for row in pixels[idx][::-1] for pix in row for v in pix];assert actual==authored
        assert part['indexBound'] and all(a['enabled'] and a['bufferMatches'] for a in part['bindings']) and part['draws']>=3
        partlist.append((attrs,ids,imgs[idx] if idx is not None else None))
    assert gpuerr<1e-6
    out={'raw_sha256':h(raw),'png_sha256':imgs,'gpu_max_error':gpuerr,'native_old_uuids':len(snap),'new_nodes':mr['new_nodes']}
    if r['expected_reason']:
        assert mr['new_nodes']==0 and not rc['clean_delivered'] and rc['rollback']['status']=='PASS' and not rc['rollback']['remaining_owned_uuids'] and mr['clean_reason']==r['expected_reason'] and rc['linked_images']==0
    else:
        later=j(m/({'cube':'two-parts','two-parts':'missing-uv'}[name]+'-scene-before.json'));assert all(later[k]==v for k,v in snap.items());new={v['name']:v for k,v in later.items() if k not in snap}
        assert len(new)==(7 if len(partlist)==1 else 15); assert Counter(v['type'] for v in new.values())==mr['new_node_types']
        coords=[p for a,_,_ in partlist for p in a['POSITION']];center=[(min(v[k] for v in coords)+max(v[k] for v in coords))*50 if k!=1 else min(v[k] for v in coords)*100 for k in range(3)]
        kpos=lambda p:tuple(round(x,3) for x in p)
        unique={};normaldot=1;poserr=uverr=0;count=0
        for a,ids,pngsha in partlist:
            for it in range(0,len(ids),3):
                face=[]
                for i in ids[it:it+3]:
                    p=tuple(100*c-t for c,t in zip(a['POSITION'][i],center));u,v=a['TEXCOORD_0'][i];face.append((p,(u,1-v),a['NORMAL'][i]))
                key=tuple(sorted(kpos(row[0]) for row in face));assert key not in unique;unique[key]=(face,pngsha)
        shaderbygroup={g['sg'].lstrip(':'):g['shader'].lstrip(':') for g in rc['clean_maya_receipt']['materials']}
        for obj in (v for v in new.values() if v['type']=='mesh'):
            v=obj['mesh'];assert len(v['points'])==8 and len(v['faces'])==12 and v['hard_edges']==12
            uv,=v['uvs'].values();assert len(uv['ids'])==len(v['normals'])==36
            edge=Counter();ugraph={};ggraph={}
            for fi,f in enumerate(v['faces']):
                assert len(f)==3
                for k in range(3):
                    a,c=f[k],f[(k+1)%3];edge[tuple(sorted([a,c]))]+=1;ggraph.setdefault(a,set()).add(c);ggraph.setdefault(c,set()).add(a)
                    a,c=uv['ids'][3*fi+k],uv['ids'][3*fi+(k+1)%3];ugraph.setdefault(a,set()).add(c);ugraph.setdefault(c,set()).add(a)
                positions=[v['points'][i] for i in f];key=tuple(sorted(kpos(p) for p in positions));face,pngsha=unique.pop(key)
                s=obj['assignments'][fi];assert new[s]['type']=='shadingEngine';mat=new[shaderbygroup[s]];assert mat['type']=='standardSurface'
                plug,=mat['inputs'];file=new[plug.split('.')[0]];assert file['sha256']==pngsha and file['colorSpace']=='sRGB'
                rot=next(i for i in range(3) if kpos(face[i][0])==kpos(positions[0]))
                for k,p in enumerate(positions):
                    op,ouv,on=face[(rot+k)%3]; poserr=max(poserr,*[abs(a-b) for a,b in zip(p,op)]);at=fi*3+k;uvid=uv['ids'][at];uverr=max(uverr,abs(ouv[0]-uv['u'][uvid]),abs(ouv[1]-uv['v'][uvid]));nn=v['normals'][at];dot=sum(a*b for a,b in zip(nn,on))/math.hypot(*nn)/math.hypot(*on);normaldot=min(normaldot,dot);count+=1
            def components(graph):
                left=set(graph);ct=0
                while left:
                    todo=[left.pop()];ct+=1
                    while todo:
                        found=graph[todo.pop()]&left;left-=found;todo.extend(found)
                return ct
            assert all(n==2 for n in edge.values()) and components(ggraph)==1 and components(ugraph)==6
        assert not unique and count==36*len(partlist) and poserr<.001 and uverr<1e-5 and normaldot>.9999
        assert abs(poserr-mr['corner_check']['position_max_error_cm'])<1e-10 and abs(normaldot-mr['corner_check']['normal_min_dot'])<1e-12
        identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]; assert new[mr['root']]['world']==identity and rc['clean_delivered'] and rc['rollback']['status']=='NOT_REQUIRED'
        assert all(x==0 for p in mr['pivots'].values() for x in p) and mr['bbox_cm'][1]==0 and abs(mr['bbox_cm'][0]+mr['bbox_cm'][3])<.001 and abs(mr['bbox_cm'][2]+mr['bbox_cm'][5])<.001
        out.update(native_corners=count,position_max_error_cm=poserr,uv_max_error=uverr,normal_min_dot=normaldot)
    outputs[name]=out
print(json.dumps(outputs,indent=2))
