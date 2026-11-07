# P06C.1 · Separate image-left eyelid

**Result** · `ONE_EYELID_NATIVE_QA_PASS` · `ARTIST_REVIEW_PENDING` · `STITCHED_INTEGRATION=NOT_VERIFIED`

The output is a portable Maya 2026.3 scene containing the reference character and one new editable polygon mesh. The operator's ZIP contains the scene, its original BaseColor and a new baked eyelid texture. All three members were extracted to a different directory, byte-verified and opened in a fresh Maya process with an isolated profile. The private delivery includes the comparison sheet and source/output SHA-256 receipts.

## What changed in the mesh

The input contained 10,400 vertices and 11,783 triangles. The reviewed region supplied 74 source triangles and its previously validated 16-span periodic eyelid guide. Twelve source-crease constraints control local sampling. Six transverse face rows connect seven closed vertex loops of 82 vertices each. Maya read back 574 vertices, 1,066 edges and 492 four-corner faces on the new mesh. Every vertex is farther than 10 µm from the nearest original indexed vertex.

The patch is one connected orientable annulus. The 410 interior vertices have valence four. The 164 boundary vertices have valence three and form two cycles of 82 edges. There are no extra openings, interior poles, nonmanifold edges, projected self-crossings, inverted cells, triangles or N-gons in its editable polygon list. Maya's internal tessellation uses two triangles per quad. The reopened copy retained the original mesh, its original UV and texture, and all three editable guides.

## Fit and corners

| Measurement on the actual eye | Result |
|---|---:|
| Maximum surface-depth difference across either tessellation of every authored quad | 0.4212 mm |
| Maximum with the specific triangulation saved/read by Maya | 0.3873 mm |
| Maximum centre row displacement from the sampled periodic guide | 0.3172 mm |
| Uncovered native facets across 984 actual Maya triangles | 0 |
| Native geometric normal difference, area-weighted p95 / worst | 19.59° / 74.77° |
| Minimum dot product of Maya's smoothed corner normals with their own polygon normal | 0.738 |
| Original projected band mask covered by the separate patch | approximately 63.5% |

The final layout limits changes in width along each side of the guide. Compared with the valid preliminary strip, the largest adjacent boundary turns in the review camera fell from 157.6° to 25.8° on the inner loop and from 133.1° to 43.9° on the outer loop. The improvement narrows the strip where it follows the eye corners. Some quads there are elongated, and the steepest local normal difference approaches the 75° limit. These are the regions to assess visually before modelling the other eye.

## UV, material and comparison

The eyelid has a new continuous UV chart, a 1,024 × 640 sRGB BaseColor and an assigned Maya `standardSurface`. Its 161,994 covered texel centres map to the reviewed source, with at least eight interior texels in every quad. On 5,412 transfer probes the mean absolute error was 0.0893 channel levels on an 8-bit scale, with a one-level maximum. The source remains separately inspectable with its original 2,048 × 2,048 texture. Source-to-patch UV identity and a transfer of rigging, normal maps or other texture channels are outside this result.

Each comparison shows the actual original triangles and the edges of Maya's actual four-corner polygons in matching orthographic crops. Occluders retain their depth. Local silhouette measures compare the patch with the source fragments under its footprint. The local scale is 0.1300 mm per pixel.

| Angle | Local projected area IoU | Maximum raster boundary difference | Patch visible in context |
|---|---:|---:|---:|
| Front | 1.0000 | 0.000 mm | 100% |
| Three-quarter, 45° | 0.9970 | 0.130 mm | 100% |
| Profile, 90° | 0.9843 | 0.184 mm | 89.6% |

The complete-character masks had zero changed pixels at 448 × 640 in all three views. The local measures and continuous surface test evaluate the small region at a finer scale. The images are software projections of saved geometry. The native evidence comes from Maya opening the extracted file and reading its polygons, UVs, shader, normals and both texture files.

## Reproduction and independent review

The sealed request binds the accepted P05/P06/P06B source, guides, review and scoped artist decision. Every input was re-read before job publication. Fifteen original inputs had identical bytes and modification times after the native run. Runtime file pins are in `manifest.json`. The exact asset, package, scene, image and texture digests are kept with the artist's private files.

The 26 targeted tests passed on Windows with the local isolated Maya test enabled. The hosted Windows workflow runs the same suite and skips the licensed Maya executable test. Controls include changed authority and region, broken guides, wrong winding, a subpixel foreign occluder, interrupted and retried jobs, a ridge between perfect corner samples, reversed slopes, a source UV seam, an upside-down UV chart and degenerate profile projections. See `review/INDEPENDENT_REVIEW.md` and `review/native-audit.json` for the independently implemented checks.

The next decision concerns the artistic flow and width at both corners of this eye. A second eye, lips, stitching, deformation and a character-wide result are separate milestones.
