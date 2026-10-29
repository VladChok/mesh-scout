const test = require('node:test');
const assert = require('node:assert/strict');
const { detect, safeFilename, legalHttpUrl, sourceUrlWithoutTokens, urlName } = require('../extension/detector.js');

const fixture = (url, headers = {}) => detect({url, headers});
test('GLB and GLTF file extensions detected', () => {
  assert.equal(fixture('https://cdn.example/thing.glb').format, 'GLB');
  assert.equal(fixture('https://cdn.example/scene.gltf?token=temporary').format, 'GLTF');
  assert.equal(fixture('https://a.test/download?filename=body.fbx').filename, 'body.fbx');
});
test('model MIME detected without filename extension', () => {
  const file = fixture('https://cdn.example/api/asset/47', {'content-type':'model/gltf-binary'});
  assert.equal(file.format, 'GLB');
  assert.equal(file.filename, '47.glb');
  assert.equal(file.role, 'model');
});
test('Content-Disposition name is preferred', () => {
  const file = fixture('https://example.test/binary', {'content-disposition': 'attachment; filename="head.usdz"'});
  assert.equal(file.filename, 'head.usdz');
  const unicode = fixture('https://example.test/file', {'content-disposition': "attachment; filename*=UTF-8''n%C3%A1p.glb"});
  assert.equal(unicode.filename, 'náp.glb');
});
test('mime type case and content length work with Chrome header arrays', () => {
  const file = fixture('https://example.test/generic', [
    {name:'CONTENT-TYPE',value:'MODEL/GLTF+JSON; charset=utf-8'},
    {name:'Content-Length',value:'2048'}
  ]);
  assert.equal(file.bytes, 2048);
  assert.equal(file.format, 'GLTF');
});
test('scene dependencies detected, unrelated images ignored', () => {
  assert.equal(fixture('https://site.test/scene.bin').role, 'resource');
  assert.equal(fixture('https://site.test/material.mtl').role, 'resource');
  assert.equal(fixture('https://site.test/textures/albedo.png').role, 'resource');
  assert.equal(fixture('https://site.test/logo.png'), null);
  assert.equal(fixture('https://site.test/home.js'), null);
});
test('all model-family formats', () => {
  for (const ext of ['obj','fbx','usd','usdz','stl','ply','dae','3mf','blend','step','splat','spz']) {
    const found = fixture(`https://site.test/a.${ext}`);
    assert.equal(found.role, 'model', ext);
    assert.equal(found.format, ext.toUpperCase(), ext);
  }
});
test('non-http protocols are rejected', () => {
  for (const url of ['blob:https://x/y', 'data:application/octet-stream;base64,AA', 'file:///thing.glb', 'javascript:alert(1)', 'not a url']) {
    assert.equal(fixture(url), null);
    assert.equal(legalHttpUrl(url), null);
  }
});
test('unsafe file names sanitized and limited', () => {
  assert.equal(safeFilename('../../evil.glb'), 'evil.glb');
  assert.equal(safeFilename('..\\..\\CON.glb'), 'asset_CON.glb');
  assert.equal(safeFilename('bad:thing*?.stl'), 'bad_thing__.stl');
  assert.ok(safeFilename('a'.repeat(250)).length <= 115);
});
test('source URLs scrub all query strings and fragments', () => {
  assert.equal(sourceUrlWithoutTokens('https://cdn.x/abc.glb?token=SECRET&key=SECRET#frag'), 'https://cdn.x/abc.glb');
});
test('tricky param filenames and percent-encoded spaces', () => {
  assert.equal(urlName('https://cdn.x/a?file=robot%20one.glb'), 'robot one.glb');
  assert.equal(fixture('https://cdn.x/a?file=robot%20one.glb').filename, 'robot one.glb');
});
