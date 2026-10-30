# P07 ALPHA · Advanced WebGL Ripper → Blender

**Prerequisites:** Mesh Scout P07 Chrome extension from the P07 draft branch, and the existing P06 Blender Bridge add-on from the verified P06 release. P06's Bridge stays on `127.0.0.1:17553`, opt-in only. Do not install a second competing Blender receiver.

## Install
1. Keep a backup of the P06 unpacked extension folder and leave its Draft PR unchanged.
2. Disable any separately installed WebGL Ripper extension while testing P07: the engine is already bundled and parallel copies can hook the same page. Build the P07 extension ZIP via `python tools/package_release.py` on the P07 branch, or use the source `extension/` folder via `chrome://extensions` → Load unpacked.
3. If Chrome assigns a new extension ID because the unpacked folder changed, pair the new ID in Blender: `N → Mesh Scout → Pair Extension`. Paste token into Chrome and choose Start Bridge.
4. Open a 3D page. In Mesh Scout, set **Движок WebGL → WebGL Ripper (Advanced)**. The tab is reloaded to install the engine before site scripts. On the first run, wait for the model to render.
5. Click **⬢ ОТПРАВИТЬ В BLENDER** with current WebGL scene chosen to stream the Advanced GLB directly into the running Blender. The captured scene should appear as a new collection; no Downloads intermediate.
6. For selection, click **⬢ Выбрать объект → Blender** and click an object on the page. For visual selection of multiple meshes instead, click **◈ Предпросмотр и скачать GLB**, select the meshes in Ripper's preview and download; P06 Blender watcher can import that file.

## Basic vs Advanced
- Basic mode retains the P06 `gpu-hook.js` and direct bridge.
- Advanced mode loads vendored WebGL Ripper v1.3.2 at `document_start` and **does not** load the Basic GPU hook on new documents. Both cannot control the same frame.
- Switch modes through the selector; Chrome reloads the page. Stop Capture unregisters the page hooks; in Advanced mode it also reloads to remove active hook code.
- URL/BLOB detection and source-based GLB/glTF/OBJ transport remain available in either mode.
- Direct transfer forces GLB, `glb_compact=false` (no quantization/JPEG compact export), and `show_preview=false`. Choosing a model URL in the dropdown still imports that exact source file rather than GPU capture.
- Ripper's preview/download is separate and retains upstream behavior; it may save a GLB to Downloads. The P06 Blender watcher imports it only if the user has enabled watcher and the filename/pattern is compatible.
- Only pages where the user has permission to capture/reuse assets. No auth/DRM bypass.

## Known limits and test gate
- **Alpha, not GUI-verified yet.** CI/static tests are not a substitute for real Chrome + Blender on the user's Windows.
- Chrome MV3 background processing and long user pick sessions require a real end-to-end stability test.
- Origin-scoped Chrome dynamic registrations affect freshly loaded documents on the same site origin, not exclusively the selected tab. Other tabs on the same origin should be reloaded or kept outside the test.
- Direct Blender transport caps **32 MiB** (generated GLB including PNGs). Over the cap, use upstream Ripper download mode and import manually or through a watcher.
- No WebGPU, OffscreenCanvas in Web Workers, skeleton or animation extraction. WebGL2 poses may bake to mesh; rig remains absent. P06 Blender Bridge still rejects some compressed GLB extensions, and advanced GPU textures are reconstructed, not original network image bytes.
- Some pages with CSP, unusual shaders, draw-call formats or iframes may not capture. Direct path currently targets top frame.
- Security: only 127.0.0.1 + paired Chrome ID/token; no request can originate from a website without an explicit extension action.
- Release gate: real Chrome 155 / Blender 5.2.x, GLB with texture/UV, WebGL1/2, pick, source mode fallback, 2+ materials, unknown formats, 32MiB boundary, browser reload/unload, cleanup/unpair. Status P07 E2E HOLD until screenshots/receipts prove it.

## Rollback
Disable the P07 unpacked extension in chrome://extensions; re-enable the preserved P06 unpacked folder, re-pair the P06 extension ID if necessary, reload the 3D page. P06 source and its Blender add-on are unchanged by this PR.
