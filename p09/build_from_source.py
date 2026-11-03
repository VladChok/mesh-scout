#!/usr/bin/env python3
"""Reproduce the Windows Mesh Scout P09 installer from reviewed, bundled source.
Requires Go 1.22+ and Python 3.10+. Does not download dependencies.
"""
from pathlib import Path
import os, subprocess, zipfile, hashlib
root=Path(__file__).resolve().parent
buildenv=dict(os.environ, GOOS='windows', GOARCH='amd64', CGO_ENABLED='0')
setup=root/'setup'; assets=setup/'assets'; assets.mkdir(parents=True, exist_ok=True)
addon=root/'payload'/'addon'
addonzip=assets/'mesh_scout_blender_bridge_addon.zip'
with zipfile.ZipFile(addonzip,'w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted(addon.rglob('*')):
        if f.is_file() and '__pycache__' not in f.parts:
            z.write(f,f.relative_to(addon).as_posix())
# The extension's fallback Get Addon button should find a real ZIP.
extzip=root/'payload'/'extension'/'mesh_scout_blender_bridge_addon.zip'
extzip.write_bytes(addonzip.read_bytes())
with zipfile.ZipFile(assets/'payload.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in sorted((root/'payload'/'extension').rglob('*')):
        if f.is_file() and '__pycache__' not in f.parts:
            z.write(f,'extension/'+f.relative_to(root/'payload'/'extension').as_posix())
    z.write(addonzip,'blender/mesh_scout_blender_bridge_addon.zip')
    for f in sorted((root/'payload'/'maya').glob('*.py')):
        z.write(f,'maya/'+f.name)
subprocess.run(['go','build','-trimpath','-ldflags=-s -w','-o',str(assets/'meshscout-native-host.exe'),'.'],cwd=root/'native',env=buildenv,check=True)
output=root/'dist'/'MeshScout-Setup-P09.exe';output.parent.mkdir(exist_ok=True)
subprocess.run(['go','build','-trimpath','-ldflags=-s -w -H windowsgui','-o',str(output),'.'],cwd=setup,env=buildenv,check=True)
print(output,output.stat().st_size,hashlib.sha256(output.read_bytes()).hexdigest())
