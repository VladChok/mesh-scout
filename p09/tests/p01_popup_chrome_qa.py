"""Own headed Chrome profile, byte-identical unpacked source. No real DCC calls.
Mock only DirectBridge methods at the worker boundary before opening popup.
Never uses the owner's Chrome profile, installed extension or Maya.
"""
import sys, os, json, hashlib, threading, argparse, base64
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT/'payload/extension'
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);parser.add_argument('--audit',action='store_true')
args=parser.parse_args(); OUT=Path(args.out).resolve();OUT.mkdir(parents=True,exist_ok=True)
class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        body=b'<!doctype html><title>Mesh Scout owned fixture</title><h1>Owned popup QA fixture</h1>'
        self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(body)
    def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),Fixture)
threading.Thread(target=server.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{server.server_port}/'
report={'browser':'','transport':'worker-boundary fixtures; no Maya E2E claim','checks':[],'errors':[], 'screenshots':[]}
installed=Path(os.environ['LOCALAPPDATA'])/'MeshScout/extension'
protected=['popup.html','popup.css','popup.js','direct-popup.js','background.js','direct-bridge.js','manifest.json']
before_hash={name:hashlib.sha256((installed/name).read_bytes()).hexdigest() for name in protected}
def check(name, condition, detail=None):
    report['checks'].append({'name':name,'pass':bool(condition), 'detail':detail})
    if not condition and not args.audit: raise AssertionError(name+': '+str(detail))

with sync_playwright() as p:
    profile=OUT/'private-profile'
    ctx=p.chromium.launch_persistent_context(str(profile),
        executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=False,
        ignore_default_args=['--disable-extensions'],args=['--enable-unsafe-extension-debugging'],
        env={**os.environ,'LOCALAPPDATA':str(OUT/'private-local')},viewport={'width':370,'height':600})
    try:
        report['browser']=ctx.browser.version
        # Own test profile only; no installed owner extension management.
        cdp=ctx.browser.new_browser_cdp_session()
        result=cdp.send('Extensions.loadUnpacked',{'path':str(EXT)})
        ext_id=result['id'];report['extension_id']=ext_id
        sw=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
        # Deny every external connection at browser routing and worker fetch boundaries.
        ctx.route('**/*',lambda route: route.continue_() if route.request.url.startswith((URL,'chrome-extension://')) else route.abort())
        sw.evaluate('''() => {
          globalThis.qa={messages:[],blocked:[],sends:[],downloads:[],busy:false,nextReceipt:null,rejectSend:false};
          globalThis.fetch=async url=>{qa.blocked.push(String(url));throw Error('QA network fence');};
          chrome.runtime.sendNativeMessage=async()=>{throw Error('QA forbids native host');};
          const original=handleMessage;
          handleMessage=async m=>{qa.messages.push(m);
            if(m.type==='P01_QA_DOWNLOAD'){qa.downloads.push(m.options);return {downloadId:qa.downloads.length};}
            if(m.type==='DIRECT_SEND'&&qa.rejectSend)throw Error('QA: выбранная модель исчезла');
            return original(m);};
          DirectBridge.bootstrap=async()=>({paired:true,source:'owned-fixture'});
          DirectBridge.busy=()=>qa.busy;
          DirectBridge.start=async(tab,item,models,engine,target,options={})=>{
            qa.busy=true;qa.sends.push({tab,item,engine,target,options});
            await chrome.storage.session.set({directStatus:{target,cleanRequested:options.cleanMaya,text:'Отправка',error:false}});
          };
          DirectBridge.cancel=async()=>{qa.busy=false;
            await chrome.storage.session.set({directStatus:{target:qa.sends.at(-1)?.target||'maya',text:'Отменено'}});
          };
          chrome.downloads.download=async options=>{qa.downloads.push(options);return qa.downloads.length;};
        }''')
        site=ctx.new_page();site.goto(URL)
        tab_id=sw.evaluate('(url)=>new Promise(resolve=>chrome.tabs.query({},tabs=>resolve(tabs.find(t=>t.url===url).id)))',URL)
        popup=ctx.new_page();popup.on('pageerror',lambda e:report['errors'].append(str(e)))
        popup.add_init_script('''if(location.protocol==='chrome-extension:') {
          chrome.downloads.download=async options=>chrome.runtime.sendMessage({type:'P01_QA_DOWNLOAD',options,tabId:1});
          navigator.clipboard.writeText=async text=>{window.qaCopied=text;};
        }''')
        def open_popup():
            popup.goto(f'chrome-extension://{ext_id}/popup.html?tab={tab_id}')
            popup.wait_for_timeout(850)
        def shot(name, full=True):
            popup.locator('#toast:not(.show)').wait_for(state='attached')
            popup.screenshot(path=str(OUT/(name+'.png')),full_page=full)
            report['screenshots'].append(name+'.png')
        def settle(): popup.wait_for_timeout(1550)
        def state(models=None, resources=None, requests=None):
            sw.evaluate('''async ([id,url,models,resources,requests])=>{
              const state=stateCache.get(id)||blankState(id,url);
              Object.assign(state,{pageUrl:url,models,resources,requests});await storeState(state);
            }''',[tab_id,URL,models or [],resources or [],requests or []]);settle()
        def terminal(receipt):
            sw.evaluate('''async receipt=>{qa.busy=false;await chrome.storage.session.set({directStatus:{target:'maya',cleanRequested:true,
              text:DirectBridge.formatReceipt(receipt,'maya',true),receipt,error:receipt.status!=='done'}})}''',receipt);settle()
        open_popup();shot('01-empty')
        report['default_height']=popup.evaluate('document.documentElement.scrollHeight')
        check('default fits 600px',report['default_height']<=600,report['default_height'])
        check('real extension origin',popup.url.startswith('chrome-extension://'+ext_id))
        check('two default visible buttons',popup.locator('button:visible').count()==2)
        check('clean defaults unchecked',not popup.locator('#clean-maya').is_checked())
        check('no horizontal overflow',popup.evaluate('document.documentElement.scrollWidth<=370'))
        before=site.evaluate('performance.timeOrigin')
        popup.locator('#start').click();settle()
        check('Find actually reloads owned tab',site.evaluate('performance.timeOrigin')!=before)
        check('Find enables capture',popup.locator('#capture-status').inner_text()=='ON')
        item={'url':URL+'cube.glb','filename':'ArtistCube.glb','format':'GLB','source':'network','bytes':2048}
        tex={'url':URL+'albedo.png','filename':'albedo.png','format':'PNG','source':'network','bytes':512}
        req={'url':URL+'mesh.bin','filename':'mesh.bin','format':'BIN','candidate':True,'mime':'application/octet-stream','bytes':512}
        state([item],[tex],[req]);shot('02-detected-clean-off')
        check('WebGL Ripper capture selected by default',popup.locator('#direct-model').input_value()=='')
        check('WebGL Ripper explicit source label','WebGL Ripper' in popup.locator('#direct-model option').first.inner_text())
        popup.locator('#direct-model').select_option(item['url'])
        check('direct GLB still selectable explicitly',popup.locator('#direct-model').input_value()==item['url'])
        popup.locator('#clean-maya').check();popup.locator('.asset-name-options > summary').click()
        popup.locator('#clean-asset-name').fill('ArtistCube');shot('03-clean-on')
        open_popup();check('Clean preference survives popup reopen',popup.locator('#clean-maya').is_checked())
        popup.locator('#send-target').select_option('blender');settle();shot('04-blender')
        check('Clean hidden for Blender',popup.locator('#clean-options').is_hidden())
        check('Blender Send label','Blender' in popup.locator('#direct-send').inner_text())
        popup.locator('#direct-send').click();settle()
        check('Blender mock Send routing',sw.evaluate('qa.sends.at(-1).target')=='blender')
        # Cancel remains in diagnostic tools with original semantics.
        popup.locator('#advanced-settings > summary').click()
        groups=popup.locator('.tool-group > summary');groups.nth(2).click()
        popup.locator('#direct-cancel').click();settle()
        check('Cancel calls boundary',not sw.evaluate('qa.busy'))
        popup.locator('#send-target').select_option('maya');settle()
        check('Clean preference retained after Blender',popup.locator('#clean-maya').is_checked())
        # Exercise manual pairing using an invented fixture key, never real credentials.
        popup.locator('.bridge-panel details > summary').click()
        popup.locator('#pair-token').fill('short');popup.locator('#pair-save').click()
        check('short pairing key rejected',popup.locator('#direct-status').inner_text()=='Неверный код')
        popup.locator('#pair-token').fill('p01_owned_fixture_key_12345678901234567890')
        popup.locator('#allowed-origins').fill('http://invalid.test');popup.locator('#pair-save').click()
        check('non-HTTPS origin rejected','HTTPS' in popup.locator('#direct-status').inner_text())
        popup.locator('#allowed-origins').fill('https://assets.example.test');popup.locator('#pair-save').click()
        check('pairing feedback matches Maya','Blender' not in popup.locator('#direct-status').inner_text(),popup.locator('#direct-status').inner_text())
        check('fixture key stored only QA and field cleared',popup.locator('#pair-token').input_value()=='')
        popup.locator('#bridge-guide').click();popup.locator('#bridge-addon').click()
        check('addon download invoked',sw.evaluate('qa.downloads.length')==1)
        groups.nth(2).click();groups.nth(0).click();shot('05-advanced-ripper')
        popup.locator('#ripper-preview').click();popup.locator('#ripper-pick').click();settle()
        sw.evaluate('async()=>{qa.busy=false;await chrome.storage.session.set({directStatus:{target:"maya",text:"Отменено"}})}');settle()
        popup.locator('#gpu-engine').select_option('basic');settle()
        check('Basic frame button available',popup.locator('#gpu').is_visible() and popup.locator('#gpu').is_enabled())
        shot('06-basic');popup.locator('#gpu').click();popup.locator('#scan').click();settle()
        popup.locator('#gpu-engine').select_option('ripper');settle()
        groups.nth(0).click();groups.nth(1).click()
        popup.locator('#tab-resources').click();check('Textures tab',popup.locator('#items').inner_text().find('albedo.png')>=0)
        popup.locator('#tab-resources').focus();popup.keyboard.press('ArrowRight')
        check('keyboard Network tab',popup.locator('#tab-requests').get_attribute('aria-selected')=='true')
        popup.locator('#tab-requests').click();check('Network tab',popup.locator('#items').inner_text().find('mesh.bin')>=0)
        popup.locator('#candidates').uncheck();popup.locator('#query').fill('no match')
        check('Network search',popup.locator('#items').inner_text()=='Нет совпадений.')
        popup.locator('#query').fill('');popup.locator('#items .mini-button').first.click();settle()
        check('promote request',popup.locator('#models-num').inner_text()=='2')
        popup.locator('#tab-models').click()
        popup.locator('#items .mini-button').filter(has_text='URL').first.click()
        check('URL copy invokes owned clipboard stub',bool(popup.evaluate('window.qaCopied')))
        popup.locator('#items .mini-button').first.click();settle()
        check('source download invokes Chrome stub',sw.evaluate('qa.downloads.length')==2)
        popup.on('dialog',lambda dialog:dialog.accept())
        popup.locator('#download-all').click();settle()
        check('download all invokes Chrome stub',sw.evaluate('qa.downloads.length')>=4)
        popup.locator('#items .mini-button').filter(has_text='ZIP').first.click()
        with popup.expect_download() as download: popup.locator('#export').click()
        check('index JSON downloaded',download.value.suggested_filename.startswith('mesh-scout-index-'))
        shot('07-network-tools');groups.nth(1).click();popup.locator('#advanced-settings > summary').click()
        state([item],[tex],[req]);popup.locator('#direct-send').click();settle();shot('08-sending')
        check('active Send locks target',popup.locator('#send-target').is_disabled())
        # Do not click a disabled control: checked as state rather than bypassing it.
        receipt={'status':'done','clean_maya':True,'clean_status':'CLEAN_PASS','clean_delivered':True,'rollback':{'status':'NOT_REQUIRED'},'meshes':1,'linked_images':1,'result':'PARTIAL'}
        terminal(receipt);shot('09-success-fixture')
        check('terminal success unlocks target',popup.locator('#send-target').is_enabled())
        check('success fidelity caveat','fidelity PARTIAL' in popup.locator('#direct-status').inner_text())
        sw.evaluate('qa.rejectSend=true');popup.locator('#direct-send').click();settle()
        check('rejected Send not overwritten by old success','QA: выбранная модель исчезла'==popup.locator('#direct-status').inner_text())
        shot('15-rejected-send-fixture');sw.evaluate('qa.rejectSend=false')
        hold={**receipt,'status':'error','clean_status':'CLEAN_HOLD','clean_delivered':False,'clean_reason':'MATERIAL_HOLD','rollback':{'status':'PASS'},'warnings':['PRIVATE_PATH_MUST_NOT_RENDER']}
        terminal(hold);shot('10-clean-hold-fixture')
        check('HOLD safe text','не выполнен' in popup.locator('#direct-status').inner_text() and 'PRIVATE_PATH' not in popup.locator('#direct-status').inner_text())
        terminal({**hold,'clean_status':'CLEAN_ROLLBACK_HOLD','rollback':{'status':'HOLD'}});shot('11-rollback-hold-fixture')
        check('rollback HOLD manual review','ручная проверка' in popup.locator('#direct-status').inner_text())
        popup.locator('#send-target').select_option('blender');settle()
        check('Maya receipt not shown as Blender status','Clean Maya' not in popup.locator('#direct-status').inner_text())
        popup.locator('#send-target').select_option('maya');settle()
        long_item={**item,'filename':'Очень_длинное_имя_модели_с_Unicode_'*6+'.glb'}
        state([long_item],[tex],[req]);shot('12-long-filename')
        check('long filename no horizontal overflow',popup.evaluate('document.documentElement.scrollWidth<=370'))
        popup.set_viewport_size({'width':370,'height':420});shot('13-narrow-height',False)
        popup.locator('#advanced-settings > summary').click();groups.nth(2).click()
        popup.locator('#direct-cancel').scroll_into_view_if_needed()
        shot('14-narrow-cancel',False)
        check('cancel reachable at 420px',popup.locator('#direct-cancel').is_visible())
        check('expanded narrow popup has no horizontal scroll',popup.evaluate('document.documentElement.scrollWidth<=window.innerWidth'))
        popup.locator('#advanced-settings > summary').click()
        popup.locator('#direct-send').focus();popup.keyboard.press('Tab')
        report['keyboard_next']=popup.evaluate('document.activeElement.id||document.activeElement.tagName')
        check('status keyboard scroll reachable',report['keyboard_next']=='direct-status')
        popup.locator('#advanced-settings > summary').click();groups.nth(0).click()
        popup.locator('#stop').click();settle();check('Stop capture',popup.locator('#capture-status').inner_text()=='OFF')
        popup.locator('#clear').click();settle();check('Clear list',popup.locator('#models-num').inner_text()=='0')
        calls=sw.evaluate('qa.messages.map(m=>m.type)');report['commands']=sorted(set(calls))
        expected={'START_CAPTURE','DIRECT_SEND','DIRECT_CANCEL','SCAN_DOM','SET_GPU_ENGINE','RIPPER_TRIGGER','DIRECT_RIPPER_PICK','CAPTURE_GPU','PROMOTE_REQUEST','DOWNLOAD','DOWNLOAD_ALL','OPEN_PACKAGE','CLEAR','STOP_CAPTURE'}
        check('all action commands reached actual worker',expected.issubset(set(calls)),sorted(expected-set(calls)))
        report['mock_sends']=sw.evaluate('qa.sends.map(({target,engine,options})=>({target,engine,cleanMaya:options.cleanMaya===true}))')
        report['blocked_fetches']=sw.evaluate('qa.blocked')
        check('no worker fetch to DCC/native',not report['blocked_fetches'])
        check('no popup JS errors',not report['errors'],report['errors'])
        report['source_files']={f:hashlib.sha256((EXT/f).read_bytes()).hexdigest() for f in ['popup.html','popup.css','popup.js','direct-popup.js','manifest.json','background.js','direct-bridge.js']}
        report['installed_extension_unchanged']=before_hash=={name:hashlib.sha256((installed/name).read_bytes()).hexdigest() for name in protected}
        check('installed extension hashes unchanged',report['installed_extension_unchanged'])
        # Capture Chrome's actual toolbar action popup, not just the extension tab.
        # Target transport below is scoped exclusively to this disposable browser.
        site.bring_to_front()
        sw.evaluate('chrome.action.openPopup()')
        popup.wait_for_timeout(2000)
        targets=cdp.send('Target.getTargets')['targetInfos']
        action=next(t for t in targets if t['url']==f'chrome-extension://{ext_id}/popup.html')
        report['action_popup_target_type']=action['type']
        action_page=next((page for page in ctx.pages if page.url==action['url']),None)
        if action_page:
            action_page.screenshot(path=str(OUT/'16-native-action-popup.png'))
        else:
            session=cdp.send('Target.attachToTarget',{'targetId':action['targetId'],'flatten':False})['sessionId']
            replies=[];cdp.on('Target.receivedMessageFromTarget',lambda event:replies.append(event))
            cdp.send('Target.sendMessageToTarget',{'sessionId':session,'message':json.dumps({'id':901,'method':'Page.captureScreenshot','params':{'format':'png'}})})
            popup.wait_for_timeout(800)
            message=next(json.loads(e['message']) for e in replies if json.loads(e['message']).get('id')==901)
            (OUT/'16-native-action-popup.png').write_bytes(base64.b64decode(message['result']['data']))
        report['screenshots'].append('16-native-action-popup.png')
        check('native toolbar action popup captured',(OUT/'16-native-action-popup.png').stat().st_size>1000)
    finally:
        (OUT/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
        ctx.close();server.shutdown()
print(json.dumps({'checks':len(report['checks']),'failed':[c['name'] for c in report['checks'] if not c['pass']],'errors':report['errors']},ensure_ascii=False))
