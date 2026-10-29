const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const policy=require('../extension/source-policy.js');
test('private targets, encoded loopback, credentials and signed URLs are rejected',()=>{
 for(const target of ['http://127.1/a','http://2130706433/a','http://10.0.0.1/a','http://169.254.169.254/a','http://[::1]/a','http://metadata.google.internal/a','https://user:pass@example.com/a','https://example.com/a?X-Amz-Signature=secret'])
  assert.throws(()=>policy.validate(target,'https://example.com', [new URL(target).origin]),/SOURCE_POLICY/);
});
test('same-page assets and explicit owner CDN origins only; local fixtures cannot escape their origin',()=>{
 assert.equal(policy.validate('https://example.com/a','https://example.com/'),'https://example.com/a');
 assert.throws(()=>policy.validate('https://cdn.example.com/a','https://example.com/'),/allowlist/);
 assert.equal(policy.validate('https://cdn.example.com/a','https://example.com/',['https://cdn.example.com']),'https://cdn.example.com/a');
 assert.equal(policy.validate('http://127.0.0.1:8765/a','http://127.0.0.1:8765/'),'http://127.0.0.1:8765/a');
 assert.throws(()=>policy.validate('http://127.0.0.1:17553/a','http://127.0.0.1:8765/'),/private/);
});
test('GLB in BIN is identified by signature; truncated GLB and arbitrary triangle bytes fail',()=>{
 const glb=fs.readFileSync(path.join(__dirname,'../demo/disguised.bin'));
 assert.equal(policy.sniff(glb,'BIN'),'GLB');
 assert.throws(()=>policy.sniff(glb.subarray(0,glb.length-1),'BIN'),/length/);
 assert.throws(()=>policy.sniff(Buffer.alloc(36),'BIN'),/BIN_NEEDS_GLTF_METADATA/);
});
test('both interfaces ship the identical canonical policy/transport modules',()=>{
 for(const name of ['source-policy.js','direct-bridge.js','package-core.js','sha256.js','zip-store.js'])
  assert.deepEqual(fs.readFileSync(path.join(__dirname,'../extension',name)),fs.readFileSync(path.join(__dirname,'../extractor-extension',name)));
});
