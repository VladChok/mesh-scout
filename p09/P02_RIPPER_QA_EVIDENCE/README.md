# P02 · Owned browser capture

On 5 November 2026, a fresh headed Chrome 156.0.8078.80 profile captured the owned fixture in WebGL 1 on an NVIDIA GeForce RTX 4070 Ti SUPER through ANGLE/D3D11. The tested extension source was commit `06ea26b4fe78ebb3be846f390267589211e29e06`. The Find button registered WebGL Ripper 1.3.2 at document start in the main world and reloaded the fixture. Send used the popup's selected current scene. All tested scenes ran in the top frame.

| Case | Browser result | Evidence |
| --- | --- | --- |
| Textured cube | 24 vertex records, 8 distinct positions, 36 indexed corners. Every position and bound authored normal matched exactly. Maximum UV difference after glTF V inversion was 1.12e-8. All 16 decoded BaseColor pixels matched the bound 4×4 RGBA input after row inversion. | [Capture](cube.glb), [PNG](cube-image-0.png), [buffers, shaders and checks](cube.json), [scene](cube-scene.png), [armed popup](cube-armed-popup.png) |
| Two parts | Both parts matched all 36 corners independently. Each primitive referenced its own material and correctly matched all 16 pixels in its own PNG. | [Capture](two-parts.glb), [bindings and pixels](two-parts.json), [scene](two-parts-scene.png) |
| UV omitted | The real capture contained the original positions, normals and readback PNG. The shader had no UV input and the GLB omitted TEXCOORD_0. | [Capture](missing-uv.glb), [checks](missing-uv.json) |
| Texture omitted | The fixture had its UV and normal buffers bound. Its GLB had those attributes, zero images and zero BaseColor texture bindings. | [Capture](missing-texture.glb), [checks](missing-texture.json) |
| No WebGL context | One cataloged triangle remained available. Default Send triggered Advanced once, received “No WebGL content in this frame.” and created zero uploads. The baseline Clean popup displayed a generic transfer error. | [Events](run.json), [popup](no-context-popup.png) |
| Direct file, live then stopped | Explicit selection fetched the 628-byte geometry-only triangle. Its SHA matched the source. With that same selection and the control server stopped, the sink health check succeeded, the real source GET failed and no upload started. The primary fixture server stayed live. | [Routes](run.json), [stopped direct source selection and popup](stopped-direct-popup.png) |
| Explicit Basic | Switching the engine reloaded the own page, changed the popup label and routed through the Basic capture event. This secondary case produced an inspectable GLB with 36 indices and one PNG. Full corner and pixel comparison was run for Advanced. | [Capture](explicit-basic.glb), [events and attributes](explicit-basic.json) |

The cube GLB SHA-256 is `c3c7c24335115f08e4df8d2847ca670db0dfb8b4ed069a8f62a86ab9a8189261`. Its embedded and extracted PNG SHA-256 is `f43c14242c54032722050959deb05a32c3ce3eba728895aefbe3c07621ebdc79`. The second pattern has SHA-256 `77e8be07083adb42970ccae327a11d8a3abc88737da8f79fa6f1897962a4f5a8`. The fixture uploaded RGBA bytes directly. These PNG hashes identify the encoded GPU readback. Each capture sidecar records the original GPU attribute arrays, linked shader sources, indexed elements, enabled attribute bindings, sampler unit and before/after draw counts. The cube drew 42 times before the run sample and 171 by the end. A complete second browser run reproduced both patterned PNG hashes. Advanced raw GLBs include the acquisition timestamp and owned localhost path.

## Transport and scope

The popup, tab registration, Ripper, page bridge, chunk assembly and upload hashing executed in Chrome. Only the disposable extension copy restricted host access to loopback, removed native messaging, replaced both DCC endpoint constants, and fenced worker fetch before loading its original code. The sink checked chunk offsets and SHA and returned an explicitly synthetic error receipt after saving the bytes. All real source fetches were limited to the owned direct file. The harness wrote the exact committed bytes using exclusive file creation. Source and QA-copy script hashes are in [run.json](run.json). A stored-state function probe on this baseline returned Ripper for a fresh tab and Basic for snapshots with missing or invalid engine. The runtime evidence here covers the browser and artifact handoff. Independent DCC receipts cover downstream behavior.

## Reproduction

From the repository root, use a new output directory, a Python environment with Playwright and a local Chrome executable that supports `Extensions.loadUnpacked`. Keep the fixture server running through downstream artifact verification.

```powershell
New-Item -ItemType Directory -Force qa-work | Out-Null
python -B demo/p02-owned-server.py --ready qa-work/fixture.json --stop qa-work/stop-fixture
```

In another shell, use the emitted port and run the capture. The output directory must be new. Put the stop file in place after the consumer finishes. Choose fresh ready/stop names on subsequent runs.

```powershell
$port = (Get-Content -Raw qa-work/fixture.json | ConvertFrom-Json).port
python -B p09/tests/p02_ripper_capture_qa.py --chrome 'C:/Program Files/Google/Chrome/Application/chrome.exe' --site-port $port --out qa-work/capture
New-Item -ItemType File qa-work/stop-fixture
```

The acquisition used fixture bytes with SHA-256 `7e90b748d6e3c11b93d7c73ee02697ec84e3ec8a582f9b56bc365d9a49d53840`. With LF normalization its SHA-256 is `9bf97d7fa2730e0bfc8fb28fbc767a67b1743bb10b3ea40c33fdfcfb1ade7001`. The reproduction harness compares the served page to the tracked fixture while accounting for checkout line endings. Preserve the committed GLBs, PNGs and JSON sidecars as acquired.
