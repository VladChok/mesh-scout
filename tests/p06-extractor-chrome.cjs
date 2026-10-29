const {chromium}=require('playwright');
const fs=require('node:fs'),path=require('node:path');
const ROOT=path.resolve(__dirname,'..');process.chdir(ROOT);
(async()=>{
 const ctx=await chromium.launchPersistentContext(fs.mkdtempSync(path.resolve('qa-work/chrome-extractor-')),{executablePath:process.env.MESH_SCOUT_CHROME||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:false,ignoreDefaultArgs:['--disable-extensions'],args:['--enable-unsafe-extension-debugging','--no-first-run']});
 const browser=ctx.browser();
 try{
 const cdp=await browser.newBrowserCDPSession();
 const {id}=await cdp.send('Extensions.loadUnpacked',{path:path.resolve('qa-work/extractor-test')});
 const page=await ctx.newPage();await page.goto('http://127.0.0.1:8765/p06-extractor.html');
 fs.rmSync('qa-work/blender-ready',{force:true});
 fs.writeFileSync('qa-work/qa-pair.json',JSON.stringify({origin:'chrome-extension://'+id,token:require('node:crypto').randomBytes(32).toString('base64url')}));
 console.log('Extractor loaded; start isolated Blender QA',id);
 for(let i=0;i<360&&!fs.existsSync('qa-work/blender-ready');i++)await page.waitForTimeout(500);
 if(!fs.existsSync('qa-work/blender-ready'))throw Error('Blender not ready');
 const pair=JSON.parse(fs.readFileSync('qa-work/qa-pair.json'));
 const ui=await ctx.newPage();await ui.goto(`chrome-extension://${id}/popup.html`);
 const tab=await ui.evaluate(async()=> (await chrome.tabs.query({})).find(t=>t.url?.includes('/p06-extractor.html')).id);
 await ui.evaluate(token=>chrome.storage.local.set({bridgeToken:token}),pair.token);
 await ui.goto(`chrome-extension://${id}/popup.html?tab=${tab}`);
 await page.reload();await page.waitForTimeout(1500);await ui.reload();
 const worker=ctx.serviceWorkers().find(w=>w.url().startsWith('chrome-extension://'+id));
 const receipts=[];
 for(const filename of ['textured-triangle.glb','scene.gltf','orphan.bin']){
  await ui.reload();await page.waitForTimeout(1200);
  const models=await ui.evaluate(tabId=>chrome.runtime.sendMessage({action:'getModels',tabId}),tab);
  fs.writeFileSync('qa-output/extractor-models.json',JSON.stringify(models,null,2));
  const cards=ui.locator('.model-item');
  const card=cards.filter({hasText:filename}).first();
  await worker.evaluate(()=>chrome.storage.session.remove('directStatus'));
  await card.getByRole('button',{name:'⬢ В Blender'}).click();
  let value;
  for(let i=0;i<120;i++){
   value=await worker.evaluate(async()=> (await chrome.storage.session.get('directStatus')).directStatus);
   if(value?.receipt||value?.error)break;await page.waitForTimeout(500);
  }
  if(!value?.receipt&&!value?.error)throw Error('No receipt '+filename);
  receipts.push({filename,...value});
  fs.writeFileSync('qa-output/extractor-receipts.json',JSON.stringify(receipts,null,2));
  await ui.screenshot({path:'qa-output/extractor-'+filename+'.png',fullPage:true});
  console.log(filename,value.receipt?.result||value.text);
 }
 fs.writeFileSync('qa-work/qa-action','screenshots');
 fs.rmSync('qa-output/P06-pbr-uv.png',{force:true});
 for(let i=0;i<120&&!fs.existsSync('qa-output/P06-pbr-uv.png');i++)await page.waitForTimeout(500);
 fs.writeFileSync('qa-work/qa-action','fbx');
 for(let i=0;i<80&&!fs.existsSync('qa-output/SID-FBX-GUI.json');i++)await page.waitForTimeout(500);
 fs.writeFileSync('qa-work/qa-action','save-proof');await page.waitForTimeout(3000);
 fs.writeFileSync('qa-work/qa-action','verify-remove');await page.waitForTimeout(1500);
 fs.writeFileSync('qa-work/qa-action','exit');
 console.log('Extractor and FBX GUI checks complete');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
