# WebGL Ripper v1.3.2 · Mesh Scout P07 adapter

Upstream: https://github.com/int3re/WebGLRipper/tree/v1.3.2
Release: https://github.com/int3re/WebGLRipper/releases/tag/v1.3.2
License: MIT (original copyright 2021 Rilshrink, retained in LICENSE).

Copied source:
- webglripper.js: upstream GitHub blob SHA 00f8bd537e51f69620da60c0bcf6ab500f679942
- viewer.js: upstream GitHub blob SHA 766a502a23eff17587b72008736b81c22ad732a6 (unchanged)

Changes limited to webglripper.js:
- User-initiated Mesh Scout bridgeRid in capture/pick commands.
- GLB-only direct streaming in 256 KiB chunks through meshscout:direct-data, without changing the GLB bytes produced by the Ripper exporter. GPU PNG readback is reconstructed, not necessarily byte-identical to source files.
- Max 32 MiB for Blender Bridge v1; no automatic Downloads in direct mode.
- Error propagation and source-URL sanitization to origin + pathname.

Why vendored: Chrome extension content scripts cannot directly reuse another extension's internal scripts or inject their private capture buffers. This source runs as MAIN at document_start on explicitly armed sites only. Mesh Scout uses its own isolated content script / service worker to transfer the result to the opt-in Blender bridge. No pairing tokens or HTTP calls are present in MAIN.

Do not interpret GPU-generated PNG as a byte-identical copy of original on-server texture data: it is a lossless encoding of the reconstructed GPU readback. Non-readable GPU textures remain unsupported.

Update procedure: compare upstream exact v1.3.2 and P07's adapter changes; reapply explicitly after reviewing upstream license and security changes. Do not overwrite the adapter with a fresh upstream file without review.
