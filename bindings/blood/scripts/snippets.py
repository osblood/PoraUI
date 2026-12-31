"""Small, stateful Blood apps shared by the website, agent reference and compiler gate."""

from textwrap import indent

ITEMS = '[poraui.Item { key: "photos", label: "Photos", detail: "Your library" }, poraui.Item { key: "music", label: "Music", detail: "Your playlists" }]'
DATE = "poraui.core.DateValue.new(2026, 9, 5) ?? poraui.core.DateValue.epoch()"
END = "poraui.core.DateValue.new(2026, 9, 12) ?? poraui.core.DateValue.epoch()"
COLOR = "poraui.core.PickerColor.from_linear(poraui.theme.Preset.accent(.BloodRed, true))"
TEXT = 'poraui.text(mut v, "copy", "Changes are saved locally.", t, poraui.Text { muted: true })'
BUTTON = 'poraui.button(mut v, "save", "Save", t, poraui.Button { icon: .Some(.Check) }, Msg.Act)'
ACTION = 'poraui.button(mut v, "action", "Continue", t, poraui.Button {}, Msg.Act)'
INPUT = 'poraui.input(mut v, "name", "Name", s.value, t, poraui.Input {}) { move value => .Changed(move value) }'
SIMPLE = {
    "alert": 'poraui.alert(mut v, "saved", t, poraui.Alert { title: "Changes saved", color: .Success }, .None)',
    "avatar": 'poraui.avatar(mut v, "owner", "Ada Lovelace", t, poraui.Avatar { color: .Accent })',
    "chip": 'poraui.chip(mut v, "status", "Ready", t, poraui.Chip { color: .Success })',
    "empty_state": 'poraui.empty_state(mut v, "empty", t, poraui.EmptyState { title: "No results", description: "Try adjusting your filters.", icon: .Some(.Inbox) }) { mut v =>\n    '
    + ACTION
    + "\n}",
    "pora_icon": 'poraui.pora_icon(mut v, "rocket", .Rocket, 24.0, t.accent, "Launch")',
    "progress_circle": 'poraui.progress_circle(mut v, "progress", "Upload", 0.72, t, poraui.ProgressCircle { show_value: true })',
    "skeleton": 'poraui.skeleton(mut v, "placeholder", t, 208.0, 18.0)',
    "spinner": 'poraui.spinner(mut v, "activity", "Loading projects", t, .Accent, 28.0)',
    "surface": 'poraui.surface(mut v, "panel", t, .Secondary, ui.Box { pad: ui.Insets.all(16.0) }) { mut v =>\n    '
    + TEXT
    + "\n}",
    "separator": 'poraui.separator(mut v, "line", .Horizontal, t)',
    "typography": 'poraui.typography(mut v, "intro", t, poraui.Typography { title: "Project", detail: "Configuration", expression: "poraui.theme.Theme.dark()" })',
    "scroll_shadow": """poraui.scroll_shadow(mut v, "feed", t, ui.Size { w: 240.0, h: 160.0 }, 24.0) { mut v =>
    let style = v.style(ui.Style { color: .Some(poraui.ink(t.foreground)), text_trim: .Cap })
    for i in 1..=12 { v.text_box("$i", "Activity $i", .Fill, .Fixed(32.0), style) }
}""",
    "badge": """poraui.badge(mut v, "inbox", "3", t, .Danger) { mut v =>
    poraui.avatar(mut v, "person", "Grace Hopper", t, poraui.Avatar {})
}""",
    "kbd": 'poraui.kbd(mut v, "keys", "Ctrl K", t)',
    "label": """poraui.label(mut v, "label", "Work email", true, t)
poraui.description(mut v, "hint", "Use your team account.", t)
poraui.field_error(mut v, "error", "Enter a valid email address.", t)""",
    "meter": 'poraui.meter(mut v, "quota", "Storage", 0.64, t, poraui.Progress { color: .Success })',
    "progress_bar": 'poraui.progress_bar(mut v, "build", "Build", .Some(0.64), t, poraui.Progress {})',
    "color_swatch": f'poraui.color_swatch(mut v, "accent", {COLOR}, 36.0, t)',
}
BOOL = {
    "button": 'poraui.button(mut v, "save", if s.on { "Saved" } else { "Save" }, t, poraui.Button { icon: .Some(.Check) }, Msg.Act)',
    "card": """poraui.card(mut v, "project", t, poraui.Card {}) { mut v =>
    poraui.card_header(mut v) { mut v =>
        poraui.card_title(mut v, "Project settings", t)
        poraui.card_description(mut v, "Configure your workspace.", t)
    }
    poraui.card_content(mut v) { mut v =>
        poraui.switch(mut v, "live", "Live updates", s.on, t, poraui.Choice {}, Msg.Act)
    }
    poraui.card_footer(mut v) { mut v =>
        poraui.button(mut v, "save", "Toggle", t, poraui.Button {}, Msg.Act)
    }
}""",
    "button_group": """poraui.button_group(mut v, "actions", .Horizontal) { mut v =>
    poraui.button(mut v, "run", if s.on { "Stop" } else { "Run" }, t, poraui.Button { edge: .First }, Msg.Act)
    poraui.button(mut v, "more", "Toggle run", t, poraui.Button { edge: .Last, icon: .Some(.Repeat), icon_only: true }, Msg.Act)
}""",
    "toggle_button": 'poraui.toggle_button(mut v, "bold", "Bold", s.on, t, poraui.Button {}, Msg.Act)',
    "close_button": """if !s.on { poraui.close_button(mut v, "close", "Dismiss message", t, Msg.Act) }
else { poraui.button(mut v, "restore", "Restore", t, poraui.Button {}, Msg.Act) }""",
    "link": 'poraui.link(mut v, "details", if s.on { "Hide details" } else { "Show details" }, .Accent, false, t, Msg.Act)\nif s.on { '
    + TEXT
    + " }",
    "toolbar": """poraui.toolbar(mut v, "options", "Formatting commands", t) { mut v =>
    poraui.toggle_button(mut v, "bold", "Bold", s.on, t, poraui.Button {}, Msg.Act)
    poraui.kbd(mut v, "key", "B", t)
}""",
    "checkbox": 'poraui.checkbox(mut v, "terms", "Accept terms", s.on, t, poraui.Choice {}, Msg.Act)',
    "switch": 'poraui.switch(mut v, "lights", "Studio lights", s.on, t, poraui.Choice { color: .Success }, Msg.Act)',
    "disclosure": """poraui.disclosure(mut v, "details", "Details", s.on, t, poraui.Disclosure {}, Msg.Act) { mut v =>
    """
    + TEXT
    + """
}""",
}
FIELDS = {
    "input": INPUT,
    "field": 'poraui.field(mut v, "profile", "Full name", true, t) { mut v =>\n    '
    + INPUT
    + "\n}",
    "fieldset": 'poraui.fieldset(mut v, "profile", "Profile", t) { mut v =>\n    '
    + INPUT
    + "\n}",
    "input_group": """let parts = poraui.Affixes { prefix: "https://", suffix: ".example.com" }
poraui.input_group(mut v, "address", "Workspace", s.value, parts, t, poraui.Input {}) { move value => .Changed(move value) }""",
    "input_otp": 'poraui.input_otp(mut v, "otp", s.value, 6, t, poraui.Input {}) { move value => .Changed(move value) }',
    "search_field": 'poraui.search_field(mut v, "query", "Search", s.value, t, poraui.Input {}) { move value => .Changed(move value) }',
}
PANELS = {
    "modal": """poraui.modal(mut v, "layer", "Create project", t, poraui.Panel {}, Msg.Close) { mut v =>
    poraui.button(mut v, "cancel", "Cancel", t, poraui.Button { variant: .Secondary }, Msg.Close)
}""",
    "alert_dialog": """let alert = poraui.AlertDialog { title: "Discard changes?", detail: "Local edits will be lost.", confirm: "Discard" }
poraui.alert_dialog(mut v, "layer", t, alert, Msg.Close, Msg.Accept)""",
    "drawer": """poraui.drawer(mut v, "layer", "Settings", .Right, t, poraui.Panel {}, Msg.Close) { mut v =>
    poraui.button(mut v, "done", "Done", t, poraui.Button {}, Msg.Close)
}""",
    "popover": """poraui.popover(mut v, "layer", t, placement, Msg.Close) { mut v =>
    poraui.card_title(mut v, "Quick note", t)
}""",
    "hover_card": """poraui.hover_card(mut v, "layer", t, placement, Msg.Close) { mut v =>
    poraui.card_title(mut v, "Ada Lovelace", t)
}""",
    "tooltip": 'poraui.tooltip(mut v, "layer", "Search the workspace", t, placement, Msg.Close)',
    "toast": 'poraui.toast(mut v, poraui.Toast { key: "saved", title: "Changes saved" }, t, Msg.Close)',
}


