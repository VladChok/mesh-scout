# Project diagnostics for a Blender BaseColor sampler

`mesh_scout_forge.read_project_glb(source, sha256)` reads a pinned, embedded GLB for the paired Maya Toolkit `diagnose` route. It returns the parsed document, bounded view/accessor readers and an optional texture description. The shader description records the original image digest, dimensions, UV set, source sampler and the native Maya filter requested for capture. The application owning the scene checks the native graph, assignments, coordinates and capture. A source description alone is insufficient to confirm those results.

The textured profile covers one static triangular primitive, one opaque BaseColor material, one explicit sampler and one embedded 8-bit RGB/RGBA PNG on `TEXCOORD_0`. The optional white BaseColor multiplier and bounded metallic/roughness factors are retained. Blender scene and node extras remain inert. Texture transforms, external resources, additional channels, shared image/geometry buffer ranges, extra declared views and unsupported sampler choices produce `HOLD`.

| glTF source | Maya diagnostic setting |
|---|---|
| `magFilter=9729`, `minFilter=9987` | `file.filterType=Mipmap` (verified index 1 in Maya 2026.3). The default on a new file node was Quadratic, index 3. |
| `wrapS=wrapT=10497`, including glTF's omitted-wrap defaults | `place2dTexture.wrapU` and `wrapV` on, repeat `(1,1)`, offset `(0,0)` |
| UV0, sRGB BaseColor | `place2dTexture.outUV → file.uvCoord`, `outUvFilterSize → uvFilterSize`, UV set 0 and sRGB |

The source specifies linear magnification and linear interpolation within and between minification mip levels. Maya's single filter selector does not offer separate glTF magnification and minification selectors. `sampling_equivalence` remains `NOT_VERIFIED`. Exact mip generation, color conversion, edge derivatives, GPU sampler behavior and renderer pixel equivalence require separate evidence. [Khronos glTF sampler specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#textures-sampler), [Autodesk file node](https://help.autodesk.com/cloudhelp/2026/ENU/Maya-Tech-Docs/Nodes/file.html)

On the SID neutral left elbow, SHA `ebc7096e5c13fe7efd8f046215228c755a23490596dfa4cfccf07459dfaf4803`, the reader confirmed a 512×512 embedded PNG with SHA `ef8fa656119b859e3b2e7de4d87f40853090d890049370977dbe182f67722e0f`. In a disposable Maya 2026.3 process the native graph retained the image, UV0, wrap and Mipmap settings across an MB save, scene reset and reopen. Three file-node sample pairs, separated by one tile in U and V, returned identical RGB. The test observed repeat behavior at those coordinates. It did not measure mip LOD or approve character appearance.

`CLEAN_STRICT` and `PRESERVE_VERIFIED` still reject this source with `HOLD_BUFFER_OR_SAMPLER`. This project reader grants no permission to weld, repair, export or modify the original asset. Pair it with the Toolkit diagnostic branch and the approved isolated host before requesting a native visual package.
