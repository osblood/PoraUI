# Standalone packages

Use one example per directory outside the library workspace. Save its manifest as `package.blood` and its implementation as `main.blood`. Install Blood 0.0.28, keep `BLOOD_DB` outside the directory, run `blood pkg lock` and commit the resulting `package.lock`. Then run `blood load .`, `blood check`, `blood lint` and `blood run`. For Linux host setup see [platforms](https://github.com/Porabuild/PoraUI/blob/main/bindings/blood/docs/platforms.md).

The core and theme manifests have no OS capabilities or FFI. The hostless scene harness needs the official UI library and its relayout callback, with an empty OS capability set. The optional CLI uses a host window, reads arguments and scripts, writes images and runs FFmpeg for videos. Its Git dependency must declare the delegated window and system effects. Adding those flags to ordinary controls is unnecessary.

The terminal demonstration only resolves colors. Its optional runtime has PTY and network dependencies. Review the terminal grants before adding that tier. Other examples do not grant the terminal graph.

## Civil dates

```blood
Package {
    name: "civil"
    entry: "civil.main"
    caps: []
    deps: [
        Dep { name: "poraui.core", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/core" } }
    ]
}
```

```blood
namespace civil

/// Return zero when the installed package behaves as expected.
pub fn main() -> u8 {
    if poraui.core.DateValue.parse("2000-02-29").is_some() && poraui.core.DateValue.parse("1900-02-29").is_none() { 0 } else { 1 }
}
```

## Theme tokens

```blood
Package {
    name: "colors"
    entry: "colors.main"
    caps: []
    deps: [
        Dep { name: "poraui.core", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/core" } }
        Dep { name: "poraui.theme", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/theme" } }
    ]
}
```

```blood
namespace colors

/// Return zero when the installed package behaves as expected.
pub fn main() -> u8 {
    if poraui.theme.Theme.dark().is_dark() && !poraui.theme.Theme.light().is_dark() { 0 } else { 1 }
}
```

## Hostless interaction test

```blood
Package {
    name: "controls"
    entry: "controls.main"
    caps: []
    deps: [
        Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }
        Dep { name: "poraui.scene", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/scene" } }
    ]
}
```

```blood
namespace controls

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
```

## Terminal palette

```blood
Package {
    name: "shellcolors"
    entry: "shellcolors.main"
    deps: [
        Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }
        Dep { name: "poraui.core", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/core" } }
        Dep { name: "poraui.theme", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/theme" } }
        Dep { name: "ui.terminal", source: .Blood, allow_ffi: true, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }
        Dep { name: "poraui.terminal", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/adapters/terminal" }, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }
    ]
    grants: [
        Grant { source: .Blood, via: ["ui.terminal", "http"], caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }
        Grant { source: .Blood, via: ["ui.terminal", "pty"], allow_ffi: true }
        Grant { source: .Blood, via: ["ui.terminal", "http", "schedule"], caps: [.Clock] }
        Grant { source: .Blood, via: ["ui.terminal", "http", "tls"], caps: [.Fs] }
        Grant { source: .Blood, via: ["ui.terminal", "http", "tls.io"], caps: [.Fs, .Net] }
    ]
}
```

```blood
namespace shellcolors

/// Return zero when the installed package behaves as expected.
pub fn main() -> u8 {
    if poraui.terminal.palette(poraui.theme.Theme.dark()).bg != poraui.terminal.palette(poraui.theme.Theme.light()).bg { 0 } else { 1 }
}
```

## Capture the hello example

```blood
Package {
    name: "hello"
    entry: "hello.main"
    deps: [
        Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }
        Dep { name: "poraui.core", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/core" } }
        Dep { name: "poraui.theme", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/theme" } }
        Dep { name: "poraui", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/components" } }
        Dep { name: "poraui.scene", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/scene" } }
        Dep { name: "poraui.capture", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/headless" }, allow_ffi: true, caps: [.Env, .Fs, .Process, .Stdio] }
    ]
}
```

Save [the program](https://porabuild.com/poraui/agent-files/hello.blood) as `main.blood`. Run `blood run hello.main -- --scene on --theme light --accent default --snap hello.png`.

## Capture the form example

```blood
Package {
    name: "form"
    entry: "form.main"
    deps: [
        Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }
        Dep { name: "poraui.core", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/core" } }
        Dep { name: "poraui.theme", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/theme" } }
        Dep { name: "poraui", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/components" } }
        Dep { name: "poraui.scene", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/scene" } }
        Dep { name: "poraui.capture", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/headless" }, allow_ffi: true, caps: [.Env, .Fs, .Process, .Stdio] }
    ]
}
```

Save [the program](https://porabuild.com/poraui/agent-files/form.blood) as `main.blood`. Run `blood run form.main -- --scene filled --theme light --accent default --snap form.png`.

## Capture the theme_switch example

```blood
Package {
    name: "theme_switch"
    entry: "theme_switch.main"
    deps: [
        Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }
        Dep { name: "poraui.core", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/core" } }
        Dep { name: "poraui.theme", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/theme" } }
        Dep { name: "poraui", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/components" } }
        Dep { name: "poraui.scene", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/scene" } }
        Dep { name: "poraui.capture", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/headless" }, allow_ffi: true, caps: [.Env, .Fs, .Process, .Stdio] }
    ]
}
```

Save [the program](https://porabuild.com/poraui/agent-files/theme_switch.blood) as `main.blood`. Run `blood run theme_switch.main -- --scene default --theme light --accent default --snap theme_switch.png`.

## Capture the workspace example

```blood
Package {
    name: "workspace"
    entry: "workspace.main"
    deps: [
        Dep { name: "ui", source: .Blood, allow_ffi: true, allow_callbacks: ["blood_ui_live_relayout_cb"] }
        Dep { name: "poraui.core", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/core" } }
        Dep { name: "poraui.theme", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/theme" } }
        Dep { name: "poraui", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/components" } }
        Dep { name: "poraui.scene", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/scene" } }
        Dep { name: "poraui.capture", source: .Git { url: "https://github.com/Porabuild/PoraUI.git", tag: "v0.3.0", path: "bindings/blood/packages/headless" }, allow_ffi: true, caps: [.Env, .Fs, .Process, .Stdio] }
    ]
}
```

Save [the program](https://porabuild.com/poraui/agent-files/workspace.blood) as `main.blood`. Run `blood run workspace.main -- --scene projects --theme light --accent default --snap workspace.png`.
