const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');

function engineSource() {
  if (process.env.MESH_SCOUT_P012_ENGINE) {
    return fs.readFileSync(process.env.MESH_SCOUT_P012_ENGINE, 'utf8');
  }
  const extension = fs.mkdtempSync(path.join(os.tmpdir(), 'mesh-scout-ripper-p012-'));
  const vendor = path.join('vendor', 'webglripper', 'webglripper.js');
  const engine = path.join(extension, vendor);
  try {
    fs.mkdirSync(path.dirname(engine), { recursive: true });
    fs.copyFileSync(path.join(__dirname, '../../candidates/p033-image64/extension', vendor), engine);
    for (const patch of ['../../tripo-p01/browser/webglripper-geometry.patch', 'normals.patch']) {
      execFileSync('git', ['-c', 'core.autocrlf=false', 'apply', '--no-index', path.resolve(__dirname, patch)],
        { cwd: extension });
    }
    return fs.readFileSync(engine, 'utf8');
  } finally {
    fs.rmSync(extension, { recursive: true, force: true });
  }
}

const source = engineSource();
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
