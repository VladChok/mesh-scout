"""Exercise the real viewer in a disposable Chrome. Accept a captured GLB as private input."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright


def run(viewer, model, chrome, output):
    raw = model.read_bytes()
    report = {'glb_bytes': len(raw), 'source_sha256': hashlib.sha256(raw).hexdigest()}
    with sync_playwright() as browser_api:
        browser = browser_api.chromium.launch(executable_path=chrome, headless=True,
            args=['--disable-background-networking', '--no-first-run'])
        try:
            page = browser.new_page(viewport={'width': 1220, 'height': 780})
            page.route('**/*', lambda request: request.abort())
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.set_content('<!doctype html><meta charset="utf-8"><title>Local viewer QA</title>')
            page.evaluate('''() => {
                const attach = Element.prototype.attachShadow;
                Element.prototype.attachShadow = function(options) {
                    window.testRoot = attach.call(this, options); return testRoot;
                };
                const upload = WebGL2RenderingContext.prototype.texImage2D;
                WebGL2RenderingContext.prototype.texImage2D = function(...args) {
                    const result=upload.apply(this,args);
                    if (args.at(-1) instanceof ImageBitmap) window.textureUploaded=true;
                    return result;
                };
                window[Symbol.for('webglripper.engine')] = {
                    ownCanvas() {}, registerViewer(api) { window.viewerApi = api; },
                    plural(n, s) { return n + ' ' + s.split('|')[n === 1 ? 0 : 1]; },
                    t(s, args) { return s.replace(/\\{(\\w+)\\}/g, (_, k) => args[k]); }
                };
            }''')
            page.add_script_tag(path=str(viewer))
            page.evaluate('''encoded => {
                const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
                const jsonLength = new DataView(bytes.buffer).getUint32(12, true);
                const doc = JSON.parse(new TextDecoder().decode(bytes.subarray(20, 20 + jsonLength)));
                const start = jsonLength + 28;
                const prim = doc.meshes[0].primitives[0];
                function array(i) {
                    const a = doc.accessors[i], b = doc.bufferViews[a.bufferView];
                    const cls = {5126:Float32Array, 5123:Uint16Array, 5125:Uint32Array}[a.componentType];
                    const width = {VEC2:2, VEC3:3, SCALAR:1}[a.type];
                    if (!cls || !width || b.byteStride) throw Error('QA fixture accessor layout');
                    return new cls(bytes.buffer, start + (b.byteOffset || 0) + (a.byteOffset || 0), a.count * width);
                }
                const tri = Uint32Array.from(array(prim.indices));
                const imageView = doc.bufferViews[doc.images[0].bufferView];
                const pos = start + (imageView.byteOffset || 0);
                const uv = array(prim.attributes.TEXCOORD_0).slice();
                for (let i = 1; i < uv.length; i += 2) uv[i] = 1 - uv[i];
                window.mesh = {name:'mesh_000', selected:true, triangleCount:tri.length / 3, triangles:tri,
                    positions:array(prim.attributes.POSITION), normals:array(prim.attributes.NORMAL), uvs:uv,
                    texture:new Blob([bytes.subarray(pos,pos+imageView.byteLength)], {type:'image/png'}),
                    textureWidth:2048, textureHeight:2048};
                window.openViewer = m => { window.result = null; viewerApi.open({title:'Local GPU capture', flipV:true,
                    reviewRid:'isolated-qa', format:'glb', meshes:[m]}).then(r => { window.result = r; }); };
                window.openViewer(mesh);
            }''', base64.b64encode(raw).decode('ascii'))
            page.wait_for_function("testRoot.querySelector('.stage canvas')?.width > 600")
            def draw():
                page.evaluate('() => new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)))')
                screenshot = page.screenshot(clip={'x': 35, 'y': 50, 'width': 790, 'height': 660})
                return Image.open(io.BytesIO(screenshot)).convert('RGB')

            def set_mode(mode):
                page.evaluate('value => { const s = testRoot.querySelector(".inspect select"); s.value = value; s.dispatchEvent(new Event("change")); }', mode)

            def click(query):
                page.evaluate('q => testRoot.querySelector(q).click()', query)

            def changed(a, b):
                delta = ImageChops.difference(a, b)
                channels = delta.split()
                largest = ImageChops.lighter(ImageChops.lighter(channels[0],channels[1]),channels[2])
                return sum(largest.histogram()[16:])

            report['chrome_version'] = browser.version
            report['renderer'] = page.evaluate('''() => { const gl=testRoot.querySelector('canvas').getContext('webgl2');
                const ext=gl.getExtension('WEBGL_debug_renderer_info'); return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER); }''')
            page.wait_for_function('document.fonts.status === "loaded"')
            page.wait_for_function('window.textureUploaded === true')
            before = page.evaluate('() => [mesh.positions,mesh.normals,mesh.uvs,mesh.triangles].map(a=>Array.from(a))')
            material = draw()
            click('.inspect button'); edges = draw()
            set_mode('checker'); checker = draw()
            set_mode('normals'); normals = draw()
            set_mode('uv'); layout = draw()
            assert page.evaluate("testRoot.querySelector('.inspect button').disabled && testRoot.querySelector('.tools button:last-child').disabled")
            page.mouse.click(420, 355); page.mouse.wheel(0, -140); zoom = draw()
            assert page.evaluate('mesh.selected')
            set_mode('material'); click('.inspect button'); restored = draw()
            for name, a, b in [('edges',material,edges),('checker',edges,checker),('normals',checker,normals),('uv_layout',normals,layout),('uv_zoom',layout,zoom)]:
                report[name+'_changed_pixels'] = changed(a,b)
                assert report[name+'_changed_pixels'] > 300, name
            # Hover can tint the surface; compare after clearing the hover via the list.
            page.evaluate('''() => {const row=testRoot.querySelector('.item');row.dispatchEvent(new Event('mouseenter'));row.dispatchEvent(new Event('mouseleave'));}''')
            assert changed(material,draw()) < 100, '3D camera or GL state changed'
            assert before == page.evaluate('() => [mesh.positions,mesh.normals,mesh.uvs,mesh.triangles].map(a=>Array.from(a))')
            assert page.evaluate("testRoot.querySelector('canvas').getContext('webgl2').getError()") == 0
            click('[data-action=maya]');page.wait_for_function('window.result !== null')
            assert page.evaluate('result') == {'action':'maya','selected':[0],'format':'glb','compact':False}
            page.evaluate('() => openViewer({...mesh, texture:null, uvs:null, normals:null})')
            for mode, attr in [('checker','UV'),('uv','UV'),('normals','нормалей')]:
                set_mode(mode);draw()
                assert attr in page.evaluate("testRoot.querySelector('.availability').textContent")
            click('.tools button:nth-child(2)');set_mode('uv');draw()
            assert page.evaluate("testRoot.querySelector('[data-action=maya]').disabled && testRoot.querySelector('[data-action=download]').disabled")
            click('.tools button:first-child');click('[data-action=download]');page.wait_for_function('window.result !== null')
            assert page.evaluate('result') == {'action':'download','selected':[0],'format':'glb','compact':False}
            assert not errors, errors
            report.update(triangles=len(before[3])//3, geometry_and_attributes_identical=True, maya_and_download_selection_verified=True,
                          missing_UV_and_normals_labelled=True, empty_selection_checked=True, gl_errors=0)
        finally:
            browser.close()
    output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',type=Path)
    parser.add_argument('--viewer',type=Path,default=Path(__file__).resolve().parents[1]/'payload/extension/vendor/webglripper/viewer.js')
    parser.add_argument('--chrome',default='C:/Program Files/Google/Chrome/Application/chrome.exe')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    run(args.viewer,args.model,args.chrome,args.output)
