# P06 setup

1. Build or use the supplied `MeshScout-v0.6-P06.zip` / `3DExtractor-P06.zip` and `mesh_scout_blender_bridge_addon.zip`. Unpack the desired Chrome ZIP, enable Developer mode at chrome://extensions and Load unpacked. Both interfaces use identical shared transport modules; the build verifies their equality.
2. In Blender, install the addon ZIP through Preferences → Get Extensions → Install from Disk. The receiver starts OFF. Open N → Mesh Scout. If another bridge already owns port 17553, stop that bridge in its owning Blender before starting this one. P06 refuses to share an occupied port, including on Windows. Do not close an unsaved scene to resolve a port conflict.
3. Copy the extension ID shown in its popup to Blender, click Pair Extension, paste the copied pairing code into the popup, save, then Start Bridge. Pair one interface at a time: pairing a different ID rotates the token and stops the receiver. No website origin is accepted.
4. Open a model page. Select the model when multiple models exist, then click В Blender. Import occurs in the existing scene, in a source-labelled collection. The scene is never saved automatically. Missing textures produce PARTIAL, not a false success.
5. Originals and `receipt.json` remain in the folder shown in the Blender panel, default `Documents/MeshScoutImports/<job-id>/`. The receipt records job ID, payload/file SHA-256, meshes, vertices, triangles, UV layers, materials, images and links. Packing external images is enabled by default and can be disabled; embedded GLB images may inherently remain packed. Keep originals even if packing is disabled. Remove last import removes only the last imported collection's objects; originals remain.
6. Stop Bridge when finished. Existing manual downloads, GLB frame capture, watcher and CLI conversion remain available. Direct transfer does not use the Downloads folder.

## Source policy and limits

Direct transfer uses credential-free HTTP(S), no referrer and rejects redirects. Dependencies must use the current page origin or one of at most eight owner-entered exact HTTPS origins. Add a CDN only when you trust it. Private/local IP literals, local DNS suffixes, embedded credentials and common signed/token query parameters are rejected. A local demo may fetch only its exact own localhost origin. The browser performs DNS resolution; this is not a DNS-pinning proxy, and arbitrary hostile DNS/CDNs are outside the verified security boundary. No claim of universal DNS-rebinding protection is made.

32 MiB total package, 150 files, 256 KiB chunks, five pending jobs, bounded metadata/accessors, 4096-pixel image side and 16 MiB decoded image budget per image; 64 MiB decoded image budget per package. Persistent storage stops at a 2 GiB soft quota or under 100 MiB free disk. No automatic deletion of preserved originals.

GLB is validated by signature/version/length. `.bin` containing GLB is accepted. A raw BIN is usable only through an observed glTF explicitly referencing its URL; a similarly named sibling is insufficient. Other BIN fails with `BIN_NEEDS_GLTF_METADATA`. Original glTF/OBJ/MTL text is retained separately as passive `.source` files while the imported copy has logged package-local URI rewrites.

PNG/JPEG are supported; WebP and KTX2/BasisU are HOLD for direct transfer. Draco and meshopt direct import are explicitly HOLD pending codec-specific real fixtures. Legacy manual converter libraries are retained, but their presence is not proof of direct codec support. Arbitrary FBX direct transfer is HOLD because external FBX paths are not validated by this receiver; the supplied owner FBX was independently tested with Blender's native importer and image search disabled.

GPU capture is an additional PARTIAL fallback: reconstructed geometry and PNG readback, not original network bytes. Unknown sampler semantics, unsupported/compressed textures, instancing, skin/animation and WebGPU are not certified. Missing textures and unsupported readbacks remain visible warnings. Blender retains AO in its glTF export group rather than the rendered Material Output; P06 reports an unlinked retained texture and PARTIAL in that case.

## Reproduce GUI QA

Use isolated Chrome profiles and Blender config/extensions directories, never the user's profile. Start `demo/demo-server.py` on 8765. Copy the desired extension into an ignored `qa-work` folder and replace only the receiver port in its `direct-bridge.js` with 17555. Production packages remain on 17553. Set `NODE_PATH` to the available Playwright installation and `MESH_SCOUT_QA_EXTENSION=qa-work/extension-test` for `tests/p06-real-chrome.cjs`.

After the browser harness writes `qa-work/qa-pair.json`, start **GUI** Blender with `--factory-startup --disable-autoexec --python tests/p06-real-blender.py`, isolated `BLENDER_USER_CONFIG` and `BLENDER_USER_EXTENSIONS`, `MESH_SCOUT_QA_PORT=17555`, and `MESH_SCOUT_IMPORT_ROOT=<repo>/qa-output/originals`. For the second frontend use `tests/p06-extractor-chrome.cjs` and `qa-work/extractor-test`. Set `MESH_SCOUT_TEST_FBX` only to an owner-provided copy when running the optional FBX test. The QA scene can be explicitly saved as evidence; the product import does not save it.

Review screenshots and receipts, then run `python tools/verify_p06_evidence.py`. Stop only processes started by the QA run. Existing listeners and unsaved user scenes must remain intact. `tests/p05-*` is historical P05 evidence scaffolding; use P06 harnesses for this release.
