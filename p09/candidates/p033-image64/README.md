# Larger embedded images and reviewed Maya GLBs

The installed receiver previously rejected an embedded image above 16 MiB. The reviewed upload path also stopped GLBs above 32 MiB. The new Maya image cap is 64 MiB per encoded PNG/JPEG, with 8192 pixels per axis, a 256 MiB aggregate decoded-raster estimate and a 128 MiB aggregate encoded-image reference budget. PNG/JPEG sample depth contributes to the decoded estimate. These estimates do not bound peak Blender, Maya or browser process RAM.

Maya's authenticated GLB upload accepts up to 128 MiB. Advanced Preview → Maya supports that size in at most 512 chunks of 256 KiB. Ordinary browser transfers, Blender, ZIP transport and legacy direct wire paths retain their separate 32 MiB transport limits. Shared Maya image validation applies also to images inside an otherwise permitted ZIP. Basic GPU capture budgets retain their previous values.

The change contains exactly eight installed files. Four support the reviewed upload path, two preserve completed signed history under the verified preceding generation, one updates the runtime cohort and one updates the Receiver. Original grant bytes, HMAC verification, typed prequeue rejection, payload SHA, cancellation, pairing and import choices remain bound to the existing protocols.

## Verification

- Fifteen receiver tests cover exact and excessive byte/pixel boundaries, high-depth images, aggregate reference/decoded costs, actual handler offsets, duplicate images and ZIP/data-URI storage variants. A valid PNG above 16 MiB reproduces the old refusal and passes the new validator.
- Six transport tests cover a real 128 MiB in-memory GLB through the controller and mocked receiver, 128 MiB + 1 byte, 512 slots, tiny-chunk amplification, trusted confirmation and legacy paths.
- Four manifest-selection controls and 36 full signed-history fixtures cover the exact previous generation, previously accepted generations, corruption, runtime drift and permanent no-retry semantics. Three independently authored image cases exercise actual entropy, high-depth PNGs and repeated overlapping ranges.
- Scratch adoption tests verify eight in-place writes, rollback, ACL preservation and external-write conflicts. The live adoption subsequently verified all eight installed SHA/SDDL values and all 16 current cohort members independently.

## Installed state

Eight files were cold-updated with an owner-protected scene, the extension switched Off and a verified backup. The original SDDL values were preserved. Normal startup loaded the updated user-script receiver. Four runtime code anchors matched its compiled disk source, HTTP/socket resources were live, and two main-thread Timer observations advanced without a last error. The observer detached itself after writing its private receipt. No model was sent by the diagnostic.

An initial startup observer failed before execution because the launcher used exec without defining __file__. The corrected read-only entry uses runpy. The Windows GUI provider could read the error but returned coordinate geometry/capture failures on input. The owner dropped the prepared file once to complete the observation. Browser/DCC peak memory was not measured.

The owner then performed one fresh reviewed Clean send and confirmed that the model appeared in Maya. Its actual on-disk receipt completed with CLEAN_PASS/CLEAN_OK and clean_delivered=true. The GLB was 27,848,464 bytes, including a 17,740,821-byte 4096² PNG that exceeds the former 16 MiB cap. It contained one imported mesh, UVs and zero missing assets. The overall receipt remains PARTIAL with FBX/PBR and preserved-unwelded-seam warnings. This limit update does not establish full PBR or stitched topology fidelity.

The first hosted CI run exposed a test fixture using an unresolved import root on the Windows runner. The fixture now canonicalizes the temporary path, matching the Receiver constructor. Product bytes and the accepted installed cohort were unchanged by that test correction.

The source fixtures and reports contain no pairing token or live IndexedDB snapshot. The installer defaults to backup preparation. Its Apply mode requires the recorded owner cold gate and repeats the process, port, SHA and ACL checks. It writes existing files under an exclusive handle, restores a partial write under that same handle, and preserves unrelated external changes during rollback.
