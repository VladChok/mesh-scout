"""Manual headed-like browser smoke for compact P09 UI; mocked extension APIs.
This does not test native Chrome installation / WebGL / Maya GUI.
"""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / 'payload' / 'extension'
html = (EXT/'popup.html').read_text('utf-8')
css = (EXT/'popup.css').read_text('utf-8')
html = html.replace('<link rel="stylesheet" href="popup.css">', '<style>'+css+'</style>')
for script in ('detector.js','popup.js','direct-popup.js'):
    html = html.replace(f'<script src="{script}"></script>', '')

stub = r'''
window.sent=[];
const stored={};
window.chrome={
  runtime:{id:'phnlbpccdjaoiekeaideeabkmfjpmlmi',getURL:p=>'chrome-extension://phnlbpccdjaoiekeaideeabkmfjpmlmi/'+p,
    sendMessage:async m=>{window.sent.push(m);
      if(m.type==='GET_STATE')return {ok:true,result:{tabId:1,enabled:true,engine:'ripper',pageUrl:'https://example.org/model',gpu:{status:'idle'},ripper:{status:'ready',text:'Ready'},models:[{url:'https://example.org/sample.glb',filename:'sample.glb',format:'GLB',source:'network'}],resources:[],requests:[]}};
      if(m.type==='BRIDGE_AUTO_SETUP')return {ok:true,result:{paired:true}};
      return {ok:true,result:{started:true}};
    }
  },
  tabs:{query:async()=>[{id:1,url:'https://example.org/model'}],get:async()=>({id:1,url:'https://example.org/model'}),create:async()=>{},reload:async()=>{}},
  storage:{local:{get:async k=>typeof k==='string'?{[k]:stored[k]}:stored,set:async obj=>Object.assign(stored,obj)},session:{get:async()=>({}),set:async()=>{}}},
  downloads:{download:async()=>1}
};
'''
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox','--disable-gpu'])
    page=b.new_page(viewport={'width':415,'height':770},device_scale_factor=2)
    errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
    page.set_content(html)
    page.evaluate(stub)
    for js in ['detector.js','popup.js','direct-popup.js']:
        page.add_script_tag(content=(EXT/js).read_text('utf-8'))
    page.wait_for_timeout(600)
    assert page.locator('#models-num').inner_text()=='1'
    assert page.locator('#send-target').input_value()=='maya'
    assert 'Maya' in page.locator('#direct-send').inner_text()
    page.locator('#direct-send').click()
    page.wait_for_timeout(300)
    sends=page.evaluate('window.sent.filter(x=>x.type==="DIRECT_SEND")')
    assert sends[-1]['target']=='maya',sends
    page.locator('#send-target').select_option('blender')
    page.locator('#direct-send').click()
    page.wait_for_timeout(200)
    sends=page.evaluate('window.sent.filter(x=>x.type==="DIRECT_SEND")')
    assert sends[-1]['target']=='blender',sends
    assert not errors,errors
    # screenshot with Maya selected to illustrate primary workflow
    page.locator('#send-target').select_option('maya')
    screenshot=ROOT/'docs'/'P09-UI-tested.png'
    screenshot.parent.mkdir(exist_ok=True)
    page.screenshot(path=str(screenshot),full_page=True)
    print(json.dumps({'status':'PASS','modelCount':1,'targetsTested':['maya','blender'],'pageErrors':errors,'screenshot':str(screenshot)},ensure_ascii=False))
    b.close()
