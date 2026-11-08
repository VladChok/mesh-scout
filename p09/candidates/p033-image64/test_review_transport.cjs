'use strict';

const assert = require('node:assert/strict');
const { createHash, randomUUID } = require('node:crypto');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');

const extension = process.env.IMAGE64_EXTENSION || path.join(__dirname, 'extension');
const source = name => readFileSync(path.join(extension, name), 'utf8');
const { createP03ReviewController } = require(path.join(extension, 'review-controller.js'));
const MiB = 1024 * 1024;
const wireLimit = 128 * MiB;
const chunkSize = 256 * 1024;
const session = '01000000-0000-4000-8000-000000000001';
const wireId = '02000000-0000-4000-8000-000000000002';
const selection = { selected_indices: [0], selected_names: ['Fixture'], selected_count: 1, triangles: 1, texture_count: 0 };
const page = { id: 'unit', tab: { id: 7 }, documentId: 'doc', frameId: 0, url: 'https://site.invalid/model' };
const digest = data => createHash('sha256').update(data).digest('hex');

// The BIN contains one triangle and inert buffer space. The complete GLB has the exact requested size.
function makeGlb(size) {
  const jsonBytes = 512;
  const binBytes = size - jsonBytes - 28;
  assert.ok(binBytes >= 36 && binBytes % 4 === 0);
  const doc = { asset: { version: '2.0' }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }],
    buffers: [{ byteLength: binBytes }], bufferViews: [{ buffer: 0, byteLength: 36 }],
    accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 0] }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }] };
  const json = Buffer.from(JSON.stringify(doc));
  assert.ok(json.length <= jsonBytes);
  const bytes = Buffer.alloc(size);
  bytes.write('glTF');
  bytes.writeUInt32LE(2, 4);
  bytes.writeUInt32LE(size, 8);
  bytes.writeUInt32LE(jsonBytes, 12);
  bytes.write('JSON', 16);
  bytes.fill(0x20, 20, 20 + jsonBytes);
  json.copy(bytes, 20);
  const bin = 20 + jsonBytes;
  bytes.writeUInt32LE(binBytes, bin);
  bytes.writeUInt32LE(0x004e4942, bin + 4);
  bytes.writeFloatLE(1, bin + 20);
  bytes.writeFloatLE(1, bin + 36);
  return bytes;
}

function reviewFixture(previous = {}, priorChunks = []) {
  let row = { id: session, tabId: 7, documentId: 'doc', expires: 1000, phase: 'capturing',
    next: 0, size: 0, attempts: [], ...previous };
  const parts = [...priorChunks];
  let sends = 0;
  const store = {
    get: async () => row,
    change: async (_id, action) => action(row, { put(value) { row = value; } }, { add(part) { parts.push(part.bytes); } }),
    parts: async () => parts,
    clearChunks: () => { parts.length = 0; }
  };
  const controller = createP03ReviewController({
    store, chrome: { runtime: { id: 'unit' } }, bridge: { sendPrepared() { sends++; } }, now: () => 1
  });
  return { controller, row: () => row, sends: () => sends,
    chunk: (index, bytes, last) => controller.handle({ type: 'P03_REVIEW_CHUNK', sessionId: session, index,
      data: bytes.toString('base64'), last, ...(index === 0 ? { selection } : {}) }, page) };
}

test('controller assembles and hashes a real 128 MiB GLB at slot 511, without starting a receiver', async () => {
  const bytes = makeGlb(wireLimit);
  const parts = Array.from({ length: 511 }, (_, i) => bytes.subarray(i * chunkSize, (i + 1) * chunkSize));
  const f = reviewFixture({ next: 511, size: 511 * chunkSize, phase: 'transferring', selection }, parts);
  assert.deepEqual(await f.chunk(511, bytes.subarray(511 * chunkSize), true), { ok: true });
  assert.equal(f.row().phase, 'staged');
  assert.equal(f.row().bytes.length, wireLimit);
  assert.equal(f.row().sha256, digest(bytes));
  assert.deepEqual(f.row().glb, { mesh_count: 1, primitives: 1, images: 0 });
  const unauthorized = await f.controller.handle({ type: 'P03_REVIEW_CONFIRM', mode: 'clean', sessionId: session,
    sha256: f.row().sha256 }, page);
  assert.equal(unauthorized.error, 'REVIEW_UNTRUSTED');
  assert.equal(f.row().phase, 'staged');
  assert.equal(f.sends(), 0);
});

