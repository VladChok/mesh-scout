# CODEX / P09 · Windows Maya & Blender release gate

**Status: ALPHA / GUI HOLD.** Do not merge P07/P08/P09 or call this release verified until real Windows E2E passes. Preserve user's open Maya/Blender projects and existing Mesh Scout P08.

## Inputs

- P09 source bundle, `MeshScout-Setup-P09.exe`, and README_RU.md (user-provided local archives).
- Parent context: `VladChok/mesh-scout` P07 Draft PR #3, P06 Draft PR #1, P08 issue #4.
- Maya 2026.3, Blender 5.2.3 Steam, Chrome 155 as available on owner machine.

## Required verification

1. **Installer:** install as ordinary user, no admin. Note existing P08 config and ID; verify exact extension ID stable, Chrome asks at most one `Load unpacked` approval, no secret manually pasted.
2. **Maya startup:** back up existing `userSetup.py`, opt-in to Maya bridge, confirm it registers `127.0.0.1:17556` on launch; decline option must not write userSetup; uninstall removes only its exact marker. Existing user scripts must remain byte-for-byte intact outside P09 block.
3. **Blender startup:** existing autostart on `127.0.0.1:17553` still works; addon UI collapsed by default. No unsaved project overwrite. Error paths for occupied ports and Steam Blender extension installer.
4. **Chrome UI:** new two-action quick flow. Switch Maya ↔ Blender without repeated pairing. Verify model dropdown, Basic/Advanced, multiple models, BIN + glTF association, Network diagnostics hidden, no chrome.runtime exceptions.
5. **Maya import:** send source GLB+PNG, external glTF+BIN+PNG, OBJ+MTL+PNG, GPU GLB to Maya. Verify hierarchy/mesh count, UV sets, scale, orientation, albedo and shader graph, material names, original image SHA256, receipt and preserved source files. Mark missing normals/ORM and geometry differences PARTIAL instead of fabricating PASS.
6. **Blender regression:** original exact GLB/glTF dependencies directly to open Blender, two PBR textures and WebGL Ripper pick. Compare UV and Shader Editor to P06 results.
7. **Security:** wrong token/origin, website POST, malformed GLB/ZIP, traversal, size caps, Maya/Blender offline, stop/unload, scene preservation, source images never re-encoded.

## Deliverables

- `P09_GUI_REPORT.md` with versions, commands, tests, hashes, screenshots, PASS/PARTIAL/HOLD per scenario.
- Small auditable fixes on **isolated** branch and Draft PR, not default branch. Separate release installer from experimental Maya adapter until Blender regression and Maya E2E validated.
- Include functional uninstall/repair evidence, known limitations and rollback to P08.
