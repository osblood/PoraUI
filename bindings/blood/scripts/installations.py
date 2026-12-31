"""Standalone Git installs used by the documentation and the clean-room consumer check."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = "https://github.com/Porabuild/PoraUI.git"
# The revision every install snippet pins: a commit until the first release with
# the bindings/ layout, then its tag. bump_release.py rewrites it.
REF = "v0.4.0"
EXAMPLES = {
    "hello": ("on", 460, 340),
    "form": ("filled", 580, 760),
    "theme_switch": ("default", 640, 600),
    "workspace": ("projects", 1040, 720),
}

CONTROLS = """namespace controls

@derive(Copy)
priv enum Msg { Act }
@derive(Copy)
priv struct Model { clicked: bool = false }

impl ui.App<Msg> for Model {
    fn draw(_s: Model, mut v: ui.View<Msg>) {
        v.button_box("tap", "Activate", .Fixed(100.0), .Fixed(36.0), v.style(ui.Style {}), Msg.Act)
    }

    fn on(mut s: Model, msg: Msg, mut _cmds: ui.Cmds<Msg>) {
        match msg { .Act => s.clicked = true }
    }
}

/// Check hit testing and semantics without a filesystem or a native window.
pub fn main() -> u8 {
    let h = poraui.scene.Harness.open<Model, Msg>(Model {}, 240.0, 100.0, false)
    h.redraw()
    if !h.speak("tap").contains("Activate") { return 1 }
    if !h.click("tap") || !h.model.clicked { return 2 }
    0
}
"""


def program(name, expression):
    return f"""namespace {name}

/// Return zero when the installed package behaves as expected.
pub fn main() -> u8 {{
    if {expression} {{ 0 }} else {{ 1 }}
}}
"""


def manifest(name, dependencies, *, pure=False, grants=""):
    caps = "    caps: []\n" if pure else ""
    deps = "\n".join(f"        {d}" for d in dependencies)
    return f"""Package {{
    name: "{name}"
    entry: "{name}.main"
{caps}    deps: [
{deps}
    ]
{grants}}}
"""


def pin(ref):
    """Name a release tag or a commit the way a Blood Git source expects."""
    return f'tag: "{ref}"' if ref.startswith("v") else f'rev: "{ref}"'


def installations(ref):
    def git(name, location, authorities=""):
        return (
            f'Dep {{ name: "{name}", source: .Git {{ url: "{UPSTREAM}", '
            f'{pin(ref)}, path: "{location}" }}{authorities} }}'
        )

    ui = 'Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }'
    core = git("poraui.core", "bindings/blood/packages/core")
    theme = git("poraui.theme", "bindings/blood/packages/theme")
    scene = git("poraui.scene", "bindings/blood/packages/scene")
    capture = git(
        "poraui.capture",
        "bindings/blood/packages/headless",
        ", allow_ffi: true, caps: [.Env, .Fs, .Process, .Stdio]",
    )
    terminal_caps = ", caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler]"
    terminal = git("poraui.terminal", "bindings/blood/adapters/terminal", terminal_caps)
    native = (
        'Dep { name: "ui.terminal", source: .Blood, allow_ffi: true'
        + terminal_caps
        + " }"
    )
    workspace = (ROOT / "workspace.blood").read_text(encoding="utf-8")
    grants = (
        "    grants: ["
        + workspace.split("    grants: [", 1)[1].split("    ]", 1)[0]
        + "    ]\n"
    )
    cases = {
        "civil": {
            "label": "Civil dates",
            "manifest": manifest("civil", [core], pure=True),
            "program": program(
                "civil",
                'poraui.core.DateValue.parse("2000-02-29").is_some() && poraui.core.DateValue.parse("1900-02-29").is_none()',
            ),
        },
        "colors": {
            "label": "Theme tokens",
            "manifest": manifest("colors", [core, theme], pure=True),
            "program": program(
                "colors",
                "poraui.theme.Theme.dark().is_dark() && !poraui.theme.Theme.light().is_dark()",
            ),
        },
        "controls": {
            "label": "Hostless interaction test",
            "manifest": manifest("controls", [ui, scene], pure=True),
            "program": CONTROLS,
        },
        "shellcolors": {
            "label": "Terminal palette",
            "manifest": manifest(
                "shellcolors", [ui, core, theme, native, terminal], grants=grants
            ),
            "program": program(
                "shellcolors",
                "poraui.terminal.palette(poraui.theme.Theme.dark()).bg != poraui.terminal.palette(poraui.theme.Theme.light()).bg",
            ),
        },
    }
    for name in EXAMPLES:
        cases[name] = {
            "label": f"Capture the {name} example",
            "manifest": manifest(
                name,
                [ui, core, theme, git("poraui", "bindings/blood/packages/components"), scene, capture],
            ),
            "program": (ROOT / f"examples/{name}/main.blood").read_text(
                encoding="utf-8"
            ),
        }
    return cases


def installation_guide(cases):
    sections = [
        """# Standalone packages

Use one example per directory outside the library workspace. Save its manifest as `package.blood` and its implementation as `main.blood`. Install Blood 0.0.28, keep `BLOOD_DB` outside the directory, run `blood pkg lock` and commit the resulting `package.lock`. Then run `blood load .`, `blood check`, `blood lint` and `blood run`. For Linux host setup see [platforms](https://github.com/Porabuild/PoraUI/blob/main/bindings/blood/docs/platforms.md).

The core and theme manifests have no OS capabilities or FFI. The hostless scene harness needs the official UI library and its relayout callback, with an empty OS capability set. The optional CLI uses a host window, reads arguments and scripts, writes images and runs FFmpeg for videos. Its Git dependency must declare the delegated window and system effects. Adding those flags to ordinary controls is unnecessary.

The terminal demonstration only resolves colors. Its optional runtime has PTY and network dependencies. Review the terminal grants before adding that tier. Other examples do not grant the terminal graph."""
    ]
    for name, spec in cases.items():
        parts = [
            "## " + spec["label"],
            "```blood\n" + spec["manifest"].rstrip() + "\n```",
        ]
        if name in EXAMPLES:
            scene = EXAMPLES[name][0]
            parts.append(
                f"Save [the program](https://porabuild.com/poraui/agent-files/{name}.blood) as `main.blood`. "
                f"Run `blood run {name}.main -- --scene {scene} --theme light --accent default --snap {name}.png`."
            )
        else:
            parts.append("```blood\n" + spec["program"].rstrip() + "\n```")
        sections.extend(parts)
    return "\n\n".join(sections) + "\n"
