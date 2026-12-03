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
