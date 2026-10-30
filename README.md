# Mesh Scout × 3D Extractor · P06

Two Chrome interfaces, one opt-in Blender bridge. Select a network model and click **В Blender** to import its original geometry, UVs, materials and supported textures into the open scene. There is no STL/3MF intermediary and no source-image recompression.

- `extension/`: Mesh Scout, network/BLOB capture and experimental WebGL GPU capture.
- `extractor-extension/`: Extractor Models/Network interface and retained manual exports.
- `blender/mesh_scout_bridge/`: the only shipped receiver, `127.0.0.1:17553/v1`.
- [Setup and limits](docs/P06_SETUP.md), [verified report](P06_REPORT.md), [protocol](BRIDGE_PROTOCOL.md), [licenses](THIRD_PARTY.md).

Build installable ZIPs with `python tools/package_release.py`. Run `node --test tests/*.test.cjs` and `python -m unittest discover -s tests -p "test_*.py" -v`. Python and Node tests require no Blender installation. Fixture generation additionally uses Pillow; headed browser QA uses Playwright, installed Chrome, and Blender.

The previous source baseline is preserved on `baseline/p05-v13`; P06 is developed on `codex/one-click-blender-p06-20261030`. No automatic merge. User models, pairing credentials, browser profiles, original downloads and local `.blend` proofs are excluded from Git.

## P07 Alpha · Advanced WebGL Ripper

P07 is a **stacked experimental branch** on top of P06. It vendors the MIT-licensed [WebGL Ripper v1.3.2](https://github.com/int3re/WebGLRipper/releases/tag/v1.3.2) engine and preview, with an explicit Basic / Advanced selector in the Mesh Scout popup.

- **Basic** remains the P06 native GPU capture.
- **Advanced** injects the Ripper capture engine at `document_start` instead of Basic hooks on new documents, so both engines do not hook the same frame. Changing the selector reloads the page.
- **⬢ ОТПРАВИТЬ В BLENDER** in Advanced mode sends an uncompressed GLB directly through the unchanged authenticated P06 bridge to the running Blender. Source file download modes remain available.
- **◈ Предпросмотр** opens the Ripper selection viewer and saves a GLB through Chrome, compatible with manual Blender import.
- **⬢ Выбрать объект → Blender** arms Ripper's click-to-pick mode, then sends just the selected object over the direct bridge.
- P07 fixes the previous corrupted Russian metadata in Chrome's extension details.

**Install and known limitations:** [docs/P07_SETUP.md](docs/P07_SETUP.md).  
**Status:** [P07_REPORT.md](P07_REPORT.md): source-integrated; real Chrome + Blender E2E **HOLD** pending user/Codex run. The P06 release and Blender receiver remain the baseline.
