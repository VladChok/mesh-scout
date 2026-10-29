const {chromium}=require('playwright');
const path=require('node:path'),fs=require('node:fs');
const ROOT=path.resolve(__dirname,'..');process.chdir(ROOT);fs.mkdirSync('qa-work',{recursive:true});
(async()=>{
 const ctx=await chromium.launchPersistentContext(fs.mkdtempSync(path.resolve('qa-work/chrome-qa-')),{executablePath:process.env.MESH_SCOUT_CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:false,viewport:{width:395,height:900},ignoreDefaultArgs:['--disable-extensions'],
  args:['--enable-unsafe-extension-debugging','--no-first-run','--disable-default-apps']});
 const browser=ctx.browser();const cdp=await browser.newBrowserCDPSession();
 const {id}=await cdp.send('Extensions.loadUnpacked',{path:path.resolve(process.env.MESH_SCOUT_QA_EXTENSION||'extension')});
 fs.writeFileSync('qa-work/chrome-id.json',JSON.stringify({id}));
 console.log('Chrome extension loaded:',id,await browser.version());

 const page=await ctx.newPage();await page.setViewportSize({width:900,height:700});await page.goto('http://127.0.0.1:8765/');
 const evidence=path.resolve('qa-output');fs.mkdirSync(evidence,{recursive:true});
 fs.rmSync('qa-work/blender-ready',{force:true});
 fs.writeFileSync('qa-work/qa-pair.json',JSON.stringify({origin:'chrome-extension://'+id,token:require('node:crypto').randomBytes(32).toString('base64url')}));
 console.log('Now start Blender with tests/p06-real-blender.py; waiting up to 180 seconds.');
 for(let i=0;i<360&&!fs.existsSync('qa-work/blender-ready');i++)await page.waitForTimeout(500);
 if(!fs.existsSync('qa-work/blender-ready'))throw Error('Blender not started');
 const pair=JSON.parse(fs.readFileSync('qa-work/qa-pair.json','utf8'));
 ctx.on('request',async req=>{if(req.url().startsWith('http://127.0.0.1:17555/')){
  const h=await req.allHeaders();fs.appendFileSync('qa-work/request-diagnostic.jsonl',JSON.stringify({method:req.method(),origin:h.origin,host:h.host,token_matches:h.authorization==='Bearer '+pair.token})+'\n');
 }});
 let ui=await ctx.newPage();await ui.goto(`chrome-extension://${id}/popup.html`);
 await ui.evaluate(token=>chrome.storage.local.set({bridgeToken:token}),pair.token);
 const tabid=await ui.evaluate(async()=>{const tabs=await chrome.tabs.query({});return tabs.find(t=>t.url==='http://127.0.0.1:8765/').id;});
 await ui.goto(`chrome-extension://${id}/popup.html?tab=${tabid}`);
 const worker=ctx.serviceWorkers().find(w=>w.url().startsWith('chrome-extension://'+id));
 async function ask(type,extra={}) {return ui.evaluate(m=>chrome.runtime.sendMessage(m),{type,tabId:tabid,...extra});}
 fs.rmSync('qa-work/bridge-stopped',{force:true});fs.rmSync(path.join(evidence,'addon-lifecycle.json'),{force:true});
 const results=[];
 async function send(label,url){
  await ask('SCAN_DOM');await page.waitForTimeout(800);
  const state=await ask('GET_STATE');
  const item=[...state.result.models,...state.result.resources].find(m=>m.url===url);
  if(url&&!item)throw Error('Model not found '+url);
  await ui.evaluate(()=>chrome.storage.session.remove('directStatus'));
  await ui.locator('#direct-model').selectOption(url);
  await ui.locator('#direct-send').click();
  console.log(label,'clicked Send to Blender');
  if(label==='A-popup-close')await ui.close();
  let s;
  for(let i=0;i<150;i++){
    s=await worker.evaluate(async()=> (await chrome.storage.session.get('directStatus')).directStatus);
    if(s&&(s.error||s.receipt))break;
    await page.waitForTimeout(500);
  }
  if(!s?.error&&!s?.receipt)throw Error('No terminal receipt '+JSON.stringify(s));
  results.push({label,...s});console.log(label,JSON.stringify(s));
  fs.writeFileSync(path.join(evidence,'chrome-receipts.json'),JSON.stringify(results,null,2));
  if(ui.isClosed()){ui=await ctx.newPage();await ui.goto(`chrome-extension://${id}/popup.html?tab=${tabid}`);}
  await ui.screenshot({path:path.join(evidence,label+'-chrome.png'),fullPage:true});
 }
 let downloads=[];page.on('download',d=>downloads.push(d.suggestedFilename()));
 await ui.screenshot({path:path.join(evidence,'B-multiple-models-chrome.png'),fullPage:true});
 await ui.evaluate(()=>chrome.storage.local.remove('bridgeToken'));
 await send('A-unpaired','http://127.0.0.1:8765/sample-triangle.glb');
 await ui.evaluate(token=>chrome.storage.local.set({bridgeToken:token}),pair.token);
 await send('A-glb','http://127.0.0.1:8765/sample-triangle.glb');
 await send('B-gltf','http://127.0.0.1:8765/sample-scene.gltf');
 await send('B-obj','http://127.0.0.1:8765/sample-triangle.obj');
 await page.goto('http://127.0.0.1:8765/p06.html');await page.waitForTimeout(600);
 await send('P06-v13-gltf','http://127.0.0.1:8765/v13/textured-triangle.gltf');
 await send('P06-disguised-glb','http://127.0.0.1:8765/disguised.bin');
 await send('P06-orphan-bin','http://127.0.0.1:8765/orphan.bin');
 await send('P06-referenced-bin','http://127.0.0.1:8765/v13/mesh.bin');
 await page.goto('http://127.0.0.1:8765/');await page.waitForTimeout(600);
 await ask('START_CAPTURE');await page.waitForTimeout(1200);
 const blobs=(await ask('GET_STATE')).result.models.filter(m=>m.source==='blob'&&m.format==='GLB');
 if(blobs.length)await send('B-blob',blobs[0].url);
 else results.push({label:'B-blob',error:true,text:'Fixture blob not detected'});
 await page.goto('http://127.0.0.1:8765/gpu-cube.html');await page.waitForTimeout(600);
 await send('C-gpu','');
 await page.goto('http://127.0.0.1:8765/gpu-textured-cube.html');await page.waitForTimeout(600);
 await send('D-texture','');
 await page.goto('http://127.0.0.1:8765/gpu-textured-cube.html?webgl1');await page.waitForTimeout(600);
 await send('D-texture-webgl1','');
 await page.goto('http://127.0.0.1:8765/gpu-textured-cube.html?unknown');await page.waitForTimeout(600);await send('D-unknown','');
 await page.goto('http://127.0.0.1:8765/gpu-textured-cube.html?oversized');await page.waitForTimeout(600);await send('E-oversized-texture','');
 await page.goto('http://127.0.0.1:8765/qa-partial.html');await page.waitForTimeout(600);
 await send('B-missing-gltf','http://127.0.0.1:8765/qa-missing-image.gltf');
 await send('B-missing-obj','http://127.0.0.1:8765/qa-missing-image.obj');
 await page.goto('http://127.0.0.1:8765/gpu-textured-cube.html');await page.waitForTimeout(600);
 fs.writeFileSync(path.join(evidence,'downloads.json'),JSON.stringify(downloads));
 await page.screenshot({path:path.join(evidence,'D-fixture-chrome.png')});
 console.log('QA complete; downloads during direct sends:',downloads.length);
 const legacy=page.waitForEvent('download');await ask('CAPTURE_GPU');const download=await legacy;
 await download.saveAs(path.join(evidence,'legacy-manual.glb'));
 const auth=await ui.evaluate(async()=>{const r=await fetch('http://127.0.0.1:17555/v1/health',{method:'POST',headers:{Authorization:'Bearer wrong'}});return r.status;});
 const website=await page.evaluate(async()=>{try{await fetch('http://127.0.0.1:17555/v1/health',{method:'POST'});return 'unexpected readable response'}catch(e){return 'blocked by CORS/origin'}});
 fs.writeFileSync(path.join(evidence,'chrome-security.json'),JSON.stringify({invalid_token_status:auth,website,no_direct_downloads:JSON.parse(fs.readFileSync(path.join(evidence,'downloads.json'))).length===0},null,2));
 await new Promise(r=>setTimeout(r,30000));
 fs.copyFileSync(path.join(evidence,'blender-live-validation.json'),path.join(evidence,'blender-before-restart.json'));
 fs.writeFileSync('qa-work/qa-action','stop');
 for(let i=0;i<40&&!fs.existsSync('qa-work/bridge-stopped');i++)await page.waitForTimeout(250);
 await send('A-offline','');
 fs.writeFileSync('qa-work/qa-action','restart');
 for(let i=0;i<40&&!fs.existsSync(path.join(evidence,'addon-lifecycle.json'));i++)await page.waitForTimeout(250);
 await page.goto('http://127.0.0.1:8765/');await page.waitForTimeout(1000);
 await send('A-reconnect','http://127.0.0.1:8765/sample-triangle.glb');
 await send('A-popup-close','http://127.0.0.1:8765/sample-triangle.glb');
 await page.waitForTimeout(1500);
 await browser.close();
})().catch(e=>{console.error(e);process.exitCode=1});


