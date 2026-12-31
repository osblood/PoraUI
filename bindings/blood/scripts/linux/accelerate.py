#!/usr/bin/env python3
"""Stage the pinned Linux renderer, including X11 surface lifetime and interior coverage."""

import argparse
import os
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_wasm import replace
from native_ir import compile_executable

HERE = Path(__file__).resolve().parent
SHADER = "7836f1502ad94e4b417e8a76c0163a42498e3272b484438f3abaa4c5a5b2bbb5"
HOST = "1f11d9bb31898c650e35298c1d50113e1968fa70fc6e447b5fa5ffe32689ce92"
SHELL = "a9a6ecb5958a144a07a59190b95a594dfd40ad03ebd98a634c2bd0cc1a82f799"
X11 = "c44e33a498e9f99d5a065eab60aa4c5bd8e4bccb5f07a91943df07ee81fb949f"
PROTOCOLS = "44c1e564af9fbf761c23f48db64a174db1b1b1bd37d8e07c4810cc0593b860b2"
SHELL_HEADER = "ea3749efcf7cfe0839461aa74d0008ce1d1b82fd9d5b3a4b341e4b32afbb57c8"


def accessibility_archive():
    default = (
        Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
        / "poraui-blood"
        / "accesskit"
    )
    cache = Path(os.environ.get("PORAUI_ACCESSKIT_TARGET", default)).resolve()
    if cache.is_relative_to(HERE.parents[1]):
        raise ValueError("Keep the native SDK cache outside the checkout")
    subprocess.run(
        [
            "cargo",
            "build",
            "--manifest-path",
            HERE / "accessibility/Cargo.toml",
            "--locked",
            "--release",
            "--jobs",
            "3",
            "--target-dir",
            cache,
        ],
        check=True,
    )
    return cache / "release/libporaui_atspi.a"


def accessibility_host(shell, header, x11):
    gate = "UI_LINUX_HAS_ATSPI && UI_LINUX_A11Y_ENABLED"
    if (
        sha256(header.read_bytes()).hexdigest() != SHELL_HEADER
        or shell.read_text().count(gate) != 11
    ):
        raise ValueError(
            "Review native accessibility registration before changing the pinned runtime"
        )
    # The stock provider depends on DBus headers. The linked AccessKit provider
    # uses its own AT-SPI connection and requires no libdbus development SDK.
    header.write_text(
        replace(
            replace(header.read_text(), gate, "UI_LINUX_A11Y_ENABLED"),
            "    UiLinuxA11y *a11y;",
            """    UiLinuxA11y *a11y;
    uint64_t hero_access_target;
    bool hero_access_focused;""",
        )
    )
    src = shell.read_text().replace(gate, "UI_LINUX_A11Y_ENABLED")
    src = replace(
        src, "#define UI_LINUX_A11Y_ENABLED 0", "#define UI_LINUX_A11Y_ENABLED 1"
    )
    key = "static pthread_mutex_t g_linux_a11y_mu = PTHREAD_MUTEX_INITIALIZER;"
    src = replace(src, key, key + "\n" + (HERE / "accessibility/host.inc").read_text())
    src = replace(
        src,
        "    caps |= UI_CAP_A11Y;",
        "    if (hero_desktop_accessible()) caps |= UI_CAP_A11Y;",
    )
    src = replace(
        src,
        "    s->focused = on;",
        """    s->focused = on;
    pthread_mutex_lock(&g_linux_a11y_mu);
    if (s->a11y) poraui_access_focus(s->a11y, on);
    pthread_mutex_unlock(&g_linux_a11y_mu);""",
    )
    key = "UI_LINUX_INTERNAL void set_size(LinuxShell *s, uint32_t w, uint32_t h) {"
    src = replace(src, key, (HERE / "accessibility/edit.inc").read_text() + "\n" + key)
    src = replace(
        src,
        "    s->focused = on;",
        """    s->focused = on;
    pthread_mutex_lock(&s->mu);
    s->hero_access_focused = on;
    pthread_mutex_unlock(&s->mu);""",
    )
    src = replace(
        src,
        "    old_a11y = s->a11y;",
        """    old_a11y = s->a11y;
    s->hero_access_target = 0;
    s->hero_access_focused = false;""",
    )
    src = src.replace("ui_linux_a11y_destroy(", "poraui_access_close(")
    src = src.replace(
        "if (!s->a11y) s->a11y = ui_linux_a11y_create(s->title);",
        "(void)hero_provider(s, host);",
    )
    src = replace(
        src,
        "ok = ui_linux_a11y_update(",
        """if (focus_changed) {
            pthread_mutex_lock(&s->mu);
            s->hero_access_target = focus_id;
            s->hero_access_focused = s->focused;
            pthread_mutex_unlock(&s->mu);
        }
        ok = poraui_access_update(""",
    )
    src = replace(
        src,
        "focus_id, focus_changed != 0uLL",
        "focus_id, focus_changed != 0uLL, s->w_pt, s->h_pt, effective_scale(s)",
    )
    src = replace(
        src, "ok = ui_linux_a11y_announce(", "ok = poraui_access_announce("
    )
    src = replace(
        src,
        "    uint64_t ok = 0u;\n    if (s->a11y) {",
        "    uint64_t ok = s->kind == UI_SURFACE_HEADLESS;\n    if (s->a11y) {",
    )
    shell.write_text(src)
    key = "                set_size(s, nw, nh);"
    x11.write_text(
        replace(
            x11.read_text(),
            key,
            key
            + """
                pthread_mutex_lock(&g_linux_a11y_mu);
                hero_access_bounds(s);
                pthread_mutex_unlock(&g_linux_a11y_mu);""",
        )
    )


