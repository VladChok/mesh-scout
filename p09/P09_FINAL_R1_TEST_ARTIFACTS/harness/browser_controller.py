"""Real headed Chrome + source extension UI on owned localhost, no API mocks."""
import hashlib,json,os,re,sys,threading,time,traceback
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
ROOT=Path(__file__).resolve().parent;FINAL=ROOT.parent/'final';QA=FINAL/'private/live-qa';RUN=QA/'r1/cold-b';OUT=RUN/'browser-v2';OUT.mkdir(exist_ok=False)
sys.path.insert(0,str(FINAL/'pythondeps'))
from playwright.sync_api import sync_playwright
EXT=QA/'local/MeshScout/extension';SITE=FINAL/'site';ID='phnlbpccdjaoiekeaideeabkmfjpmlmi'
assert all(not p.is_symlink() for p in SITE.rglob('*'))
def write(name,data):
    p=OUT/name;tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,p)
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(SITE),**kw)
    def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
base='http://127.0.0.1:'+str(server.server_port)
try:
  with sync_playwright() as p:
    ctx=p.chromium.launch_persistent_context(str(QA/'chrome-profile'),executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=False,
        env=dict(os.environ,LOCALAPPDATA=str(QA/'local')),ignore_default_args=['--disable-extensions'],args=['--enable-unsafe-extension-debugging'],
        viewport={'width':1150,'height':900},accept_downloads=True,downloads_path=str(OUT/'downloads'))
    browser=ctx.browser;cdp=browser.new_browser_cdp_session()
    extensions=cdp.send('Extensions.getExtensions').get('extensions',[])
    if any(x.get('id')==ID for x in extensions):cdp.send('Extensions.uninstall',{'id':ID})
    assert cdp.send('Extensions.loadUnpacked',{'path':str(EXT)})['id']==ID
    for old in ctx.pages:
        assert old.url.startswith(('about:blank','chrome://newtab','http://127.0.0.1:','chrome-extension://'+ID)), 'Unexpected QA-profile tab; do not touch it'
    fixture=ctx.new_page();fixture.goto(base+'/cube.html')
    popup=ctx.new_page();popup.goto('chrome-extension://'+ID+'/popup.html')
    tabid=popup.evaluate('''async url=>(await chrome.tabs.query({})).find(t=>t.url===url).id''',fixture.url)
    popup.goto('chrome-extension://'+ID+'/popup.html?tab='+str(tabid));popup.wait_for_timeout(1800)
    native=popup.evaluate('''async id=>{await chrome.storage.local.remove('bridgeToken');return await chrome.runtime.sendMessage({type:'BRIDGE_AUTO_SETUP',tabId:id});}''',tabid)
    secret=popup.evaluate('''async()=> (await chrome.storage.local.get('bridgeToken')).bridgeToken''')
    pair=json.loads((QA/'local/MeshScout/config/pair.json').read_text('utf-8'))
    matched=secret==pair['token'];del secret,pair
    assert matched,'Native bootstrap does not match the isolated QA configuration'
    write('startup.json',{'time':time.time(),'version':browser.version,'extension_id':ID,'native':native,'native_token_matches_qa_only':matched,
        'headless':False,'base_url':base,'tab_id':tabid,'fixtures':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in SITE.rglob('*') if f.is_file()}})
    last=None
    while True:
      popup.wait_for_timeout(300)
      cmdpath=OUT/'command.json'
      if not cmdpath.exists():continue
      command=json.loads(cmdpath.read_text('utf-8'))
      if command['id']==last:continue
      last=command['id'];assert re.fullmatch(r'[A-Za-z0-9_-]{1,80}',last)
      try:
        action=command['action']
        if action=='engine':
            assert command['engine'] in ('ripper','basic')
            popup.locator('#advanced-settings').evaluate('(e)=>e.open=true')
            popup.locator('#gpu-engine').select_option(command['engine'])
            fixture.bring_to_front();fixture.wait_for_function('window.QADraws>3',timeout=12000)
            fixture.wait_for_timeout(700)
        elif action=='fixture':
            assert command['name'] in ('cube','two-parts','direct')
            fixture.goto(base+'/'+command['name']+'.html');fixture.wait_for_timeout(1200)
            popup.locator('#scan').click();popup.wait_for_timeout(1000)
        elif action=='send':
            popup.bring_to_front();popup.locator('#advanced-settings').evaluate('(e)=>e.open=true')
            popup.locator('#clean-maya').set_checked(command.get('clean',True))
            popup.locator('#clean-asset-name').fill(command['asset'])
            popup.locator('#send-target').select_option('maya')
            if command.get('model'):
                assert command['model'] in ('sample-scene.gltf','sample-triangle.obj','missing-image.glb')
                popup.locator('#direct-model').select_option(base+'/'+command['model'])
            else:popup.locator('#direct-model').select_option('')
            popup.locator('#direct-send').click();fixture.bring_to_front()
        elif action=='screenshots':
            fixture.screenshot(path=str(OUT/(last+'-fixture.png')))
            popup.screenshot(path=str(OUT/(last+'-popup.png')),full_page=True)
        elif action=='status':pass
        elif action=='quit':
            write('result-'+last+'.json',{'id':last,'ok':True});break
        else:raise ValueError('unsupported browser QA action')
        state=popup.evaluate('''async id=>({catalog:await chrome.runtime.sendMessage({type:'GET_STATE',tabId:id}),direct:(await chrome.storage.session.get('directStatus')).directStatus})''',tabid)
        write('result-'+last+'.json',{'id':last,'ok':True,'time':time.time(),'text':popup.locator('#direct-status').inner_text(),'state':state,
            'model_options':popup.locator('#direct-model').inner_text(),'gpu':fixture.evaluate('''()=>{const g=document.querySelector('canvas')?.getContext('webgl');const e=g?.getExtension('WEBGL_debug_renderer_info');return {draws:window.QADraws||0,hook:!!window.__meshScoutGpuInstalled,renderer:e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):null};}''')})
      except Exception:write('result-'+last+'.json',{'id':last,'ok':False,'error':traceback.format_exc()})
    ctx.close()
except Exception:write('error.json',{'error':traceback.format_exc()})
finally:server.shutdown();server.server_close()
