"""Optional full Chromium smoke test. Run under xvfb-run on Linux."""
import io
import json
import tempfile
import threading
import zipfile
import os
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
sys.path.insert(0,str(Path(__file__).parent.parent/'demo'))
from importlib.machinery import SourceFileLoader
servermod=SourceFileLoader('demo_server',str(Path(__file__).parent.parent/'demo'/'demo-server.py')).load_module()

base=Path(__file__).parent.parent
extension=base/'extension'
server=ThreadingHTTPServer(('127.0.0.1',8765),servermod.Handler)
thread=threading.Thread(target=server.serve_forever,daemon=True)
thread.start()
try:
    with tempfile.TemporaryDirectory() as profile, sync_playwright() as p:
        browser=p.chromium.launch_persistent_context(profile,executable_path='/usr/bin/chromium',headless=False,accept_downloads=True,
            args=[f'--disable-extensions-except={extension}',f'--load-extension={extension}', '--no-sandbox','--disable-dev-shm-usage','--no-first-run'])
        try:
            worker=browser.service_workers[0] if browser.service_workers else browser.wait_for_event('serviceworker',timeout=20000)
            extid=worker.url.split('/')[2]
            print('Loaded extension',extid)
            demo=browser.new_page()
            demo.goto('http://127.0.0.1:8765/',wait_until='domcontentloaded')
            demo.wait_for_function("document.querySelector('#result').textContent.includes('geometry')",timeout=10000)
            toolbox=browser.new_page()
            toolbox.goto(f'chrome-extension://{extid}/collector.html?tab=0&id=0')
            tabid=toolbox.evaluate("""async () => {
                const t=await chrome.tabs.query({});
                return t.find(t=>t.url?.startsWith('http://127.0.0.1:8765/')).id;
            }""")
            print('Demo tab',tabid)
            start=toolbox.evaluate("""tab => chrome.runtime.sendMessage({type:'START_CAPTURE',tabId:tab})""",tabid)
            assert start['ok'],start
            demo.wait_for_function("document.querySelector('#result').textContent.includes('geometry') && window.testBlobURL",timeout=12000)
            demo.wait_for_timeout(1200)
            state=toolbox.evaluate("""tab => chrome.runtime.sendMessage({type:'GET_STATE',tabId:tab})""",tabid)
            assert state['ok'],state
            s=state['result']
            print('Models',[(x['format'],x['filename'],x['source']) for x in s['models']]);print('Requests:',len(s['requests']))
            assert any(x['format']=='GLB' and x['source']=='network' for x in s['models'])
            assert any(x['format']=='GLTF' for x in s['models'])
            assert any(x['source']=='blob' for x in s['models']), 'Blob not recorded in real Chromium'
            assert any('geometry' in x['url'] and x['candidate'] for x in s['requests'])
            i=next(i for i,x in enumerate(s['models']) if x['format']=='GLTF')
            collector=browser.new_page()
            collector.goto(f'chrome-extension://{extid}/collector.html?tab={tabid}&id={i}')
            collector.get_by_role('button',name='Собрать ZIP').wait_for()
            with collector.expect_download(timeout=15000) as down:
                collector.get_by_role('button',name='Собрать ZIP').click()
            file=down.value.path()
            with zipfile.ZipFile(file) as z:
                names=z.namelist();print('Zip entries:',names)
                assert any(x.endswith('.gltf') for x in names)
                assert any(x.endswith('.bin') for x in names)
                scene=json.loads(z.read(next(x for x in names if x.endswith('.gltf'))))
                assert all(u['uri'] in names for u in scene['buffers'] if 'uri' in u)
            print('PASS: network, blob, bundle ZIP in Chromium')
            # snapshot popup (extension page direct); it cannot be initialized against itself as active tab.
            collector.screenshot(path=str(base/'preview-collector.png'))
        finally:browser.close()
finally:server.shutdown();server.server_close()