def app(
    name, body, fields="", msg="Act", update="let _ = msg", *, stack=False, init=""
):
    if "??" in fields:
        # Blood requires closed constants or pure calls in default initializers.
        # The checked date constructor returns Option, so resolve it in main.
        actual = []
        for line in fields.splitlines():
            if "??" in line:
                key, value = line.split(" = ", 1)
                init = key.split(":")[0] + ": " + value
                actual.append(key)
            else:
                actual.append(line)
        fields = "\n".join(actual)
    model = "    theme: poraui.theme.Theme"
    if fields:
        model += "\n" + indent(fields, "    ")
    if stack:
        view = (
            'v.stack("root", ui.Box { h: .Fill, style: v.style(ui.Style { bg: .Some(poraui.ink(t.background)) }) }) { mut v =>\n'
            + indent(body, "    ")
            + "\n}"
        )
    else:
        view = (
            'poraui.page(mut v, "page", t) { mut v =>\n    v.col("sample", ui.Box { w: .Fixed(360.0), gap: 12.0, align: .Center }) { mut v =>\n'
            + indent(body, "        ")
            + "\n    }\n}"
        )
    argv = (
        "Model { theme: poraui.theme.Theme.skin(.Dark, .BloodRed)"
        + (", " + init if init else "")
        + " }"
    )
    handler = "mut s" if "s." in update else "mut _s"
    commands = "mut cmds" if "cmds" in update else "mut _cmds"
    owns = (
        "str",
        "FieldChange",
        "SegmentEvent",
        "DateEvent",
        "ColorEvent",
        "NumberEvent",
        "poraui.PickerEvent",
    )
    derive = "" if any(token in msg for token in owns) else "@derive(Copy)\n"
    return f"""namespace sample_{name}

{derive}priv enum Msg {{ {msg} }}
priv struct Model {{
{model}
}}

priv fn draw(s: Model, mut v: ui.View<Msg>) {{
    let t = s.theme
{indent(view, "    ")}
}}

priv fn on({handler}: Model, move msg: Msg, {commands}: ui.Cmds<Msg>) {{
{indent(update, "    ")}
}}

/// Open this example.
pub fn main() -> u8 {{
    provide {{ ui.WindowHost }} {{
        let model = {argv}
        ui.app.run("PoraUI", 560.0, 480.0, move model, draw, on)
    }}
}}"""


