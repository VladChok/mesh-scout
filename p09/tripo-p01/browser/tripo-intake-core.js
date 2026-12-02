/* Shared by the owner-only intake page and its extension service worker. */
const TripoIntake = (() => {
  const MAX_BYTES = 32 * 1024 * 1024;
  const CHUNK = 256 * 1024;
  const UUID = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
  const SHA256 = /^[a-f0-9]{64}$/;
  const PORT = 'mesh-scout-tripo-original-v1';
  const PENDING = 'meshScoutTripoOriginalPending';
  const PAGE = 'tripo-intake.html';

  function validateGLB(bytes) {
    const invalid = () => { throw Error('INVALID_GLB'); };
    if (!(bytes instanceof Uint8Array) || bytes.length < 28 || bytes.length > MAX_BYTES) invalid();
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const word = offset => view.getUint32(offset, true);
    if (word(0) !== 0x46546c67 || word(4) !== 2 || word(8) !== bytes.length || word(16) !== 0x4e4f534a) invalid();
    const jsonLength = word(12);
    const binHeader = 20 + jsonLength;
    if (jsonLength % 4 || binHeader + 8 > bytes.length || word(binHeader + 4) !== 0x004e4942) invalid();
    const binaryLength = word(binHeader);
    if (binaryLength % 4 || binHeader + 8 + binaryLength !== bytes.length) invalid();

    let doc;
    try {
      doc = JSON.parse(new TextDecoder('utf-8', {fatal:true}).decode(bytes.subarray(20, binHeader)));
    } catch {
      invalid();
    }
    if (doc?.asset?.version !== '2.0' || !Array.isArray(doc.meshes) || !doc.meshes.length ||
        !Array.isArray(doc.buffers) || doc.buffers.length !== 1 || !doc.buffers[0] ||
        !Array.isArray(doc.bufferViews) || !doc.bufferViews.length) invalid();
    const buffer = doc.buffers[0];
    if (Object.hasOwn(buffer, 'uri')) throw Error('EXTERNAL_RESOURCE');
    if (!Number.isSafeInteger(buffer.byteLength) || buffer.byteLength <= 0 ||
        binaryLength - buffer.byteLength < 0 || binaryLength - buffer.byteLength > 3) invalid();
    for (const part of doc.bufferViews) {
      const offset = part?.byteOffset ?? 0;
      if (part?.buffer !== 0 || !Number.isSafeInteger(offset) || offset < 0 ||
          !Number.isSafeInteger(part.byteLength) || part.byteLength <= 0 ||
          offset + part.byteLength > buffer.byteLength) invalid();
    }
    if (doc.images !== undefined && !Array.isArray(doc.images)) invalid();
    for (const image of doc.images ?? []) {
      if (!image || typeof image !== 'object') invalid();
      if (Object.hasOwn(image, 'uri')) {
        if (typeof image.uri !== 'string' || !/^data:image\/(png|jpeg);base64,[A-Za-z0-9+/]+=*$/i.test(image.uri)) {
          throw Error('EXTERNAL_RESOURCE');
        }
        if (image.bufferView !== undefined) invalid();
        continue;
      }
      if (!Number.isSafeInteger(image.bufferView) || !doc.bufferViews[image.bufferView] ||
          !['image/png', 'image/jpeg'].includes(image.mimeType)) invalid();
    }
  }

  async function hash(bytes) {
    const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
    return Array.from(digest, byte => byte.toString(16).padStart(2, '0')).join('');
  }

  return {MAX_BYTES, CHUNK, UUID, SHA256, PORT, PENDING, PAGE, validateGLB, hash};
})();

if (typeof module !== 'undefined') module.exports = TripoIntake;
