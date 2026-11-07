# Legacy undefined payload — isolated lifecycle and wire compatibility

**ISOLATED_LEGACY_CHROME_PASS_WITH_LIMITS / PASS_UNCHANGED_NATIVE_WIRE_SCHEMA.** One actual isolated Chrome lifecycle and one pure native schema validation completed with exit code 0. No primary application, database, scene or Receiver was accessed by these tests.

Frozen source:

| File | SHA-256 |
|---|---|
| `review-retirement.js` | `d7b5aabc467281dd3e624d59b621b13bee66e819ee2fa4f7bf4721ce0c4776e1` |
| `recovery-ui.js` | `2871dfaca798e552575c64ab0411922b4b5bd2d0bf06069a786ec5b700f7a366` |
| `recovery-machine-cohort.json` | `8f37a8ff6851a9491eedb8f495d22718bfaaa53ab7a75d004d5041e019ffb72f` |

The harness checked all 13 runtime pins and verified that only these three files differ from the accepted status-diagnostic package. Browser profiles and files were new owned workspace copies. Native Messaging and host permissions were removed from that test package. A dead explicit proxy with loopback bypass removed and an external-fetch denial isolated the browser. The only two witness responses were generated in JavaScript with the synthetic fixture HMAC key; no HTTP request reached a Receiver.

## Actual Chrome result

Chrome `156.0.8078.80` used the real extension page, normal message route, `ownerAuthority/getContexts`, candidate STATUS, execution guards, signature verification, state transitions and admission policy. The earlier exact synthetic prepared-history verifier was the declared history seam. The target row had the fixed known session/job and the legacy metadata shape, including an own `bytes` property with value `undefined`, a bounded positive size, one clean attempt, the legacy code and maximum expiry. Its declared SHA came from a synthetic fixture's original bytes; it is not an invented hash for the owner's model.

Five checks passed:

1. An untrusted DOM click did not start a witness or change the database.
2. A genuine isolated button click showed the missing-GLB/unverified-SHA/unknown-outcome warning. Cancelling that single confirmation preserved the complete database and made no witness request.
3. A subsequent genuine click and confirmation produced one active preservation record using exactly two synthetic witnesses. The complete original typed row, original machine and database projection excluding the added grant stayed identical.
4. Both `clean` and the real Raw mode `raw_preserve` returned `REVIEW_HISTORICAL_NO_RETRY` for the old UUID. A new capture gate admitted a no-op callback explicitly marked `noCapture:true, noSend:true`; it did not create work or mutate accounting.
5. Restarting only that disposable Chrome profile preserved the exact active database/grant and original undefined row. The synthetic seams were reinstalled before reading the candidate; existing signatures were verified by the real candidate. No new witness or replay occurred.

Original row SHA before, after and after restart: `c7582dc7c5e95076f4d50a0ac4fc94d98cff99dac2815c0a5a09fb9f1036dff9`. The original `bytes` property remained present and `undefined`; no payload was reconstructed, filled, deleted or rehashed. Local/session settings and the old machine remained unchanged in this no-new-work scope. This is not a claim that accounting would remain unchanged after a future real new operation.

The signed grant recorded exactly:

```json
{
  "payloadRepresentation": "LEGACY_UNDEFINED",
  "payloadHashSource": "DECLARED_ROW_METADATA",
  "payloadBytesVerified": false,
  "ownerAcknowledgedMissingPayload": true
}
```

The actual message contained the matching expected representation and explicit acknowledgement. The UI retained honest wording before confirmation, after completion and after the owned restart: only the remaining record was preserved, missing model data were not restored, and the old import outcome was not certified.

## Unchanged native compatibility

The two actual generated synthetic challenges were passed to the unchanged accepted Python validator, source SHA `87cf9c42722afa9ce2cf9a5123172adcb2b0cd9c1848cffa0925036beca4fbb1`. Both used the exact old field set, existing target/job, same receiver pins, current cohort SHA and unchanged 15000-ms TTL. Both validated at their recorded creation time. Adding a representation field to either wire challenge was correctly rejected.

The representation marker belongs only to the authenticated grant. Native signing would attest idle/runtime state and echo the supplied declared SHA plus typed row/DB bindings; it does **not** verify missing payload bytes or the import outcome. Existing exact-source, main-thread, identity, idle and replay guards stay unchanged. This pure test did not instantiate Receiver, open a socket, launch mayapy or collect a native witness. The earlier accepted real native handshake evidence was reused without rerunning it. No Receiver file update or Maya restart is required by this wire-compatible extension patch.

The current owner's full legacy row shape and native one-use ledger were not inspected here. A screenshot showing `TARGET_PAYLOAD_UNDEFINED` alone does not prove every additional legacy shape condition. Any mismatch, consumed attempt, invalid history or other HOLD remains governed by the unchanged fail-closed checks. Absent-property, null/empty/type errors, wrong identity, missing consent and representation drift belong to the separately reviewed focused unit tests, not additional real-Chrome runs claimed here.

## Evidence

| Artifact | SHA-256 |
|---|---|
| `runtime/legacy-chrome-results.json` | `3d7526e3e20a0ffc39939795cbfa9501805582590e8964419bb2aba90e8e07c3` |
| `runtime/native-wire-result.json` | `efb82cb1b3c0171244ed1f04c9c9582f7216ea13c3ffb6f76596a443c58c8063` |
| `runtime/synthetic-native-challenges.json` | `500f35d3ea325560651c5cc9fc1e62070daa5fb7b27566f6130b2051c85d8c55` |
| `run_legacy_chrome.py` | `b32220a42c00e5575a9b51c0e2133a71fa68334ba4d84a42ae702da0be4a3489` |
| `setup-legacy-seam.js` | `8afb3b8411734ec93487afd0601071843d869871752a9f92f8b4b2336843aa4c` |
| `check_native_wire.py` | `fbe10ba6fae00942be50b99aa5e9597c18ff2c78c4e1295e71bb82b37b6d46ff` |

Three actual screenshots are retained under `runtime/`: `01-legacy-ready.png`, `02-legacy-active.png`, `03-legacy-after-owned-restart.png`. The first and third were visually inspected in addition to the captured DOM/state assertions. This evidence does not claim a primary install, real native roundtrip, model import, working database retirement or owner-model fidelity.