test('controller rejects crossing byte and object budgets before storage or send, and accepts small fragments', async () => {
  const one = Buffer.from([23]);
  for (const [index, size, last, expected] of [[3, wireLimit, true, 'REVIEW_SIZE_HOLD'],
    [511, 511, false, 'REVIEW_CHUNK_HOLD'], [512, 512, true, 'REVIEW_CHUNK_HOLD']]) {
    const f = reviewFixture({ next: index, size, phase: 'transferring', selection });
    const before = f.row();
    assert.equal((await f.chunk(index, one, last)).error, expected);
    assert.equal(f.row(), before);
    assert.equal(f.sends(), 0);
  }
  const bytes = makeGlb(1024);
  const f = reviewFixture();
  assert.deepEqual(await f.chunk(0, bytes.subarray(0, 1), false), { ok: true });
  assert.deepEqual(await f.chunk(1, bytes.subarray(1), true), { ok: true });
  assert.equal(f.row().sha256, digest(bytes));
  assert.equal(f.sends(), 0);
});

class BrowserEvent {
  constructor(type, { detail }) { this.type = type; this.detail = detail; }
}

function eventWindow() {
  const handlers = new Map();
  return {
    addEventListener(type, fn) { handlers.set(type, fn); },
    removeEventListener(type, fn) { if (handlers.get(type) === fn) handlers.delete(type); },
    dispatchEvent(event) { return handlers.get(event.type)?.(event); }
  };
}

async function contentFixture() {
  const window = eventWindow();
  const messages = [];
  let listener;
  const runtime = { id: 'unit', onMessage: { addListener(fn) { listener = fn; } },
    async sendMessage(message) { messages.push([message.type, message.index, message.code]); return { ok: true }; } };
  vm.runInNewContext(source('p03-review-content.js'), {
    window, chrome: { runtime }, CustomEvent: BrowserEvent, atob, setTimeout: () => 1, clearTimeout() {}
  });
  const capture = await new Promise(resolve => listener({ type: 'P03_REVIEW_CAPTURE', sessionId: session,
    wireRid: wireId }, { id: 'unit' }, resolve));
  assert.equal(capture.ok, true);
  return { messages, chunk: (index, data, last) => window.dispatchEvent(new BrowserEvent('meshscout:review-data',
    { detail: { rid: wireId, index, data, last, ...(index === 0 ? { selection } : {}) } })) };
}

test('ISOLATED adapter forwards all 512 full preview chunks and rejects tiny-chunk amplification', async () => {
  const full = Buffer.alloc(chunkSize).toString('base64');
  const ok = await contentFixture();
  for (let i = 0; i < 512; i++) await ok.chunk(i, full, i === 511);
  assert.equal(ok.messages.filter(([type]) => type === 'P03_REVIEW_CHUNK').length, 512);
  assert.ok(ok.messages.every(([type]) => ['P03_REVIEW_BIND', 'P03_REVIEW_CHUNK'].includes(type)));
  const bad = await contentFixture();
  for (let i = 0; i < 513; i++) await bad.chunk(i, 'YQ==', false);
  assert.equal(bad.messages.filter(([type]) => type === 'P03_REVIEW_CHUNK').length, 511);
  assert.deepEqual(bad.messages.at(-1), ['P03_REVIEW_EVENT', undefined, 'REVIEW_INVALID_CHUNK']);
});

test('vendor saveBlob dispatch keeps a distinct size limit for preview and ordinary direct handoff', async () => {
  const adapter = source('vendor/webglripper/webglripper.js');
  const start = adapter.indexOf('function meshScoutReviewError(');
  const end = adapter.indexOf('const sleep = ', start);
  assert.ok(start >= 0 && end > start);
  for (const [kind, size, accepts] of [['review', 32 * MiB + 1, true], ['review', wireLimit, true],
    ['review', wireLimit + 1, false], ['wire', 32 * MiB, true], ['wire', 32 * MiB + 1, false]]) {
    const events = [];
    let slices = 0;
    const window = eventWindow();
    const native = { ...window, CustomEvent: BrowserEvent, now: () => 1, setTimeout: () => 1, clearTimeout() {},
      dispatchEvent(event) { events.push(event); } };
    // Run the vendor adapter and its normal dispatch verbatim, with the native browser endpoints substituted.
    const save = vm.runInNewContext(adapter.slice(start, end) + '\nsaveBlob', {
      window, native, apply: Reflect.apply, btoa, Uint8Array
    });
    const blob = { size, slice(a, b) {
      assert.equal(a, 0); assert.equal(b, chunkSize); slices++;
      return { arrayBuffer: async () => Uint8Array.of(5, 4).buffer };
    } };
    save('fixture.glb', blob, { kind, rid: wireId, selection });
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(slices, accepts ? 1 : 0);
    assert.equal(events.length, 1);
    if (accepts) assert.equal(events[0].detail.data, 'BQQ=');
    else if (kind === 'review') assert.equal(events[0].detail.code, 'REVIEW_SIZE_LIMIT');
    else assert.match(events[0].detail.error, /32 MiB/);
  }
});

