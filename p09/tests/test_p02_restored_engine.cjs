const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const vm = require('node:vm');

test('session restore requires an explicit Basic engine and preserves valid choices', async () => {
  const source = readFileSync(require.resolve('../payload/extension/background.js'), 'utf8');
  const snapshot = {
    mesh_scout_tab_2: {enabled: true},
    mesh_scout_tab_3: {engine: 'retired-engine'},
    mesh_scout_tab_4: {engine: 'basic'},
    mesh_scout_tab_5: {engine: 'ripper'},
    mesh_scout_tab_6: {engine: null}
  };
  let onMessage;
  const unusedEvent = {addListener() {}};
  const runtime = {id: 'owned-qa', onMessage: {addListener(fn) {onMessage = fn;}}};
  vm.runInNewContext(source, {
    importScripts() {},
    createP031Recovery:()=>({gate:(_kind,fn)=>fn(),attachMachine(){}}),
    createP032ReadonlyDiagnostics:()=>({attachMachineVerifier(){}}),
    createP032MachineRecovery:()=>({diagnostic:()=>{}}),
    createP03ReviewController:()=>({invalidate:async()=>{}}),P03ReviewStore:{},DirectBridge:{},
    chrome: {
      runtime,
      storage: {session: {get: async () => snapshot}},
      tabs: {onRemoved: unusedEvent,onUpdated:unusedEvent},
      webRequest: {onHeadersReceived: unusedEvent}
    }
  });

  for (const [tabId, expected] of [[1,'ripper'], [2,'ripper'], [3,'ripper'],
                                   [4,'basic'], [5,'ripper'], [6,'ripper']]) {
    const response = await new Promise(resolve => {
      assert.equal(onMessage({type: 'GET_STATE', tabId}, {id: runtime.id}, resolve), true);
    });
    assert.equal(response.ok, true);
    assert.equal(response.result.engine, expected, 'tab ' + tabId);
    if (tabId === 2) assert.equal(response.result.enabled, true);
  }
});
