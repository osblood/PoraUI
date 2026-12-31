# `blood-bridge` + `blood-bindgen` Standalone Extraction (Completed)

`blood-bridge` and `blood-bindgen` have been extracted with full commit history from `Porabuild/PoraUI` into the standalone open-source repository:

- **Repository:** [`https://github.com/Porabuild/blood-bridge`](https://github.com/Porabuild/blood-bridge)
- **Pinned release tag:** `v0.2.1`
- **License:** Apache-2.0

## Extracted Modules

Every file inside the five extracted directories below is strictly PoraUI-free and now maintained in `Porabuild/blood-bridge`:

| Previous PoraUI Path | Path in `Porabuild/blood-bridge` | Artifact |
| --- | --- | --- |
| `bindings/blood/packages/bridge/` | `blood/bridge/` | `blood_bridge` (Blood `0.0.28`) |
| `tools/blood-bindgen/` | `blood/bindgen/` | `blood-bindgen` (Blood-native CLI, prebuilt release binaries) |
| `crates/blood-bridge/` | `crates/blood-bridge/` | `blood-bridge` (Rust 2024, zero external runtime deps) |
| `crates/blood-bridge-rune/` | `crates/blood-bridge-rune/` | `blood-bridge-rune` (Rust 2024, `rune`) |
| `crates/blood-bridge-gpui/` | `crates/blood-bridge-gpui/` | `blood-bridge-gpui` (Rust 2024, `gpui = "=0.3.0"`) |

## Enforcement in `Porabuild/PoraUI`

- `scripts/check_bridge_firewall.py` prevents re-vendoring any of the 5 extracted directories back into `Porabuild/PoraUI`.
- `scripts/check_versions.py` asserts every `Porabuild/blood-bridge` tag pin across Blood manifests, Cargo manifests, and `.github/workflows/ci.yml` matches the same version (`v0.2.1`).
- `poraui.bridge` (`bindings/blood/packages/poraui_bridge`) and `core/poraui-protocol` stay in `Porabuild/PoraUI` because they lower PoraUI's 82 components directly.

## Stable C-ABI & Wire Contracts

- **C-ABI (`BRIDGE_ABI_VERSION = 2`, `--rt-prefix blood_bridge`):** 25 versioned `blood_bridge_*` C exports covering lifecycle, input/IME, clipboard, binary RPC (including lossless `blood_bridge_read_reply` >64 KB and `blood_bridge_schema_fingerprint`), POD frame planes, semantic events, and Tier 1 GPU pixels.
- **48-word `BridgeHeader`:** Primitive counts, `Wakeup` flags & deadline (`Idle` / `At(deadline_ns)` / `Now`), `CursorKind`, focus & IME cursor rect, intrinsic base-layer `(content_w, content_h)`, and monotonic `frame_seq` / `pixel_seq`.
- **Binary Widget-Tree Envelope (`BWT1`, `OP_COMMIT_TREE = 0x4257_0001`):** Little-endian length-prefixed arena with `TREE_FLAG_FORCE_PROPS`, built-in containers (`KIND_STACK`, `KIND_ROW`, `KIND_NATIVE_SLOT`, `KIND_SCROLL`), and schema-generated widget payloads.
- **PoraUI Protocol Handshake (`OP_PROTOCOL_INFO = 0x4257_0002`):** Returns schema version, catalog widget count, and `poraui_version` so `open_default()` / `open_verified()` reject stale or mismatched `poraui_bridge` cdylibs with actionable errors.
