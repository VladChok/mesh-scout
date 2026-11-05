import sys,os,json,base64,threading,argparse
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
ROOT=Path(__file__).resolve().parents[1]
from playwright.sync_api import sync_playwright
parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
OUT=Path(args.out).resolve();OUT.mkdir(parents=True,exist_ok=True)
EXT=ROOT/'payload/extension'
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body=(ROOT.parent/'demo/sample-triangle.glb').read_bytes() if self.path=='/sample-triangle.glb' else b'<title>Owned popup QA</title><a href="sample-triangle.glb">Owned triangle</a><script>fetch("sample-triangle.glb")</script>'
        self.send_response(200);self.end_headers();self.wfile.write(body)
    def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as p:
    ctx=p.chromium.launch_persistent_context(str(OUT/'profile'),executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=False,ignore_default_args=['--disable-extensions'],args=['--enable-unsafe-extension-debugging'],env={**os.environ,'LOCALAPPDATA':str(OUT/'local')})
    cdp=ctx.browser.new_browser_cdp_session();extid=cdp.send('Extensions.loadUnpacked',{'path':str(EXT)})['id']
    sw=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
    sw.evaluate('''()=>{globalThis.fetch=async()=>{throw Error('QA fence');};
      chrome.runtime.sendNativeMessage=async()=>{throw Error('QA fence');};
      DirectBridge.bootstrap=async()=>({paired:true,source:'owned-fixture'});
      DirectBridge.start=async()=>{};
    }''')
    page=ctx.new_page();page.goto(f'http://127.0.0.1:{server.server_port}/');page.bring_to_front()
    sw.evaluate('chrome.action.openPopup()');page.wait_for_timeout(2000)
    target=next(t for t in cdp.send('Target.getTargets')['targetInfos'] if t['url']==f'chrome-extension://{extid}/popup.html')
    session=cdp.send('Target.attachToTarget',{'targetId':target['targetId'],'flatten':False})['sessionId']
    replies=[];cdp.on('Target.receivedMessageFromTarget',lambda e:replies.append(json.loads(e['message'])))
    def command(method,params={}):
        ident=len(replies)+101
        cdp.send('Target.sendMessageToTarget',{'sessionId':session,'message':json.dumps({'id':ident,'method':method,'params':params})})
        for _ in range(20):
            page.wait_for_timeout(100)
            found=next((r for r in replies if r.get('id')==ident),None)
            if found:
                if 'error' in found: raise RuntimeError(found)
                return found['result']
        raise TimeoutError(method)
    state=command('Runtime.evaluate',{'expression':"JSON.stringify([...document.querySelectorAll('select')].map(s=>({id:s.id,value:s.value,text:s.selectedOptions[0]?.textContent,options:[...s.options].map(o=>o.textContent),color:getComputedStyle(s).color,rect:s.getBoundingClientRect().toJSON()})))",'returnByValue':True})
    values=json.loads(state['result']['value'])
    assert values[0]['id']=='direct-model' and values[0]['value']=='',values
    assert values[0]['text']=='Текущая WebGL-сцена · WebGL Ripper',values
    assert 'sample-triangle.glb · GLB' in values[0]['options'],values
    assert values[1]['value']=='maya',values
    (OUT/'dom.json').write_text(json.dumps(state,indent=2),'utf-8')
    for surface in [True,False]:
        result=command('Page.captureScreenshot',{'format':'png','fromSurface':surface})
        (OUT/f'popup-surface-{surface}.png').write_bytes(base64.b64decode(result['data']))
    before=page.evaluate('performance.timeOrigin')
    command('Runtime.evaluate',{'expression':"document.getElementById('start').click()"});page.wait_for_timeout(1600)
    assert page.evaluate('performance.timeOrigin')!=before
    command('Runtime.evaluate',{'expression':"document.getElementById('advanced-settings').open=true;document.querySelectorAll('.tool-group')[1].open=true;document.getElementById('tab-requests').click();document.getElementById('items').scrollIntoView()"})
    page.wait_for_timeout(2800)
    network=command('Runtime.evaluate',{'expression':"JSON.stringify({requests:document.getElementById('items').textContent,selected:document.getElementById('tab-requests').getAttribute('aria-selected'),on:document.getElementById('capture-status').textContent})",'returnByValue':True})
    network=json.loads(network['result']['value']);assert 'sample-triangle.glb' in network['requests'] and network['selected']=='true',network
    (OUT/'network.json').write_text(json.dumps({'actual_HTML_discovery':True,'actual_Find_reload':True,'actual_Network_request_seen':True,'native_selected_model':values[0]['text'],'native_selected_target':values[1]['value'],'capture_enabled':network['on']},indent=2)+'\n','utf-8')
    result=command('Page.captureScreenshot',{'format':'png','fromSurface':True})
    (OUT/'native-network.png').write_bytes(base64.b64decode(result['data']))
    ctx.close()
server.shutdown()
print((OUT/'dom.json').read_text('utf-8'))
