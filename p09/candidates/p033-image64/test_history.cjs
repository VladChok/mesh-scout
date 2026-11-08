'use strict';
// Manifest selection seam only. Signed-record/witness verifiers are byte-unchanged.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const test=require('node:test'),assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const root=__dirname,raw=fs.readFileSync(path.join(root,'baseline/recovery-machine-cohort.json'),'utf8');
const sha=x=>createHash('sha256').update(x).digest('hex'),pin=sha(raw);
function helper(name,fn){
 const text=fs.readFileSync(path.join(root,'extension',name),'utf8');
 const declaration=text.split('\n').filter(s=>/const (previousInstalledSHA|historicalActiveSHA|historicalActiveText|historicalRetirementSHA|historicalRetirementText)=/.test(s)).join('\n');
 const re=new RegExp('async function '+fn+'\\([^]*?\\n  ?}');
 const source=text.match(re)?.[0];assert.ok(source);
 const c={sha:async s=>sha(s),hashBytes:async s=>sha(s),TextEncoder,fail:x=>{throw Error(x)}};
 vm.runInNewContext(declaration+'\n'+source+'\nthis.fn='+fn,c);
 return c.fn;
}
for(const [name,fn] of [['recovery-machine.js','historicalActiveManifest'],['review-retirement.js','retainedManifest']]){
 test(name+' retains exact completed current generation and original receiver pins',async()=>{
  const f=helper(name,fn),result=await f({state:'active',candidateSHA:pin},{sha:'0'.repeat(64)});
  assert.equal(result.sha,pin);
  assert.equal(JSON.stringify(result.receiverPins),JSON.stringify(JSON.parse(raw).receiverFiles));
 });
 test(name+' pending/unknown current generations are not retained',async()=>{
  const f=helper(name,fn);
  for(const state of ['prepared','pending','requesting','held_after_active_drift']){
   await assert.rejects(()=>f({state,candidateSHA:pin},{sha:'0'.repeat(64)}));
  }
  await assert.rejects(()=>f({state:'active',candidateSHA:'e'.repeat(64)},{sha:'0'.repeat(64)}));
 });
}
