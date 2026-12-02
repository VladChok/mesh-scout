const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');

const source = readFileSync(process.env.MESH_SCOUT_P012_ENGINE, 'utf8');
const scope = {};
vm.createContext(scope);
vm.runInContext(source.slice(source.indexOf('function useSiblingNormals('), source.indexOf('function transformNormals(')), scope);
const { useSiblingNormals, validateCaptureNormals } = scope;
const model = () => ({ matrix:{kind:'model', m:[1,0,0,0,1,0,0,0,1]}, positions:[0,0,0, 1,0,0, 0,1,0], triangles:[0,1,2] });
const raw = (normal=[0,0,1]) => ({ ...model(), normals:[...normal, ...normal, ...normal], normalSource:'draw-attribute' });

test('accepts same positions, indices and transform, independent of draw preference', () => {
  const target = {...model(), normalSource:'no-attribute'};
  useSiblingNormals(target, raw());
  assert.equal(target.normalSource,'matching-pass');
  assert.deepEqual(target.normals,raw().normals);
});

test('source normals owned by the selected draw take precedence; conflicting auxiliary data is refused', () => {
  const target = {...model(), normalSource:'no-attribute'};
  useSiblingNormals(target, raw());
  useSiblingNormals(target, raw([0,1,0]));
  assert.equal(target.normalSource,'conflicting-passes');
  assert.equal(target.normals,null);
  const selected = raw();
  useSiblingNormals(selected,raw([0,-1,0]));
  assert.deepEqual(selected.normals,raw().normals);
});

test('changed indices, changed transform, baked poses and invalid normal vectors do not bind', () => {
  const target = {...model(), normalSource:'no-attribute'};
  useSiblingNormals(target,{...raw(),triangles:[0,2,1]});
  useSiblingNormals(target,{...raw(),posed:true});
  useSiblingNormals(target,{...raw(),matrix:{kind:'model',m:[3,0,0,0,1,0,0,0,1]}});
  assert.equal(target.normals,undefined);
  assert.equal(validateCaptureNormals([0,0,0]),null);
  assert.equal(validateCaptureNormals([0,NaN,0]),null);
  assert.deepEqual(validateCaptureNormals([0,0,4]),[0,0,1]);
});
