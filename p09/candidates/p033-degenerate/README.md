P03.3 editable import with source topology warnings

Owner request: let the model reach Maya for manual editing instead of blocking delivery on source topology defects.

Scope: three source files, isolated tests, unchanged original GLB. No installed files, primary Maya, Chrome, IndexedDB, recovery, FORGE or runtime guards are modified by this candidate.

Clean adapts a working copy. It omits only exactly zero-area triangles after bounded finite-coordinate/index validation. Remaining valid triangles retain their original corner UVs, normals, material assignments and colors. If the strict seam planner cannot safely weld them, the adapter uses an identity remap with explicit PARTIAL topology and a warning. It does not join unrelated points or guess a partial weld. Invalid data, size limits and an all-empty result still refuse conversion. The conservative seam planner itself is unchanged.

The native receipt preserves the unresolved seam reason, omitted face count and partial topology report. Successful assembly status is distinct from topology quality. The existing outer job result is PARTIAL; no manifold, watertight or fully welded claim is made.

If Maya's original shared-normal assignment fails its strict comparison on an all-partial, preserved-unwelded asset, assign the exact source face-corner normals once and repeat all guards. This may harden face boundaries and is explicitly reported. Fully welded/mixed/unknown assets and invalid normal/index arrays do not enter this fallback. The normal threshold is unchanged.

The owner's GLB and exported scenes/textures are private and must not be committed. Public tests use synthetic arrays; actual DCC reports contain only aggregate evidence and hashes.
