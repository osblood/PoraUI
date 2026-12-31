# Platform setup

Install the [Blood 0.0.28 release](https://github.com/anomalyco/blood/releases/tag/v0.0.28) for your host, keeping the executable, `std-store` and `share` directories together, and use a regular checkout without symlinks. Set `BLOOD_DB` to a directory outside the checkout for the shell session.

Jump to: [macOS](#macos-on-apple-silicon) · [Windows](#windows-x86-64) · [Linux](#linux-x86-64-and-arm64) · [WebAssembly](#webassembly) · [Maintainer & CI prerequisites](#maintainer-and-ci-prerequisites)

## macOS on Apple Silicon

### Quick start (macOS)

Building and running PoraUI apps on macOS uses stock `blood run` / `blood build` with Apple Clang, AppKit, Metal and CoreText — no extra graphics downloads or release wrapper needed.

**1. Install Xcode Command Line Tools:**

```sh
xcode-select --install
```

**2. Build and run the gallery from this checkout:**

```sh
export BLOOD_DB="$(mktemp -d)/store"
blood pkg fetch
blood load .
blood build gallery.main -o ../gallery-app && ../gallery-app --accent blood-red
```

For a new standalone app directory (using the manifest in `README.md`), run `blood pkg lock`, `blood load .`, and `blood run`.

A functional Metal device is required for offscreen `--snap` captures; hostless unit tests use an outline measurer. For a downloaded prebuilt CLI binary, check its SHA-256 against the release before making it executable (release binaries are unsigned developer tools).

### Maintainer release builds (macOS)

`scripts/build_release.py` wraps `blood build --release` on macOS:

```sh
python3 scripts/build_release.py gallery.main -o ../gallery-app
../gallery-app --scene overview --theme dark --snap ../overview.png
../gallery-app --scene focused:button --theme light --scale 2 --snap ../button.png
```

## Windows x86-64

### Quick start (Windows)

Building and running PoraUI apps on Windows uses stock `blood run` / `blood build` with D3D12 and DirectWrite — **no Python, `dxc.exe`, or release builder is required**. Blood falls back to WARP when no hardware GPU adapter is available.

**1. Install Visual Studio Build Tools (C++ & Windows SDK) and LLVM (Clang 16+ and `lld-link`):**

```powershell
winget install -e --id Microsoft.VisualStudio.2022.BuildTools --override "--quiet --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
winget install -e --id LLVM.LLVM
```

**2. Open an x64 Native Tools Command Prompt, start PowerShell (`pwsh` or `powershell`), and build and run the gallery from this checkout:**

```powershell
if (Test-Path "C:\Program Files\LLVM\bin") { $env:PATH = "C:\Program Files\LLVM\bin;$env:PATH" }
$env:BLOOD_DB = Join-Path $env:TEMP "poraui-blood-store"
$env:BLOOD_CC = (Get-Command clang.exe).Source
blood pkg fetch
blood load .
blood build gallery.main -o ..\gallery-app.exe
..\gallery-app.exe --accent blood-red
```

For a new standalone app directory (using the manifest in `README.md`), run `blood pkg lock`, `blood load .`, and `blood run`.

### Maintainer release builds, benchmarks, and CI (Windows)

Only needed when building the optimized D3D12/UIA release gallery (`scripts/build_release.py`), running Windows smoke tests, or updating hardware benchmarks.

The optimized release additionally uses the Windows SDK’s `dxc.exe` to compile shader model 6 programs offline and adds a focused UI Automation `ValuePattern` edit path (stock Blood 0.0.28 reports text fields as read-only to UI Automation). Run from a Visual Studio x64 Native Tools environment (`scripts\ci\msvc.cmd` initializes it in `cmd`):

```powershell
$env:BLOOD_DB = Join-Path $env:TEMP "poraui-blood-store"
$env:BLOOD_JOBS = "3"
$env:BLOOD_THREADS = "3"
$env:PYTHONUTF8 = "1"
$env:BLOOD_CC = (Get-Command clang.exe).Source
blood pkg fetch
blood load .
blood check
blood lint
blood test --guard
python scripts/build_release.py gallery.main -o ..\gallery-app.exe --stock ..\stock-gallery.exe
..\gallery-app.exe --scene overview --theme dark --snap ..\overview.png
python scripts/windows/window_smoke.py ..\gallery-app.exe ..\window-proof
```

Run the window smoke on an interactive desktop large enough for a 1200×800 client area plus window borders. It verifies the PID and foreground window, reads only the visible client rectangle and closes its own process. Test native refresh rates on a GPU-backed machine. For physical results, verify the DXGI adapter and its driver before capture. The trace must report `backend=d3d12` on every submission. The [archived Windows guest](evidence/windows-vm.json.gz) used x86-64 emulation on ARM64 and WARP.

`measure.py` records the processor, installed RAM, Windows build, GPU and driver in `measure/platform.json`. On a host with multiple controllers, match the replay process’s 3D engine LUID to the DXGI adapter and pass its exact `Win32_VideoController` name to `measure.py --windows-gpu`. This labels the capture without changing device selection. Ambiguous names fail before sampling. To update Windows alone, place the [performance captures](../.claude/skills/performance/SKILL.md) under `ROOT/windows/{measure,stock,motion}` and run

```powershell
python scripts/performance_report.py ROOT --complete --update-windows --site ../website
python scripts/verify_measurements.py --archive ROOT --update-windows
python scripts/verify_measurements.py
```

This retains the published Mac and Linux data and verifies all three hosts against the counters. The Windows VM report and its original counters are checked separately.

Use `scripts\windows\accessibility_smoke.ps1 -Binary ..\gallery-app.exe` in a Windows PowerShell desktop session that permits local scripts. The test queries only its own windows. It checks bounds, focus, checked and mixed state, disabled and pending actions, whole-field editing, overflow rejection, invalid state, modal isolation and retirement of stale providers.

## Linux x86-64 and ARM64

### Quick start (Linux)

Building and running PoraUI apps on Linux uses stock `blood run` / `blood build` — **no Rust, Cargo, Wayland scanner, or release builder is required**. Blood 0.0.28 emits asm-free `.blood.deplibs` records directly from `pkg/ui`, so stock Clang builds cleanly without a compiler wrapper.

**1. Install system compiler, GUI/font headers, and Vulkan drivers:**

Ubuntu 24.04 / Debian 13+ (on Debian 12, add `apt.llvm.org` for `clang-19`/`lld-19`):

```sh
sudo apt-get update && sudo apt-get install -y --no-install-recommends \
  clang-19 lld-19 \
  libwayland-dev libxcb1-dev libxcb-randr0-dev libxkbcommon-dev \
  libharfbuzz-dev libfreetype-dev libfontconfig1-dev fonts-dejavu-core \
  mesa-vulkan-drivers libvulkan1 vulkan-tools
```

Fedora:

```sh
sudo dnf install -y \
  clang lld \
  wayland-devel libxcb-devel libxkbcommon-devel \
  harfbuzz-devel freetype-devel fontconfig-devel dejavu-sans-fonts \
  mesa-vulkan-drivers vulkan-loader vulkan-tools
```

Arch Linux (also install your GPU's Vulkan driver, e.g. `vulkan-radeon`, `vulkan-intel`, `nvidia-utils`, or `vulkan-swrast` for software rendering):

```sh
sudo pacman -S --needed \
  clang lld \
  wayland libxcb libxkbcommon \
  harfbuzz freetype2 fontconfig ttf-dejavu \
  vulkan-icd-loader vulkan-tools
```

**2. Install `wgpu-native 29.0.1.1` and verify your host (from a PoraUI checkout):**

```sh
python3 scripts/linux/setup.py
```

This downloads [wgpu-native 29.0.1.1](https://github.com/gfx-rs/wgpu-native/releases/tag/v29.0.1.1) for x86-64 or ARM64, verifies its SHA-256 against the pinned hashes in [scripts/ci/setup.py](../scripts/ci/setup.py), installs `/usr/local/include/webgpu/webgpu.h`, `/usr/local/include/webgpu/wgpu.h` and `/usr/local/lib/libwgpu_native.so`, configures `ldconfig` (including `/etc/ld.so.conf.d/poraui-local.conf` on Fedora/Arch), and checks Blood, Clang, `lld`, system headers and Vulkan. Pass `--check` to verify without modifying `/usr/local`, `--dry-run` to preview, or `--wgpu-only` on a runtime-only machine.

<details>
<summary>Installing wgpu-native 29.0.1.1 without a PoraUI checkout</summary>

```sh
arch="$(uname -m)"
[ "$arch" = "arm64" ] && arch="aarch64"
zip="wgpu-linux-${arch}-release.zip"
expected="95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a"
[ "$arch" = "aarch64" ] && expected="015fcdf1dbae82e614a783cc38017e5399ae0927a889fe9b69c9b664bc61b47a"
tmp="$(mktemp -d)"
curl -fsSL "https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/${zip}" -o "$tmp/$zip"
echo "${expected}  $tmp/$zip" | sha256sum -c -
unzip -q "$tmp/$zip" -d "$tmp/wgpu"
sudo install -Dm644 "$(find "$tmp/wgpu" -name webgpu.h -print -quit)" /usr/local/include/webgpu/webgpu.h
sudo install -Dm644 "$(find "$tmp/wgpu" -name wgpu.h -print -quit)" /usr/local/include/webgpu/wgpu.h
sudo install -Dm755 "$(find "$tmp/wgpu" -name libwgpu_native.so -print -quit)" /usr/local/lib/libwgpu_native.so
# Fedora/Arch do not index /usr/local/lib by default:
echo "/usr/local/lib" | sudo tee /etc/ld.so.conf.d/poraui-local.conf >/dev/null
sudo ldconfig
rm -rf "$tmp"
```

</details>

**3. Build and run the gallery from this checkout:**

```sh
export BLOOD_DB="$(mktemp -d)/store"
export BLOOD_CC=clang-19   # omit if your default clang is already 19+
export PATH="/usr/lib/llvm-19/bin:$PATH"   # Ubuntu/Debian clang-19/lld-19 only
blood pkg fetch
blood load .
blood build gallery.main -o ../gallery-app && ../gallery-app --accent blood-red
```

For a new standalone app directory (using the manifest in `README.md`), run `blood pkg lock`, `blood load .`, and `blood run`.

A downloaded prebuilt Linux binary needs only `libwgpu_native.so` (`python3 scripts/linux/setup.py --wgpu-only` from a checkout, or the manual `wgpu-native` placement above), Vulkan, and the desktop/font runtime libraries — no compiler or Rust tools. Use `vulkaninfo --summary` to confirm which adapter is active. On a headless host, Mesa’s lavapipe Vulkan ICD provides a software renderer; its timings depend heavily on available vCPUs and `LP_NUM_THREADS`.

### Maintainer release builds and CI (Linux)

Only needed when building the patched Linux release gallery (`scripts/build_release.py`) or running the X11 and AT-SPI smoke suites. The Blood component packages themselves have no Rust dependency.

The release builder reads `.blood.deplibs` from compiled objects when linking with `lld`, generates Wayland `text-input-v3` bindings, links the locked AccessKit AT-SPI adapter, and handles X11 windows destroyed during resize. Stock `blood build` remains useful for everyday apps and rendering comparisons, though it lacks those host patches and AT-SPI exposure in Blood 0.0.28.

Install Rust 1.89+ with Cargo plus the extra Ubuntu 24.04 release/CI tools:

```sh
sudo apt-get update && sudo apt-get install -y --no-install-recommends \
  libwayland-bin wayland-protocols \
  xvfb xauth xdotool \
  dbus-x11 at-spi2-core python3-dbus gsettings-desktop-schemas
python3 scripts/linux/setup.py --check --release
```

Set `PORAUI_ACCESSKIT_TARGET` outside the checkout to choose the Cargo build directory. It defaults to `$XDG_CACHE_HOME/poraui-blood/accesskit` or `~/.cache/poraui-blood/accesskit`. For a nonstandard protocol installation set `WAYLAND_PROTOCOLS_DIR` to its share directory.

```sh
export BLOOD_CC=clang-19
export PATH="/usr/lib/llvm-19/bin:$PATH"
blood pkg fetch
blood load .
python3 scripts/build_release.py gallery.main -o ../gallery-app --stock ../stock-gallery
../gallery-app --scene overview --theme light --snap ../overview.png
xvfb-run -a -s '-screen 0 1600x1000x24' python3 scripts/linux/window_smoke.py ../gallery-app ../window-proof
/usr/bin/python3 scripts/linux/accessibility_smoke.py ../gallery-app
python3 scripts/linux/notices.py --check
```

The X11 smoke uses `xdotool`, `xauth` and Xvfb; a desktop session can open the same application directly. The accessibility smoke runs in a private D-Bus session and Xvfb display, checking accessibility activation, action delivery, disabled and mixed controls, focus, editable Unicode text, modal isolation and detachment. At runtime the bridge needs the user's desktop session bus. Headless captures and sessions with `NO_AT_BRIDGE=1` do not register an accessibility tree.

## WebAssembly

For a web application, keep the `poraui` component code in Blood and supply rendering and HTML editing through the `ui.web` host. To serve the gallery, deploy the [complete 16-file bundle](../scripts/stage_site.py) together, including `atlas.js`, `frost.js`, `inter-latin.woff2` and `NOTICE.txt`. The [font check](../scripts/sync_inter.py) verifies the pinned Inter v21 Latin variable font (100–900) and license. Desktop applications use native font families.

```sh
python3 scripts/sync_inter.py
python3 scripts/build_wasm.py --out dist/wasm32-web
node scripts/check_wasm.mjs dist/wasm32-web
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist/wasm32-web
```

Open the HTTP origin with `?component=button&embed=1&theme=dark` or `?category=forms`. The module has no imports. It starts with Blood Red. Select `?accent=default-blue` for the reference blue, or pass `--accent blood-red` when capturing the desktop gallery to match the site. The website also stages all native fallback PNGs alongside the gallery. The direct message bridge validates both parent identity and origin. The website isolates each embedded document in a script-only sandbox and binds a private message port to its exact source window, a per-mount fragment and the parent origin.

The [Node check](../scripts/check_wasm.mjs) exercises the shipped Wasm and JavaScript adapter. It checks atlas bounds, band order and reuse at 1×, 2× and 3× and tests which backdrops qualify for blur. Use WebKit to verify the displayed pixels.

### WebKit pixel check

On a Mac with WebGPU, run the browser verification against the unpacked release folder. Keep npm and its links in an external directory. The test starts its own loopback server and closes the browser and server on exit.

```sh
web="$(pwd)/dist/wasm32-web"
catalog="$(pwd)/docs/api.json"
test_dir="$(mktemp -d)"
cp -R scripts/browser "$test_dir/browser"
(
  cd "$test_dir/browser"
  export PLAYWRIGHT_BROWSERS_PATH="$test_dir/drivers"
  npm ci --ignore-scripts --no-audit
  ./node_modules/.bin/playwright install webkit
  node check_webgpu.mjs "$web" "$test_dir/frames" "$catalog"
)
```

The [WebKit check](../scripts/browser/check_webgpu.mjs) requires WebGPU and checks that Inter loaded. With the catalog argument above, it captures 728 frames (182 scenes × light and dark × 1× and 2×) and checks each for the expected dimensions and nonblank content. Separate pixel checks cover the overview, switching to Blue, resizing the color picker and the frosted dialog backdrop. CI runs it against the release archive.

## Maintainer and CI prerequisites

The workspace pins Blood 0.0.28 and `package.lock` pins the package graph; later toolchains require a compatibility run, especially for the native compilation adapters and the browser ABI. Limit compilation to available memory when running the full workspace checks:

```sh
export BLOOD_DB="$(mktemp -d)/store"
export BLOOD_JOBS=3 BLOOD_THREADS=3
blood --version
blood pkg fetch
blood load .
blood check
blood lint
blood test --guard
```

The stock command is `blood build gallery.main -o ../gallery-app` (`.exe` on Windows). The same binary opens a window without output flags and captures a native GPU surface when given `--snap`.

The Python verification tools use Python 3.13 and the versions in [requirements.txt](../scripts/ci/requirements.txt); install them in a virtual environment outside the checkout. FFmpeg and ffprobe are needed for MP4s. The web build uses `wasm-ld` and Node.js 26.

## Release verification

The window smokes click a category, switch the running application to dark and back to light, and resize the client. Pass `--idle-seconds 20` to sample CPU for the settled process. `scripts/idle_sample.py PID OUT.json` also accepts a running Mac gallery process.

For cross-platform proofs, pass `--keep-stills` to `scripts/compare_replays.py`. It writes the actual release captures to `gallery` inside the output folder. Do this for both scales and compare matching sets. Missing images fail verification before any comparison starts.

```sh
python3 scripts/check_focus.py --bin ../gallery-app --out ../keyboard
python3 scripts/check_capture.py --bin ../gallery-app --video
python3 scripts/compare_platforms.py --scale 1 --macos ../mac-gallery --windows ../win-gallery --linux ../linux-gallery --out ../comparisons
python3 scripts/verify_measurements.py
```

Use `python3 scripts/verify_icons.py --bin PATH_TO_CHECKS --out artifacts/icons` after building `checks.main`. For optimized builds, pass `--stock PATH_TO_STOCK_CHECKS`. The [performance procedure](../.claude/skills/performance/SKILL.md) describes the paired release builds, frame scripts, native waits, profiles and pixel-equivalence checks.