def text_input(stage):
    # Blood 0.0.28 probes for both generated files, but ships neither. Generate
    # the protocol into the disposable SDK copy shared by the shell and bindings.
    xml = (
        Path(os.environ.get("WAYLAND_PROTOCOLS_DIR", "/usr/share/wayland-protocols"))
        / "unstable/text-input/text-input-unstable-v3.xml"
    )
    if not xml.is_file() or not shutil.which("wayland-scanner"):
        raise RuntimeError(
            "The Linux release needs wayland-protocols and wayland-scanner"
        )
    target = stage / "linux/third_party"
    for mode, suffix in [
        ("client-header", "client-protocol.h"),
        ("private-code", "protocol.c"),
    ]:
        subprocess.run(
            [
                "wayland-scanner",
                mode,
                xml,
                target / ("text-input-unstable-v3-" + suffix),
            ],
            check=True,
        )


def desktop_host(source, work):
    # shell_linux.c includes x11_linux.c as a unity build. Change only the
    # release staging copy. The package store and exported IR stay immutable.
    stage = work / "native-shell"
    shutil.copytree(
        source.parent.parent, stage, dirs_exist_ok=True, copy_function=shutil.copyfile
    )
    text_input(stage)
    x11 = stage / "linux/x11_linux.c"
    if (
        sha256(source.read_bytes()).hexdigest() != SHELL
        or sha256(x11.read_bytes()).hexdigest() != X11
    ):
        raise ValueError(
            "Review XCB window lifetime before changing the pinned runtime"
        )
    key = "        if (type == XCB_CLIENT_MESSAGE) {"
    x11.write_text(
        replace(
            x11.read_text(),
            key,
            """        // A server-side destroy has no WM_DELETE_WINDOW handshake.
        // Retire this shell only, and never destroy the same XID again.
        if (type == XCB_DESTROY_NOTIFY && !synthetic && s->xwin != XCB_NONE &&
            ((const xcb_destroy_notify_event_t *)ev)->window == s->xwin) {
            s->xwin = XCB_NONE;
            free(ev);
            shell_die(s);
            return;
        }
"""
            + key,
        )
    )
    shell = stage / "linux" / source.name
    accessibility_host(shell, shell.with_name("shell_linux.h"), x11)
    return shell


