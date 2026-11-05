"""P03 source-only native cohort. Fresh isolated roots, no HTTP server/GUI.

python p03_dcc_driver.py --work NEW_DIRECTORY --blender blender.exe --mayapy mayapy.exe
"""
import argparse
import json
from pathlib import Path
import shutil
import struct
import sys
from p02_dcc_driver import PAYLOAD, TESTS, isolated_env, run_logged, sha, write_json,read_glb


def derived_fixtures(root):
    def encode(path,doc,binary):
        text=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode()
        text+=b' '*(-len(text)%4)
        raw=struct.pack('<III',0x46546c67,2,28+len(text)+len(binary))
        raw+=struct.pack('<II',len(text),0x4e4f534a)+text
        raw+=struct.pack('<II',len(binary),0x004e4942)+binary
        path.write_bytes(raw)
    doc,binary,_=read_glb(root/'two-textures.glb');binary=bytearray(binary)
    primitive=doc['meshes'][1]['primitives'][0]
    accessor=doc['accessors'][primitive['attributes']['POSITION']]
    view=doc['bufferViews'][accessor['bufferView']]
    start=view.get('byteOffset',0)+accessor.get('byteOffset',0)
    for i in range(accessor['count']):
        at=start+i*view.get('byteStride',12)
        x,y,z=struct.unpack_from('<fff',binary,at)
        struct.pack_into('<fff',binary,at,x-3,y-1,z)
    doc['meshes'][0]['primitives']+=doc['meshes'][1]['primitives'];doc['meshes']=doc['meshes'][:1]
    doc['nodes']=[{'mesh':0,'name':'OverlappingIndependentShells'}]
    doc['scenes'][doc.get('scene',0)]['nodes']=[0]
    encode(root/'ambiguous-two-png.glb',doc,binary)
    # 13,728 triangles: 572 spatially distributed cube pairs. Each pair has
    # coincident independent shells and two original PNG/material identities.
    # This is an owned ambiguity stress control, not a real-model equivalence.
    copies=572
    for primitive in doc['meshes'][0]['primitives']:
        old_position=doc['accessors'][primitive['attributes']['POSITION']]
        vertices=old_position['count']
        def read(index):
            a=doc['accessors'][index];v=doc['bufferViews'][a['bufferView']]
            width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
            kind={5126:'f',5123:'H',5125:'I'}[a['componentType']]
            fmt='<'+kind*width;step=struct.calcsize(fmt)
            at=v.get('byteOffset',0)+a.get('byteOffset',0)
            return [struct.unpack_from(fmt,binary,at+i*v.get('byteStride',step)) for i in range(a['count'])]
        def append(index,values):
            old=doc['accessors'][index]
            kind={5126:'f',5123:'H',5125:'I'}[old['componentType']]
            binary.extend(b'\0'*(-len(binary)%4));at=len(binary)
            data=struct.pack('<'+kind*sum(len(v) for v in values),*(x for v in values for x in v))
            binary.extend(data)
            view=len(doc['bufferViews']);doc['bufferViews'].append({'buffer':0,'byteOffset':at,'byteLength':len(data)})
            new={'bufferView':view,'componentType':old['componentType'],'type':old['type'],'count':len(values)}
            doc['accessors'].append(new)
            return len(doc['accessors'])-1
        for semantic,index in list(primitive['attributes'].items()):
            values=read(index);expanded=[]
            for copy in range(copies):
                expanded.extend([(v[0]*.01+(copy%26)*.03,v[1]*.01,v[2]*.01+(copy//26)*.03) if semantic=='POSITION' else v for v in values])
            primitive['attributes'][semantic]=append(index,expanded)
        index=primitive['indices'];values=read(index)
        primitive['indices']=append(index,[(v[0]+copy*vertices,) for copy in range(copies) for v in values])
    binary.extend(b'\0'*(-len(binary)%4));doc['buffers'][0]['byteLength']=len(binary)
    encode(root/'hightri-overlap-two-png.glb',doc,binary)
    doc,binary,_=read_glb(root/'cube-basic.glb')
    doc['nodes'][0].update(translation=[1,2,3],scale=[2,3,4])
    encode(root/'node-placement.glb',doc,binary)
    for semantic,label in (('NORMAL','mixed-normals'),('TEXCOORD_0','mixed-uv')):
        doc,binary,_=read_glb(root/'two-textures.glb')
        del doc['meshes'][1]['primitives'][0]['attributes'][semantic]
        encode(root/(label+'.glb'),doc,binary)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--blender',type=Path,required=True)
    p.add_argument('--mayapy',type=Path,required=True)
    p.add_argument('--gpu-handoff',type=Path)
    args=p.parse_args();work=args.work.resolve()
    assert not work.exists(), 'Fresh scratch required'
    work.mkdir(parents=True);(work/'evidence').mkdir()
    env=isolated_env(work)
    report={'status':'RUNNING','gui':'NOT_RUN','http_transport':'NOT_RUN',
            'primary_or_installed_changes':False,'processes':[],
            'payload_sha256':{f.name:sha(f) for f in PAYLOAD.glob('*.py')}}
    run_logged([shutil.which('node'),str(TESTS/'p096_fixtures.js'),str(work/'fixtures')],
               'fixtures',work,env,report)
    derived_fixtures(work/'fixtures')
    cases=[]
    names=['cube-basic','offset','node-placement','touching','two-textures','ambiguous','ambiguous-two-png','hightri-overlap-two-png','missing-uv','missing-image','missing-normals','mixed-normals','mixed-uv']
    if args.gpu_handoff:
        for source in ('cube','two-parts'):
            shutil.copyfile(args.gpu_handoff/(source+'.glb'),work/'fixtures'/('gpu-'+source+'.glb'))
            names.append('gpu-'+source)
        report['gpu_handoff_report_sha256']=sha(args.gpu_handoff/'report.json')
    for name in names:
        source=work/'fixtures'/(name+'.glb')
        for mode in ('raw','clean') if name in ('cube-basic','ambiguous','ambiguous-two-png','hightri-overlap-two-png','gpu-cube') else ('raw',):
            out=work/'converted'/(name+'-'+mode)
            command=[str(args.blender),'--background','--factory-startup','--disable-autoexec',
                '--python-exit-code','1','--python',str(PAYLOAD/'maya_convert.py'),'--',str(source),str(out),
                '--raw-preserve' if mode=='raw' else '--clean-maya']
            if name.startswith('mixed-'):
                try:run_logged(command,name+'-'+mode,work,env,report)
                except RuntimeError:
                    assert report['processes'][-1]['returncode']==1
                    assert 'RAW_MIXED_SOURCE_ATTRIBUTES_HOLD' in (work/'evidence'/(name+'-'+mode+'.txt')).read_text()
                else:raise AssertionError('Mixed authored attributes were not rejected')
                cases.append({'case':name,'mode':mode,'source_sha256':sha(source),'conversion_error':'RAW_MIXED_SOURCE_ATTRIBUTES_HOLD'})
                continue
            run_logged(command,name+'-'+mode,work,env,report)
            manifest=json.loads((out/'material_manifest.json').read_text())
            assert manifest['source_sha256']==sha(source)
            cases.append({'case':name,'mode':mode,'source_sha256':sha(source)})
    write_json(work/'cases.json',cases)
    run_logged([str(args.mayapy),'-B',str(TESTS/'p03_maya_qa.py'),str(work)],'mayapy',work,env,report)
    report.update(status='PASS',cases=cases,scene_files_created=len(list(work.rglob('*.ma'))+list(work.rglob('*.mb'))))
    assert report['scene_files_created']==0
    write_json(work/'evidence/run.json',report)
    print('P03_NATIVE_COHORT_PASS',len(cases))


if __name__=='__main__':main()
