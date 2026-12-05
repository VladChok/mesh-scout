# Mesh Scout P02.1 Windows Setup

Build for Windows x64 with Python 3.12 and Go 1.27.3.

```powershell
python p09/setup-p020/build.py
Set-Location p09/setup-p020
go test -v .
```

`dist` receives `MeshScout-Setup-P021-x64.exe`, the SHA-256 list and the per-file manifest. The build verifies the frozen P01.9 Artist RC, all seven Receiver files and the Chrome 0.9.0 snapshot. The Native Messaging host builds from the existing `p09/native` source. A first-time installation includes Receiver and Chrome support. Over the verified P01.9/P02.0 baseline, Setup adds only the P02.1 workbench and its deferred Maya startup marker. The existing Chrome registration, pairing, Receiver and both shelves are retained.

The installer requires 64-bit Windows, Maya 2026.3 and Google Chrome. Most systems find them via Windows registration. Use the Choose buttons for custom installations, a moved Maya profile or multiple matches. The qualified Blender 5.3.0 converter is used locally. If it is missing, choose **Official Blender download**, extract the complete ZIP and select its `blender.exe`. The official ZIP SHA-256 is `3ac567a63d59d9934f7b9213bfb27ba05760e1fb366f8f55c381573ec3eabfa8`. Setup verifies the executable against its independently confirmed production SHA-256. Chrome, Maya, Blender and FORGE are distributed separately.

Maya must be closed for each maintenance action. Setup checks port 17556, verifies payload hashes and records reversible changes before applying them. **Install** is repeatable. **Repair** restores missing files owned by P02.1. **Uninstall** restores the preceding Maya startup and installed files from the receipt. Over the prior verified baseline, this rolls back only the P02.1 overlay. An interrupted run is recovered on the next maintenance action. An unexpected file preimage or unqualified FORGE installation results in a HOLD.

For a first-time Chrome installation, choose **Extension folder** and **Chrome extensions**. Enable **Developer mode**, choose **Load unpacked**, and select the opened folder. The extension ID is `phnlbpccdjaoiekeaideeabkmfjpmlmi`. Start Maya and send an asset. A verified new Receiver import automatically runs Repair → Smart Quads V1, even with the panel closed. **MeshScout_Repair → Repair + Quads** provides persistent opt-out, tolerance and manual processing. **MeshScout_QuadsV2 → Smart Quads V2** opens the manual artist tool.

Verified static meshes can be presented in the same scene with their original shading bindings. The old shapes stay in the scene and are hidden after the new shapes are verified. Maya Undo restores the exact original visibility. The workbench retains the source, Repair and Smart Quads copies. If the scene or source changes, or a mesh attribute cannot be proved, the validated copies remain available for manual review.

The EXE is unsigned. Windows SmartScreen may identify an unknown publisher. Compare the downloaded SHA-256 with the distribution checksum before use. Keep antivirus enabled. The build has no dependency on developer tools at install time.
