#!/usr/bin/env python3
"""Post-extraction guard for `blood-bridge` and `blood-bindgen`.

`blood-bridge` and `blood-bindgen` live in the standalone repository
`https://github.com/Porabuild/blood-bridge` (consumed at a pinned git tag).
This guard verifies none of the extracted directories have been re-vendored
into `Porabuild/PoraUI`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXTRACTED_DIRS = (
    "bindings/blood/packages/bridge",
    "tools/blood-bindgen",
    "crates/blood-bridge",
    "crates/blood-bridge-rune",
    "crates/blood-bridge-gpui",
)


def main() -> int:
    revendored = [rel for rel in EXTRACTED_DIRS if (ROOT / rel).exists()]
    if revendored:
        print("FAIL: extracted blood-bridge / blood-bindgen directory re-vendored into PoraUI:")
        for rel in revendored:
            print(f"  {rel}")
        print("Make changes in https://github.com/Porabuild/blood-bridge and bump its pinned tag instead.")
        return 1

    print(
        f"OK: blood-bridge extraction guard clean "
        f"(0 of {len(EXTRACTED_DIRS)} extracted directories re-vendored)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
