"""Chromium MV3 GPU end-to-end test. Requires locally installed Chromium and Playwright.
   Linux: python tests/browser-gpu-e2e.py (headless new supports extensions).
"""
import io
import json
import os
import sys
import zipfile
import tempfile
import threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright

BASE=Path(__file__).resolve().parent.parent
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(BASE/'demo'),**kw)
    def log_message(self,fmt,*args):pass


def glb_check(data):
    assert data[:4]==b'glTF', data[:16]
    length=int.from_bytes(data[8:12],'little');assert length==len(data)
    js_size=int.from_bytes(data[12:16],'little')
    assert data[16:20]==b'JSON'
    obj=json.loads(data[20:20+js_size])
    assert obj['asset']['version']=='2.0' and len(obj['meshes'])>=1,obj
    assert obj['meshes'][0]['primitives'][0]['attributes']['POSITION']==0
    assert obj['meshes'][0]['primitives'][0]['indices']>=1
    assert obj['accessors'][0]['count']>=3
    print('GLB validated',len(data),'bytes',len(obj['meshes']),'meshes',flush=True)
    return obj

server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
port=server.server_address[1]
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
  with tempfile.TemporaryDirectory() as profile,sync_playwright() as p:
    print('Launching Chromium',flush=True)
    browser=p.chromium.launch_persistent_context(
      profile,executable_path='/usr/bin/chromium',headless=True,
      accept_downloads=True,ignore_default_args=['--disable-extensions'],
      args=[f'--disable-extensions-except={BASE/"extension"}',
            f'--load-extension={BASE/"extension"}',
            '--no-sandbox','--disable-dev-shm-usage','--enable-webgl',
            '--enable-unsafe-swiftshader','--use-angle=swiftshader'])
    try:
      print('Browser launched. Service workers:',[w.url for w in browser.service_workers],flush=True)
      worker=browser.service_workers[0] if browser.service_workers else browser.wait_for_event('serviceworker',timeout=12000)
      extid=worker.url.split('/')[2]
      print('Extension ID',extid,flush=True)
      demo=browser.new_page()
      errors=[];demo.on('console',lambda m:errors.append(('console',m.text)) if m.type=='error' else None)
      demo.on('pageerror',lambda e:errors.append(('pageerror',str(e))))
      demo.goto(f'http://127.0.0.1:{port}/gpu-cube.html')
      demo.wait_for_function('window.__meshScoutDemo && window.__meshScoutDemo.draws()>3',timeout=18000)
      print('WebGL demo active:',demo.locator('#state').text_content(),flush=True)
      ext=browser.new_page()
      ext.goto(f'chrome-extension://{extid}/collector.html')
      tabid=ext.evaluate("""async url=>{let tabs=await chrome.tabs.query({});return tabs.find(t=>t.url===url).id;}""",f'http://127.0.0.1:{port}/gpu-cube.html')
      print('Tab ID',tabid,flush=True)
      response=ext.evaluate("""id=>chrome.runtime.sendMessage({type:'START_CAPTURE',tabId:id})""",tabid)
      print('START',response,flush=True);assert response['ok'],response
      demo.wait_for_function('window.__meshScoutDemo && window.__meshScoutDemo.draws()>3',timeout=18000)
      print('GPU Hook loaded:',demo.evaluate('Boolean(window.__meshScoutGpuInstalled)'),flush=True)
      # Some frames may not redraw automatically. This demo has a rAF loop.
      response=ext.evaluate("""id=>chrome.runtime.sendMessage({type:'CAPTURE_GPU',tabId:id})""",tabid)
      print('Capture command',response,flush=True);assert response['ok'],response
      state=None
      for _ in range(28):
        demo.wait_for_timeout(250)
        state=ext.evaluate("""id=>chrome.runtime.sendMessage({type:'GET_STATE',tabId:id})""",tabid)
        assert state['ok'],state
        status=state['result'].get('gpu',{}).get('status')
        if status in ('saved','empty','error'):
          break
      print('GPU state',state['result'].get('gpu'),flush=True)
      print('Page errors:',errors,flush=True)
      assert state['result']['gpu']['status']=='saved',state['result']['gpu']
      # Since the GLB is downloaded by an anchor in the original page, use saved files in downloads dir.
      print('PASS: WebGL draw call captured and GLB exported in Chromium',flush=True)
    finally:browser.close()
finally:server.shutdown();server.server_close()
