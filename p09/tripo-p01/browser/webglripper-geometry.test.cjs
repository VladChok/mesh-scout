/* The production patch is exercised against a historical source copy by default.
 * Set MESH_SCOUT_P01_ENGINE to test the packaged, already patched engine. */
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const { MessageChannel, MessagePort } = require('node:worker_threads');

function engineSource() {
  if (process.env.MESH_SCOUT_P01_ENGINE) {
    return fs.readFileSync(process.env.MESH_SCOUT_P01_ENGINE, 'utf8');
  }
  const extension = fs.mkdtempSync(path.join(os.tmpdir(), 'mesh-scout-ripper-p01-'));
  const vendor = path.join('vendor', 'webglripper', 'webglripper.js');
  try {
    const engine = path.join(extension, vendor);
    fs.mkdirSync(path.dirname(engine), { recursive: true });
    fs.copyFileSync(path.join(__dirname, '../../candidates/p033-image64/extension', vendor), engine);
    execFileSync('git', ['apply', '--no-index', path.join(__dirname, 'webglripper-geometry.patch')], { cwd: extension });
    return fs.readFileSync(engine, 'utf8');
  } finally {
    fs.rmSync(extension, { recursive: true, force: true });
  }
}

function engineInternals() {
  class TestDocument extends EventTarget {
    elementsFromPoint() { return []; }
    createElement() {}
  }
  class TestNode { appendChild() {} removeChild() {} }
  class TestElement extends TestNode { click() {} }
  const testHook = {};
  const sandbox = {
    __WEBGLRIPPER_TEST__: testHook, WebGLRenderingContext: class {},
    document: new TestDocument(), Document: TestDocument, Node: TestNode, HTMLElement: TestElement,
    EventTarget, CustomEvent, URL, performance, console, Blob, Response, CompressionStream, TextEncoder,
    MessagePort, MessageChannel, requestAnimationFrame() {}, setTimeout, clearTimeout,
  };
  sandbox.window = sandbox;
  vm.runInNewContext(engineSource(), sandbox, { filename: 'webglripper.js' });
  return testHook.internals;
}

const { ContextCapture, CaptureSession, finalizeMeshes, buildGLB } = engineInternals();
const ARRAY_MODE = 4, STRIP_MODE = 5, FAN_MODE = 6;
const UNSIGNED_BYTE = 5121, UNSIGNED_SHORT = 5123, UNSIGNED_INT = 5125, FLOAT = 5126;
const positionBuffer = {}, uvBuffer = {}, indexBuffer = {}, program = {};
const lines = (array) => Array.from(array);

function interleavedVertices(count) {
  const vertices = new Float32Array(count * 8);
  for (let i = 0; i < count; i++) {
    vertices.set([i, i % 2, 0.5, 0, 0, 1, i / 8, 0.25], i * 8);
  }
  return vertices;
}

function setup({ elements, vertices = interleavedVertices(9), shortUVs, webgl2 = true, matrix = null } = {}) {
  const attribs = [
    { buffer: positionBuffer, size: 3, type: FLOAT, stride: 32, offset: 0 },
    { buffer: positionBuffer, size: 3, type: FLOAT, stride: 32, offset: 12 },
    { buffer: shortUVs ? uvBuffer : positionBuffer, size: 2, type: FLOAT,
      stride: shortUVs ? 8 : 32, offset: shortUVs ? 0 : 24 },
  ];
  const values = new Map([
    [0x8b8d, program], [0x8ca6, null], [0x0ba2, [0, 0, 80, 80]], [0x8895, elements && indexBuffer],
    [0x0b72, true], [0x0b45, 0x0405], [0x0b46, matrix ? 0x0900 : 0x0901],
  ]);
  const buffers = new Map([[positionBuffer, { bytes: new Uint8Array(vertices.buffer) }]]);
  if (elements) buffers.set(indexBuffer, { bytes: new Uint8Array(elements.buffer) });
  if (shortUVs) buffers.set(uvBuffer, { bytes: new Uint8Array(shortUVs.buffer) });
  const capture = new CaptureSession({ applyMatrix: !!matrix });
  const context = Object.assign(Object.create(ContextCapture.prototype), {
    session: capture, index: 0, webgl2, bufferCache: buffers,
    g: {
      getParameter: (pname) => values.get(pname),
      isEnabled: (cap) => cap === 0x0B44,
    },
    programInfo: () => ({
      attribs: { position: { location: 0 }, normal: { location: 1 }, uv: { location: 2 } },
      colors: {}, factors: {},
    }),
    attribState: (location) => attribs[location],
    boundTextures: () => [],
    readColor: () => null,
    readFactor: () => null,
    uvTransform: () => null,
    drawMatrix: () => matrix ? { kind: 'model', m: matrix } : null,
  });
  if (!webgl2) {
    // WebGL 1 uploads are shadowed. The draw path still receives the exact selected bytes.
    context.readBuffer = (buffer, start, length) => buffers.get(buffer)?.bytes.subarray(start, start + length);
  }
  return { capture, context, draw: (...args) => context.captureDraw(...args) };
}

test('indexed strip respects byte offset, integer type, stride and winding across restart and degenerates', () => {
  for (const [elementType, ArrayType, restart] of [
    [UNSIGNED_BYTE, Uint8Array, 0xff],
    [UNSIGNED_SHORT, Uint16Array, 0xffff],
    [UNSIGNED_INT, Uint32Array, 0xffffffff],
  ]) {
    const data = ArrayType.of(99, 1, 2, 3, 4, restart, 5, 5, 6, 7, 8, 99);
    const { draw } = setup({ elements: data });
    const mesh = draw(STRIP_MODE, 0, data.length - 2, elementType, data.BYTES_PER_ELEMENT);
    assert.deepEqual(lines(mesh.triangles), [0, 1, 2, 2, 1, 3, 4, 5, 6, 4, 6, 7]);
    assert.deepEqual(lines(mesh.positions).filter((_, i) => i % 3 === 0), [1, 2, 3, 4, 6, 5, 7, 8]);
    assert.deepEqual(lines(mesh.uvs).filter((_, i) => i % 2 === 0), [1, 2, 3, 4, 6, 5, 7, 8].map(i => i / 8));
  }
});

