'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('fs'),path=require('path'),vm=require('vm'),crypto=require('crypto');
const root=path.resolve(__dirname,'../payload/extension');
const manifest=JSON.parse(fs.readFileSync(path.join(root,'manifest.json'),'utf8'));
test('stable extension id derived from public manifest key',()=>{
 const pub=Buffer.from(manifest.key,'base64');
 const id=crypto.createHash('sha256').update(pub).digest('hex').slice(0,32).replace(/[0-9a-f]/g,c=>String.fromCharCode(97+parseInt(c,16)));
 assert.equal(id,'phnlbpccdjaoiekeaideeabkmfjpmlmi');
 assert.ok(manifest.permissions.includes('nativeMessaging'));
 assert.equal(manifest.version,'0.9.0');
});
test('Native Messaging bootstrap stores secret only in Chrome extension storage',async()=>{
 const saved={};let sent=0;
 const chrome={storage:{local:{get:async key=>({[key]:saved[key]}),set:async obj=>Object.assign(saved,obj)},session:{set:async()=>{}}},runtime:{sendNativeMessage:async(name,payload)=>{
   assert.equal(name,'com.meshscout.bridge');assert.equal(payload.cmd,'bootstrap');sent++;
   return {ok:true,token:'A'.repeat(43)};
 }}};
 const sandbox={chrome,console,Blob,URL,AbortSignal,TextEncoder,TextDecoder,crypto:crypto.webcrypto,setTimeout,clearTimeout};
 vm.createContext(sandbox);vm.runInContext(fs.readFileSync(path.join(root,'direct-bridge.js'),'utf8')+'\nthis.bridge=DirectBridge;',sandbox);
 assert.equal((await sandbox.bridge.bootstrap()).paired,true);assert.equal(saved.bridgeToken,'A'.repeat(43));
 assert.equal((await sandbox.bridge.bootstrap()).source,'saved');assert.equal(sent,1);
 assert.equal((await sandbox.bridge.bootstrap(true)).source,'native');assert.equal(sent,2);
});
test('no native host executable is supplied to webpages',()=>{
 const background=fs.readFileSync(path.join(root,'background.js'),'utf8');
 const popup=fs.readFileSync(path.join(root,'direct-popup.js'),'utf8');
 assert.match(background,/case 'BRIDGE_AUTO_SETUP'/);
 assert.match(popup,/BRIDGE_AUTO_SETUP/);
 assert.doesNotMatch(background,/case 'WRITE_PAIR_TOKEN'/);
});
