"""Real headed Chrome GPU/Preview QA. Disposable extension/profile; SW is an artifact sink ONLY.
No DCC/native messaging permission, no endpoint, no installed extension/profile access.
Reuses the authored P02 scene and independent accessor/pixel oracle without changing them.
"""
import argparse, base64, hashlib, importlib.util, json, secrets, shutil, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
oracle=module('oracle',ROOT/'p09/tests/p02_ripper_capture_qa.py')
server=module('owned',ROOT/'demo/p02-owned-server.py')
SW=r'''
const qa={chunks:[],events:[],binds:[],blocked:[]};
chrome.runtime.onMessage.addListener((m,s,reply)=>{
 if(m.type==='P03_REVIEW_BIND'){qa.binds.push({sessionId:m.sessionId,documentId:s.documentId,frameId:s.frameId});reply({ok:true});return;}
 if(m.type==='P03_REVIEW_CHUNK'){qa.chunks.push(m);reply({ok:true});return;}
 if(m.type==='P03_REVIEW_EVENT'){qa.events.push(m);reply({ok:true});return;}
});
globalThis.fetch=()=>{qa.blocked.push('fetch');throw Error('No network in artifact-only SW');};
'''
MONITOR=r'''
const attach=Element.prototype.attachShadow;
Element.prototype.attachShadow=function(opts){const root=attach.call(this,opts);if(opts.mode==='closed')window.__p03Root=root;return root;};
window.p03Wire=[];window.p03States=[];
for(const name of ['meshscout:ripper-review','meshscout:review-data','meshscout:review-error'])window.addEventListener(name,e=>{
 p03Wire.push({name,...e.detail,data:e.detail?.data?`bytes:${e.detail.data.length}`:undefined});
});
document.addEventListener('webglripper:ext',e=>{const d=JSON.parse(e.detail);if(d.type==='state')p03States.push({state:d.state,text:d.text});});
'''
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(out,chrome,headless=False):
 out.mkdir(parents=True,exist_ok=False);scratch=out/'private-disposable';scratch.mkdir()
 report={'scope':'SOURCE ISOLATED QA; real Chrome/GPU/viewer; mock SW artifact sink; NO DCC receipt','cases':{},'source_sha256':{}}
 with server.server() as http:
  threading.Thread(target=http.serve_forever,daemon=True).start();origin=f'http://127.0.0.1:{http.server_port}'
  ext=scratch/'extension';ext.mkdir()
  names=['vendor/webglripper/webglripper.js','vendor/webglripper/viewer.js','ripper-bridge.js','p03-review-content.js']
  for name in names:
   dest=ext/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/'p09/payload/extension'/name,dest);report['source_sha256'][name]=sha(dest)
  manifest={'manifest_version':3,'name':'P03 Artifact Sink QA','version':'0.0.1','permissions':['tabs'],
    'host_permissions':[origin+'/*'],'background':{'service_worker':'qa-sw.js'},
    'content_scripts':[{'matches':[origin+'/*'],'js':names[:2],'run_at':'document_start','world':'MAIN'},
      {'matches':[origin+'/*'],'js':names[2:],'run_at':'document_start','world':'ISOLATED'}]}
  (ext/'manifest.json').write_text(json.dumps(manifest),encoding='utf8');(ext/'qa-sw.js').write_text(SW,encoding='utf8')
  with sync_playwright() as pw:
   ctx=pw.chromium.launch_persistent_context(str(scratch/'profile'),executable_path=chrome,headless=headless,
    ignore_default_args=['--disable-extensions'],accept_downloads=True,viewport={'width':1280,'height':850},
    args=['--enable-unsafe-extension-debugging','--disable-background-networking','--disable-sync','--no-first-run','--disable-background-timer-throttling','--disable-backgrounding-occluded-windows'])
   try:
    ident=ctx.browser.new_browser_cdp_session().send('Extensions.loadUnpacked',{'path':str(ext)})['id']
    sw=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
    assert sw.evaluate("typeof chrome.runtime.sendNativeMessage==='undefined'")
    report['chrome_version']=ctx.browser.version;site=ctx.new_page();site.add_init_script(MONITOR)
    downloads=[];site.on('download',lambda download:downloads.append(download))
    def button(text):
     pt=site.evaluate("text=>{const b=[...__p03Root.querySelectorAll('button')].find(b=>b.textContent===text);if(!b)throw Error('missing '+text);const r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2,disabled:b.disabled};}",text)
     site.mouse.click(pt['x'],pt['y']);return pt
    def start(scene):
     site.goto(origin+f'/{scene}.html');site.bring_to_front();oracle.wait_for(lambda:site.evaluate('window.ownedDraw?.().parts[0].draws>=3'),site)
     baseline=site.evaluate('ownedDraw()');tab=sw.evaluate('async u=>(await chrome.tabs.query({})).find(t=>t.url===u).id',site.url)
     sid,rid=secrets.token_hex(16),secrets.token_hex(16)
     import uuid
     sid,rid=str(uuid.UUID(sid)),str(uuid.UUID(rid))
     sw.evaluate('qa.chunks=[];qa.events=[];qa.binds=[]')
     assert sw.evaluate('async p=>chrome.tabs.sendMessage(p.tab,{type:"P03_REVIEW_CAPTURE",sessionId:p.sid,wireRid:p.rid},{frameId:0})',{'tab':tab,'sid':sid,'rid':rid})['ok']
     oracle.wait_for(lambda:site.evaluate('!!window.__p03Root?.querySelector("button[data-action=maya]")'),site)
     assert not sw.evaluate('qa.chunks.length');assert not downloads
     # Inspect the capture in 3D and UV space, then export the selected meshes through the normal UI.
     site.evaluate("""() => {const root=__p03Root; const select=root.querySelector('.inspect select');
         root.querySelector('.inspect button').click();
         for(const mode of ['checker','normals','uv']) {select.value=mode;select.dispatchEvent(new Event('change'));}}""")
     return baseline,tab,sid,rid
    def cancel(tab,sid):sw.evaluate('async p=>chrome.tabs.sendMessage(p.tab,{type:"MESH_P03_REVIEW_CANCEL",sessionId:p.sid},{frameId:0})',{'tab':tab,'sid':sid})
    for scene,select in [('cube',None),('two-parts',1)]:
     baseline,tab,sid,rid=start(scene)
     if select is not None:
      button('None');site.evaluate('()=>{const b=__p03Root.querySelectorAll(".item")[1];const r=b.getBoundingClientRect();window.__rowPt={x:r.x+r.width/2,y:r.y+r.height/2}}')
      point=site.evaluate('__rowPt');site.mouse.click(**point)
     site.screenshot(path=str(out/f'{scene}-preview.png'))
     if select is None:
      site.evaluate('__p03Root.querySelector("button[data-action=maya]").focus()');site.keyboard.press('Enter')
     else:assert not button('Отправить выбранное в Maya')['disabled']
     oracle.wait_for(lambda:sw.evaluate('qa.chunks.at(-1)?.last'),site)
     chunks=sw.evaluate('qa.chunks');assert [c['index'] for c in chunks]==list(range(len(chunks)))
     assert all(len(base64.b64decode(c['data']))<=256*1024 for c in chunks)
     raw=b''.join(base64.b64decode(c['data']) for c in chunks);(out/f'{scene}.glb').write_bytes(raw)
     if select is not None:baseline['parts']=[baseline['parts'][select]]
     examined=oracle.check_capture(out,scene+'-selected',raw,site,baseline,True);examined['glb']=scene+'.glb'
     assert chunks[0]['selection']['selected_count']==len(examined['meshes'])==1
     assert chunks[0]['selection']['selected_indices']==([0] if select is None else [select])
     assert all('sessionId' not in e for e in site.evaluate('p03Wire'))
     assert sw.evaluate('async p=>chrome.tabs.sendMessage(p.tab,{type:"P03_REVIEW_PROBE",sessionId:p.sid},{frameId:0})',{'tab':tab,'sid':sid})=={'ok':True,'sessionId':sid}
     report['cases'][scene]={'status':'PASS','selection':chunks[0]['selection'],'capture':examined,'chunks':len(chunks),'downloads':len(downloads),'document_bound':bool(sw.evaluate('qa.binds[0].documentId'))}
     cancel(tab,sid)
    baseline,tab,sid,rid=start('cube');button('None')
    assert button('Отправить выбранное в Maya')['disabled'];assert button('Скачать GLB')['disabled'];assert not sw.evaluate('qa.chunks.length')
    button('Invert');assert not site.evaluate('__p03Root.querySelector("button[data-action=maya]").disabled')
    site.evaluate('__p03Root.querySelector("button[data-action=cancel]").focus()');site.keyboard.press('Enter');oracle.wait_for(lambda:sw.evaluate('qa.events.length'),site)
    assert sw.evaluate('qa.events[0].code')=='REVIEW_CANCELLED';assert not sw.evaluate('qa.chunks.length')
    report['cases']['empty-and-cancel']={'status':'PASS','empty_disables_both':True,'invert_restores_selection':True,'chunks':0};cancel(tab,sid)
    baseline,tab,sid,rid=start('cube');button('Скачать GLB');oracle.wait_for(lambda:len(downloads),site)
    downloads[0].save_as(out/'download-only.glb');assert not sw.evaluate('qa.chunks.length')
    assert sw.evaluate('qa.events[0].code')=='REVIEW_DOWNLOAD_ONLY'
    report['cases']['download-only']={'status':'PASS','downloads':1,'chunks':0,'sha256':sha(out/'download-only.glb')};cancel(tab,sid)
    report['no_fetch_requests']=not sw.evaluate('qa.blocked.length');assert report['no_fetch_requests']
    report['gpu']=site.evaluate("()=>{const g=document.querySelector('canvas').getContext('webgl');const e=g.getExtension('WEBGL_debug_renderer_info');return {vendor:g.getParameter(e.UNMASKED_VENDOR_WEBGL),renderer:g.getParameter(e.UNMASKED_RENDERER_WEBGL)}}")
   finally:ctx.close()
  http.shutdown()
 (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps({'status':'PASS','report':str(out/'report.json'),'cases':list(report['cases'])}),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--chrome',required=True);p.add_argument('--headless',action='store_true');a=p.parse_args();main(a.out,a.chrome,a.headless)