def guard_swapchain(src):
    # XCB can deliver a final ConfigureNotify *before* DestroyNotify. Also,
    # acquire() can notice surface loss while XCB has yet to drain its queue.
    # Check the window only when (re)configuring, outside the normal draw path.
    src = replace(
        src,
        "#include <webgpu/wgpu.h>",
        """#include <webgpu/wgpu.h>
#if UI_LINUX_HAS_SHELL
#include <xcb/xcb.h>
#endif""",
    )
    src = replace(
        src,
        "    bool                surface_configured;",
        """    bool                surface_configured;
#if UI_LINUX_HAS_SHELL
    xcb_connection_t   *hero_xcb;
    xcb_window_t        hero_xwindow;
#endif""",
    )
    src = replace(
        src,
        "            xcb.window = surf->xcb_window;",
        """            xcb.window = surf->xcb_window;
#if UI_LINUX_HAS_SHELL
            g->hero_xcb = surf->display;
            g->hero_xwindow = surf->xcb_window;
#endif""",
    )
    return replace(
        src,
        "    wgpuSurfaceConfigure(g->surface, &cfg);",
        """#if UI_LINUX_HAS_SHELL
    if (g->hero_xcb) {
        xcb_generic_error_t *error = NULL;
        xcb_get_geometry_cookie_t cookie = xcb_get_geometry(g->hero_xcb, g->hero_xwindow);
        xcb_get_geometry_reply_t *geometry = xcb_get_geometry_reply(g->hero_xcb, cookie, &error);
        const bool available = geometry && !error && !xcb_connection_has_error(g->hero_xcb);
        free(error);
        free(geometry);
        if (!available) {
            g->surface_ok = false;
            return false;
        }
    }
#endif
    wgpuSurfaceConfigure(g->surface, &cfg);""",
    )


def shader_source(src):
    src = replace(
        src,
        "struct QuadVOut {",
        """struct QuadVOut {
    @location(2) @interpolate(flat) solid: vec4<f32>,
    @location(3) @interpolate(flat) ink: vec4<f32>,
    @location(4) @interpolate(flat) ramp: vec4<f32>,""",
    )
    src = replace(
        src,
        "    out.iid = iid;\n    return out;\n}\n\n@fragment\nfn quad_fs",
        "    out.iid = iid;\n"
        + (HERE / "solid_vertex.wgsl").read_text()
        + "    return out;\n}\n\n@fragment\nfn quad_fs",
    )
    key = "fn quad_fs(in: QuadVOut) -> @location(0) vec4<f32> {\n"
    src = replace(src, key, key + (HERE / "solid_fragment.wgsl").read_text())
    return src + "\n" + (HERE / "flat.wgsl").read_text()


def solid_rectangles(src):
    src = replace(
        src,
        "    WGPURenderPipeline  quad_pso;",
        "    WGPURenderPipeline  hero_flat;\n    WGPURenderPipeline  quad_pso;",
    )
    key = '    g->quad_pso = make_pso(g, g->frame_pl, "quad_vs", "quad_fs");'
    src = replace(
        src,
        key,
        key
        + """
    WGPUAdapterInfo info = WGPU_ADAPTER_INFO_INIT;
    if (wgpuAdapterGetInfo(g->adapter, &info) == WGPUStatus_Success) {
        if (info.adapterType == WGPUAdapterType_CPU)
            g->hero_flat = make_pso(g, g->frame_pl, "flat_vs", "flat_fs");
        wgpuAdapterInfoFreeMembers(info);
    }""",
    )
    key = "    WGPURenderPipeline psos[5] ="
    src = replace(
        src,
        key,
        "    if (g->hero_flat) wgpuRenderPipelineRelease(g->hero_flat);\n" + key,
    )
    key = "static void draw_quads("
    src = replace(src, key, (HERE / "flat.inc").read_text() + "\n" + key)
    for before, after in [
        (
            "bool is_vib = g->quads[i].kind == 1u;",
            "WGPURenderPipeline pipe = hero_quad_pipeline(g, g->quads + i);",
        ),
        (
            "(g->quads[j].kind == 1u) == is_vib",
            "hero_quad_pipeline(g, g->quads + j) == pipe",
        ),
        ("is_vib ? g->vibrancy_pso : g->quad_pso", "pipe"),
        (
            "    WGPURenderPassDescriptor rpd = WGPU_RENDER_PASS_DESCRIPTOR_INIT;",
            "    uint32_t first = hero_background(g, base_q, &ca.clearValue);\n    WGPURenderPassDescriptor rpd = WGPU_RENDER_PASS_DESCRIPTOR_INIT;",
        ),
        ("draw_layer(g, rp, 0u, base_q,", "draw_layer(g, rp, first, base_q - first,"),
    ]:
        src = replace(src, before, after)
    return src


