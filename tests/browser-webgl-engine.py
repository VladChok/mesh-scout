"""WebGL GPU engine integration in real Chromium, independent of extension loading."""
import json
import tempfile
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
BASE=Path(__file__).resolve().parent.parent
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(BASE/'demo'),**kw)
 def log_message(self,*a):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as p:
  context=p.chromium.launch(headless=True,executable_path='/usr/bin/chromium',
    args=['--no-sandbox','--enable-webgl','--enable-unsafe-swiftshader','--use-angle=swiftshader'])
  page=context.new_page(accept_downloads=True)
  init=(BASE/'extension'/'gpu-glb.js').read_text()+'\n'+(BASE/'extension'/'gpu-hook.js').read_text()
  errors=[]
  page.on('pageerror',lambda e:errors.append(str(e)))
  html=(BASE/'demo'/'gpu-cube.html').read_text()
  from re import search,sub
  code=search(r'<script>(.*?)</script>',html,flags=__import__('re').S).group(1)
  page.set_content(sub(r'<script>.*?</script>','',html,flags=__import__('re').S))
  page.evaluate(init)
  page.evaluate(code)
  print('Status',page.locator('#state').text_content(),'gl=',page.evaluate("!!document.querySelector('canvas').getContext('webgl2')"),'hook=',page.evaluate('!!window.__meshScoutGpuInstalled'),'errors=',errors,flush=True)
  page.wait_for_function('window.__meshScoutDemo && window.__meshScoutDemo.draws()>3',timeout=6000)
  print('WebGL running',page.locator('#state').text_content(),flush=True)
  print('Hook installed',page.evaluate('window.__meshScoutGpuInstalled'),flush=True)
  print('Wrapped bufferData:',page.evaluate("WebGLRenderingContext.prototype.bufferData?.__meshScoutHook || WebGL2RenderingContext.prototype.bufferData?.__meshScoutHook"),flush=True)
  page.evaluate("window.meshScoutGPUResults=[];addEventListener('meshscout:gpu-result',e=>window.meshScoutGPUResults.push(e.detail));")
  with page.expect_download(timeout=15000) as dl:
   page.evaluate("window.dispatchEvent(new Event('meshscout:gpu-request'))")
  download=dl.value
  data=Path(download.path()).read_bytes()
  print('Download',download.suggested_filename,len(data),'bytes',flush=True)
  print('RESULT',page.evaluate('window.meshScoutGPUResults'),flush=True)
  print('PAGE ERRORS',errors,flush=True)
  assert data[:4]==b'glTF';assert len(data)>256
  jl=int.from_bytes(data[12:16],'little');doc=json.loads(data[20:20+jl])
  assert doc['meshes'] and doc['accessors'][0]['count']>=4
  print('PASS: WebGL1/2 canvas geometry → downloadable valid GLB',flush=True)
  context.close()
finally:server.shutdown();server.server_close()