def chart_data(categories, *rows):
    """Model setup for a chart. Blood field defaults cannot build one."""
    names = ", ".join(f'"{c}"' for c in categories.split())
    series = "".join(
        f'\n                poraui.ChartSeries {{ label: "{label}", values: [{", ".join(values.split())}] }}'
        for label, values in rows
    )
    return (
        f"data: poraui.ChartData.new(\n            [{names}]\n            [{series}\n            ]\n"
        "            .Decimal\n        )"
    )


def example(name):
    if name in SIMPLE:
        return app(name, SIMPLE[name])
    if name in BOOL:
        return app(
            name,
            BOOL[name],
            "on: bool = false",
            "Act",
            "match msg { .Act => s.on = !s.on }",
        )
    if name in FIELDS:
        return app(
            name,
            FIELDS[name],
            'value: str = ""',
            "Changed { value: str }",
            "match move msg { .Changed(value) => s.value = move value }",
        )
    if name == "form":
        return app(
            name,
            """poraui.form(mut v, "profile", "Profile", t, Msg.Submit) { mut v =>
    """
            + INPUT
            + """
    if s.invalid { poraui.field_error(mut v, "error", "Name is required.", t) }
}""",
            'value: str = ""\ninvalid: bool = false',
            "Changed { value: str }, Submit",
            """match move msg {
    .Changed(value) => { s.value = move value
        s.invalid = false }
    .Submit => s.invalid = s.value.trim().is_empty()
}""",
        )
    if name == "text_area":
        return app(
            name,
            'poraui.text_area(mut v, "notes", "Notes", s.notes, 120.0, t, poraui.Input {}) { move change => .Write(move change) }',
            'notes: poraui.TextAreaState = poraui.TextAreaState.new("")',
            "Write { change: ui.FieldChange }",
            "match msg { .Write(change) => { let _ = s.notes.apply(change) } }",
        )
    if name == "number_field":
        return app(
            name,
            'poraui.number_field(mut v, "count", "Quantity", s.number, t, poraui.Input {}) { move e => .Number(move e) }',
            "number: poraui.NumberFieldState = poraui.NumberFieldState { value: 3.0, max: 10.0 }",
            "Number { event: poraui.NumberEvent }",
            "match msg { .Number(e) => s.number.apply(e) }",
        )
    if name in ("accordion", "checkbox_group", "switch_group", "tag_group"):
        extra = (
            ", poraui.Disclosure {}"
            if name == "accordion"
            else ", poraui.Choice {}"
            if name == "checkbox_group"
            else ", poraui.SwitchGroup {}"
            if name == "switch_group"
            else ""
        )
        return app(
            name,
            f'poraui.{name}(mut v, "options", s.items.view_of(), s.selected, t{extra}) {{ i => .Pick(i) }}',
            "items: Vec<poraui.Item> = "
            + ITEMS
            + "\nselected: poraui.core.SelectedKeys = poraui.core.SelectedKeys.new()",
            "Pick { index: u64 }",
            "match msg { .Pick(i) => { let _ = s.selected.activate(s.items[i].key, .Multiple, .Toggle, false) } }",
        )
    if name == "toggle_button_group":
        return app(
            name,
            'poraui.toggle_button_group(mut v, "format", s.items.view_of(), s.selected, t, poraui.ToggleButtonGroup {}) { e => .Toggle(e) }',
            "items: Vec<poraui.Item> = "
            + ITEMS
            + "\nselected: poraui.core.SelectedKeys = poraui.core.SelectedKeys.new()",
            "Toggle { event: poraui.ToggleGroupEvent }",
            "let group = poraui.ToggleButtonGroup {}\nmatch msg { .Toggle(e) => { let _ = group.apply(s.items.view_of(), mut s.selected, e, mut cmds) } }",
        )
    if name == "disclosure_group":
        return app(
            name,
            'poraui.disclosure_group(mut v, "options", s.items.view_of(), s.expanded, t, poraui.DisclosureGroup {}) { e => .Toggle(e) }',
            "items: Vec<poraui.Item> = "
            + ITEMS
            + "\nexpanded: poraui.core.SelectedKeys = poraui.core.SelectedKeys.new()",
            "Toggle { event: poraui.DisclosureGroupEvent }",
            "let group = poraui.DisclosureGroup {}\nmatch msg { .Toggle(e) => { let _ = group.apply(s.items.view_of(), mut s.expanded, e, mut cmds) } }",
        )
    if name == "calendar_year_picker":
        return app(
            name,
            'poraui.calendar_year_picker(mut v, "years", s.years, .Some(s.selected), t, poraui.CalendarYearPicker { current_year: .Some(2026) }) { e => .Year(e) }',
            "years: poraui.core.YearPickerState = poraui.core.YearPickerState { open: true, focused: 2026 }\nselected: i32 = 2026",
            "Year { event: poraui.YearPickerEvent }",
            """match msg {
    .Year(e) => {
        if poraui.year_picker_change(mut s.years, e, mut cmds) is .Some(year) { s.selected = year }
    }
}""",
        )
    if name in ("tabs", "radio_group"):
        spec = "poraui.Tabs {}" if name == "tabs" else "poraui.Choice {}"
        return app(
            name,
            f'poraui.{name}(mut v, "options", s.items.view_of(), s.active, t, {spec}) {{ nav => .Pick(nav) }}',
            "items: Vec<poraui.Item> = " + ITEMS + "\nactive: u64 = 0",
            "Pick { nav: poraui.Navigation }",
            "match msg { .Pick(nav) => s.active = nav.focus(mut cmds) }",
        )
    if name in ("pagination", "breadcrumbs"):
        call = (
            'poraui.pagination(mut v, "pages", s.index, 12, t) { i => .Page(i) }'
            if name == "pagination"
            else """poraui.breadcrumbs(mut v, "trail", s.items.view_of(), t) { i => .Page(i) }
poraui.text(mut v, "page", s.items[s.index].label, t, poraui.Text {})"""
        )
        setup = "" if name == "pagination" else "\nitems: Vec<poraui.Item> = " + ITEMS
        return app(
            name,
            call,
            "index: u64 = 1" + setup,
            "Page { index: u64 }",
            "match msg { .Page(i) => s.index = i }",
        )
    if name in ("table", "list_box"):
        cols = ", s.columns.view_of()" if name == "table" else ""
        fields = "data: poraui.Collection = poraui.Collection.new(" + ITEMS + ", .Single)"
        if name == "table":
            fields += '\ncolumns: Vec<poraui.TableColumn> = [poraui.TableColumn { title: "Collection" }]'
        return app(
            name,
            f'poraui.{name}(mut v, "rows", s.data{cols}, t, poraui.ListBox {{}}) {{ e => .List(e) }}',
            fields,
            "List { event: poraui.ListEvent }",
            "match msg { .List(e) => { let _ = s.data.apply(e, mut cmds) } }",
        )
    if name == "slider":
        return app(
            name,
            'poraui.slider(mut v, "level", "Volume", s.level, t, poraui.Slider {}) { x => .Set(x) }\n'
            'poraui.range_slider(mut v, "interval", "Volume range", s.interval, t, poraui.RangeSlider { min_distance: 5.0 }) { x => .Interval(x) }',
            "level: f32 = 64.0\ninterval: poraui.RangeValue = poraui.RangeValue { start: 20.0, end: 80.0 }",
            "Set { value: f32 }, Interval { value: poraui.RangeValue }",
            "match msg { .Set(x) => s.level = x, .Interval(x) => s.interval = x }",
        )
    if name == "sparkline":
        return app(
            name,
            'poraui.sparkline(mut v, "trend", "Requests per hour", s.data, t, poraui.Sparkline {})',
            "data: poraui.ChartData",
            init=chart_data("9 10 11 12 13 14", ("Requests", "18.0 24.0 21.0 32.0 30.0 41.0")),
        )
    if name in ("line_chart", "area_chart", "bar_chart", "pie_chart", "donut_chart", "radar_chart", "radial_chart"):
        # The model keeps the data and what the reader inspects. One event drives both.
        spec = {
            "line_chart": "poraui.Chart {}",
            "area_chart": "poraui.Chart { stack: .Sum }",
            "bar_chart": "poraui.Chart {}",
            "radar_chart": "poraui.Radar {}",
            "radial_chart": "poraui.Radial {}",
        }.get(name, "poraui.Pie {}")
        data = (
            chart_data("Desktop Mobile Tablet", ("Sessions", "58.0 34.0 8.0"))
            if name in ("pie_chart", "donut_chart", "radial_chart")
            else chart_data(
                "Mon Tue Wed Thu Fri",
                ("Direct", "42.0 51.0 47.0 63.0 70.0"),
                ("Search", "28.0 33.0 41.0 38.0 52.0"),
            )
        )
        return app(
            name,
            f'poraui.{name}(mut v, "visits", "Visits", s.data, s.chart, t, {spec}) {{ event => .Chart(event) }}',
            "data: poraui.ChartData\nchart: poraui.ChartState = poraui.ChartState.new()",
            "Chart { event: poraui.ChartEvent }",
            "match msg { .Chart(event) => s.chart.apply(event) }",
            init=data,
        )
    if name in ("select", "dropdown", "autocomplete", "combo_box", "command_palette"):
        fields = "picker: poraui.PickerState = poraui.PickerState.new(" + ITEMS + ")"
        msg = "Menu { event: poraui.PickerEvent }"
        change = "match msg { .Menu(e) => { let _ = s.picker.apply(e, mut cmds) } }"
        if name == "command_palette":
            call = """let trigger = v.scope_id().child("open").child("action")
let first = poraui.command_query_id(v.scope_id().child("palette"))
poraui.button(mut v, "open", "Search", t, poraui.Button {}, Msg.Menu(.Open { trigger, first }))
poraui.command_palette(mut v, "palette", s.picker, t, poraui.Picker { width: 400.0 }) { move e => .Menu(move e) }"""
        else:
            call = (
                """let spec = poraui.Picker { anchor: .Some(ui.Rect.new(60.0, 40.0, 256.0, 36.0)) }
poraui."""
                + name
                + '(mut v, "picker", "Library", s.picker, t, spec) { move e => .Menu(move e) }'
            )
        return app(name, call, fields, msg, change, stack=True)
    if name in PANELS:
        anchor = name in ("popover", "tooltip", "hover_card")
        opener = """let trigger = v.scope_id().child("open").child("action")
poraui.button(mut v, "open", "Open", t, poraui.Button {}, Msg.Open(trigger))"""
        if name in ("hover_card", "tooltip"):
            opener = """let trigger = v.scope_id().child("open").child("action")
poraui.button_with_target(mut v, "open", "Details", t, poraui.Button {}, Msg.Open(trigger)) { mut v =>
    poraui.hover_target(mut v, s.layer.open) { event => match event {
        .Enter(_) => .Open(trigger)
        .Leave => .Close
    } }
}"""
        if anchor:
            opener += "\nlet placement = poraui.Popover { anchor: ui.Rect.new(0.0, 0.0, 96.0, 36.0) }"
        msg = "Open { trigger: ui.Id }, Close"
        accept = ""
        if name == "alert_dialog":
            msg += ", Accept"
            accept = "\n    .Accept => s.layer.dismiss(mut cmds)"
        body = opener + "\nif s.layer.open {\n" + indent(PANELS[name], "    ") + "\n}"
        return app(
            name,
            body,
            "layer: poraui.OverlayState = poraui.OverlayState {}",
            msg,
            """match msg {
    .Open(id) => s.layer.show(id, ui.Id.none(), mut cmds)
    .Close => s.layer.dismiss(mut cmds)"""
            + accept
            + "\n}",
            stack=True,
        )
    if name in ("color_area", "color_slider", "color_swatch_picker"):
        extra = ""
        if name == "color_area":
            call = 'poraui.color_area(mut v, "area", s.color, t, poraui.ColorArea {}) { p => .Set(p) }'
        elif name == "color_slider":
            call = 'poraui.color_slider(mut v, "hue", "Hue", s.color, t, poraui.ColorSlider {}) { p => .Set(p) }'
        else:
            call = 'poraui.color_swatch_picker(mut v, "palette", s.palette.view_of(), s.color.value, t) { move event => .Color(move event) }'
            extra = (
                "\npalette: Vec<poraui.core.PickerColor> = ["
                + COLOR
                + ", poraui.core.PickerColor.hsb(145.0, 0.7, 0.8)]"
            )
            return app(
                name,
                call,
                "color: poraui.ColorPickerState = poraui.ColorPickerState { value: "
                + COLOR
                + " }"
                + extra,
                "Color { event: poraui.ColorEvent }",
                "match msg { .Color(e) => s.color.apply(e, mut cmds) }",
            )
        return app(
            name,
            call,
            "color: poraui.core.PickerColor = " + COLOR + extra,
            "Set { color: poraui.core.PickerColor }",
            "match msg { .Set(p) => s.color = p }",
        )
    if name in ("color_field", "color_picker"):
        call = f'poraui.{name}(mut v, "color", "Accent", s.color, t, poraui.Input {{}}) {{ move e => .Color(move e) }}'
        if name == "color_picker":
            call = 'let opts = poraui.ColorPicker { anchor: .Some(ui.Rect.new(60.0, 20.0, 128.0, 48.0)) }\nporaui.color_picker(mut v, "color", "Accent", s.color, t, opts) { move e => .Color(move e) }'
        return app(
            name,
            call,
            "color: poraui.ColorPickerState = poraui.ColorPickerState { value: "
            + COLOR
            + " }",
            "Color { event: poraui.ColorEvent }",
            "match msg { .Color(e) => s.color.apply(e, mut cmds) }",
            stack=name == "color_picker",
        )
    if name in ("calendar", "range_calendar"):
        single = name == "calendar"
        field = (
            "day: Option<poraui.core.DateValue> = .None"
            if single
            else "range: poraui.core.DateRangePickerState = poraui.core.DateRangePickerState {}"
        )
        selected = "s.day" if single else "s.range"
        pick = "s.day = .Some(day)" if single else "let _ = s.range.pick(day)"
        return app(
            name,
            f'poraui.{name}(mut v, "month", s.nav, {selected}, t, poraui.Calendar {{}}) {{ e => .Calendar(e) }}',
            "nav: poraui.core.CalendarNavState = poraui.core.CalendarNavState { focused: "
            + DATE
            + " }\n"
            + field,
            "Calendar { event: poraui.CalendarEvent }",
            """match msg {
    .Calendar(e) => {
        if poraui.calendar_change(mut s.nav, e, mut cmds) is .Some(day) { """
            + pick
            + """ }
    }
}""",
        )
    if name in ("date_field", "time_field"):
        fields = (
            "field: poraui.core.DateFieldState = poraui.core.DateFieldState { value: "
            + DATE
            + " }"
            if name == "date_field"
            else "field: poraui.core.TimeFieldState = poraui.core.TimeFieldState {}"
        )
        arg = ", poraui.TimeField {}" if name == "time_field" else ""
        return app(
            name,
            f'poraui.{name}(mut v, "field", s.field{arg}, t, poraui.Input {{}}) {{ move e => .Edit(move e) }}',
            fields,
            "Edit { event: poraui.SegmentEvent }",
            "match msg { .Edit(e) => poraui.edit_"
            + name.split("_")[0]
            + "(mut s.field, e, mut cmds) }",
        )
    if name in ("date_picker", "date_range_picker"):
        init = (
            "poraui.DatePickerState.single(" + DATE + ")"
            if name == "date_picker"
            else "poraui.DatePickerState.between(poraui.core.DateRange.between("
            + DATE
            + ", "
            + END
            + "))"
        )
        return app(
            name,
            f'poraui.{name}(mut v, "picker", s.picker, t, poraui.DatePicker {{ label: "Schedule" }}) {{ move e => .Date(move e) }}',
            "picker: poraui.DatePickerState = " + init,
            "Date { event: poraui.DateEvent }",
            "match msg { .Date(e) => s.picker.apply(e, mut cmds) }",
        )
    raise ValueError(f"No runnable app for {name}")
