#!/usr/bin/env bash
# Sync this fork (blood_code/poraui) cleanly with upstream https://github.com/Porabuild/PoraUI.git.
#
# Branch model:
#   upstream           - unmodified mirror of Porabuild/PoraUI main (never commit here directly)
#   development        - upstream + our minimal Blood compatibility patch (poraui.* namespace)
#   v0.2.0-blood-0.0.26 - upstream v0.2.0 + minimal Blood 0.0.26 patch (legacy hero.* namespace)
#
# Usage:
#   ./scripts/sync_upstream.sh            # fetch upstream, merge into development, run blood check
#   ./scripts/sync_upstream.sh --rebase   # rebase our patch commit(s) cleanly on top of upstream/main
set -euo pipefail

repo=$(cd "$(dirname "$0")/.." && pwd)
cd "$repo"

if ! git remote get-url upstream >/dev/null 2>&1; then
    git remote add upstream https://github.com/Porabuild/PoraUI.git
fi

echo "→ fetching upstream (https://github.com/Porabuild/PoraUI.git)..."
git fetch upstream --tags

echo "→ updating local 'upstream' branch to upstream/main..."
git branch -f upstream upstream/main

current=$(git branch --show-current)
if [ "$current" != "development" ]; then
    echo "→ switching to development (was $current)..."
    git checkout development
fi

if [ "${1:-}" = "--rebase" ]; then
    echo "→ rebasing development onto upstream/main..."
    git rebase upstream/main
else
    echo "→ merging upstream/main into development..."
    git merge --no-edit upstream/main
fi

# The Blood that workspace.blood names, whatever the default of this machine is.
blood_version=$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' bindings/blood/workspace.blood)
export PATH="$HOME/.blood/toolchains/v$blood_version:$HOME/.local/blood:$PATH"
echo "→ checking Blood packages with $(blood --version)..."
(cd bindings/blood && blood pkg lock && blood --all-errors check)

echo "✓ synced with upstream/main ($(git rev-parse --short upstream/main)). Push with: lab repo push"