function bridgeFixture(sourceResponse) {
  const calls = [], offsets = [];
  let total = 0, hashCalls = 0;
  class Hash {
    constructor() { this.h = createHash('sha256'); hashCalls++; }
    update(bytes) { this.h.update(bytes); return this; }
    hex() { return this.h.digest('hex'); }
  }
  let committed;
  const chrome = { storage: { session: { async set() {} },
    local: { async get(key) { return key === 'bridgeToken' ? { bridgeToken: 'offline-fixture' } : {}; } } },
    tabs: { async get() { return { url: page.url }; } } };
  const fetch = async (url, options) => {
    const uri = new URL(url);
    if (uri.origin === 'https://site.invalid') return sourceResponse();
    const route = uri.pathname.slice('/v1'.length);
    calls.push([route.split('/')[1], options.method, uri.port]);
    let payload;
    if (route === '/health') payload = { features: ['review_provenance_v1', 'maya_raw_preserve_v1'] };
    else if (route.startsWith('/uploads/') && options.method === 'POST') {
      const meta = JSON.parse(options.body);
      assert.equal(meta.kind, 'glb'); assert.equal(meta.source_host, 'review');
      payload = {};
    } else if (route.startsWith('/uploads/') && options.method === 'PUT') {
      const bytes = options.body;
      assert.equal(Number(options.headers['X-Offset']), total);
      assert.ok(bytes.length > 0 && bytes.length <= chunkSize);
      offsets.push(total); total += bytes.length; payload = {};
    } else if (route.startsWith('/commit/')) {
      committed = JSON.parse(options.body).sha256; payload = {};
    } else if (route.startsWith('/jobs/')) {
      payload = { status: 'done', clean_status: 'CLEAN_PASS', clean_delivered: true, rollback: { status: 'NOT_REQUIRED' },
        job_id: route.split('/')[2], payload_sha256: committed, review_provenance: { session_id: session } };
    } else assert.fail('unexpected fixture endpoint');
    return { ok: true, status: 200, json: async () => payload };
  };
  const bridge = vm.runInNewContext(source('direct-bridge.js') + '\nDirectBridge', {
    chrome, fetch, MeshSHA256: Hash, MeshSourcePolicy: { validate: u => u, sniff: (_bytes, hint) => hint },
    MeshPackage: { planGltf: bytes => ({ bytes, deps: [] }) },
    MeshZip: { makeZip: () => ({ size: 32 * MiB + 1 }) },
    Uint8Array, AbortController, AbortSignal, URL, Blob, TextDecoder, TextEncoder, crypto: { randomUUID }
  });
  return { bridge, calls, offsets, total: () => total, hashes: () => hashCalls, committed: () => committed };
}

test('prepared Maya GLB sends exactly 128 MiB through the real upload loop to a fake receiver; +1 sends nothing', async () => {
  const f = bridgeFixture();
  const bad = new Uint8Array(wireLimit + 1);
  await assert.rejects(f.bridge.sendPrepared(7, bad, { mayaMode: 'clean', sha256: 'unused' }),
    e => e.meshScoutFailure === 'SOURCE_DATA_INVALID');
  assert.deepEqual(f.calls, []);
  assert.equal(f.hashes(), 0);
  const good = makeGlb(wireLimit), sha256 = digest(good);
  const result = await f.bridge.sendPrepared(7, good, { mayaMode: 'clean', sha256, sessionId: session,
    reviewProvenance: { session_id: session }, assetName: 'Fixture' });
  assert.equal(result.clean_status, 'CLEAN_PASS');
  assert.equal(f.total(), wireLimit);
  assert.ok(f.offsets.length >= 512);
  assert.equal(f.committed(), sha256);
  assert.ok(f.calls.every(([, , port]) => port === '17556'));
  assert.deepEqual(f.calls.filter(([, method]) => method !== 'PUT').map(([route]) => route),
    ['health', 'uploads', 'commit', 'jobs']);
});

test('ordinary Blender/Maya GLB and generated ZIP retain the 32 MiB ceiling without an upload', async () => {
  for (const target of ['blender', 'maya']) {
    const f = bridgeFixture(() => ({ ok: true, headers: { get: () => String(32 * MiB + 1) },
      body: { getReader() { assert.fail('oversize content was read'); } } }));
    await assert.rejects(f.bridge.start(7, { url: page.url, format: 'GLB' }, [], 'basic', target), /32 MiB/);
    assert.deepEqual(f.calls.map(([route]) => route), ['health']);
  }
  const gltf = new Blob(['{"asset":{"version":"2.0"}}']);
  const f = bridgeFixture(() => ({ ok: true, headers: { get: () => String(gltf.size) }, body: gltf.stream() }));
  await assert.rejects(f.bridge.start(7, { url: page.url, format: 'GLTF' }, [], 'basic', 'blender'), /32 MiB/);
  assert.deepEqual(f.calls.map(([route]) => route), ['health']);
});
