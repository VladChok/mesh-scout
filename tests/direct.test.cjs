const test=require('node:test'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const SHA=require('../extension/sha256.js');
const GLB=require('../extension/gpu-glb.js');
test('incremental SHA256 matches native hashing across arbitrary chunk boundaries',()=>{
 for(const size of [0,1,55,56,63,64,65,1000,262145,1048576]){
  const bytes=crypto.randomBytes(size),hash=new SHA();
  for(let at=0;at<size;at+=113)hash.update(bytes.subarray(at,at+113));
  assert.equal(hash.hex(),crypto.createHash('sha256').update(bytes).digest('hex'));
 }
});
test('GPU GLB embeds PNG and links only textured primitives with UV',()=>{
 const png=require('node:fs').readFileSync(require('node:path').join(__dirname,'../demo/textures/albedo.png'));
 const mesh={positions:[0,0,0,1,0,0,0,1,0],indices:[0,1,2],uvs:[0,0,1,0,0,1],texture:png};
 const out=GLB.write([mesh,{...mesh,texture:undefined}]);
 assert.equal(out.document.images.length,1);
 assert.equal(out.document.materials[0].pbrMetallicRoughness.baseColorTexture.index,0);
 assert.equal(out.document.materials[1].pbrMetallicRoughness.baseColorTexture,undefined);
 const image=out.document.images[0];assert.equal(image.mimeType,'image/png');
 assert.equal(out.document.bufferViews[image.bufferView].byteLength,png.length);
 assert.ok(out.document.extras.meshScoutWarnings.length);
});
