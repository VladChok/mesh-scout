/* The only network destination is the existing authenticated Mesh Scout receiver. */
function installTripoIntake({
  chrome, request, formatReceipt, ready, gate, assertIdle, reviewIdle,
  fetchFile = fetch, pause = () => new Promise(resolve => setTimeout(resolve, 600))
}) {
  const {MAX_BYTES, CHUNK, UUID, SHA256, PORT, PENDING, PAGE, validateGLB, hash} =
    typeof module === 'undefined' ? TripoIntake : require('./tripo-intake-core.js');
  const safeFailures = new Set(['INVALID_GLB', 'EXTERNAL_RESOURCE', 'SOURCE_CHANGED',
    'BRIDGE_UNAVAILABLE', 'REVIEW_RECOVERY_HOLD', 'RECOVERY_LOCAL_BUSY_HOLD', 'REVIEW_BUSY']);
  const extensionPage = chrome.runtime.getURL(PAGE);
  const blobPrefix = 'blob:' + chrome.runtime.getURL('');
  let active = null;

  async function ownsPage(sender) {
    if (sender?.id !== chrome.runtime.id || sender.url !== extensionPage ||
        sender.tab?.incognito || !Number.isSafeInteger(sender.tab?.id) ||
        sender.frameId !== 0 || typeof sender.documentId !== 'string') return false;
    const contexts = await chrome.runtime.getContexts({contextTypes:['TAB'], documentUrls:[extensionPage]});
    return contexts.some(context => context.documentId === sender.documentId &&
      context.tabId === sender.tab.id && context.frameId === 0 && context.incognito !== true);
  }

  async function readFile({url, size, sha256}, signal) {
    const response = await fetchFile(url, {redirect:'error', credentials:'omit',
      signal:AbortSignal.any([signal, AbortSignal.timeout(12000)])});
    if (!response.ok || !response.body) throw Error('SOURCE_CHANGED');
    const reader = response.body.getReader();
    const bytes = new Uint8Array(size);
    let offset = 0;
    try {
      for (;;) {
        const {done, value} = await reader.read();
        if (done) break;
        if (offset + value.byteLength > size) throw Error('SOURCE_CHANGED');
        bytes.set(value, offset);
        offset += value.byteLength;
      }
      if (offset !== size || await hash(bytes) !== sha256) throw Error('SOURCE_CHANGED');
      validateGLB(bytes);
      return bytes;
    } finally {
      await reader.cancel().catch(() => {});
    }
  }

  function call(path, settings, context) {
    return request(path, {redirect:'error', credentials:'omit', cache:'no-store', ...settings}, context);
  }

  async function pending() {
    const record = (await chrome.storage.local.get(PENDING))[PENDING];
    if (record === undefined) return null;
    if (!record || !UUID.test(record.jobId) || !SHA256.test(record.sha256) ||
        !['maya','blender'].includes(record.target)) throw Error('PENDING_INVALID');
    return record;
  }

  async function finalize(record, receipt, fromJobLookup = false) {
    if (receipt?.status === 'cancelled') {
      await chrome.storage.local.remove(PENDING);
      return {state:'cancelled', record};
    }
    if (!['done','error'].includes(receipt?.status)) return null;
    // Legacy receivers use an authenticated per-job error response without a digest.
    // This can attest rejection, never successful delivery or rollback.
    const legacyError = fromJobLookup && receipt.status === 'error' &&
      receipt.job_id === undefined && receipt.payload_sha256 === undefined;
    if (!legacyError && (receipt.job_id !== record.jobId || receipt.payload_sha256 !== record.sha256)) {
      throw Error('UNCONFIRMED');
    }
    const mayaRaw = record.target === 'maya' && receipt.maya_mode === 'raw_preserve' &&
      receipt.raw_status === 'RAW_IMPORTED_WITH_WARNINGS' && receipt.raw_delivered === true &&
      receipt.rollback?.status === 'NOT_REQUIRED';
    if (receipt.status === 'done' && record.target === 'maya' && !mayaRaw) throw Error('UNCONFIRMED');
    await chrome.storage.local.remove(PENDING);
    return {state:receipt.status, record, text:receipt.status === 'done'
      ? formatReceipt(receipt, record.target) : 'Получатель подтвердил ошибку задания.'};
  }

  async function cancelJob(operation) {
    if (!operation.record) return {state:'cancelled'};
    const {record} = operation;
    if (!operation.enteredUpload) {
      await chrome.storage.local.remove(PENDING);
      return {state:'cancelled'};
    }
    const context = {target:record.target, controller:new AbortController()};
    try {
      const reply = await call('/cancel/' + record.jobId, {}, context);
      return await finalize(record, reply) ?? {state:'hold', record};
    } catch {
      return {state:'hold', record};
    }
  }

  async function start(message, operation, send, sender) {
    const {url, size, sha256, target} = message;
    if (!['blender','maya'].includes(target) || typeof url !== 'string' || !url.startsWith(blobPrefix) ||
        !UUID.test(url.slice(blobPrefix.length)) || !SHA256.test(sha256) ||
        !Number.isSafeInteger(size) || size < 28 || size > MAX_BYTES) throw Error('INVALID_GLB');
    const context = {target, controller:operation.controller};
    const signal = context.controller.signal;
    const previous = await pending();
    if (previous) return {state:'hold', record:previous};
    send({state:'validating'});
    const bytes = await readFile(message, signal);
    signal.throwIfAborted();
    await ready();
    return gate(async () => runTransfer(context, bytes, size, sha256, operation, send, sender)
      .catch(error => {
        if (signal.aborted) return cancelJob(operation);
        throw error;
      }));
  }

  async function runTransfer(context, bytes, size, sha256, operation, send, sender) {
    const {target, controller:{signal}} = context;
    signal.throwIfAborted();
    if (!await ownsPage(sender)) throw Error('SOURCE_CHANGED');
    assertIdle();
    if (!await reviewIdle()) throw Error('REVIEW_BUSY');
    signal.throwIfAborted();
    send({state:'connecting'});
    const health = await call('/health', {}, context).catch(() => { throw Error('BRIDGE_UNAVAILABLE'); });
    if (health?.protocol !== 'mesh-scout/v1' || health.running !== true ||
        (target === 'maya' && (!Array.isArray(health.features) || !health.features.includes('maya_raw_preserve_v1')))) {
      throw Error('BRIDGE_UNAVAILABLE');
    }
    signal.throwIfAborted();
    const record = {target, sha256, jobId:crypto.randomUUID()};
    await chrome.storage.local.set({[PENDING]:record});
    operation.record = record;
    signal.throwIfAborted();
    const job = record.jobId;
    const meta = {kind:'glb', source_host:'original-glb'};
    if (target === 'maya') meta.maya_mode = 'raw_preserve';
    operation.enteredUpload = true;
    const accepted = await call('/uploads/' + job, {body:JSON.stringify(meta)}, context);
    if (accepted?.job_id !== job) throw Error('UNCONFIRMED');
    for (let offset = 0; offset < size; offset += CHUNK) {
      const chunk = bytes.subarray(offset, offset + CHUNK);
      const reply = await call('/uploads/' + job, {
        method:'PUT', headers:{'X-Offset':String(offset)}, body:chunk
      }, context);
      if (reply?.received !== offset + chunk.length) throw Error('UNCONFIRMED');
      send({state:'sending', percent:Math.floor((offset + chunk.length) / size * 100)});
    }
    signal.throwIfAborted();
    const committed = await call('/commit/' + job, {body:JSON.stringify({sha256})}, context);
    const rejected = committed?.status === 'error' && await finalize(record, committed);
    if (rejected) return rejected;
    if (committed?.job_id !== job) throw Error('UNCONFIRMED');
    for (let poll = 0; poll < 180; poll++) {
      signal.throwIfAborted();
      const receipt = await call('/jobs/' + job, {}, context);
      const terminal = await finalize(record, receipt, true);
      if (terminal) return terminal;
      send({state:'waiting', record});
      await pause();
    }
    return {state:'hold', record};
  }

  async function check() {
    const record = await pending();
    if (!record) return {state:'idle'};
    try {
      const context = {target:record.target, controller:new AbortController()};
      return await finalize(record, await call('/jobs/' + record.jobId, {}, context), true) ?? {state:'hold', record};
    } catch {
      return {state:'hold', record};
    }
  }

  chrome.runtime.onConnect.addListener(port => {
    if (port.name !== PORT) return;
    const authority = ownsPage(port.sender).catch(() => false);
    let connected = true;
    const send = value => {
      if (connected) port.postMessage(value);
    };
    port.onDisconnect.addListener(() => {
      connected = false;
      if (active?.port === port) active.controller.abort();
    });
    port.onMessage.addListener(async message => {
      if (!await authority || !connected) return;
      if (message?.type === 'cancel') {
        if (active?.port === port) active.controller.abort();
        return;
      }
      if (message?.type === 'status') {
        try {
          const record = await pending();
          if (active) send({state:'busy'});
          else send(record ? {state:'hold', record} : {state:'idle'});
        } catch {
          send({state:'unavailable'});
        }
        return;
      }
      if (!['start','check'].includes(message?.type) || message.confirmed !== true) return;
      if (active) {
        send({state:'busy'});
        return;
      }
      const operation = {port, controller:new AbortController()};
      active = operation;
      let result;
      try {
        result = message.type === 'start' ? await start(message, operation, send, port.sender) : await check();
      } catch (error) {
        if (operation.controller.signal.aborted) result = await cancelJob(operation);
        else if (operation.record) result = {state:'hold', record:operation.record};
        else result = {state:'error', code:safeFailures.has(error?.message) ? error.message : 'UNAVAILABLE'};
      } finally {
        active = null;
      }
      send(result);
    });
  });
}

if (typeof module !== 'undefined') module.exports = installTripoIntake;
