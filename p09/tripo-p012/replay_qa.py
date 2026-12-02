"""Exercise both render-pass orders in Chromium with caller-owned real mesh buffers."""
import argparse
import base64
import json
from pathlib import Path
import sys
from uuid import uuid4

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'tripo-p011'))
from compare import compare, glb_document, read_profile


URL = 'http://mesh-scout.test/p012-owned-replay'
PREVIEW = "window.__WEBGLRIPPER_TEST__={onPreview:data=>({selected:data.meshes.map((_,i)=>i),action:'maya',format:'glb',compact:false})};"
DRAW = r'''parts => {
 const gl = document.querySelector('canvas').getContext('webgl2');
 if (!gl) throw Error('WebGL2 unavailable');
 function shader(type, code) {
   const s = gl.createShader(type); gl.shaderSource(s,code); gl.compileShader(s);
   if (!gl.getShaderParameter(s,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(s));
   return s;
 }
 function program(input, attribute, pixel) {
   const p=gl.createProgram();
   gl.attachShader(p,shader(gl.VERTEX_SHADER,'#version 300 es\nin vec3 position; uniform mat4 modelMatrix;'+input+'\nvoid main(){ '+attribute+'; gl_Position=modelMatrix*vec4(position,1.); }'));
   gl.attachShader(p,shader(gl.FRAGMENT_SHADER,'#version 300 es\nprecision highp float; out vec4 result;'+pixel));
   gl.linkProgram(p); if(!gl.getProgramParameter(p,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(p));
   return p;
 }
 const aux=program('in vec3 normal; out vec3 n;','n=normal','in vec3 n; void main(){result=vec4(n*.5+.5,1.);}');
 const color=program('in vec2 uv; out vec2 v;','v=uv','in vec2 v; uniform sampler2D baseColorTexture; void main(){result=texture(baseColorTexture,v);}');
 const m=new Float32Array([1.5,0,0,0, 0,1.5,0,0, 0,0,1.5,0, 0,-.75,0,1]);
 const buffer=(target,data)=>{const b=gl.createBuffer();gl.bindBuffer(target,b);gl.bufferData(target,data,gl.STATIC_DRAW);return b;};
 const rows=parts.map((part,i)=>{
  const a=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,a);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([70+i*20,150,190,255]));
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);
  const attrs=Object.fromEntries(['position','uv','normal'].map(name=>[name,buffer(gl.ARRAY_BUFFER,Float32Array.from(part[name].flat()))]));
  return {texture:a,attrs,e:buffer(gl.ELEMENT_ARRAY_BUFFER,Uint16Array.from(part.triangles.flat())),count:part.triangles.length*3};
 });
 function draw(p,row,names){
  gl.useProgram(p);
  gl.uniformMatrix4fv(gl.getUniformLocation(p,'modelMatrix'),false,m);
  for(const name of names){const loc=gl.getAttribLocation(p,name);gl.bindBuffer(gl.ARRAY_BUFFER,row.attrs[name]);gl.vertexAttribPointer(loc,name==='uv'?2:3,gl.FLOAT,false,0,0);gl.enableVertexAttribArray(loc);}
  if(p===color)gl.bindTexture(gl.TEXTURE_2D,row.texture);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,row.e);gl.drawElements(gl.TRIANGLES,row.count,gl.UNSIGNED_SHORT,0);
 }
 function frame(){
  gl.enable(gl.DEPTH_TEST);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  for(let i=0;i<rows.length;i++){
   if(i%2===0) draw(aux,rows[i],['position','normal']);
   draw(color,rows[i],['position','uv']);
   if(i%2!==0) draw(aux,rows[i],['position','normal']);
  }
  requestAnimationFrame(frame);
 }
 frame();
}'''
REQUEST = r'''rid => new Promise((done, reject) => {
 const chunks=[];
 const timer=setTimeout(()=>reject(Error('capture timed out')),20000);
 window.addEventListener('meshscout:review-error',e=>{clearTimeout(timer);reject(Error(e.detail.code));},{once:true});
 window.addEventListener('meshscout:review-data',e=>{
   if(e.detail.rid!==rid)return; chunks.push(e.detail.data);
   if(e.detail.last){clearTimeout(timer);done(chunks);}
   else setTimeout(()=>window.dispatchEvent(new CustomEvent('meshscout:review-read',{detail:{rid}})),0);
 });
 document.dispatchEvent(new CustomEvent('webglripper:page',{detail:JSON.stringify({type:'review',reviewRid:rid,
 settings:{skip_overlays:false,skip_duplicates:true,weld_vertices:false,compute_normals:true,
 do_model_view_matrix:true,bake_poses:false,unflip_textures:false,should_download_zip:false}})}));
})'''


def capture(browser, engine, rows, path):
    page = browser.new_page(viewport={'width': 900, 'height': 800})
    page.route('**/*', lambda route: route.fulfill(content_type='text/html',
               body='<canvas width=880 height=780></canvas>') if route.request.url == URL else route.abort())
    try:
        page.on('console', lambda message: print('replay console', message.text, flush=True) if message.type in ('error','warning') else None)
        page.on('pageerror', lambda error: print('replay page error', error, flush=True))
        page.add_init_script(PREVIEW + '\n' + engine.read_text(encoding='utf-8'))
        page.goto(URL)
        page.evaluate(DRAW, rows)
        page.wait_for_function("Boolean(window.__WEBGLRIPPER_TEST__?.internals)")
        chunks = page.evaluate(REQUEST, str(uuid4()))
        path.write_bytes(b''.join(base64.b64decode(chunk, validate=True) for chunk in chunks))
    finally:
        page.close()
    doc, _ = glb_document(path.read_bytes())
    return doc['scenes'][0].get('extras', {}).get('meshScoutNormals')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ('reference', 'baseline', 'engine', 'out'):
        ap.add_argument('--'+arg, type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir()
    raw = args.reference.read_bytes()
    rows = [{'position': p['positions'], 'normal': p['normals'], 'uv': p['uvs'], 'triangles':p['triangles']}
            for p in read_profile(raw, *glb_document(raw))]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--enable-unsafe-swiftshader','--use-angle=swiftshader'])
        for label, engine in [('baseline', args.baseline), ('candidate', args.engine)]:
            path = args.out / (label+'.glb')
            provenance = capture(browser, engine, rows, path)
            result = compare(args.reference, path)
            result['normal_provenance'] = provenance
            (args.out / (label+'.json')).write_text(json.dumps(result, indent=2), encoding='utf-8')
            aligned = result['comparison']['axis_aligned']
            expected = sum(len(row['triangles']) for row in rows)
            assert aligned['matched_wound_triangles'] == expected, aligned
            print(label, aligned['matched_wound_triangles'], aligned['p95_normal_delta_degrees'], provenance)
            if label == 'candidate':
                assert all(p == {'source':'captured','reason':'matching-pass'} for p in provenance), provenance
                assert aligned['max_normal_delta_degrees'] < .02, aligned


if __name__ == '__main__':
    main()
