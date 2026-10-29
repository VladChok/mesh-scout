# P06 protocol update

Both frontends use mesh-scout/v1 on 127.0.0.1:17553. POST health/jobs is intentional: Chrome service-worker GET requests do not reliably include Origin. Authorization remains exact Origin plus Bearer token, including for status. Windows binds the port exclusively.

Validated uploads are copied to the owner-selected originals folder before main-thread import. Temporary staging is cleaned; originals and final receipt.json persist. File hashes, original text documents and URI rewrites are retained. The receipt includes job_id, payload_sha256, result PASS/PARTIAL, triangles, uv_layers, images, linked_images, unlinked_images and warnings. See docs/P06_SETUP.md for policy and limits.

## Historical P05 protocol details

The text below describes the inherited transport. Where its temporary-file lifetime differs, the P06 rules above apply.

# Mesh Scout Bridge v1 / implementation 0.5.0

All receiver endpoints bind exclusively to `127.0.0.1:17553`. Start is opt-in in the running Blender process. There is no cloud service and no Blender-side URL fetching. Installation does not start a listener.

Pairing establishes one exact `chrome-extension://<32-letter-id>` origin and a 256-bit random token. Both must match on every request, along with the literal loopback Host header. Token travels in `Authorization: Bearer …`; it never appears in URLs or receipts. Blender stores it in its user CONFIG directory; Chrome uses extension-local storage. Status uses session storage. Pair rotates the token and stops an existing listener.

Chrome 155 extension service workers omit Origin on GET, but send the extension Origin on POST. Health and status therefore use authenticated POST, verified with the installed Chrome. CORS has no wildcard and allows only the paired origin. Arbitrary websites and missing/invalid tokens are refused before payload parsing. A token is a local bearer secret, not protection from another process already controlling the same OS account.

| Endpoint | Method | Body / response |
|---|---|---|
| `/v1/health` | POST | version and running flag |
| `/v1/uploads/<uuid>` | POST | `{kind: "glb" or "zip", source_host: "hostname"}` → 201 |
| `/v1/uploads/<uuid>` | PUT | binary chunk, `X-Offset` → received count |
| `/v1/commit/<uuid>` | POST | `{sha256: "hex"}` → 202 job ID |
| `/v1/jobs/<uuid>` | POST | receiving, queued, importing, done, error, cancelled |
| `/v1/cancel/<uuid>` | POST | cancel only receiving/queued jobs |

UUIDs cannot be reused within a receiver session. A repeated commit cannot delete or re-import the original queued job. The service worker orchestrates transfers and polls receipts after the popup closes. Exact network GLB is streamed from response reader to chunk requests; SHA-256 is incremental. GLTF/OBJ packages and reconstructed GPU GLBs are bounded in memory. MAIN→ISOLATED→MV3 data is acknowledged one chunk at a time, never one giant base64 message. Page data has no pairing token and cannot start a transfer without a pending extension command.

Limits: 256 KiB binary chunks; 32 MiB transferred and expanded package; 150 files; compression ratio 100; five active jobs; eight HTTP workers; 200 receipts/IDs per receiver session; 10 seconds/request; 120 seconds/incomplete upload; 60 seconds/import polling. GPU: 230 draws, 420,000 vertices, recorded buffer memory 192 MiB; individual recovered texture ≤8 MiB RGBA and frame texture budget 16 MiB; texture dimensions ≤4096. Receiver graph caps: 320 meshes, 2000 nodes, 512 materials, 150 images/textures, 10000 accessors/views. Decoded image memory budget: 64 MiB. Receiver images: PNG/JPEG with bounded dimensions and ≤16 MiB decoded RGBA size. Large capacity and memory pressure at the maximum limits have not been benchmarked.

ZIP requires `mesh-scout-manifest.json` with `root_asset`, warnings and source host only. Paths reject absolute/drive/UNC paths, parent traversal, backslashes, Windows device names and trailing dot/space normalization. Symlinks, encrypted/duplicate entries, excessive expansion and active file types are refused. GLB magic/version/length/chunks, BIN views, counts and embedded image bounds are checked. External paths/URLs in glTF and MTL are refused. glTF/OBJ missing images are removed from texture references in the extension and reported; missing geometry buffers remain fatal. Unsafe ZIPs never reach bpy.

HTTP threads only validate, stage files and enqueue jobs. Blender timers import into the existing scene, identify new objects, create a collection, pack readable images and return mesh/vertex/UV/material/image counts and warnings. Temporary files are removed after import, cancellation, rejection, expiry or stop. No receiver payload can request an executable, filesystem destination, URL or subprocess. Disable/unregister closes the server; re-enable defaults OFF.

GPU reconstruction always carries partial-support warnings. Only one recognized active albedo sampler with readable RGBA8 texture and UV gets a baseColorTexture link. Other sampler semantics are skipped and reported. FBO, pack state and pixel-pack buffer bindings are restored after readback. WebGPU, arbitrary shader appearance, compressed/non-readable textures, rigs, instancing and animation are outside this implementation.
