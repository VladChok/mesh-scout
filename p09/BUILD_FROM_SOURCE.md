# Build the Windows Mesh Scout P08 installer from source

This bundle is self-contained; no network fetch is required. You need **Go 1.22+**, **Python 3.10+**, and 64-bit Windows or Linux/macOS with Go's Windows cross-compiler.

From the extracted source root:

```sh
python build_from_source.py
```

The script packages the reviewed `payload/extension` and Blender add-on, cross-compiles the Native Messaging helper as Windows x64, and embeds both into the one-file `dist/MeshScout-Setup-P08.exe`.

Run checks:

```sh
cd native && go test ./...
node --test tests/test_native_bootstrap.cjs
python -m unittest discover -s tests -p 'test_*.py'
```

The Chrome public extension key is embedded into `payload/extension/manifest.json` and intentionally has **no private key**. The installer generates its own random pairing token **on each new user installation**. No local secrets are stored in this source archive.

The ZIP in the release includes source and tests for review. The binary is **unsigned** and real Windows/Blender CLI installation remains E2E HOLD until tested on the user's machine.
