# SEARCHER P02 — Ripper failure map

Independent `p02_searcher`, gpt-6-astra/xhigh, Issue #11. Read-only exact-SHA GitHub audit at
`b6601ec028e41129d5fbf89d44597b29c80ab963`; no app launches or repository edits.
Coordinator-condensed report from the agent's returned Markdown.

| Claim | Source / evidence | Limit / gate |
|---|---|---|
| Historical actual Advanced capture | R1 job45cd6c3a-dbf2-4e1a-91f1-ae701ecffc01; GLB2336 bytes SHA `1f1a09502adf836c56c8e29011036dedfaff84a653310bec5f374f7ecf3be4ab`; P09.7 job931cad50-73ec-4573-add8-80d61daf76b8 SHA `0a18eb9a14492de5321f2c2137f6ab9c7de650c7f2984bd12685212666d1208f` | Independently rehashed archives; not a new P02 capture |
| Raw mesh/image binding | Both archived cubes have24 position/normal/UV rows,36indices, generator WebGL Ripper1.3.2 and a69-byte embedded BaseColor PNG matching sidecar `7d676548230a1511b73f2c54bcd15d8bfadf7c42a42b51e3dda958fbcbad546a` | Historical native8v/12tri/1component/6UVshells/12hardedges; source PNG means GPU readback, not arbitrary authored-image byte identity |
| Two-part historical capture | GLB4236 bytes SHA `d3bdf92c1e1fa195dfcbfc550193644bbf31c79a3760f22aebd686152394bb70`; second PNG `b9eeadb0f25fd531cd796c967d1501acab130103ca8cbb7492f78e9e15abf6f0` | Historical only; fresh two-part run required |
| Source cannot be inferred from generic failure | direct-bridge.js:start L220–256 checks health before acquisition, masks Clean acquisition exceptions | Distinguish health/auth, direct404/refused, capture timeout/readback using stage evidence |
| Context routing | direct-bridge.js:captured L201–217 addresses frame0; background registration L149–159 covers frames but strips origin frame/context status | Positive scope: owned continuously rendered top-frame WebGL. Iframe-only, worker-only and WebGPU unproven/HOLD |
| Exported NORMAL is insufficient provenance | vendor/webglripper.js L2936–2940 can compute missing normals; captureDraw L1826–1965 depends on recognized/readable attributes | Prove authored fixture buffers/shader bindings and all36corner matches |
| Texture reconstruction | vendor sampler reflection L1304–1312, slot ranking L851–871, readback L2045–2085 can omit unsupported/depth/integer/lost textures or reconstruct RGBA8 | Require material→texture→image bufferView and PNG SHA; shader fidelity PARTIAL, missing BaseColor HOLD |
| Transfer limits and engines | direct-page-bridge.js L17–24 selects Ripper/Basic/blob; Ripper L3383–3426 streams256KiB chunks within32MiB | No silent fallback; sequence/size/timeout failure HOLD |

Fresh QA must keep an allowlisted localhost fixture server alive through capture/handoff,
arm the early hook before reload, verify increasing real draw counter, preserve immutable
raw GLB+PNG, and separately test stopped direct source. Historical receipts are in
`P09_FINAL_R1_TEST_ARTIFACTS` and `P09_WORKING_MAYA_CUTOVER_EVIDENCE` at the pinned source.
