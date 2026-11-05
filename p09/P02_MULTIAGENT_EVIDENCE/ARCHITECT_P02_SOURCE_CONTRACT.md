# ARCHITECT P02 — source contract

Independent `p02_architect`, gpt-6-astra/xhigh, Issue #13. Design review PASS; runtime gates open.
Exact GitHub source pin b6601ec028e41129d5fbf89d44597b29c80ab963, baseline06ea26b4fe78ebb3be846f390267589211e29e06.
No source writes/app launches/tests by this agent. Coordinator-condensed returned report.

```text
Open/poll → current scene, active engine label
  Find → early hook → reload → armed
  Explicit Basic → Basic hook/reload → current scene labelled Basic
  Explicit file → retain exact URL while present
    file removed before poll → visible current-scene reset, no automatic Send
    removed after click → worker rejects URL; never replaces submitted source
Send once → lock → worker validation → Bridge health → capture/exact file acquisition
  acquisition failure → terminal source reason, no fallback
  acquisition OK → hash-checked upload → terminal receipt / Clean PASS or HOLD
```

| Gate | Required / implemented limitation |
|---|---|
| Default/manual source | direct-popup.js L38–50:0/1/many files keep value empty; explicit selection retained; Basic label honest. Vanished reset is specified, not a regression |
| Engine | background.js L11–23 fresh engine Ripper; legacy invalid/missing stored engine normalizes Basic without explicit choice (gap). No Send-driven engine reset/reload |
| Direct source | GLB/glTF dependencies/OBJ dependencies manual; BIN resolves only explicitly linked metadata/sniffed GLB; arbitrary FBX HOLD; worker rejects vanished submitted URL |
| Busy/receipt | direct-popup.js L59–74 locks target/source/Clean/Send; started:true is dispatch only. Delivered Clean requires status=done, CLEAN_PASS, clean_delivered=true and rollback NOT_REQUIRED |
| GPU provenance | Live owned top-frame fixture, real draw, preserved raw GLB and embedded/readback PNG, actual shader normal/UV buffers and all36corner comparisons. NORMAL accessor or vendor generator alone insufficient |
| Failure map | Separate unarmed/no context/no draw/readback, stale source, missing attributes, receiver health/auth, upload/commit/poll and cleanup HOLD. Pinned generic Clean catch currently hides distinctions |
| Native geometry | Exact captured GLB through existing pipeline;8v/12tri/1component/6UVshells/12hardedges, zero boundary/nonmanifold edges; UV1e-5, normaldot>.9999, documented V convention |
| Placement | Bbox minY0 and centerXZ0, rotate/scale pivots0 within.001cm, TR0/S1, clean_GEO/no compensation or FBX debris |
| Material/safety | Assigned SG and file→standardSurface BaseColor sRGB; file exists and SHA equals captured image. Sentinel UUID/hierarchy/world/local matrices/mesh/material graph unchanged |
| Negative outcome | Missing UV/normals→CLEAN_SOURCE_ATTRIBUTES_HOLD; ambiguous weld→TOPOLOGY_WELD_HOLD; missing/unverified PNG→MATERIAL_HOLD. No fake UV/flat-color CLEAN_PASS; uncertain cleanup→CLEAN_ROLLBACK_HOLD |

Source UI mocked receipt tests, real GPU capture, native mayapy conversion and a full GUI
Chrome→Maya transfer are separate gates. If capture and DCC stages pass separately, report
that exact scope and fresh GUI E2E NOT_RUN. Existing R1/P09.7 primary results stay historical.
