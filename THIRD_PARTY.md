# Source provenance and licenses

Mesh Scout v0.5: owner-provided P05 source, MIT (`LICENSE`). Its original 74 files and ZIP were kept unchanged. 3D Extractor Blender Bridge v1.3: owner-provided archive, SHA-256 `33961fa999f050fd6f235e641371364bb9ce8d6881247f5f7d5a759d400a5071`. Extractor's embedded README declares MIT, copyright 2026 3D Model Extractor; original notices remain in `extractor-extension/README.md` and `LICENSE`. Upstream project attribution: https://github.com/hoodini/3d-extracter . The archive itself is retained locally, not treated as downloaded verified upstream release.

The inherited manual converter includes Google Draco wrapper/WASM and meshoptimizer 0.20 decoder. Their bytes remain unchanged. Exact Draco build provenance is unverified; no replacement decoder was downloaded. Official project licenses are included in `extractor-extension/licenses/`: [Draco license](https://github.com/google/draco/blob/main/LICENSE), [meshoptimizer 0.20 MIT license](https://github.com/zeux/meshoptimizer/blob/v0.20/LICENSE.md). Direct compressed-asset support remains HOLD.

P06 policy/transport changes and authored synthetic QA fixtures use the root MIT license. No SID/FBX or third-party website model is included in Git or release packages. Websites' own model rights are not inferred from technical accessibility.

Validation references: [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html). We validate container/buffer/accessor bounds and delegate supported material/scene import to Blender; this is not a replacement for the complete Khronos validator.
