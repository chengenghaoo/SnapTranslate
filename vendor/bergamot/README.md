# Vendored Bergamot WebAssembly glue

This file is copied byte-for-byte from Mozilla Firefox:

- Upstream repository: https://github.com/mozilla-firefox/firefox
- Upstream path: `toolkit/components/translations/bergamot-translator/bergamot-translator.js`
- Upstream commit: `48d55cf7ec80093903e2ef7f58b61a84a22ef716`
- Runtime version embedded in the file: `v0.6.0+eea6e5a8`
- SHA-256: `faff1ef6285b0d26f01787776fd49299dfb756ecb9688aa990c250e66797b47d`
- License: Mozilla Public License 2.0; see [MPL-2.0.txt](MPL-2.0.txt).

Do not edit the generated glue manually. Update it only together with a
compatible official Bergamot WASM runtime record, and update the commit,
version, checksum, and acceptance tests together.

The glue exposes `loadBergamot(Module)`. SnapTranslate supplies the matching
WASM bytes through `Module.wasmBinary`; it must not allow the glue to fetch
runtime files from the public internet at translation time.

## Matching WebAssembly binary

The exact runtime artifact is recorded in [engine.lock.json](engine.lock.json).
It pins the Mozilla `translations-wasm-v2` record, compressed and
decompressed SHA-256 hashes, file sizes, and the compatible model major.

Fetch and verify the binary before packaging or running the real-engine smoke
test:

```powershell
py -m pip install -e ".[bergamot-build]"
py scripts/fetch_bergamot_runtime.py
```

The script verifies the downloaded zstd attachment before decompression, then
verifies the decompressed WASM size and SHA-256 before atomically placing
`bergamot-translator.wasm` beside this file. It does not run during translation
and the application must not download the runtime at startup.
