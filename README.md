# Mesh Scout × 3D Extractor · P06

Two Chrome interfaces, one opt-in Blender bridge. Select a network model and click **В Blender** to import its original geometry, UVs, materials and supported textures into the open scene. There is no STL/3MF intermediary and no source-image recompression.

- `extension/`: Mesh Scout, network/BLOB capture and experimental WebGL GPU capture.
- `extractor-extension/`: Extractor Models/Network interface and retained manual exports.
- `blender/mesh_scout_bridge/`: the only shipped receiver, `127.0.0.1:17553/v1`.
- [Setup and limits](docs/P06_SETUP.md), [verified report](P06_REPORT.md), [protocol](BRIDGE_PROTOCOL.md), [licenses](THIRD_PARTY.md).

Build installable ZIPs with `python tools/package_release.py`. Run `node --test tests/*.test.cjs` and `python -m unittest discover -s tests -p "test_*.py" -v`. Python and Node tests require no Blender installation. Fixture generation additionally uses Pillow; headed browser QA uses Playwright, installed Chrome, and Blender.

The previous source baseline is preserved on `baseline/p05-v13`; P06 is developed on `codex/one-click-blender-p06-20261030`. No automatic merge. User models, pairing credentials, browser profiles, original downloads and local `.blend` proofs are excluded from Git.
