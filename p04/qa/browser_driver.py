"""Real owned WebGL capture -> trusted extension UI -> native receiver -> FORGE.

Uses an uninstalled disposable Chrome profile and generated QA-only endpoint
constants. No staged/terminal record or successful receipt is injected.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def wait(fn,limit=180):
    end=time.monotonic()+limit
    while time.monotonic()<end:
        value=fn()
        if value:return value
        time.sleep(.15)
    raise TimeoutError('QA_CONDITION_TIMEOUT')

def main():
    p=argparse.ArgumentParser();p.add_argument('--local-config',type=Path,required=True);p.add_argument('--config-sha256',required=True)
    p.add_argument('--chrome',required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--p03-image16',action='store_true',help='Use the accepted P03.3 IMAGE16 extension/receiver source cohort in this disposable QA only')
    a=p.parse_args()
    assert sha(a.local_config)==a.config_sha256
    cfg=json.loads(a.local_config.read_bytes());repo=Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(repo/'p04'));from build_overlay import build,inventory
    from pins import verify_release
    verify_release(cfg['release'])
    for k in ['mayapy','blender']:assert sha(cfg[k])==cfg[k+'_sha256']
    assert sha(Path(cfg['mayapy']).with_name('maya.exe'))==cfg['maya_exe_sha256']
    work=Path(tempfile.mkdtemp(prefix='p04web-')).resolve();a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'private-root.txt').write_text(str(work),encoding='utf8')
    for d in ['profile','local','roaming','temp','blender','workspace','forge/jobs']:(work/d).mkdir(parents=True,exist_ok=True)
    if a.p03_image16:
        baseline=work/'p03-extension';shutil.copytree(repo/'p09/payload/extension',baseline)
        for file in baseline.rglob('*'):
            if file.is_file():file.write_bytes(file.read_bytes().replace(b'\r\n',b'\n'))
        for file in (repo/'p09/candidates/p033-image16/integration/extension').rglob('*'):
            if file.is_file():
                target=baseline/file.relative_to(repo/'p09/candidates/p033-image16/integration/extension');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,target)
        maya=work/'p03-maya';shutil.copytree(repo/'p09/payload/maya',maya)
        for directory in ['p09/candidates/p033-image16/integration/maya','p09/candidates/p033-degenerate/source']:
            for file in (repo/directory).glob('*.py'):shutil.copyfile(file,maya/file.name)
    host={k:cfg[k] for k in ['mayapy','mayapy_sha256','maya_exe_sha256','blender','blender_sha256','dependencies']}
    host.update(jobs=str(work/'forge/jobs'),mesh_scout=str(Path(cfg['release'])/'mesh-scout'))
    (work/'host.json').write_text(json.dumps(host),encoding='utf8')
    origin='chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi'
    request=dict(work=str(work),repo=str(repo),release=cfg['release'],host=str(work/'host.json'),python=sys.executable,origin=origin,p03_image16=a.p03_image16)
    req=work/'request.json';req.write_text(json.dumps(request),encoding='utf8')
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('MAYA','PYTHON','MESHSCOUT','BLENDER','MTOA','ARNOLD','OCIO','QT_'))}
    env.update(MAYA_APP_DIR=str(work/'profile'),MAYA_SKIP_USERSETUP_PY='1',MAYA_DISABLE_CIP='1',MAYA_DISABLE_CER='1',
        PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=cfg['dependencies'],LOCALAPPDATA=str(work/'local'),
        APPDATA=str(work/'roaming'),TEMP=str(work/'temp'),TMP=str(work/'temp'),BLENDER_USER_RESOURCES=str(work/'blender'),
        MESHSCOUT_BLENDER_EXE=cfg['blender'],MESHSCOUT_MAYA_IMPORT_ROOT=str(work/'originals'))
    log=(work/'mayapy.private.log').open('wb')
    child=subprocess.Popen([cfg['mayapy'],'-s','-B',str(Path(__file__).with_name('browser_service.py')),str(req),sha(req)],
        cwd=work/'workspace',env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    sources=list((repo/'p04').glob('*.py'))+list((repo/'p04/extension').glob('*.js'))+[Path(__file__),Path(__file__).with_name('browser_service.py')]
    cohort={f.relative_to(repo).as_posix():sha(f) for f in sources}
    report=dict(schema='p04-real-browser-e2e/v1',scope='REAL_GPU_CAPTURE_TRUSTED_UI_ACTUAL_NATIVE_RECEIPT_AND_FORGE',cases=[],
        primary_modified=False,receipt_or_terminal_state_injected=False,base_head='7c14de4d963421c15456a9a13552f13300c2b416',source_cohort=cohort)
    if a.p03_image16:report.update(p03_extension_before=inventory(baseline),p03_maya_before=inventory(maya),p03_source_profile='P03_3_IMAGE16_AND_789e0b')
    try:
        wait(lambda:(work/'control.private.json').is_file() or child.poll() is not None,120)
        assert child.poll() is None,'QA_NATIVE_SERVICE_FAILED'
        control=json.loads((work/'control.private.json').read_bytes())
        ext=work/'extension'
        overlay=build(ext,source_root=baseline,source_inventory=report['p03_extension_before'],source_label=report['p03_source_profile']) if a.p03_image16 else build(ext)
        before=inventory(ext)
        report.update(qa_ports={k:control[k] for k in ['receiver_port','forge_port']},producer_metadata_profile=overlay['producer_metadata_profile'],overlay_before_qa=before)
        manifest=json.loads((ext/'manifest.json').read_bytes());manifest['permissions'].remove('nativeMessaging');manifest['host_permissions']=['http://127.0.0.1/*']
        (ext/'manifest.json').write_text(json.dumps(manifest),encoding='utf8')
        endpoint='http://127.0.0.1:'+str(control['receiver_port'])+'/v1'
        direct=ext/'direct-bridge.js';text=direct.read_text('utf8')
        for port in [17553,17556]:text=text.replace('http://127.0.0.1:'+str(port)+'/v1',endpoint)
        text=text.replace('async function bootstrap(force=false){',"async function bootstrap(force=false){throw Error('QA_NATIVE_BOOTSTRAP_DISABLED');")
        direct.write_text(text,encoding='utf8',newline='\n')
        f=ext/'forge-background.js';text=f.read_text('utf8');text=text.replace('127.0.0.1:17557','127.0.0.1:'+str(control['forge_port']));f.write_text(text,encoding='utf8',newline='\n')
        qa=load('p04_viewer_qa',repo/'p09/tests/p03_viewer_chrome_qa.py')
        from playwright.sync_api import sync_playwright
        with qa.server.server() as site_server:
            threading.Thread(target=site_server.serve_forever,daemon=True).start();site_origin=f'http://127.0.0.1:{site_server.server_port}'
            bg=ext/'background.js';fence="const p04Fetch=globalThis.fetch.bind(globalThis);globalThis.__qaFetch=[];globalThis.fetch=(input,options)=>{const u=new URL(input);if(!QA_ORIGINS.includes(u.origin))throw Error('QA_NETWORK_FENCE');__qaFetch.push({origin:u.origin,path:u.pathname});return p04Fetch(input,options);};\n"
            bg.write_text('const QA_ORIGINS='+json.dumps([site_origin,endpoint.rsplit('/v1',1)[0],'http://127.0.0.1:'+str(control['forge_port'])])+';\n'+fence+bg.read_text('utf8'),encoding='utf8',newline='\n')
            report['qa_changes']={n:h for n,h in inventory(ext).items() if h!=before.get(n)}
            report['overlay_after_qa']=inventory(ext)
            assert set(report['qa_changes'])=={'manifest.json','direct-bridge.js','forge-background.js','background.js'}
            with sync_playwright() as pw:
                ctx=pw.chromium.launch_persistent_context(str(work/'chrome'),executable_path=a.chrome,headless=False,
                    ignore_default_args=['--disable-extensions'],viewport={'width':1280,'height':900},args=['--enable-unsafe-extension-debugging','--disable-background-networking','--disable-sync','--no-first-run','--disable-background-timer-throttling','--disable-backgrounding-occluded-windows'])
                try:
                    ident=ctx.browser.new_browser_cdp_session().send('Extensions.loadUnpacked',{'path':str(ext)})['id']
                    assert 'chrome-extension://'+ident==origin
                    sw=ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
                    assert sw.evaluate("typeof chrome.runtime.sendNativeMessage==='undefined'")
                    sw.evaluate('t=>chrome.storage.local.set({bridgeToken:t})',control['token'])
                    site=ctx.new_page();site.add_init_script(qa.MONITOR);site.goto(site_origin+'/two-parts.html')
                    tab=sw.evaluate('async u=>(await chrome.tabs.query({})).find(t=>t.url===u).id',site.url)
                    popup=ctx.new_page();popup.goto(origin+f'/popup.html?tab={tab}')
                    with site.expect_navigation(wait_until='load'):popup.locator('#start').click()
                    site.wait_for_function('window.ownedDraw?.().parts[0].draws>=3')
                    report['chrome_version']=ctx.browser.version;report['chrome_sha256']=sha(a.chrome)
                    for mode in ['clean','raw']:
                        popup.locator('#direct-send').click();site.bring_to_front()
                        site.wait_for_function('!!window.__p03Root?.querySelector("button[data-action=maya]")?.isConnected')
                        review=wait(lambda:next((p for p in ctx.pages if '/review.html?session=' in p.url and not p.is_closed()),None))
                        def button(label):
                            point=site.evaluate("s=>{let b=[...__p03Root.querySelectorAll('button')].find(b=>b.textContent===s);let r=b.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}}",label);site.mouse.click(**point)
                        button('None');point=site.evaluate("()=>{let r=__p03Root.querySelectorAll('.item')[1].getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}}")
                        site.mouse.click(**point);button('Отправить выбранное в Maya')
                        review.locator('#review-clean').wait_for(state='visible');wait(lambda:not review.locator('#review-clean').is_disabled())
                        assert review.locator('#forge-inspect').is_disabled()
                        if mode=='raw':review.locator('#review-raw-ack').check();review.locator('#review-raw').click()
                        else:review.locator('#review-clean').click()
                        wait(lambda:not review.locator('#forge-inspect').is_disabled(),180)
                        assert sw.evaluate("__qaFetch.filter(x=>x.path==='/v1/forge/inspect').length")==len(report['cases'])
                        review.locator('#forge-inspect').click()
                        wait(lambda:review.locator('#forge-status').inner_text().startswith(('PASS','HOLD')),950)
                        state=review.locator('#forge-status').inner_text();summary=review.locator('#forge-report').inner_text()
                        review.locator('#forge-status').scroll_into_view_if_needed()
                        assert not review.locator('#forge-details').evaluate('(e)=>e.open')
                        review.screenshot(path=str(a.out/(mode+'-forge.png')))
                        review.locator('#forge-details summary').click()
                        binding=review.locator('#forge-binding').inner_text()
                        proof_text=review.locator('#forge-proof').inner_text()
                        jid=re.search(r'Job: ([0-9a-f-]{36})',binding).group(1)
                        assert sha(work/'originals'/jid/'payload.glb') in binding
                        assert sha(work/'originals'/jid/'receipt.json') in binding
                        assert len(re.findall('[0-9a-f]{64}',proof_text))==3
                        report['cases'].append(dict(mode=mode,status=state,summary=summary,binding=binding,proof=proof_text,
                            technical_details_collapsed_by_default=True,technical_details_opened_by_actual_click=True))
                        review.close()
                    report['fetch_routes']=sw.evaluate('__qaFetch');report['status']='PASS' if all(c['status'].startswith('PASS') for c in report['cases']) else 'HOLD'
                finally:ctx.close()
            site_server.shutdown()
    finally:
        (work/'stop').touch()
        try:child.wait(timeout=30)
        finally:log.close()
        if (work/'native.json').is_file():
            report['native']=json.loads((work/'native.json').read_bytes())
        assert cohort=={f.relative_to(repo).as_posix():sha(f) for f in sources},'QA_SOURCE_COHORT_CHANGED'
        if report.get('status')=='PASS':
            assert report['native']['sentinel_preserved'] and len(report['native']['jobs'])==2
            assert all(j['forge']['status']=='PASS' and j['forge']['images']==31 for j in report['native']['jobs'])
        (a.out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print(json.dumps(dict(status=report['status'],cases=len(report['cases']))),flush=True)
    return int(report['status']!='PASS')

if __name__=='__main__':raise SystemExit(main())
