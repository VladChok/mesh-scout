# P07 · WebGL Ripper integration — provisional report

Date: 2026-10-30  
Base: P06 head cadce7a2da1a03a378897424fd18ff05968e280d  
Upstream: int3re/WebGLRipper v1.3.2 (MIT), source pinned to release tag  
Branch: codex/p07-webglripper-advanced-20261030  
**Overall: INTEGRATED IN SOURCE / E2E HOLD.**

## Implemented
- Vendored upstream WebGL Ripper capture engine and viewer, upstream MIT notice preserved.
- Explicit **Basic / Advanced** switch with single capture engine per new document, origin-scoped injection at document_start.
- Advanced Ripper preview and pick mode controls from Mesh Scout popup.
- Direct GLB pass-through to the **existing P06 Blender Bridge** via acked 256KiB chunking with 32MiB limit and source URL sanitization. The receiver and Blender add-on remain unchanged.
- Direct mode opts out of WebGL Ripper compact JPEG/quantization. Normal native download mode preserved.
- Existing source-model, BLOB, network, downloads and Basic GPU paths remain wired.

## Not yet proven
- Real installed Chrome P07 extension with actual complex WebGL scenes and Blender 5.2.x GUI import.
- Advanced raw textures/materials UV fidelity across independent sites and shaders.
- Long pick / timeout / MV3 worker wakeups; top-frame / iframe behavior.
- Memory pressure with up to 32 MiB of reconstructed GLB.
- The P06 receiver still limits package size and source codecs (Draco/KTX2/WebP hold).

## Verification
- GitHub Actions CI PASS on 2026-10-30: JavaScript syntax check + **45 Node tests** + **26 Python tests** + all three installable ZIPs built. Evidence: https://github.com/VladChok/mesh-scout/actions/runs/41034341888 . Also fixed Linux loopback TIME_WAIT restart without reducing Windows exclusive bind.
- Passing CI proves compatibility of existing parsers, adapters, and build. It is not real WebGL Chrome/Blender GUI proof.
- Additional real **Chromium SwiftShader WebGL2 engine-only smoke PASS**: generated 2-mesh/2-PNG GLB, then click-picked single-mesh/1-PNG GLB, independently parsed and validated through the P06 receiver. Evidence and hashes: [docs/evidence/P07_ENGINE_SMOKE.md](docs/evidence/P07_ENGINE_SMOKE.md). This does **not** count as installed-extension / Blender GUI E2E.
- **Do not mark PASS for Chrome/Blender E2E without fresh screenshots, scene report, receipts and source hash comparisons.**
- Build and smoke test instructions: docs/P07_SETUP.md. Real Windows GUI verification task: docs/P07_CODEX_GUI_QA.md.

## Acceptance proposal
Move to product trial only after Codex/owner runs P07 setup on Windows, captures a textured WebGL2 model, sends it directly to existing Blender, validates Shader Editor/UV/mesh counts and shows no Downloads intermediate. Preserve P06 Draft PR and release as rollback.
