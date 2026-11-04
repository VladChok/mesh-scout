# P09 · UI simplification + Maya receiver · Report

**State:** LOCAL ALPHA / MAYA GUI HOLD  
**Source:** P08 QuickSetup artifact + bundled P07 WebGL Ripper v1.3.2  
**Build:** Windows x64 PE32+ user-level setup, stable extension ID  
**Git:** not merged; this P09 source bundle is not yet committed to the private GitHub repo.

## Implemented

- P09 Chrome compact UI: two main buttons, live model selector, Blender/Maya target selector. GPU/Network/advanced download actions retained but hidden.
- Maya P09 bridge: opt-in per-user userSetup bootstrap, 127.0.0.1:17556 exact origin + token shared with Native Messaging; 256 KiB chunks and source validations inherited from P06 receiver. Maya API timer dispatch on UI thread; HTTP threads do not call cmds.
- GLB/glTF/OBJ → Blender headless FBX for Maya, with original image encoded bytes preserved in sidecar. No JPEG recompaction in intermediate image assets. Explicit PARTIAL for FBX conversion fidelity and complex PBR material remapping.
- Blender addon compact default panel, full legacy tools preserved behind checkbox.
- Windows installer P09 opt-in Maya setup, backup of existing userSetup.py and owned-marker uninstall, no admin requirement.

## Tested in this environment

- 7 Node tests PASS (Native Messaging baseline + compact UI routing).
- 8 Python tests PASS (Blender addon static + Maya origin/token, loopback, byte-preserving image handling, converter validation).
- 3 Go native host tests PASS.
- Chromium popup render with stubbed extension APIs PASS: two main actions, one detected model, Maya/Blender target switching, no JS errors; `docs/P09-UI-tested.png` screenshot.
- Installer cross-built as Windows x64 EXE; ZIP and embedded payload verified. No actual Maya or Blender binary available in this runtime.

## HOLDs

- Windows installer run on user machine (including Steam Blender 5.2.3 compatibility).
- Real Maya 2026.3 `MTimerMessage`, FBX import, material assignment and shader graph, UV and geometry fidelity. Native Maya Bridge interface and source parsing should be treated as engineering prototype.
- 3D asset E2E in installed Chrome and Maya.
- Shader re-link for normal, ORM, roughness/metal, AO and complex materials.
- No guarantees of source topology, rig, animation or original GPU texture bytes.

**Approval:** No merge or public release before P09 GUI QA and user acceptance.
