# 0.6.0 — P06

- Two frontends share one 17553 receiver, one chunk protocol, one source policy. The obsolete v1.3 upload adapter is disabled.
- Preserve original GLB, BIN and image bytes, retain original text documents beside rewritten import copies, persist SHA-256 manifests and receipts.
- Sniff disguised GLB; associate BIN only through a real glTF buffer URI; reject orphan BIN without manufacturing geometry.
- Restrict dependency origins, redirect/auth forwarding and local addresses; reject encoded paths/case collisions, invalid accessor bounds and unverified compressed codecs.
- Fix Windows exclusive port binding: a second receiver cannot silently share another Blender's socket.
- Count UV layers/triangles and material-output-connected images; expose unlinked retained maps as PARTIAL. Preserve hierarchy and transforms through native import.
- Add original-folder setting, optional image packing, GUI fixtures and native Chrome/Blender evidence. Keep manual export/watcher/CLI routes.
