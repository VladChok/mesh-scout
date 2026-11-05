# P03 Review → Maya; P04 FORGE boundary

Scope: source-only personal workflow under Issue #21. Installed P02, the working Maya profile and `VladChok/maya-toolkit` are outside this change. No public release or installer adoption is authorized.

## Existing viewer, one selected payload

The compact popup's Maya/current-Ripper-scene action opens the existing WebGL Ripper v1.3.2 Preview. It captures once. Selection, All/None/Invert and thumbnails remain in the vendored MIT viewer. Its Maya action exports that selection once, without centering, camera export or a download. Download GLB and Cancel remain separate actions. The P02 quick send, Basic and explicit Network-file paths remain available.

The viewer runs in website MAIN world. Its Maya action **stages**, and cannot authorize an import. A second, extension-origin page shows the selected mesh/triangle/texture counts and extension-computed GLB SHA. Only that page's explicit Clean or acknowledged Raw action can invoke the receiver. This extra confirmation is intentional; neither a closed shadow root nor `Event.isTrusted` is an authentication boundary against a website.

The isolated adapter binds a private UUID to Chrome's tab/frame/document ID before dispatching the public wire rid. It exposes neither the private session ID nor the bearer to MAIN. Chunks are sequential, at most 256KiB, at most 32MiB total. Names/counts remain untrusted, bounded metadata. Current safe envelope: up to128 selected meshes,2m declared triangles,150 declared textures; sanitized selection JSON at most7000 UTF-8 bytes within the receiver's8KiB provenance envelope. The generated GLB must contain one mesh/triangle primitive per selected draw mesh. External GLB resource URIs are rejected; no dependency fetch happens during confirmation.

Extension-origin IndexedDB stores one active immutable selected GLB and SHA; it does not put32MiB into Chrome's10MiB session-storage quota. Capture/review expiry is20min, chunk transfer120s, staged review10min. No DCC health/upload request occurs while selection is being reviewed. Source reload/navigation/back-forward/pagehide invalidates the session; a document-targeted isolated PROBE is required again before Send.

The mode claim is committed before any receiver I/O. Clean and Raw cannot overlap. An explicit Raw attempt may reuse the exact staged bytes after a confirmed Clean HOLD with verified rollback; there is no fallback. Unknown delivery/cancellation or a service-worker interruption after claim blocks retries and new reviews indefinitely until separate local reconciliation. TTL must never erase an unresolved import. Cancellation may say cancelled only when no import began or the receiver confirms cancellation; it never proves rollback merely from HTTP200.

## Clean and Raw results

Clean retains existing strict topology/material/UV/pivot/scene checks. Ambiguous topology remains `TOPOLOGY_WELD_HOLD`. Raw uses `maya_mode: raw_preserve`, requires the receiver's `maya_raw_preserve_v1` and `review_provenance_v1` features, and never sets `clean_maya:true`. Old receivers HOLD before upload. Raw validates supported static triangle GLB, preserves parts/source placement/UV/normals and available BaseColor PNG, verifies the actual Maya result and pre-existing graph, and rolls back its own nodes if verification fails. Its only positive status is `RAW_IMPORTED_WITH_WARNINGS`; FBX and supported-material limits remain explicit. Missing attributes are not fabricated. Source GLB bytes and their SHA remain unchanged in job artifacts.

## Future P04 FORGE adapter — contract only

No FORGE imports, CLI invocation, credentials, private-repository edits or repair occur in P03. A later, independently authorized adapter may emit this versioned, closed record after verifying the real local receiver receipt:

```json
{
  "schema": "mesh-scout-forge-handoff/v1",
  "local_job_uuid": "<receiver job UUID>",
  "source_glb_sha256": "<64 lowercase hex>",
  "receipt_sha256": "<SHA-256 of exact UTF-8 receipt file bytes>",
  "capture_engine": "webglripper-1.3.2",
  "selected": {
    "indices": [0],
    "names": ["Owned Cube"],
    "mesh_count": 1,
    "triangles": 12,
    "texture_count": 1
  },
  "maya_mode": "clean",
  "import_status": "CLEAN_PASS"
}
```

The receiving local adapter resolves the UUID under its configured trusted import root, rejects reparse/escape paths, hashes the **actual preserved original GLB and actual receipt file**, verifies their association and terminal delivery status, then supplies them to existing FORGE `diagnose` read-only. The browser must not provide arbitrary filesystem paths, commands, executables, shell text, bearer tokens or source URLs. Selection is declared metadata, not independent proof of source authenticity. Raw status remains `RAW_IMPORTED_WITH_WARNINGS`; HOLD/unknown never becomes a successful handoff. SHA of an in-memory JSON reserialization is not receipt-file SHA.

FORGE profile HOLD on unsupported complex assets remains intact. Repair, retopology, welding, saving and any broader acceptance require separate exact owner approval at P04. This document is a proposed interface, not a claim that FORGE accepted an asset.
