# 🟣 FRIDAY · P09 P02 · RIPPER-FIRST CAPTURE → CLEAN MAYA

**User direction:** Prefer the WebGL Ripper Advanced path for everyday WebGL model capture; after capture, let our existing Clean Maya converter reconstruct welded editable topology, preserve UV shells and materials, and deliver the result in the user's **existing personalized Maya**.

**Status:** SOURCE UI FIX + TEST SPEC. This does NOT authorize changing the already-installed Mesh Scout extension or main Maya.
**Repository:** `VladChok/mesh-scout` · **branch:** `codex/mesh-scout-ripper-first-p02` · **base:** accepted UI P01 `codex/mesh-scout-popup-simplify-p01` (PR #7; SHA `054c4fddcb665c13b684f6c4f12e238e24f374e3`).
**Core source:** P09.7 working Maya branch, `PR #6` (personal static-asset MVP accepted).

## 0 · Actual discovered root of confusion

Current installed simplified popup had this behavior in `p09/payload/extension/direct-popup.js`:

```js
if (items.length===1) sel.value=items[0].url
```

That means **any single detected GLB/GLTF/OBJ/BIN/FBX** silently replaced the intended default `Текущая WebGL-сцена` with a direct network-file send.

The user's recent test had an **owned temporary HTTP server that was stopped**, leaving `sample-triangle.glb` in the detected-files catalog. The file is geometry-only with no proper UV/material/PNG. A send of that stale GLB is **not** an Advanced WebGL Ripper capture and is not a valid Clean Maya Import materials acceptance fixture. Do not conclude from that failure that Maya Bridge, Ripper or topology repair is broken.

The actual Advanced WebGL Ripper → Clean Maya pipeline already has real successful evidence, including a genuine one-shot send into the user's personalized Maya. We are changing **source selection UX**, not rewriting working backend.

## 1 · Target artist workflow

```text
WebGL scene drawn by permitted website
     ↓
WebGL Ripper (Advanced, default capture engine)
     ↓
Raw GPU captured GLB + embedded/reconstructed PNG + raw SHA/provenance
     ↓
Mesh Scout transport to localhost Maya Bridge
     ↓
Blender geometry topology adaptation (verified boundary-edge reconstruction)
     ↓
Maya Clean Import assembly (UV loops, hard normals, naming, pivot/origin)
     ↓
CapturedAsset_GEO + standardSurface + assigned BaseColor PNG
```

**User UI:** select `Текущая WebGL-сцена · WebGL Ripper` by default regardless of detected files; opt-in `Clean Maya Import` visible and previously stored value respected; `Отправить в Maya` is the single actual send action. `Найти на странице` arms/reloads early hook as before. The GPU capture engine in the active tab is shown accurately: if user manually switched to Basic GPU, dropdown must say `Текущая WebGL-сцена · Basic GPU` instead of lying that Ripper is active.

**Direct-file fallback**: GLB, GLTF+BIN and OBJ are still permitted **only when the user explicitly chooses one from the dropdown**. Do NOT attempt to route arbitrary network assets through WebGL Ripper automatically: a file may not be rendered via WebGL at all and may be stale or lack embedded textures. DO NOT silently jump from failed Ripper to Basic/direct-file Send, because that can change provenance and expected quality.

## 2 · Source patch already prepared

- `p09/payload/extension/direct-popup.js`: `GET_STATE` selector always defaults to empty-valued current WebGL scene; preserve a user-selected file only when still present; include active engine in signature/label; **remove auto-selection of sole detected file and `choose` placeholder for multi-file case**.
- `p09/tests/test_p01_popup_behavior.cjs`: assert default current WebGL selection with one/two GLBs, safe fallback on stale selection, explicit direct selection still works.
- `p09/tests/p01_popup_chrome_qa.py`: assert actual browser default and direct-file override explicitly; fixture receipt/screenshot tests still apply.
- No changes to `direct-bridge.js`, `background.js`, `ripper-bridge.js`, Maya Python modules, pair/native/manifest permissions or installed files. Advanced already is the default in `background.js` `blankState.engine='ripper'`.

## 3 · Required QA before UI adoption

Run in an **isolated Chrome QA profile** and owned localhost pages with the server kept alive until terminal receipt:
1. One detected geometrical file `sample-triangle.glb` with **no UV/texture** does NOT override default Ripper capture source. Explicitly selecting it routes direct and may give proper `CLEAN_HOLD`; never false CLEAN_PASS.
2. Multi-file catalog (GLB/GLTF/OBJ) defaults to current WebGL scene. An explicitly selected valid file remains selected through GET_STATE polling; removed/disappeared file reverts to current WebGL source.
3. Advanced Ripper capture on an **actual WebGL-rendered textured UV-seam cube**: generated source GLB contains geometry, face-corner UVs, normals and readable PNG; actual running Maya Clean importer yields one connected 8v/12tri/6UVshell/12hard-edge mesh, bottom-center pivot/world zero and SHA-verified sRGB BaseColor. Reuse P09.7/R1 runtime fixtures and receipts where appropriate, but **one new real browser run must be separately authorized if targeting primary Maya**. The default UX regression can be tested with an isolated QA receiver instead.
4. When user chose Basic GPU explicitly, label must say Basic. No automatic engine reset or site reload during send; changing engine intentionally still uses existing Advanced/Basic state machine.
5. Missing active WebGL context / source server 404 / missing UV or PNG must be reported honestly (source unavailable vs insufficient source attributes), not silently patched with fake UVs, flat color and `CLEAN_PASS`. Do not guarantee every website has recoverable texture data or original source topology.
6. Test Find arms + reloads, Send calls right engine for current scene (empty URL), direct-file route sends URL only after manual selection, busy lock remains, no duplicate clicks, no leak of private origin/token in popup statuses. Verify Chrome 370px viewport/keyboard and all advanced tools.
7. Run Node P09 + legacy regressions, source JS syntax, **Windows CI** and if code changed related source Maya tests; verify exact source diff and pinned SHA.

**Do not** use the user's expired 628-byte triangle as a Clean acceptance fixture; for that path an online owned server + UV/PNG model is needed.

## 4 · Installation and safety boundary

This is a separate UI P02 milestone. **Do not modify the owner's current Chrome extension or Maya until P02 source/isolated Chrome QA is accepted and the owner separately approves a hash-guarded UI-only update.** The current installed P01 is accepted with limits, and the main Maya + Bridge is already functional with the older proven route. Preserve extension ID/pair/NativeMessaging/permission schema; no broad Windows ACL reset or direct Chrome storage mutations.

Future update must capture all four UI-file original DACL metadata **before** any replacement; never repeat the staging-ACL incident. Use the conservative proven same-directory inheritance approach, exact backup/SHA/ACL afterchecks and the supported single-extension reload. No installer, merge or public release.

## 5 · Final handoff / acceptance

Deliver `p09/P09_RIPPER_FIRST_P02_QA_REPORT.md`, real isolated Chrome screenshots/trace for default Ripper and explicit-file fallback, exact Node/CI counts, and a concise decision about whether a new live source capture is needed.

**Expected:** `RIPPER_FIRST_SOURCE_UI_QA_PASS` if default selection and safe fallback actually verified; full `PRIMARY_WEBGL_E2E` remains only the earlier accepted P09.7 result until a separately approved new Send occurs.

**Final product principle:** capture rendered WebGL through Ripper whenever present, then assemble via Mesh Scout Clean Import. Never pretend a stale/downloaded geometry-only GLB came through the Ripper pipeline.
