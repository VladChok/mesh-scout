# P07 · Codex Windows GUI QA handoff

**Inputs:** https://github.com/VladChok/mesh-scout/pull/3 and P06 Draft PR #1.
**Status:** WRITE ACCESS ALLOWED ONLY IN P07 task branch; no merge or deploy.
**Goal:** verify the already-integrated WebGL Ripper engine and Blender bridge on real Windows Chrome 155 + Blender 5.2.x.

## Setup / safety
1. Read `P07_REPORT.md`, `docs/P07_SETUP.md`, `extension/vendor/webglripper/INTEGRATION.md`.
2. Check GitHub Actions P07 CI and build `python tools/package_release.py`. Install P07 `MeshScout-v0.7-P07.zip` (unpacked) in isolated Chrome profile and P07 Blender add-on ZIP in isolated Blender config. Keep existing P06 extension, browser profile, user scene and port 17553 untouched during QA.
3. Use test port 17555 only in ignored copies of extension/receiver. No changes to shipped port 17553. Pair exact new extension ID. Never store test tokens in Git.
4. Disable the standalone WebGL Ripper extension in the isolated QA profile: P07 vendors the engine already, and two simultaneously installed Ripper instances would hook the same page.

## Required GUI evidence
- **Advanced direct**: open `demo/gpu-textured-cube.html`, select WebGL Ripper (Advanced), let the page reload, choose current scene and click `⬢ ОТПРАВИТЬ В BLENDER`. Capture Blender Outliner + Shader Editor + UV. Verify mesh count, texture linked, PNG color space, coordinates and absence of Downloads GLB. Save neutral receipt and screenshots.
- **Pick-to-Blender**: make or use a local fixture with two separately textured meshes. Press `⬢ Выбрать объект → Blender`, click one mesh and verify that only the chosen mesh arrives.
- **Preview and fallback watcher**: click `◈ Предпросмотр и скачать GLB`, choose meshes in Ripper UI, download. Verify that only newly downloaded `webglripper_*.glb` is discovered by Blender watcher when it is explicitly enabled. Do not touch old downloads.
- **Mode switching**: Basic → Advanced → Basic, each switching and reloading correctly, no double hooks, imported hierarchy stable, original network GLB/GLTF+BIN paths still work.
- **Failure / security**: Blender offline, invalid token, 32 MiB generated GLB bound, no WebGL draw calls, canvas in iframe, repeated capture, stopping and closing receiver, partial texture readback. No website-triggered unauthorized import.
- **Fidelity**: verify Advanced `glb_compact=false`; no JPEG-based compact export; record recovered GPU PNG as reconstructed, not original bytes. Compare UVs and PBR material slots with a known permitted source.
- **Browser lifetime**: validate pick session with 20–60sec user delay; record any MV3 service worker suspension or timeout (HOLD if unreliable). Test 2+ materials, WebGL1/2, skin pose caveats.
- **No code changes to user scene**: check Camera/Cube/Light survive, no autosave, original files preserved.

## Output
`P07_GUI_REPORT.md` with PASS/PARTIAL/HOLD per scenario, screenshots, exact Chrome and Blender versions, source URLs sanitized, receipt JSON and SHA256 of test artifacts. If defects are found, fix them in the same P07 Draft PR with small auditable commits, rerun CI and keep the PR Draft. **Do not merge or announce GUI PASS without real evidence.**
