# Releasing Pora.UI (Unified Monorepo Release)

Pora.UI uses a **single unified SemVer version** across all three frameworks and shared protocol crates:

- Blood packages (`bindings/blood/packages/*`, `adapters/*`, gallery, examples, `BRIDGE_PROTOCOL_VERSION`)
- Shared Rust crates (`core/poraui-protocol`, `core/poraui-blood-compat`)
- Rune binding (`bindings/rune`: `poraui-rune`)
- GPUI workspace (`bindings/gpui`: `poraui-gpui-core`, `poraui-gpui-theme`, `poraui-gpui-components`, `poraui-gpui`)

The generic runtime (`blood_bridge`, `blood-bridge`, `blood-bridge-rune`, `blood-bridge-gpui`, `blood-bindgen`) is released independently from [`Porabuild/blood-bridge`](https://github.com/Porabuild/blood-bridge) and consumed at one pinned Git tag enforced by `scripts/check_versions.py`.

## Why the GPUI pin is exact

`bindings/gpui/Cargo.toml` pins `gpui` and `gpui_platform` at `=0.3.0`.
GPUI is a `0.x` crate whose point releases can change renderer or API behavior, so a caret would let a downstream build resolve GPUI code no Pora.UI release was tested against.

## Release Workflow

1. From `main`, run the unified bumper (or dispatch `.github/workflows/release.yml` with `bump` / `version` / `summary` / `dry_run`):

   ```sh
   python3 scripts/bump_release.py --version X.Y.Z --cargo-toolchain +1.101.0
   python3 scripts/check_versions.py
   ```

2. `.github/workflows/ci.yml` verifies all 4 platforms and builds:
   - 4 `poraui-blood-gallery-{VERSION}-{triple}` binaries
   - 4 `poraui-bridge-{VERSION}-{triple}.{dylib,dll,so}` prebuilt Mode B cdylibs + `poraui_bridge.h`
   - `wasm32-web.tar.gz` browser bundle
   - Clean-room Blood, Rune, and GPUI consumer installs

3. `bindings/blood/scripts/ci/release.py` validates the exact artifact set, copies `LICENSE` and `NOTICE`, and writes `SHA256SUMS.txt` before `release.yml` creates the `vX.Y.Z` GitHub Release.

4. For `v0.3.0`, Blood, Rune, and GPUI are distributed via Git tags on `Porabuild/PoraUI` (plus prebuilt `poraui_bridge` cdylibs fetched via `scripts/fetch_runtime.py`). `crates.io` publication for `poraui-gpui*` can be layered on later once `Porabuild/blood-bridge` is published to `crates.io`.