def adapt(source, work):
    if source.name == "shell_linux.c":
        return desktop_host(source, work)
    if source.name == "protocols_linux.c":
        if sha256(source.read_bytes()).hexdigest() != PROTOCOLS:
            raise ValueError(
                "Review Wayland protocol declarations for the pinned runtime"
            )
        # Native IR may list this unit before the shell. Its copy is consumed
        # only after the entire manifest has passed integrity verification.
        return work / "native-shell" / "linux" / source.name
    if source.name != "wgpu_linux.c":
        return source
    stage = work / "native"
    shutil.copytree(
        source.parent.parent, stage, dirs_exist_ok=True, copy_function=shutil.copyfile
    )
    file = stage / "linux" / "shaders.wgsl.inc"
    if (
        sha256(file.read_bytes()).hexdigest() != SHADER
        or sha256(source.read_bytes()).hexdigest() != HOST
    ):
        raise ValueError("Review the Linux adapter before changing the pinned runtime")
    file.write_text(shader_source(file.read_text()))
    src = solid_rectangles(guard_swapchain(source.read_text()))
    src = replace(
        src,
        "struct UiGpu {",
        """typedef struct HeroTiming { uint64_t submit_ns, wait_ns; uint32_t cleared, flat; } HeroTiming;
struct UiGpu {
    HeroTiming *hero_timings;
    unsigned hero_count;
    uint32_t hero_flat_quads;""",
    )
    key = "        wgpuRenderPassEncoderSetPipeline(rp, pipe);"
    src = replace(
        src,
        key,
        key
        + """
        if (g->hero_timings && pipe == g->hero_flat) g->hero_flat_quads += j - i;""",
    )
    key = "    uint32_t first = hero_background(g, base_q, &ca.clearValue);"
    src = replace(src, key, key + "\n    g->hero_flat_quads = 0u;")
    key = "    g->headless = !surf || surf->kind == UI_SURFACE_HEADLESS;"
    src = replace(
        src,
        key,
        key
        + """
    const char *trace = getenv("PORAUI_TRACE_GPU");
    if (g->headless && trace && strcmp(trace,"1")==0) g->hero_timings=calloc(1024,sizeof(HeroTiming));""",
    )
    key = "    return present_elapsed_us(presented, t0, t1);"
    src = replace(
        src,
        key,
        """    if (g->hero_timings && g->hero_count<1024) {
        uint64_t end=now_ns();
        g->hero_timings[g->hero_count++]=(HeroTiming){t1-t0,end-t1,first,g->hero_flat_quads};
    }
"""
        + key,
    )
    key = "    // Let every submitted frame finish before its buffers and textures go away."
    src = replace(
        src,
        key,
        r"""    if (g->hero_timings) {
        for (unsigned i=0;i<g->hero_count;i++) {
            HeroTiming frame=g->hero_timings[i];
            fprintf(stderr,"hero gpu: backend=vulkan submit_us=%llu fence_us=%llu cleared=%u flat=%u\n",
                (unsigned long long)(frame.submit_ns/1000),
                (unsigned long long)(frame.wait_ns/1000), frame.cleared, frame.flat);
        }
        free(g->hero_timings);
    }
"""
        + key,
    )
    dest = stage / "linux" / source.name
    dest.write_text(src)
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ir", type=Path, required=True)
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args()
    compile_executable(
        args.ir,
        args.out,
        native_edit=adapt,
        platform_archives=(accessibility_archive(),),
    )