test('unindexed fan honors first and count and indexed fan resets the anchor on restart', () => {
  const fan = setup().draw(FAN_MODE, 4, 4, -1, 0);
  assert.deepEqual(lines(fan.triangles), [0, 1, 2, 0, 2, 3]);
  assert.deepEqual(lines(fan.positions).filter((_, i) => i % 3 === 0), [4, 5, 6, 7]);
  const indexed = setup({ elements: Uint8Array.of(0, 1, 2, 3, 255, 4, 5, 6, 7) });
  assert.deepEqual(lines(indexed.draw(FAN_MODE, 0, 9, UNSIGNED_BYTE, 0).triangles),
    [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]);
});

test('WebGL 1 preserves the highest unsigned-byte index as a vertex', () => {
  const fixture = setup({
    elements: Uint8Array.of(255, 2, 3), vertices: interleavedVertices(256), webgl2: false,
  });
  assert.deepEqual(lines(fixture.draw(ARRAY_MODE, 0, 3, UNSIGNED_BYTE, 0).positions)
    .filter((_, i) => i % 3 === 0), [255, 2, 3]);
});

test('incomplete buffer, unaligned indices, out-of-range source positions and UVs reject the complete draw', () => {
  const bad = [
    [setup({ elements: Uint16Array.of(0, 1, 2) }), [ARRAY_MODE, 0, 6, UNSIGNED_SHORT, 0]],
    [setup({ elements: Uint16Array.of(0, 256, 512, 0) }), [ARRAY_MODE, 0, 3, UNSIGNED_SHORT, 1]],
    [setup({ elements: Uint16Array.of(0, 1, 2, 91) }), [ARRAY_MODE, 0, 4, UNSIGNED_SHORT, 0]],
    [setup({ elements: Uint16Array.of(0, 1, 91) }), [ARRAY_MODE, 0, 3, UNSIGNED_SHORT, 0]],
    [setup({ shortUVs: new Float32Array(4) }), [ARRAY_MODE, 0, 3, -1, 0]],
    [setup(), [ARRAY_MODE, 7, 3, -1, 0]],
  ];
  for (const [{ capture, draw }, args] of bad) {
    assert.equal(draw(...args), undefined);
    assert.equal(capture.stats.unreadable, 1);
    assert.equal(capture.meshes.length, 0);
  }
});

function glbAccessors(blob) {
  const docLength = blob.readUInt32LE(12);
  const json = JSON.parse(blob.subarray(20, 20 + docLength));
  const binary = blob.subarray(28 + docLength);
  const readAccessor = (id) => {
    const accessor = json.accessors[id], view = json.bufferViews[accessor.bufferView];
    const base = (view.byteOffset || 0) + (accessor.byteOffset || 0);
    const components = { SCALAR: 1, VEC2: 2, VEC3: 3 }[accessor.type];
    const isFloat = accessor.componentType === FLOAT;
    return Array.from({ length: accessor.count * components }, (_, i) => (
      isFloat ? binary.readFloatLE(base + i * 4) : binary.readUInt16LE(base + i * 2)
    ));
  };
  return { json, readAccessor };
}

test('baked reflection reverses winding once without moving corner UVs or normals and remains separate in GLB', async () => {
  const reflectX = [-1, 0, 0, 0, 0, 2, 0, 0, 0, 0, 1, 0, 2, 3, 4, 1];
  const vertices = interleavedVertices(3);
  vertices.set([1, 0], 8);
  vertices.set([0, 1], 16);
  const fixture = setup({ matrix: reflectX, vertices });
  const reflected = fixture.draw(ARRAY_MODE, 0, 3, -1, 0);
  const local = setup().draw(ARRAY_MODE, 3, 3, -1, 0);
  fixture.capture.meshes.push(local);
  reflected.name = 'reflected';
  local.name = 'local';
  const meshes = finalizeMeshes(fixture.capture);
  assert.equal(fixture.capture.stats.reflectedDraws, 1);
  assert.equal(reflected.insideOut, false);

  const result = await buildGLB(meshes, false, {}, {}).arrayBuffer();
  const { json, readAccessor } = glbAccessors(Buffer.from(result));
  assert.deepEqual(json.nodes.map(node => node.name), ['reflected', 'local']);
  const [transformedPrimitive, localPrimitive] = json.meshes.map(mesh => mesh.primitives[0]);
  assert.equal(transformedPrimitive.mode, ARRAY_MODE);
  assert.deepEqual(readAccessor(transformedPrimitive.indices), [0, 2, 1]);
  assert.deepEqual(readAccessor(localPrimitive.indices), [0, 1, 2]);
  assert.deepEqual(readAccessor(transformedPrimitive.attributes.POSITION), [2, 3, 4.5, 1, 3, 4.5, 2, 5, 4.5]);
  assert.deepEqual(readAccessor(transformedPrimitive.attributes.NORMAL).map(n => n === 0 ? 0 : n),
    [0, 0, 1, 0, 0, 1, 0, 0, 1]);
  assert.deepEqual(readAccessor(transformedPrimitive.attributes.TEXCOORD_0), [0, 0.25, 0.125, 0.25, 0.25, 0.25]);
});
