# P07 engine-only WebGL2 smoke · 2026-10-30

**Scope:** real Chromium with SwiftShader WebGL2 in an isolated automation session, **not** a Chrome-installed extension or a Blender GUI session. Navigation to localhost and data URLs was blocked by the test environment administrator, so this test used an `about:blank` document, `page.set_content`, and loaded the vendored engine before creating WebGL context. The synthetic scene was rendered using ordinary WebGL2 drawElements, two differently-colored RGBA8 2x2 textures and per-draw model transforms.

**Engine tested:** `extension/vendor/webglripper/webglripper.js`, WebGL Ripper v1.3.2 plus P07 direct GLB adapter.

## Observed PASS

1. On capture command `webglripper:page` with 36-character `bridgeRid`, engine reports `waiting → capturing → exporting → done`, and records **2 meshes / 2 GPU textures / 2 draw calls**.
2. Direct GLB chunks streamed through `meshscout:direct-data`, acknowledged by `meshscout:direct-read`; no intermediate download.
3. GLB output: **2,944 bytes**, **2 meshes / 2 materials / 2 PNG images / 2 textures / 2 nodes**. Independent trimesh parser: **8 vertices / 4 triangles**. Embedded PNGs are valid 2x2 red and green textured images. P06 Blender Bridge `receiver.validate_glb`: PASS.
4. Pick command `webglripper:page` with `bridgeRid`, mouse click left quad: **1 mesh / 1 material / 1 PNG texture**; GLB **1,684 bytes**. Independent trimesh: **4 vertices / 2 triangles**. P06 receiver validation: PASS.
5. Neither run produced JavaScript page errors.

### Reproduction artifacts

`ripper-direct-capture.glb`: SHA-256 `c953fdcd43572eff73836492255d789d708c89c9f08f0ec446dfa2181be554f4`  
`ripper-direct-picked.glb`: SHA-256 `1b3605099a7ab67cd225c0c8c57a0875db3e8ef86a55b47cf04267021d0a1708`

These are synthetic QA outputs in the local ChatGPT test session, **not** uploaded into source Git; they can be regenerated from WebGL fixture and code.

## Remaining HOLD

- Real installed Chrome extension UI and MV3 service worker transferring bytes from page to receiver.
- Actual Blender 5.2.3 UI import and shader/UV verification.
- Complex 3D websites, third-party materials, WebGL1, skinned characters, 32MiB cap, tab navigation, iframe, multi-tab registration and 60-second click delay.

**Verdict:** engine-only Chromium WebGL2 smoke **PASS**; P07 end-to-end product gate **HOLD**. Do not promote to release or merge P07 until real Windows GUI evidence is recorded.
