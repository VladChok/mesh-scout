const test=require('node:test');const assert=require('node:assert/strict');
const {inspectRequest,detect}=require('../extension/detector.js');
test('extensionless opaque 3D responses marked candidate without auto-claiming model',()=>{
 const req=inspectRequest({url:'https://cdn.test/api/assets/geometry?id=2',headers:{'content-type':'application/octet-stream'},type:'xmlhttprequest',statusCode:200});
 assert.equal(req.candidate,true);assert.equal(req.role,'');
 assert.equal(detect({url:req.url,headers:{'content-type':'application/octet-stream'}}),null);
});
test('website CSS and JS noise not labeled 3d',()=>{
 const req=inspectRequest({url:'https://page.test/static/app.js',headers:{'content-type':'application/javascript'},statusCode:200});
 assert.equal(req.candidate,false);
});
test('MIME wins when remote endpoint mislabeled with .bin',()=>{
 const d=detect({url:'https://page.test/file.bin',headers:{'content-type':'model/gltf-binary'}});
 assert.equal(d.role,'model');assert.equal(d.format,'GLB');assert.equal(d.filename,'file.glb');
});
