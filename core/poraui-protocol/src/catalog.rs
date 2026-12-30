//! Canonical smoke trees covering all 82/82 Pora.UI catalog components (85 widgets total)
//! built via `blood-bindgen`-generated fluent builders in [`crate::widgets`].

use blood_bridge::{ContainerProps, NodeId, WidgetTree};

use crate::widgets::*;

/// One smoke specimen for a generated Pora.UI Mode B widget.
pub struct WidgetSpecimen {
    pub name: &'static str,
    pub family: &'static str,
    pub expects_overlay: bool,
    pub tree: WidgetTree,
}

fn sample_items() -> Vec<ItemSpec> {
    vec![
        ItemSpec {
            key: "alpha".to_owned(),
            label: "Alpha".to_owned(),
            detail: "Primary item".to_owned(),
            cells: vec!["Healthy".to_owned(), "18ms".to_owned()],
            ..ItemSpec::default()
        },
        ItemSpec {
            key: "beta".to_owned(),
            label: "Beta".to_owned(),
            detail: "Secondary item".to_owned(),
            cells: vec!["Active".to_owned(), "24ms".to_owned()],
            ..ItemSpec::default()
        },
        ItemSpec {
            key: "gamma".to_owned(),
            label: "Gamma".to_owned(),
            detail: "Tertiary item".to_owned(),
            cells: vec!["Idle".to_owned(), "31ms".to_owned()],
            ..ItemSpec::default()
        },
    ]
}

fn sample_columns() -> Vec<TableColumnSpec> {
    vec![
        TableColumnSpec {
            title: "Service".to_owned(),
            width: 140.0,
            sortable: true,
        },
        TableColumnSpec {
            title: "Status".to_owned(),
            width: 100.0,
            sortable: true,
        },
        TableColumnSpec {
            title: "Latency".to_owned(),
            width: 90.0,
            sortable: true,
        },
    ]
}

fn sample_categories() -> Vec<String> {
    vec!["Q1".into(), "Q2".into(), "Q3".into(), "Q4".into()]
}

fn sample_series() -> Vec<ChartSeriesSpec> {
    vec![ChartSeriesSpec {
        label: "Throughput".to_owned(),
        values: vec![24.0, 42.0, 35.0, 58.0],
        line: false,
        dashed: false,
    }]
}

fn sample_anchor() -> RectSpec {
    RectSpec {
        x: 40.0,
        y: 40.0,
        width: 120.0,
        height: 36.0,
    }
}

fn wrap_with_child(build_parent: impl FnOnce(&mut WidgetTree, NodeId) -> NodeId) -> WidgetTree {
    let mut t = WidgetTree::new();
    let p = build_parent(&mut t, NodeId::ROOT);
    let _ = TextBuilder::new("Nested child content").push(&mut t, p);
    t
}

/// Build one canonical Mode B `WidgetTree` for every single widget in [`WIDGET_CATALOG`]
/// (covering 100% — 82/82 catalog components plus `Text`, `Heading`, and `Code`).
#[must_use]
pub fn all_widget_specimens() -> Vec<WidgetSpecimen> {
    let items = sample_items();
    let cols = sample_columns();
    let cats = sample_categories();
    let series = sample_series();
    let anchor = sample_anchor();
    let crimson = ColorHsbSpec::default();
    let date = DateSpec {
        year: 2026,
        month: 12,
        day: 29,
    };
    let date_end = DateSpec {
        year: 2026,
        month: 12,
        day: 31,
    };

    let mut out = Vec::with_capacity(WIDGET_CATALOG.len());

    // --- Display (16) ---
    out.push(WidgetSpecimen {
        name: "Alert",
        family: "display",
        expects_overlay: false,
        tree: AlertBuilder::new("System notice")
            .description("All clusters healthy")
            .color(SemanticColor::Success)
            .dismissible(true)
            .action_id(10)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Avatar",
        family: "display",
        expects_overlay: false,
        tree: AvatarBuilder::new("Pora UI")
            .color(SemanticColor::Accent)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Card",
        family: "display",
        expects_overlay: false,
        tree: wrap_with_child(|t, r| CardBuilder::new().width(280.0).push(t, r)),
    });
    out.push(WidgetSpecimen {
        name: "EmptyState",
        family: "display",
        expects_overlay: false,
        tree: wrap_with_child(|t, r| {
            EmptyStateBuilder::new()
                .title("No results")
                .description("Adjust your filters")
                .width(280.0)
                .push(t, r)
        }),
    });
    out.push(WidgetSpecimen {
        name: "PoraIcon",
        family: "display",
        expects_overlay: false,
        tree: PoraIconBuilder::new("sparkles")
            .label("Sparkles")
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ProgressCircle",
        family: "display",
        expects_overlay: false,
        tree: ProgressCircleBuilder::new("Upload")
            .value(0.68)
            .show_value(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ScrollShadow",
        family: "display",
        expects_overlay: false,
        tree: wrap_with_child(|t, r| ScrollShadowBuilder::new().push(t, r)),
    });
    out.push(WidgetSpecimen {
        name: "Separator",
        family: "display",
        expects_overlay: false,
        tree: SeparatorBuilder::new().into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Skeleton",
        family: "display",
        expects_overlay: false,
        tree: SkeletonBuilder::new().width(180.0).height(24.0).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Spinner",
        family: "display",
        expects_overlay: false,
        tree: SpinnerBuilder::new().label("Loading").into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Surface",
        family: "display",
        expects_overlay: false,
        tree: wrap_with_child(|t, r| {
            SurfaceBuilder::new()
                .level(SurfaceLevel::Secondary)
                .width(260.0)
                .push(t, r)
        }),
    });
    out.push(WidgetSpecimen {
        name: "Table",
        family: "display",
        expects_overlay: false,
        tree: TableBuilder::new(21)
            .columns(cols)
            .rows(items.clone())
            .width(360.0)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Typography",
        family: "display",
        expects_overlay: false,
        tree: TypographyBuilder::new()
            .title("Pora.UI")
            .body("Single Blood source of truth")
            .detail("Rune & GPUI parity")
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Text",
        family: "display",
        expects_overlay: false,
        tree: TextBuilder::new("Canonical text").into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Heading",
        family: "display",
        expects_overlay: false,
        tree: HeadingBuilder::new("Canonical heading")
            .level(HeadingLevel::H2)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Code",
        family: "display",
        expects_overlay: false,
        tree: CodeBuilder::new("blood build").into_tree(),
    });

    // --- Buttons (17) ---
    out.push(WidgetSpecimen {
        name: "Accordion",
        family: "buttons",
        expects_overlay: false,
        tree: AccordionBuilder::new(30)
            .items(items.clone())
            .expanded_keys(vec!["alpha".into()])
            .width(300.0)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Badge",
        family: "buttons",
        expects_overlay: false,
        tree: wrap_with_child(|t, r| BadgeBuilder::new("9+").push(t, r)),
    });
    out.push(WidgetSpecimen {
        name: "Breadcrumbs",
        family: "buttons",
        expects_overlay: false,
        tree: BreadcrumbsBuilder::new(32).items(items.clone()).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Button",
        family: "buttons",
        expects_overlay: false,
        tree: ButtonBuilder::new(33, "Deploy")
            .variant(ButtonVariant::Primary)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ButtonGroup",
        family: "buttons",
        expects_overlay: false,
        tree: {
            let mut t = WidgetTree::new();
            let g = ButtonGroupBuilder::new().push(&mut t, NodeId::ROOT);
            let _ = ButtonBuilder::new(341, "Left").push(&mut t, g);
            let _ = ButtonBuilder::new(342, "Right").push(&mut t, g);
            t
        },
    });
    out.push(WidgetSpecimen {
        name: "Chip",
        family: "buttons",
        expects_overlay: false,
        tree: ChipBuilder::new("Active")
            .color(SemanticColor::Success)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "CloseButton",
        family: "buttons",
        expects_overlay: false,
        tree: CloseButtonBuilder::new(36).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Disclosure",
        family: "buttons",
        expects_overlay: false,
        tree: wrap_with_child(|t, r| {
            DisclosureBuilder::new(37, "Advanced")
                .expanded(true)
                .width(260.0)
                .push(t, r)
        }),
    });
    out.push(WidgetSpecimen {
        name: "DisclosureGroup",
        family: "buttons",
        expects_overlay: false,
        tree: DisclosureGroupBuilder::new(38)
            .items(items.clone())
            .expanded_keys(vec!["alpha".into()])
            .width(280.0)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Kbd",
        family: "buttons",
        expects_overlay: false,
        tree: KbdBuilder::new("Ctrl+K").into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Link",
        family: "buttons",
        expects_overlay: false,
        tree: LinkBuilder::new(40, "Documentation").into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Pagination",
        family: "buttons",
        expects_overlay: false,
        tree: PaginationBuilder::new(41).page(2).total(7).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Tabs",
        family: "buttons",
        expects_overlay: false,
        tree: TabsBuilder::new(42)
            .items(items.clone())
            .active(1)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "TagGroup",
        family: "buttons",
        expects_overlay: false,
        tree: TagGroupBuilder::new(43)
            .items(items.clone())
            .selected_keys(vec!["alpha".into()])
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ToggleButton",
        family: "buttons",
        expects_overlay: false,
        tree: ToggleButtonBuilder::new(44, "Bold")
            .selected(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ToggleButtonGroup",
        family: "buttons",
        expects_overlay: false,
        tree: ToggleButtonGroupBuilder::new(45)
            .items(items.clone())
            .selected_keys(vec!["alpha".into()])
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Toolbar",
        family: "buttons",
        expects_overlay: false,
        tree: {
            let mut t = WidgetTree::new();
            let tb = ToolbarBuilder::new()
                .name("Editor")
                .push(&mut t, NodeId::ROOT);
            let _ = ButtonBuilder::new(461, "Save").push(&mut t, tb);
            t
        },
    });

    // --- Forms (19) ---
    out.push(WidgetSpecimen {
        name: "Checkbox",
        family: "forms",
        expects_overlay: false,
        tree: CheckboxBuilder::new(50, "Accept terms")
            .checked(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "CheckboxGroup",
        family: "forms",
        expects_overlay: false,
        tree: CheckboxGroupBuilder::new(51)
            .items(items.clone())
            .selected_keys(vec!["alpha".into()])
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Field",
        family: "forms",
        expects_overlay: false,
        tree: {
            let mut t = WidgetTree::new();
            let f = FieldBuilder::new("Email")
                .required_mark(true)
                .push(&mut t, NodeId::ROOT);
            let _ = InputBuilder::new(521)
                .hint("you@example.com")
                .push(&mut t, f);
            t
        },
    });
    out.push(WidgetSpecimen {
        name: "Fieldset",
        family: "forms",
        expects_overlay: false,
        tree: wrap_with_child(|t, r| FieldsetBuilder::new("Profile").push(t, r)),
    });
    out.push(WidgetSpecimen {
        name: "Form",
        family: "forms",
        expects_overlay: false,
        tree: {
            let mut t = WidgetTree::new();
            let fm = FormBuilder::new(54)
                .name("Login")
                .push(&mut t, NodeId::ROOT);
            let _ = InputBuilder::new(541).hint("Username").push(&mut t, fm);
            t
        },
    });
    out.push(WidgetSpecimen {
        name: "Input",
        family: "forms",
        expects_overlay: false,
        tree: InputBuilder::new(55)
            .hint("Search...")
            .value("Pora.UI")
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "InputGroup",
        family: "forms",
        expects_overlay: false,
        tree: InputGroupBuilder::new(56)
            .prefix("https://")
            .suffix(".dev")
            .value("porabuild")
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "InputOtp",
        family: "forms",
        expects_overlay: false,
        tree: InputOtpBuilder::new(57).value("123").digits(6).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Label",
        family: "forms",
        expects_overlay: false,
        tree: LabelBuilder::new("Workspace")
            .required_mark(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ListBox",
        family: "forms",
        expects_overlay: false,
        tree: ListBoxBuilder::new(59)
            .items(items.clone())
            .selected_keys(vec!["beta".into()])
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Meter",
        family: "forms",
        expects_overlay: false,
        tree: MeterBuilder::new("CPU").value(0.62).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "NumberField",
        family: "forms",
        expects_overlay: false,
        tree: NumberFieldBuilder::new(61).value(42.0).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ProgressBar",
        family: "forms",
        expects_overlay: false,
        tree: ProgressBarBuilder::new("Build")
            .value(Some(0.75))
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "RadioGroup",
        family: "forms",
        expects_overlay: false,
        tree: RadioGroupBuilder::new(63)
            .items(items.clone())
            .selected(1)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "SearchField",
        family: "forms",
        expects_overlay: false,
        tree: SearchFieldBuilder::new(64).value("blood").into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Slider",
        family: "forms",
        expects_overlay: false,
        tree: SliderBuilder::new(65, "Volume").value(64.0).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Switch",
        family: "forms",
        expects_overlay: false,
        tree: SwitchBuilder::new(66, "Notifications")
            .checked(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "SwitchGroup",
        family: "forms",
        expects_overlay: false,
        tree: SwitchGroupBuilder::new(67)
            .label("Alerts")
            .items(items.clone())
            .selected_keys(vec!["alpha".into()])
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "TextArea",
        family: "forms",
        expects_overlay: false,
        tree: TextAreaBuilder::new(68)
            .name("Release notes")
            .value("Line 1\nLine 2")
            .into_tree(),
    });

    // --- Overlays (12) ---
    out.push(WidgetSpecimen {
        name: "AlertDialog",
        family: "overlays",
        expects_overlay: true,
        tree: AlertDialogBuilder::new(70, "Delete workspace?")
            .detail("This cannot be undone.")
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Autocomplete",
        family: "overlays",
        expects_overlay: true,
        tree: AutocompleteBuilder::new(71, "Command")
            .items(items.clone())
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ComboBox",
        family: "overlays",
        expects_overlay: true,
        tree: ComboBoxBuilder::new(72, "Framework")
            .items(items.clone())
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "CommandPalette",
        family: "overlays",
        expects_overlay: true,
        tree: CommandPaletteBuilder::new(73)
            .items(items.clone())
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Drawer",
        family: "overlays",
        expects_overlay: true,
        tree: wrap_with_child(|t, r| DrawerBuilder::new(74, "Inspector").open(true).push(t, r)),
    });
    out.push(WidgetSpecimen {
        name: "Dropdown",
        family: "overlays",
        expects_overlay: true,
        tree: DropdownBuilder::new(75, "Actions")
            .items(items.clone())
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "HoverCard",
        family: "overlays",
        expects_overlay: true,
        tree: wrap_with_child(|t, r| {
            HoverCardBuilder::new(76)
                .anchor(anchor.clone())
                .open(true)
                .push(t, r)
        }),
    });
    out.push(WidgetSpecimen {
        name: "Modal",
        family: "overlays",
        expects_overlay: true,
        tree: wrap_with_child(|t, r| ModalBuilder::new(77, "Settings").open(true).push(t, r)),
    });
    out.push(WidgetSpecimen {
        name: "Popover",
        family: "overlays",
        expects_overlay: true,
        tree: wrap_with_child(|t, r| {
            PopoverBuilder::new(78)
                .anchor(anchor.clone())
                .open(true)
                .push(t, r)
        }),
    });
    out.push(WidgetSpecimen {
        name: "Select",
        family: "overlays",
        expects_overlay: true,
        tree: SelectBuilder::new(79, "Region")
            .items(items)
            .selected_key(Some("alpha".into()))
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Toast",
        family: "overlays",
        expects_overlay: false,
        tree: ToastBuilder::new(80, "Saved")
            .detail("Changes synced")
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Tooltip",
        family: "overlays",
        expects_overlay: true,
        tree: TooltipBuilder::new(81, "Press Ctrl+K")
            .anchor(anchor)
            .open(true)
            .into_tree(),
    });

    // --- Colors (6) ---
    out.push(WidgetSpecimen {
        name: "ColorArea",
        family: "colors",
        expects_overlay: false,
        tree: ColorAreaBuilder::new(85).color(crimson.clone()).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ColorField",
        family: "colors",
        expects_overlay: false,
        tree: ColorFieldBuilder::new(86)
            .color(crimson.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ColorPicker",
        family: "colors",
        expects_overlay: true,
        tree: ColorPickerBuilder::new(87)
            .color(crimson.clone())
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ColorSlider",
        family: "colors",
        expects_overlay: false,
        tree: ColorSliderBuilder::new(88)
            .color(crimson.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ColorSwatch",
        family: "colors",
        expects_overlay: false,
        tree: ColorSwatchBuilder::new().color(crimson.clone()).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "ColorSwatchPicker",
        family: "colors",
        expects_overlay: false,
        tree: ColorSwatchPickerBuilder::new(90)
            .palette(vec![
                crimson.clone(),
                ColorHsbSpec {
                    hue: 210.0,
                    ..ColorHsbSpec::default()
                },
            ])
            .selected(crimson)
            .into_tree(),
    });

    // --- Dates (7) ---
    out.push(WidgetSpecimen {
        name: "Calendar",
        family: "dates",
        expects_overlay: false,
        tree: CalendarBuilder::new(95)
            .focused(date.clone())
            .selected(Some(date.clone()))
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "CalendarYearPicker",
        family: "dates",
        expects_overlay: false,
        tree: CalendarYearPickerBuilder::new(96)
            .focused_year(2026)
            .selected_year(Some(2026))
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "DateField",
        family: "dates",
        expects_overlay: false,
        tree: DateFieldBuilder::new(97).date(date.clone()).into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "DatePicker",
        family: "dates",
        expects_overlay: true,
        tree: DatePickerBuilder::new(98)
            .date(date.clone())
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "DateRangePicker",
        family: "dates",
        expects_overlay: true,
        tree: DateRangePickerBuilder::new(99)
            .start(date.clone())
            .end(date_end.clone())
            .open(true)
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "RangeCalendar",
        family: "dates",
        expects_overlay: false,
        tree: RangeCalendarBuilder::new(100)
            .start(date)
            .end(Some(date_end))
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "TimeField",
        family: "dates",
        expects_overlay: false,
        tree: TimeFieldBuilder::new(101)
            .hour(14)
            .minute(30)
            .seconds(true)
            .into_tree(),
    });

    // --- Charts (8) ---
    out.push(WidgetSpecimen {
        name: "LineChart",
        family: "charts",
        expects_overlay: false,
        tree: LineChartBuilder::new(105, "Line")
            .categories(cats.clone())
            .series(series.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "AreaChart",
        family: "charts",
        expects_overlay: false,
        tree: AreaChartBuilder::new(106, "Area")
            .categories(cats.clone())
            .series(series.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "BarChart",
        family: "charts",
        expects_overlay: false,
        tree: BarChartBuilder::new(107, "Bar")
            .categories(cats.clone())
            .series(series.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "PieChart",
        family: "charts",
        expects_overlay: false,
        tree: PieChartBuilder::new(108, "Pie")
            .categories(cats.clone())
            .series(series.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "DonutChart",
        family: "charts",
        expects_overlay: false,
        tree: DonutChartBuilder::new(109, "Donut")
            .categories(cats.clone())
            .series(series.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "RadarChart",
        family: "charts",
        expects_overlay: false,
        tree: RadarChartBuilder::new(110, "Radar")
            .categories(cats.clone())
            .series(series.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "RadialChart",
        family: "charts",
        expects_overlay: false,
        tree: RadialChartBuilder::new(111, "Radial")
            .categories(cats.clone())
            .series(series.clone())
            .into_tree(),
    });
    out.push(WidgetSpecimen {
        name: "Sparkline",
        family: "charts",
        expects_overlay: false,
        tree: SparklineBuilder::new("Latency")
            .categories(cats)
            .series(series)
            .into_tree(),
    });

    // Sanity helper ensuring container + native slot composition also compiles cleanly.
    let mut _check_layout = WidgetTree::new();
    let root = _check_layout.stack(NodeId::ROOT, ContainerProps::default());
    let _ = _check_layout.native_slot(root, 1, 120.0, 48.0);

    out
}

/// Build the rich canonical Wave 5 Mode B multi-component showcase tree shared
/// across Blood native, Rune, and GPUI for side-by-side visual parity & timing proof.
#[must_use]
pub fn wave5_showcase_tree() -> WidgetTree {
    let mut t = WidgetTree::new();
    let root = t.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 14.0,
            pad_x: 20.0,
            pad_y: 18.0,
            ..ContainerProps::default()
        },
    );

    // Header row: title + badges + action buttons
    let header = t.row(
        root,
        ContainerProps {
            gap: 10.0,
            align: 1,
            ..ContainerProps::default()
        },
    );
    let _ = HeadingBuilder::new("Pora.UI · Single Blood Core")
        .level(HeadingLevel::H2)
        .push(&mut t, header);
    let _ = BadgeBuilder::new("82 / 82")
        .color(SemanticColor::Accent)
        .push(&mut t, header);
    let _ = ChipBuilder::new("Mode B")
        .color(SemanticColor::Success)
        .push(&mut t, header);
    let _ = ButtonBuilder::new(201, "Deploy")
        .variant(ButtonVariant::Primary)
        .push(&mut t, header);
    let _ = ButtonBuilder::new(202, "Inspect")
        .variant(ButtonVariant::Secondary)
        .push(&mut t, header);

    // Middle two-column layout: controls on the left, live BarChart + Calendar on the right
    let cols = t.row(
        root,
        ContainerProps {
            gap: 16.0,
            ..ContainerProps::default()
        },
    );

    let left = t.stack(
        cols,
        ContainerProps {
            gap: 12.0,
            width: 310.0,
            ..ContainerProps::default()
        },
    );
    let _ = SwitchBuilder::new(204, "GPU Pixel Surface (Tier 1)")
        .checked(true)
        .push(&mut t, left);
    let _ = SliderBuilder::new(205, "Scale Quality")
        .value(84.0)
        .width(290.0)
        .push(&mut t, left);
    let _ = ProgressBarBuilder::new("Catalog Coverage")
        .value(Some(1.0))
        .width(290.0)
        .color(SemanticColor::Accent)
        .push(&mut t, left);
    let _ = ColorSwatchPickerBuilder::new(206)
        .palette(vec![
            ColorHsbSpec {
                hue: 350.0,
                saturation: 0.87,
                brightness: 0.75,
                alpha: 1.0,
            },
            ColorHsbSpec {
                hue: 234.0,
                saturation: 0.56,
                brightness: 0.85,
                alpha: 1.0,
            },
            ColorHsbSpec {
                hue: 152.0,
                saturation: 0.72,
                brightness: 0.68,
                alpha: 1.0,
            },
            ColorHsbSpec {
                hue: 36.0,
                saturation: 0.88,
                brightness: 0.90,
                alpha: 1.0,
            },
        ])
        .selected(ColorHsbSpec {
            hue: 350.0,
            saturation: 0.87,
            brightness: 0.75,
            alpha: 1.0,
        })
        .push(&mut t, left);
    let _ = SelectBuilder::new(203, "Target Engine")
        .items(vec![
            ItemSpec {
                key: "blood".into(),
                label: "Blood Native (D3D12 / Metal / Vulkan)".into(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "rune".into(),
                label: "Rune (blood-bridge-rune)".into(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "gpui".into(),
                label: "GPUI 0.3.0 (blood-bridge-gpui)".into(),
                ..ItemSpec::default()
            },
        ])
        .selected_key(Some("blood".into()))
        .width(290.0)
        .open(true)
        .push(&mut t, left);

    let right = t.stack(
        cols,
        ContainerProps {
            gap: 12.0,
            width: 370.0,
            ..ContainerProps::default()
        },
    );
    let _ = BarChartBuilder::new(207, "Frame Throughput (fps)")
        .categories(vec!["Blood".into(), "Rune".into(), "GPUI".into()])
        .series(vec![ChartSeriesSpec {
            label: "Tier 1 GPU".into(),
            values: vec![120.0, 120.0, 120.0],
            ..ChartSeriesSpec::default()
        }])
        .height(175.0)
        .push(&mut t, right);
    let _ = CalendarBuilder::new(208)
        .focused(DateSpec {
            year: 2026,
            month: 12,
            day: 29,
        })
        .selected(Some(DateSpec {
            year: 2026,
            month: 12,
            day: 29,
        }))
        .push(&mut t, right);

    t
}

/// One labeled visual QA page containing a clean non-overlapping grid of Pora.UI widgets.
pub struct QaPage {
    pub id: &'static str,
    pub title: &'static str,
    pub widget_names: Vec<&'static str>,
    pub tree: WidgetTree,
}

fn push_labeled_specimen(
    tree: &mut WidgetTree,
    col: NodeId,
    name: &'static str,
    specimen: &WidgetTree,
) {
    let cell = tree.stack(
        col,
        ContainerProps {
            gap: 4.0,
            ..ContainerProps::default()
        },
    );
    let _ = TextBuilder::new(name).muted(true).push(tree, cell);
    let _ = tree.append_subtree(cell, specimen);
}

fn build_column_page(
    id: &'static str,
    title: &'static str,
    columns: &[(&[&'static str], f32)],
    by_name: &std::collections::HashMap<&'static str, &WidgetSpecimen>,
) -> QaPage {
    let mut t = WidgetTree::new();
    let root = t.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 12.0,
            pad_x: 18.0,
            pad_y: 14.0,
            ..ContainerProps::default()
        },
    );
    let _ = HeadingBuilder::new(title)
        .level(HeadingLevel::H3)
        .push(&mut t, root);
    let row = t.row(
        root,
        ContainerProps {
            gap: 16.0,
            ..ContainerProps::default()
        },
    );
    let mut widget_names = Vec::new();
    for (names, width) in columns {
        let col = t.stack(
            row,
            ContainerProps {
                gap: 10.0,
                width: *width,
                ..ContainerProps::default()
            },
        );
        for &name in *names {
            let sp = by_name
                .get(name)
                .unwrap_or_else(|| panic!("missing widget specimen {name}"));
            push_labeled_specimen(&mut t, col, name, &sp.tree);
            widget_names.push(name);
        }
    }
    QaPage {
        id,
        title,
        widget_names,
        tree: t,
    }
}

/// Build visual QA pages covering 100% — all 85/85 widgets (82/82 Pora.UI catalog
/// components plus `Text`, `Heading`, `Code`) laid out cleanly for `1120x1040` windows.
#[must_use]
pub fn qa_catalog_pages() -> Vec<QaPage> {
    let specimens = all_widget_specimens();
    let by_name: std::collections::HashMap<&'static str, &WidgetSpecimen> =
        specimens.iter().map(|s| (s.name, s)).collect();

    let mut pages = vec![
        // Page 1: Display (16 widgets)
        build_column_page(
            "page1_display",
            "Pora.UI 82/82 QA · Page 1/8 · Display (16)",
            &[
                (
                    &[
                        "Alert",
                        "Avatar",
                        "Card",
                        "EmptyState",
                        "PoraIcon",
                        "ProgressCircle",
                    ],
                    332.0,
                ),
                (
                    &[
                        "ScrollShadow",
                        "Separator",
                        "Skeleton",
                        "Spinner",
                        "Surface",
                        "Typography",
                    ],
                    332.0,
                ),
                (&["Table", "Text", "Heading", "Code"], 384.0),
            ],
            &by_name,
        ),
        // Page 2: Buttons & Navigation (17 widgets)
        build_column_page(
            "page2_buttons",
            "Pora.UI 82/82 QA · Page 2/8 · Buttons & Navigation (17)",
            &[
                (
                    &[
                        "Accordion",
                        "Badge",
                        "Breadcrumbs",
                        "Button",
                        "ButtonGroup",
                        "Chip",
                    ],
                    344.0,
                ),
                (
                    &[
                        "CloseButton",
                        "Disclosure",
                        "DisclosureGroup",
                        "Kbd",
                        "Link",
                        "Pagination",
                    ],
                    344.0,
                ),
                (
                    &[
                        "Tabs",
                        "TagGroup",
                        "ToggleButton",
                        "ToggleButtonGroup",
                        "Toolbar",
                    ],
                    344.0,
                ),
            ],
            &by_name,
        ),
        // Page 3: Forms (19 widgets)
        build_column_page(
            "page3_forms",
            "Pora.UI 82/82 QA · Page 3/8 · Forms (19)",
            &[
                (
                    &[
                        "Checkbox",
                        "CheckboxGroup",
                        "Field",
                        "Fieldset",
                        "Form",
                        "Input",
                        "InputGroup",
                    ],
                    344.0,
                ),
                (
                    &[
                        "InputOtp",
                        "Label",
                        "ListBox",
                        "Meter",
                        "NumberField",
                        "ProgressBar",
                    ],
                    344.0,
                ),
                (
                    &[
                        "RadioGroup",
                        "SearchField",
                        "Slider",
                        "Switch",
                        "SwitchGroup",
                        "TextArea",
                    ],
                    344.0,
                ),
            ],
            &by_name,
        ),
        // Page 4: Colors (5 inline) + Dates (5 inline) + Toast (1) = 11 widgets
        build_column_page(
            "page4_colors_dates",
            "Pora.UI 82/82 QA · Page 4/8 · Colors, Dates & Toast (11)",
            &[
                (
                    &[
                        "ColorArea",
                        "ColorField",
                        "ColorSlider",
                        "ColorSwatch",
                        "ColorSwatchPicker",
                    ],
                    344.0,
                ),
                (&["Calendar", "CalendarYearPicker", "DateField"], 344.0),
                (&["RangeCalendar", "TimeField", "Toast"], 344.0),
            ],
            &by_name,
        ),
    ];

    // Page 5: Charts (8 widgets in a 3-column grid)
    let cats = sample_categories();
    let series = sample_series();
    {
        let mut t = WidgetTree::new();
        let root = t.stack(
            NodeId::ROOT,
            ContainerProps {
                gap: 12.0,
                pad_x: 18.0,
                pad_y: 14.0,
                ..ContainerProps::default()
            },
        );
        let _ = HeadingBuilder::new("Pora.UI 82/82 QA · Page 5/8 · Charts (8)")
            .level(HeadingLevel::H3)
            .push(&mut t, root);
        let r1 = t.row(
            root,
            ContainerProps {
                gap: 14.0,
                ..ContainerProps::default()
            },
        );
        let r2 = t.row(
            root,
            ContainerProps {
                gap: 14.0,
                ..ContainerProps::default()
            },
        );
        let r3 = t.row(
            root,
            ContainerProps {
                gap: 14.0,
                ..ContainerProps::default()
            },
        );
        let mut add_chart = |row: NodeId, label: &'static str, chart: WidgetTree| {
            let cell = t.stack(
                row,
                ContainerProps {
                    gap: 4.0,
                    width: 344.0,
                    ..ContainerProps::default()
                },
            );
            let _ = TextBuilder::new(label).muted(true).push(&mut t, cell);
            let _ = t.append_subtree(cell, &chart);
        };
        add_chart(
            r1,
            "LineChart",
            LineChartBuilder::new(105, "Line")
                .categories(cats.clone())
                .series(series.clone())
                .height(185.0)
                .into_tree(),
        );
        add_chart(
            r1,
            "AreaChart",
            AreaChartBuilder::new(106, "Area")
                .categories(cats.clone())
                .series(series.clone())
                .height(185.0)
                .into_tree(),
        );
        add_chart(
            r1,
            "BarChart",
            BarChartBuilder::new(107, "Bar")
                .categories(cats.clone())
                .series(series.clone())
                .height(185.0)
                .into_tree(),
        );
        add_chart(r2, "PieChart", by_name["PieChart"].tree.clone());
        add_chart(r2, "DonutChart", by_name["DonutChart"].tree.clone());
        add_chart(r2, "RadarChart", by_name["RadarChart"].tree.clone());
        add_chart(r3, "RadialChart", by_name["RadialChart"].tree.clone());
        add_chart(
            r3,
            "Sparkline",
            SparklineBuilder::new("Latency")
                .categories(cats)
                .series(series)
                .height(120.0)
                .into_tree(),
        );
        pages.push(QaPage {
            id: "page5_charts",
            title: "Pora.UI 82/82 QA · Page 5/8 · Charts (8)",
            widget_names: vec![
                "LineChart",
                "AreaChart",
                "BarChart",
                "PieChart",
                "DonutChart",
                "RadarChart",
                "RadialChart",
                "Sparkline",
            ],
            tree: t,
        });
    }

    // Page 6: Open Picker & Menu Overlays (6 widgets spaced in 2 non-overlapping rows)
    {
        let mut t = WidgetTree::new();
        let root = t.stack(
            NodeId::ROOT,
            ContainerProps {
                gap: 12.0,
                pad_x: 18.0,
                pad_y: 14.0,
                ..ContainerProps::default()
            },
        );
        let _ = HeadingBuilder::new("Pora.UI 82/82 QA · Page 6/8 · Picker & Menu Overlays (6)")
            .level(HeadingLevel::H3)
            .push(&mut t, root);
        let r1 = t.row(
            root,
            ContainerProps {
                gap: 16.0,
                height: 360.0,
                ..ContainerProps::default()
            },
        );
        for name in ["Select", "ComboBox", "Autocomplete"] {
            let col = t.stack(
                r1,
                ContainerProps {
                    gap: 4.0,
                    width: 344.0,
                    ..ContainerProps::default()
                },
            );
            push_labeled_specimen(&mut t, col, name, &by_name[name].tree);
        }
        let r2 = t.row(
            root,
            ContainerProps {
                gap: 16.0,
                height: 520.0,
                ..ContainerProps::default()
            },
        );
        for name in ["Dropdown", "ColorPicker", "DatePicker"] {
            let col = t.stack(
                r2,
                ContainerProps {
                    gap: 4.0,
                    width: 344.0,
                    ..ContainerProps::default()
                },
            );
            push_labeled_specimen(&mut t, col, name, &by_name[name].tree);
        }
        pages.push(QaPage {
            id: "page6_overlays_pickers",
            title: "Pora.UI 82/82 QA · Page 6/8 · Picker & Menu Overlays (6)",
            widget_names: vec![
                "Select",
                "ComboBox",
                "Autocomplete",
                "Dropdown",
                "ColorPicker",
                "DatePicker",
            ],
            tree: t,
        });
    }

    // Page 7: Anchored Overlays & DateRangePicker (4 widgets in distinct quadrants)
    {
        let mut t = WidgetTree::new();
        let root = t.stack(
            NodeId::ROOT,
            ContainerProps {
                gap: 12.0,
                pad_x: 18.0,
                pad_y: 14.0,
                ..ContainerProps::default()
            },
        );
        let _ = HeadingBuilder::new(
            "Pora.UI 82/82 QA · Page 7/8 · DateRangePicker, Popover, HoverCard & Tooltip (4)",
        )
        .level(HeadingLevel::H3)
        .push(&mut t, root);
        let top = t.stack(
            root,
            ContainerProps {
                gap: 4.0,
                width: 480.0,
                ..ContainerProps::default()
            },
        );
        push_labeled_specimen(
            &mut t,
            top,
            "DateRangePicker",
            &by_name["DateRangePicker"].tree,
        );

        let pop = PopoverBuilder::new(78)
            .anchor(RectSpec {
                x: 680.0,
                y: 90.0,
                width: 140.0,
                height: 36.0,
            })
            .open(true)
            .push(&mut t, NodeId::ROOT);
        let _ = TextBuilder::new("Popover content anchored top-right").push(&mut t, pop);

        let hc = HoverCardBuilder::new(76)
            .anchor(RectSpec {
                x: 140.0,
                y: 560.0,
                width: 140.0,
                height: 36.0,
            })
            .open(true)
            .push(&mut t, NodeId::ROOT);
        let _ = TextBuilder::new("HoverCard anchored bottom-left").push(&mut t, hc);

        let _ = TooltipBuilder::new(81, "Tooltip · Press Ctrl+K")
            .anchor(RectSpec {
                x: 680.0,
                y: 560.0,
                width: 140.0,
                height: 36.0,
            })
            .open(true)
            .push(&mut t, NodeId::ROOT);

        pages.push(QaPage {
            id: "page7_overlays_anchored",
            title: "Pora.UI 82/82 QA · Page 7/8 · Anchored Overlays (4)",
            widget_names: vec!["DateRangePicker", "Popover", "HoverCard", "Tooltip"],
            tree: t,
        });
    }

    // Page 8a-8d: Full-backdrop overlays (Modal, AlertDialog, Drawer, CommandPalette)
    for (id, name, title) in [
        (
            "page8a_modal",
            "Modal",
            "Pora.UI 82/82 QA · Page 8a · Modal",
        ),
        (
            "page8b_alert_dialog",
            "AlertDialog",
            "Pora.UI 82/82 QA · Page 8b · AlertDialog",
        ),
        (
            "page8c_drawer",
            "Drawer",
            "Pora.UI 82/82 QA · Page 8c · Drawer",
        ),
        (
            "page8d_command_palette",
            "CommandPalette",
            "Pora.UI 82/82 QA · Page 8d · CommandPalette",
        ),
    ] {
        let mut t = WidgetTree::new();
        let bg = t.stack(
            NodeId::ROOT,
            ContainerProps {
                gap: 12.0,
                pad_x: 24.0,
                pad_y: 20.0,
                ..ContainerProps::default()
            },
        );
        let _ = HeadingBuilder::new(title)
            .level(HeadingLevel::H3)
            .push(&mut t, bg);
        let _ = TextBuilder::new("Underlying page content behind full-viewport overlay backdrop")
            .muted(true)
            .push(&mut t, bg);
        let _ = ButtonBuilder::new(990, "Underlying Action")
            .variant(ButtonVariant::Secondary)
            .push(&mut t, bg);
        let _ = t.append_subtree(NodeId::ROOT, &by_name[name].tree);
        pages.push(QaPage {
            id,
            title,
            widget_names: vec![name],
            tree: t,
        });
    }

    pages
}

/// Interactive Mode B QA tree exercising click, toggle, typing/clipboard, slider drag,
/// select overlay, wheel scroll, native slot embedding, and modal input blocking.
#[must_use]
pub fn interactive_qa_tree(clicks: u32, flag_on: bool, modal_open: bool) -> WidgetTree {
    let mut t = WidgetTree::new();
    let root = t.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 14.0,
            pad_x: 24.0,
            pad_y: 20.0,
            ..ContainerProps::default()
        },
    );
    let hdr = t.row(
        root,
        ContainerProps {
            gap: 12.0,
            align: 1,
            ..ContainerProps::default()
        },
    );
    let _ = HeadingBuilder::new("Pora.UI Interactive Desktop QA")
        .level(HeadingLevel::H2)
        .push(&mut t, hdr);
    let _ = ChipBuilder::new(format!("Clicks: {clicks}"))
        .color(SemanticColor::Accent)
        .push(&mut t, hdr);
    let _ = ButtonBuilder::new(1001, "Increment")
        .variant(ButtonVariant::Primary)
        .push(&mut t, hdr);
    let _ = ButtonBuilder::new(1006, "Open Modal")
        .variant(ButtonVariant::Secondary)
        .push(&mut t, hdr);

    let controls = t.row(
        root,
        ContainerProps {
            gap: 16.0,
            align: 1,
            ..ContainerProps::default()
        },
    );
    let _ = InputBuilder::new(1003)
        .hint("Type or paste here...")
        .width(260.0)
        .push(&mut t, controls);
    let _ = SelectBuilder::new(1005, "Environment")
        .items(vec![
            ItemSpec {
                key: "dev".into(),
                label: "Development".into(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "staging".into(),
                label: "Staging".into(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "prod".into(),
                label: "Production".into(),
                ..ItemSpec::default()
            },
        ])
        .selected_key(Some("dev".into()))
        .width(200.0)
        .push(&mut t, controls);
    let _ = SwitchBuilder::new(1002, "Auto-sync")
        .checked(flag_on)
        .push(&mut t, controls);

    let _ = SliderBuilder::new(1004, "Opacity")
        .value(35.0)
        .width(320.0)
        .push(&mut t, root);

    let bottom = t.row(
        root,
        ContainerProps {
            gap: 18.0,
            ..ContainerProps::default()
        },
    );
    let scroll = t.scroll(
        bottom,
        blood_bridge::ScrollProps {
            width: 340.0,
            height: 180.0,
            gap: 8.0,
            pad: 12.0,
        },
    );
    for i in 0..14 {
        let _ =
            TextBuilder::new(format!("Scrollable log line #{i:02} · Pora.UI")).push(&mut t, scroll);
    }

    let slot_card = CardBuilder::new().width(280.0).push(&mut t, bottom);
    let _ = TextBuilder::new("Host NativeSlot #1")
        .muted(true)
        .push(&mut t, slot_card);
    let _ = t.native_slot(slot_card, 1, 240.0, 140.0);

    if modal_open {
        let modal = ModalBuilder::new(1007, "QA Modal Dialog")
            .open(true)
            .push(&mut t, NodeId::ROOT);
        let _ = TextBuilder::new("Press Escape or click Close to dismiss.").push(&mut t, modal);
        let _ = ButtonBuilder::new(1008, "Close")
            .variant(ButtonVariant::Primary)
            .push(&mut t, modal);
    }

    t
}

fn state_section_header(tree: &mut WidgetTree, parent: NodeId, title: &str) {
    let _ = TextBuilder::new(title).muted(true).push(tree, parent);
}

fn state_labeled_cell(tree: &mut WidgetTree, parent: NodeId, width: f32, label: &str) -> NodeId {
    let cell = tree.stack(
        parent,
        ContainerProps {
            gap: 4.0,
            width,
            ..ContainerProps::default()
        },
    );
    let _ = TextBuilder::new(label).muted(true).push(tree, cell);
    cell
}

fn state_row(tree: &mut WidgetTree, parent: NodeId, gap: f32, align: u8) -> NodeId {
    tree.row(
        parent,
        ContainerProps {
            gap,
            align,
            ..ContainerProps::default()
        },
    )
}

fn state_items_with_states() -> Vec<ItemSpec> {
    vec![
        ItemSpec {
            key: "alpha".to_owned(),
            label: "Alpha".to_owned(),
            detail: "Active item".to_owned(),
            ..ItemSpec::default()
        },
        ItemSpec {
            key: "beta".to_owned(),
            label: "Beta".to_owned(),
            detail: "Selected item".to_owned(),
            ..ItemSpec::default()
        },
        ItemSpec {
            key: "disabled".to_owned(),
            label: "Disabled".to_owned(),
            detail: "Unavailable".to_owned(),
            disabled: true,
            ..ItemSpec::default()
        },
        ItemSpec {
            key: "danger".to_owned(),
            label: "Delete".to_owned(),
            detail: "Destructive".to_owned(),
            danger: true,
            ..ItemSpec::default()
        },
    ]
}

fn state_items_short() -> Vec<ItemSpec> {
    vec![
        ItemSpec {
            key: "overview".to_owned(),
            label: "Overview".to_owned(),
            ..ItemSpec::default()
        },
        ItemSpec {
            key: "metrics".to_owned(),
            label: "Metrics".to_owned(),
            ..ItemSpec::default()
        },
        ItemSpec {
            key: "logs".to_owned(),
            label: "Logs".to_owned(),
            ..ItemSpec::default()
        },
    ]
}

fn build_state_variants_buttons() -> QaPage {
    let mut t = WidgetTree::new();
    let root = t.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 18.0,
            pad_x: 20.0,
            pad_y: 16.0,
            ..ContainerProps::default()
        },
    );
    let _ = HeadingBuilder::new("Pora.UI State Matrix · Buttons & Actions")
        .level(HeadingLevel::H3)
        .push(&mut t, root);

    // 1. Button variants (Md)
    let s1 = t.stack(
        root,
        ContainerProps {
            gap: 8.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(&mut t, s1, "Button · Variants (Md)");
    let r1 = state_row(&mut t, s1, 12.0, 1);
    for (idx, (label, variant)) in [
        ("Primary", ButtonVariant::Primary),
        ("Secondary", ButtonVariant::Secondary),
        ("Tertiary", ButtonVariant::Tertiary),
        ("Outline", ButtonVariant::Outline),
        ("Ghost", ButtonVariant::Ghost),
        ("Danger", ButtonVariant::Danger),
        ("DangerSoft", ButtonVariant::DangerSoft),
    ]
    .into_iter()
    .enumerate()
    {
        let _ = ButtonBuilder::new(3001 + idx as u32, label)
            .key(format!("svb_var_{idx}"))
            .variant(variant)
            .size(ControlSize::Md)
            .push(&mut t, r1);
    }

    // 2. Button semantic colors (Primary)
    let s2 = t.stack(
        root,
        ContainerProps {
            gap: 8.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(&mut t, s2, "Button · Semantic Tones & Outline");
    let r2a = state_row(&mut t, s2, 12.0, 1);
    for (idx, (label, color)) in [
        ("Default", SemanticColor::Default),
        ("Accent", SemanticColor::Accent),
        ("Success", SemanticColor::Success),
        ("Warning", SemanticColor::Warning),
        ("Danger", SemanticColor::Danger),
    ]
    .into_iter()
    .enumerate()
    {
        let _ = ButtonBuilder::new(3020 + idx as u32, label)
            .key(format!("svb_tone_{idx}"))
            .variant(ButtonVariant::Primary)
            .color(color)
            .push(&mut t, r2a);
    }
    let r2b = state_row(&mut t, s2, 12.0, 1);
    for (idx, (label, color)) in [
        ("Default", SemanticColor::Default),
        ("Accent", SemanticColor::Accent),
        ("Success", SemanticColor::Success),
        ("Warning", SemanticColor::Warning),
        ("Danger", SemanticColor::Danger),
    ]
    .into_iter()
    .enumerate()
    {
        let _ = ButtonBuilder::new(3030 + idx as u32, label)
            .key(format!("svb_outline_tone_{idx}"))
            .variant(ButtonVariant::Outline)
            .color(color)
            .push(&mut t, r2b);
    }

    // 3. Button states (disabled / pending / icon) & sizes (Sm / Md / Lg)
    let s3 = t.stack(
        root,
        ContainerProps {
            gap: 8.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(
        &mut t,
        s3,
        "Button · States (Disabled, Loading/Pending) & Sizes",
    );
    let r3 = state_row(&mut t, s3, 12.0, 1);
    let _ = ButtonBuilder::new(3040, "Normal")
        .key("svb_st_normal")
        .variant(ButtonVariant::Primary)
        .push(&mut t, r3);
    let _ = ButtonBuilder::new(3041, "Disabled")
        .key("svb_st_disabled")
        .variant(ButtonVariant::Primary)
        .disabled(true)
        .push(&mut t, r3);
    let _ = ButtonBuilder::new(3042, "Loading")
        .key("svb_st_pending")
        .variant(ButtonVariant::Primary)
        .pending(true)
        .push(&mut t, r3);
    let _ = ButtonBuilder::new(3043, "Outline Disabled")
        .key("svb_st_out_dis")
        .variant(ButtonVariant::Outline)
        .disabled(true)
        .push(&mut t, r3);
    let _ = ButtonBuilder::new(3044, "Ghost Disabled")
        .key("svb_st_ghost_dis")
        .variant(ButtonVariant::Ghost)
        .disabled(true)
        .push(&mut t, r3);
    let _ = ButtonBuilder::new(3045, "Small")
        .key("svb_sz_sm")
        .variant(ButtonVariant::Secondary)
        .size(ControlSize::Sm)
        .push(&mut t, r3);
    let _ = ButtonBuilder::new(3046, "Medium")
        .key("svb_sz_md")
        .variant(ButtonVariant::Secondary)
        .size(ControlSize::Md)
        .push(&mut t, r3);
    let _ = ButtonBuilder::new(3047, "Large")
        .key("svb_sz_lg")
        .variant(ButtonVariant::Secondary)
        .size(ControlSize::Lg)
        .push(&mut t, r3);

    // 4. ToggleButton: pressed/selected, disabled, sizes, variants
    let s4 = t.stack(
        root,
        ContainerProps {
            gap: 8.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(
        &mut t,
        s4,
        "ToggleButton · Unselected, Selected/Pressed, Disabled, Sizes & Variants",
    );
    let r4 = state_row(&mut t, s4, 12.0, 1);
    let _ = ToggleButtonBuilder::new(3050, "Off")
        .key("svb_tog_off")
        .selected(false)
        .push(&mut t, r4);
    let _ = ToggleButtonBuilder::new(3051, "Pressed")
        .key("svb_tog_on")
        .selected(true)
        .push(&mut t, r4);
    let _ = ToggleButtonBuilder::new(3052, "Disabled")
        .key("svb_tog_dis")
        .selected(false)
        .disabled(true)
        .push(&mut t, r4);
    let _ = ToggleButtonBuilder::new(3053, "Pressed Dis")
        .key("svb_tog_on_dis")
        .selected(true)
        .disabled(true)
        .push(&mut t, r4);
    let _ = ToggleButtonBuilder::new(3054, "Outline")
        .key("svb_tog_out")
        .variant(ButtonVariant::Outline)
        .selected(true)
        .push(&mut t, r4);
    let _ = ToggleButtonBuilder::new(3055, "Ghost")
        .key("svb_tog_ghost")
        .variant(ButtonVariant::Ghost)
        .selected(true)
        .push(&mut t, r4);
    let _ = ToggleButtonBuilder::new(3056, "Sm")
        .key("svb_tog_sm")
        .size(ControlSize::Sm)
        .selected(true)
        .push(&mut t, r4);
    let _ = ToggleButtonBuilder::new(3057, "Lg")
        .key("svb_tog_lg")
        .size(ControlSize::Lg)
        .selected(true)
        .push(&mut t, r4);

    // 5. Chip: tones, variants, sizes, disabled
    let s5 = t.stack(
        root,
        ContainerProps {
            gap: 8.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(&mut t, s5, "Chip · Tones, Variants, Sizes & Disabled");
    let r5a = state_row(&mut t, s5, 10.0, 1);
    for (idx, (label, color)) in [
        ("Default", SemanticColor::Default),
        ("Accent", SemanticColor::Accent),
        ("Success", SemanticColor::Success),
        ("Warning", SemanticColor::Warning),
        ("Danger", SemanticColor::Danger),
    ]
    .into_iter()
    .enumerate()
    {
        let _ = ChipBuilder::new(label)
            .key(format!("svb_chip_tone_{idx}"))
            .color(color)
            .variant(ChipVariant::Soft)
            .push(&mut t, r5a);
    }
    let _ = ChipBuilder::new("Disabled")
        .key("svb_chip_dis")
        .color(SemanticColor::Accent)
        .disabled(true)
        .push(&mut t, r5a);
    let r5b = state_row(&mut t, s5, 10.0, 1);
    for (idx, (label, variant)) in [
        ("Soft", ChipVariant::Soft),
        ("Primary", ChipVariant::Primary),
        ("Secondary", ChipVariant::Secondary),
        ("Tertiary", ChipVariant::Tertiary),
    ]
    .into_iter()
    .enumerate()
    {
        let _ = ChipBuilder::new(label)
            .key(format!("svb_chip_var_{idx}"))
            .color(SemanticColor::Accent)
            .variant(variant)
            .push(&mut t, r5b);
    }
    for (idx, (label, size)) in [
        ("Sm", ControlSize::Sm),
        ("Md", ControlSize::Md),
        ("Lg", ControlSize::Lg),
    ]
    .into_iter()
    .enumerate()
    {
        let _ = ChipBuilder::new(label)
            .key(format!("svb_chip_sz_{idx}"))
            .color(SemanticColor::Success)
            .size(size)
            .push(&mut t, r5b);
    }

    // 6. Badge, Link & CloseButton
    let s6 = t.stack(
        root,
        ContainerProps {
            gap: 10.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(&mut t, s6, "Badge · Tones");
    let r6 = state_row(&mut t, s6, 28.0, 1);
    for (idx, (badge_txt, color)) in [
        ("3", SemanticColor::Default),
        ("New", SemanticColor::Accent),
        ("OK", SemanticColor::Success),
        ("!", SemanticColor::Warning),
        ("9+", SemanticColor::Danger),
    ]
    .into_iter()
    .enumerate()
    {
        let b = BadgeBuilder::new(badge_txt)
            .key(format!("svb_badge_{idx}"))
            .color(color)
            .push(&mut t, r6);
        let _ = ButtonBuilder::new(3070 + idx as u32, "Inbox")
            .key(format!("svb_badge_host_{idx}"))
            .variant(ButtonVariant::Secondary)
            .size(ControlSize::Sm)
            .push(&mut t, b);
    }

    let s7 = t.stack(
        root,
        ContainerProps {
            gap: 8.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(&mut t, s7, "Link · Tones & Disabled / CloseButton");
    let r7 = state_row(&mut t, s7, 20.0, 1);
    for (idx, (label, color)) in [
        ("Default Link", SemanticColor::Default),
        ("Accent Link", SemanticColor::Accent),
        ("Success Link", SemanticColor::Success),
        ("Warning Link", SemanticColor::Warning),
        ("Danger Link", SemanticColor::Danger),
    ]
    .into_iter()
    .enumerate()
    {
        let _ = LinkBuilder::new(3080 + idx as u32, label)
            .key(format!("svb_link_{idx}"))
            .color(color)
            .push(&mut t, r7);
    }
    let _ = LinkBuilder::new(3086, "Disabled Link")
        .key("svb_link_dis")
        .color(SemanticColor::Accent)
        .disabled(true)
        .push(&mut t, r7);
    let _ = CloseButtonBuilder::new(3090)
        .key("svb_close_1")
        .label("Close")
        .push(&mut t, r7);
    let _ = CloseButtonBuilder::new(3091)
        .key("svb_close_2")
        .label("Dismiss")
        .push(&mut t, r7);

    QaPage {
        id: "state_variants_buttons",
        title: "Pora.UI State Matrix · Buttons & Actions",
        widget_names: vec![
            "Button",
            "ToggleButton",
            "Chip",
            "Badge",
            "Link",
            "CloseButton",
        ],
        tree: t,
    }
}

fn build_state_variants_forms() -> QaPage {
    let mut t = WidgetTree::new();
    let root = t.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 12.0,
            pad_x: 18.0,
            pad_y: 14.0,
            ..ContainerProps::default()
        },
    );
    let _ = HeadingBuilder::new("Pora.UI State Matrix · Forms & Inputs")
        .level(HeadingLevel::H3)
        .push(&mut t, root);

    let cols = t.row(
        root,
        ContainerProps {
            gap: 16.0,
            ..ContainerProps::default()
        },
    );

    // Column 1: Input & SearchField
    let c1 = t.stack(
        cols,
        ContainerProps {
            gap: 10.0,
            width: 344.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(&mut t, c1, "Input · Sizes & States");
    let _ = InputBuilder::new(3201)
        .key("svf_in_sm")
        .hint("Small input")
        .value("Sm value")
        .size(ControlSize::Sm)
        .width(320.0)
        .push(&mut t, c1);
    let _ = InputBuilder::new(3202)
        .key("svf_in_md")
        .hint("Medium input")
        .value("Md value")
        .size(ControlSize::Md)
        .width(320.0)
        .push(&mut t, c1);
    let _ = InputBuilder::new(3203)
        .key("svf_in_lg")
        .hint("Large input")
        .value("Lg value")
        .size(ControlSize::Lg)
        .width(320.0)
        .push(&mut t, c1);
    let _ = InputBuilder::new(3204)
        .key("svf_in_placeholder")
        .hint("Active hint placeholder...")
        .width(320.0)
        .push(&mut t, c1);
    let _ = InputBuilder::new(3205)
        .key("svf_in_secondary")
        .hint("Secondary surface")
        .value("Secondary")
        .secondary(true)
        .width(320.0)
        .push(&mut t, c1);
    let _ = InputBuilder::new(3206)
        .key("svf_in_invalid")
        .hint("Invalid email")
        .value("bad@@example")
        .invalid(true)
        .width(320.0)
        .push(&mut t, c1);
    let _ = InputBuilder::new(3207)
        .key("svf_in_disabled")
        .hint("Disabled input")
        .value("Read-only")
        .disabled(true)
        .width(320.0)
        .push(&mut t, c1);
    let _ = InputBuilder::new(3208)
        .key("svf_in_clearable")
        .hint("Clearable")
        .value("Clear me")
        .clearable(true)
        .width(320.0)
        .push(&mut t, c1);

    state_section_header(&mut t, c1, "SearchField · Sizes & Disabled");
    let _ = SearchFieldBuilder::new(3210)
        .key("svf_srch_sm")
        .hint("Search Sm...")
        .value("blood")
        .size(ControlSize::Sm)
        .width(320.0)
        .push(&mut t, c1);
    let _ = SearchFieldBuilder::new(3211)
        .key("svf_srch_md")
        .hint("Search Md...")
        .value("poraui")
        .size(ControlSize::Md)
        .width(320.0)
        .push(&mut t, c1);
    let _ = SearchFieldBuilder::new(3212)
        .key("svf_srch_lg")
        .hint("Search Lg...")
        .value("parity")
        .size(ControlSize::Lg)
        .width(320.0)
        .push(&mut t, c1);
    let _ = SearchFieldBuilder::new(3213)
        .key("svf_srch_dis")
        .hint("Disabled search")
        .value("locked")
        .disabled(true)
        .width(320.0)
        .push(&mut t, c1);

    // Column 2: TextArea, NumberField, Select
    let c2 = t.stack(
        cols,
        ContainerProps {
            gap: 10.0,
            width: 344.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(&mut t, c2, "TextArea · Normal, Invalid & Disabled");
    let _ = TextAreaBuilder::new(3220)
        .key("svf_ta_norm")
        .name("Notes")
        .value("Line 1\nLine 2")
        .width(320.0)
        .height(68.0)
        .push(&mut t, c2);
    let _ = TextAreaBuilder::new(3221)
        .key("svf_ta_inv")
        .name("Invalid notes")
        .value("Required field error")
        .invalid(true)
        .width(320.0)
        .height(68.0)
        .push(&mut t, c2);
    let _ = TextAreaBuilder::new(3222)
        .key("svf_ta_dis")
        .name("Disabled notes")
        .value("Locked content")
        .disabled(true)
        .width(320.0)
        .height(68.0)
        .push(&mut t, c2);

    state_section_header(&mut t, c2, "NumberField · Normal, Invalid & Disabled");
    let _ = NumberFieldBuilder::new(3230)
        .key("svf_nf_norm")
        .name("Retries")
        .value(3.0)
        .min(0.0)
        .max(10.0)
        .width(240.0)
        .push(&mut t, c2);
    let _ = NumberFieldBuilder::new(3231)
        .key("svf_nf_inv")
        .name("Invalid count")
        .value(99.0)
        .invalid(true)
        .width(240.0)
        .push(&mut t, c2);
    let _ = NumberFieldBuilder::new(3232)
        .key("svf_nf_dis")
        .name("Disabled count")
        .value(7.0)
        .disabled(true)
        .width(240.0)
        .push(&mut t, c2);

    state_section_header(&mut t, c2, "Select · Closed, Selected & Disabled");
    let sel_items = state_items_short();
    let _ = SelectBuilder::new(3240, "Region")
        .key("svf_sel_empty")
        .items(sel_items.clone())
        .width(280.0)
        .open(false)
        .push(&mut t, c2);
    let _ = SelectBuilder::new(3241, "Selected")
        .key("svf_sel_val")
        .items(sel_items.clone())
        .selected_key(Some("metrics".into()))
        .width(280.0)
        .open(false)
        .push(&mut t, c2);
    let _ = SelectBuilder::new(3242, "Disabled")
        .key("svf_sel_dis")
        .items(sel_items)
        .selected_key(Some("overview".into()))
        .disabled(true)
        .width(280.0)
        .open(false)
        .push(&mut t, c2);

    // Column 3: Checkbox, RadioGroup, Switch, Slider
    let c3 = t.stack(
        cols,
        ContainerProps {
            gap: 10.0,
            width: 344.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(
        &mut t,
        c3,
        "Checkbox · Unchecked, Checked, Mixed, Invalid & Disabled",
    );
    let cb_r1 = state_row(&mut t, c3, 18.0, 1);
    let _ = CheckboxBuilder::new(3250, "Unchecked")
        .key("svf_cb_off")
        .checked(false)
        .push(&mut t, cb_r1);
    let _ = CheckboxBuilder::new(3251, "Checked")
        .key("svf_cb_on")
        .checked(true)
        .push(&mut t, cb_r1);
    let cb_r2 = state_row(&mut t, c3, 18.0, 1);
    let _ = CheckboxBuilder::new(3252, "Mixed")
        .key("svf_cb_mix")
        .mixed(true)
        .push(&mut t, cb_r2);
    let _ = CheckboxBuilder::new(3253, "Invalid")
        .key("svf_cb_inv")
        .invalid(true)
        .push(&mut t, cb_r2);
    let cb_r3 = state_row(&mut t, c3, 18.0, 1);
    let _ = CheckboxBuilder::new(3254, "Disabled")
        .key("svf_cb_dis")
        .disabled(true)
        .push(&mut t, cb_r3);
    let _ = CheckboxBuilder::new(3255, "Checked Dis")
        .key("svf_cb_on_dis")
        .checked(true)
        .disabled(true)
        .push(&mut t, cb_r3);
    let cb_r4 = state_row(&mut t, c3, 18.0, 1);
    let _ = CheckboxBuilder::new(3256, "Sm")
        .key("svf_cb_sm")
        .checked(true)
        .size(ControlSize::Sm)
        .push(&mut t, cb_r4);
    let _ = CheckboxBuilder::new(3257, "Md")
        .key("svf_cb_md")
        .checked(true)
        .size(ControlSize::Md)
        .push(&mut t, cb_r4);
    let _ = CheckboxBuilder::new(3258, "Lg")
        .key("svf_cb_lg")
        .checked(true)
        .size(ControlSize::Lg)
        .push(&mut t, cb_r4);

    state_section_header(&mut t, c3, "RadioGroup · Selected, Invalid & Disabled");
    let radio_items = vec![
        ItemSpec {
            key: "a".to_owned(),
            label: "Option A".to_owned(),
            ..ItemSpec::default()
        },
        ItemSpec {
            key: "b".to_owned(),
            label: "Option B".to_owned(),
            ..ItemSpec::default()
        },
    ];
    let _ = RadioGroupBuilder::new(3260)
        .key("svf_rg_norm")
        .items(radio_items.clone())
        .selected(1)
        .push(&mut t, c3);
    let _ = RadioGroupBuilder::new(3261)
        .key("svf_rg_inv")
        .items(radio_items.clone())
        .selected(0)
        .invalid(true)
        .push(&mut t, c3);
    let _ = RadioGroupBuilder::new(3262)
        .key("svf_rg_dis")
        .items(radio_items)
        .selected(1)
        .disabled(true)
        .push(&mut t, c3);

    state_section_header(&mut t, c3, "Switch · States & Sizes");
    let sw_r1 = state_row(&mut t, c3, 16.0, 1);
    let _ = SwitchBuilder::new(3270, "Off")
        .key("svf_sw_off")
        .checked(false)
        .push(&mut t, sw_r1);
    let _ = SwitchBuilder::new(3271, "On")
        .key("svf_sw_on")
        .checked(true)
        .push(&mut t, sw_r1);
    let sw_r2 = state_row(&mut t, c3, 16.0, 1);
    let _ = SwitchBuilder::new(3272, "Off Dis")
        .key("svf_sw_off_dis")
        .checked(false)
        .disabled(true)
        .push(&mut t, sw_r2);
    let _ = SwitchBuilder::new(3273, "On Dis")
        .key("svf_sw_on_dis")
        .checked(true)
        .disabled(true)
        .push(&mut t, sw_r2);
    let sw_r3 = state_row(&mut t, c3, 16.0, 1);
    let _ = SwitchBuilder::new(3274, "Sm")
        .key("svf_sw_sm")
        .checked(true)
        .size(ControlSize::Sm)
        .push(&mut t, sw_r3);
    let _ = SwitchBuilder::new(3275, "Md")
        .key("svf_sw_md")
        .checked(true)
        .size(ControlSize::Md)
        .push(&mut t, sw_r3);
    let _ = SwitchBuilder::new(3276, "Lg")
        .key("svf_sw_lg")
        .checked(true)
        .size(ControlSize::Lg)
        .push(&mut t, sw_r3);

    state_section_header(&mut t, c3, "Slider · Tones & Disabled");
    let _ = SliderBuilder::new(3280, "Accent")
        .key("svf_sl_acc")
        .value(64.0)
        .width(310.0)
        .color(SemanticColor::Accent)
        .push(&mut t, c3);
    let _ = SliderBuilder::new(3281, "Success")
        .key("svf_sl_ok")
        .value(82.0)
        .width(310.0)
        .color(SemanticColor::Success)
        .push(&mut t, c3);
    let _ = SliderBuilder::new(3282, "Disabled")
        .key("svf_sl_dis")
        .value(38.0)
        .width(310.0)
        .disabled(true)
        .push(&mut t, c3);

    QaPage {
        id: "state_variants_forms",
        title: "Pora.UI State Matrix · Forms & Inputs",
        widget_names: vec![
            "Input",
            "TextArea",
            "SearchField",
            "NumberField",
            "Select",
            "Checkbox",
            "RadioGroup",
            "Switch",
            "Slider",
        ],
        tree: t,
    }
}

fn build_state_variants_display_overlays() -> QaPage {
    let mut t = WidgetTree::new();
    let root = t.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 12.0,
            pad_x: 18.0,
            pad_y: 14.0,
            ..ContainerProps::default()
        },
    );
    let _ = HeadingBuilder::new("Pora.UI State Matrix · Display, Navigation & Overlays")
        .level(HeadingLevel::H3)
        .push(&mut t, root);

    let cols = t.row(
        root,
        ContainerProps {
            gap: 16.0,
            ..ContainerProps::default()
        },
    );

    // Column 1: Alert tones, ProgressBar, ProgressCircle, Spinner, Skeleton
    let c1 = t.stack(
        cols,
        ContainerProps {
            gap: 6.0,
            width: 344.0,
            ..ContainerProps::default()
        },
    );
    state_section_header(&mut t, c1, "Alert · Tones");
    for (idx, (title, desc, color)) in [
        ("Default", "Neutral notice", SemanticColor::Default),
        ("Accent", "Action recommended", SemanticColor::Accent),
        ("Success", "All systems healthy", SemanticColor::Success),
        ("Warning", "Latency elevated", SemanticColor::Warning),
        ("Danger", "Deployment blocked", SemanticColor::Danger),
    ]
    .into_iter()
    .enumerate()
    {
        let _ = AlertBuilder::new(title)
            .key(format!("svd_alert_{idx}"))
            .description(desc)
            .color(color)
            .push(&mut t, c1);
    }

    state_section_header(&mut t, c1, "ProgressBar · Tones, Indeterminate & Disabled");
    let _ = ProgressBarBuilder::new("Determinate")
        .key("svd_pb_det")
        .value(Some(0.65))
        .width(320.0)
        .color(SemanticColor::Accent)
        .show_value(true)
        .push(&mut t, c1);
    let _ = ProgressBarBuilder::new("Complete")
        .key("svd_pb_ok")
        .value(Some(1.0))
        .width(320.0)
        .color(SemanticColor::Success)
        .show_value(true)
        .push(&mut t, c1);
    let _ = ProgressBarBuilder::new("Indeterminate")
        .key("svd_pb_indet")
        .value(None)
        .width(320.0)
        .color(SemanticColor::Warning)
        .push(&mut t, c1);
    let _ = ProgressBarBuilder::new("Disabled")
        .key("svd_pb_dis")
        .value(Some(0.4))
        .width(320.0)
        .disabled(true)
        .push(&mut t, c1);

    state_section_header(&mut t, c1, "ProgressCircle, Spinner & Skeleton");
    let pc_row = state_row(&mut t, c1, 20.0, 1);
    let _ = ProgressCircleBuilder::new("68%")
        .key("svd_pc_det")
        .value(0.68)
        .color(SemanticColor::Accent)
        .show_value(true)
        .push(&mut t, pc_row);
    let _ = ProgressCircleBuilder::new("Loading")
        .key("svd_pc_indet")
        .indeterminate(true)
        .color(SemanticColor::Success)
        .push(&mut t, pc_row);
    let _ = ProgressCircleBuilder::new("Disabled")
        .key("svd_pc_dis")
        .value(0.45)
        .disabled(true)
        .push(&mut t, pc_row);
    let sp_row = state_row(&mut t, c1, 18.0, 1);
    let _ = SpinnerBuilder::new()
        .key("svd_spin_acc")
        .label("Sync")
        .color(SemanticColor::Accent)
        .push(&mut t, sp_row);
    let _ = SpinnerBuilder::new()
        .key("svd_spin_ok")
        .label("Ready")
        .color(SemanticColor::Success)
        .push(&mut t, sp_row);
    let _ = SpinnerBuilder::new()
        .key("svd_spin_err")
        .label("Retry")
        .color(SemanticColor::Danger)
        .push(&mut t, sp_row);
    let skel_row = state_row(&mut t, c1, 12.0, 1);
    let _ = SkeletonBuilder::new()
        .key("svd_skel_1")
        .width(140.0)
        .height(16.0)
        .push(&mut t, skel_row);
    let _ = SkeletonBuilder::new()
        .key("svd_skel_2")
        .width(168.0)
        .height(22.0)
        .push(&mut t, skel_row);

    // Column 2: Tabs, Accordion, Disclosure, Pagination, Breadcrumbs
    let c2 = t.stack(
        cols,
        ContainerProps {
            gap: 6.0,
            width: 344.0,
            ..ContainerProps::default()
        },
    );
    let tabs_items = state_items_short();
    state_section_header(&mut t, c2, "Tabs · Primary, Secondary & Disabled");
    let _ = TabsBuilder::new(3401)
        .key("svd_tabs_pri")
        .items(tabs_items.clone())
        .active(0)
        .push(&mut t, c2);
    let _ = TabsBuilder::new(3402)
        .key("svd_tabs_sec")
        .items(tabs_items.clone())
        .active(1)
        .secondary(true)
        .push(&mut t, c2);
    let _ = TabsBuilder::new(3403)
        .key("svd_tabs_dis")
        .items(tabs_items.clone())
        .active(2)
        .disabled(true)
        .push(&mut t, c2);

    state_section_header(&mut t, c2, "Accordion · Expanded & Disabled");
    let acc_items: Vec<ItemSpec> = sample_items().into_iter().take(2).collect();
    let _ = AccordionBuilder::new(3410)
        .key("svd_acc_open")
        .items(acc_items.clone())
        .expanded_keys(vec!["alpha".into()])
        .width(320.0)
        .push(&mut t, c2);
    let _ = AccordionBuilder::new(3411)
        .key("svd_acc_dis")
        .items(acc_items)
        .disabled(true)
        .width(320.0)
        .push(&mut t, c2);

    state_section_header(&mut t, c2, "Disclosure · Closed, Open & Disabled");
    let _ = DisclosureBuilder::new(3420, "Collapsed section")
        .key("svd_disc_closed")
        .expanded(false)
        .width(320.0)
        .push(&mut t, c2);
    let disc_open = DisclosureBuilder::new(3421, "Expanded section")
        .key("svd_disc_open")
        .expanded(true)
        .width(320.0)
        .push(&mut t, c2);
    let _ = TextBuilder::new("Visible disclosure body")
        .key("svd_disc_body")
        .push(&mut t, disc_open);
    let _ = DisclosureBuilder::new(3422, "Disabled section")
        .key("svd_disc_dis")
        .expanded(false)
        .disabled(true)
        .width(320.0)
        .push(&mut t, c2);

    state_section_header(&mut t, c2, "Pagination & Breadcrumbs");
    let _ = PaginationBuilder::new(3431)
        .key("svd_page_3")
        .page(3)
        .total(7)
        .push(&mut t, c2);
    let _ = BreadcrumbsBuilder::new(3432)
        .key("svd_bc")
        .items(tabs_items)
        .push(&mut t, c2);

    // Column 3: TagGroup, ListBox, Closed Overlays, Menu Triggers
    let c3 = t.stack(
        cols,
        ContainerProps {
            gap: 10.0,
            width: 344.0,
            ..ContainerProps::default()
        },
    );
    let rich_items = state_items_with_states();
    state_section_header(&mut t, c3, "TagGroup · Selected & Multi");
    let _ = TagGroupBuilder::new(3440)
        .key("svd_tag_multi")
        .items(rich_items.clone())
        .selected_keys(vec!["alpha".into(), "beta".into()])
        .selection_mode(SelectionMode::Multiple)
        .push(&mut t, c3);

    state_section_header(&mut t, c3, "ListBox · Selected, Disabled & Danger Items");
    let _ = ListBoxBuilder::new(3441)
        .key("svd_lb_norm")
        .items(rich_items.clone())
        .selected_keys(vec!["beta".into()])
        .checkmarks(true)
        .visible_rows(4)
        .width(320.0)
        .push(&mut t, c3);
    let _ = ListBoxBuilder::new(3442)
        .key("svd_lb_dis")
        .items(rich_items.clone())
        .selected_keys(vec!["alpha".into()])
        .disabled(true)
        .visible_rows(3)
        .width(320.0)
        .push(&mut t, c3);

    state_section_header(&mut t, c3, "Menu (Dropdown) · Closed & Disabled");
    let dd_row = state_row(&mut t, c3, 12.0, 1);
    let _ = DropdownBuilder::new(3450, "Closed Menu")
        .key("svd_dd_closed")
        .items(rich_items.clone())
        .open(false)
        .width(154.0)
        .push(&mut t, dd_row);
    let _ = DropdownBuilder::new(3451, "Disabled")
        .key("svd_dd_dis")
        .items(rich_items.clone())
        .disabled(true)
        .open(false)
        .width(154.0)
        .push(&mut t, dd_row);

    state_section_header(
        &mut t,
        c3,
        "Closed Overlays (Modal / Popover / Tooltip open=false)",
    );
    let _ = TextBuilder::new("Mounted closed below; open Popover/Tooltip/Menu in bottom strip. Open Modal is page8a_modal.")
        .key("svd_overlay_note")
        .muted(true)
        .push(&mut t, c3);
    // Explicitly verify closed overlay nodes emit no backdrop or panel.
    let _ = ModalBuilder::new(3460, "Closed Modal")
        .key("svd_modal_closed")
        .open(false)
        .push(&mut t, NodeId::ROOT);
    let _ = PopoverBuilder::new(3461)
        .key("svd_pop_closed")
        .anchor(RectSpec {
            x: 720.0,
            y: 720.0,
            width: 120.0,
            height: 32.0,
        })
        .open(false)
        .push(&mut t, NodeId::ROOT);
    let _ = TooltipBuilder::new(3462, "Closed tooltip")
        .key("svd_tip_closed")
        .anchor(RectSpec {
            x: 860.0,
            y: 720.0,
            width: 120.0,
            height: 32.0,
        })
        .open(false)
        .push(&mut t, NodeId::ROOT);

    // Open overlay strip reserved cleanly below c1/c2 (content_h=826) so zero panels overlap columns above.
    let pop_open = PopoverBuilder::new(3470)
        .key("svd_pop_open")
        .anchor(RectSpec {
            x: 36.0,
            y: 836.0,
            width: 120.0,
            height: 32.0,
        })
        .placement(Placement::BottomStart)
        .width(240.0)
        .open(true)
        .push(&mut t, NodeId::ROOT);
    let _ = TextBuilder::new("Open Popover content")
        .key("svd_pop_open_text")
        .push(&mut t, pop_open);

    let _ = TooltipBuilder::new(3471, "Open Tooltip · Ctrl+K")
        .key("svd_tip_open")
        .anchor(RectSpec {
            x: 380.0,
            y: 836.0,
            width: 120.0,
            height: 32.0,
        })
        .placement(Placement::BottomStart)
        .open(true)
        .push(&mut t, NodeId::ROOT);

    let open_menu_col = t.stack(
        NodeId::ROOT,
        ContainerProps {
            pad_x: 724.0,
            pad_y: 790.0,
            ..ContainerProps::default()
        },
    );
    let _ = DropdownBuilder::new(3472, "Open Menu")
        .key("svd_dd_open")
        .items(rich_items)
        .open(true)
        .width(200.0)
        .push(&mut t, open_menu_col);

    QaPage {
        id: "state_variants_display_overlays",
        title: "Pora.UI State Matrix · Display, Navigation & Overlays",
        widget_names: vec![
            "Alert",
            "ProgressBar",
            "ProgressCircle",
            "Spinner",
            "Skeleton",
            "Tabs",
            "Accordion",
            "Disclosure",
            "Pagination",
            "TagGroup",
            "ListBox",
            "Dropdown",
            "Breadcrumbs",
            "Modal",
            "Popover",
            "Tooltip",
        ],
        tree: t,
    }
}

/// Generously spaced, non-overlapping interactive control grid designed for
/// deterministic live OS `:hover`, `:pressed`, `:focus-visible` (Tab ring),
/// open-overlay + hovered menu item, and focused input caret captures in `1120x760`.
#[must_use]
pub fn state_interactions_tree() -> WidgetTree {
    let mut t = WidgetTree::new();
    let root = t.stack(
        NodeId::ROOT,
        ContainerProps {
            gap: 28.0,
            pad_x: 32.0,
            pad_y: 24.0,
            ..ContainerProps::default()
        },
    );

    let hdr = t.stack(
        root,
        ContainerProps {
            gap: 6.0,
            ..ContainerProps::default()
        },
    );
    let _ = HeadingBuilder::new("Pora.UI Live State Interactions")
        .key("si_heading")
        .level(HeadingLevel::H3)
        .push(&mut t, hdr);
    let _ = TextBuilder::new(
        "Non-overlapping targets for :hover, :pressed, :focus-visible (Tab), input caret, and open menu captures",
    )
    .key("si_subtitle")
    .muted(true)
    .push(&mut t, hdr);

    // Row 1: Actions & toggles (Button, ToggleButton, Chip, Link, CloseButton)
    let r1 = state_row(&mut t, root, 40.0, 1);
    let c_btn = state_labeled_cell(&mut t, r1, 156.0, "Button");
    let _ = ButtonBuilder::new(2001, "Primary Action")
        .key("si_btn_primary")
        .variant(ButtonVariant::Primary)
        .size(ControlSize::Md)
        .push(&mut t, c_btn);

    let c_tog = state_labeled_cell(&mut t, r1, 136.0, "ToggleButton");
    let _ = ToggleButtonBuilder::new(2002, "Pin Item")
        .key("si_toggle")
        .variant(ButtonVariant::Secondary)
        .selected(false)
        .size(ControlSize::Md)
        .push(&mut t, c_tog);

    let c_chip = state_labeled_cell(&mut t, r1, 128.0, "Chip");
    let _ = ChipBuilder::new("Filter Chip")
        .key("si_chip")
        .action_id(2003)
        .color(SemanticColor::Accent)
        .variant(ChipVariant::Soft)
        .size(ControlSize::Md)
        .push(&mut t, c_chip);

    let c_link = state_labeled_cell(&mut t, r1, 128.0, "Link");
    let _ = LinkBuilder::new(2004, "Docs Link")
        .key("si_link")
        .color(SemanticColor::Accent)
        .push(&mut t, c_link);

    let c_close = state_labeled_cell(&mut t, r1, 100.0, "CloseButton");
    let _ = CloseButtonBuilder::new(2005)
        .key("si_close")
        .label("Close")
        .push(&mut t, c_close);

    // Row 2: Binary choices & Tabs (Checkbox, Switch, Tabs)
    let r2 = state_row(&mut t, root, 48.0, 1);
    let c_cb = state_labeled_cell(&mut t, r2, 180.0, "Checkbox");
    let _ = CheckboxBuilder::new(2006, "Enable checks")
        .key("si_checkbox")
        .checked(false)
        .size(ControlSize::Md)
        .push(&mut t, c_cb);

    let c_sw = state_labeled_cell(&mut t, r2, 180.0, "Switch");
    let _ = SwitchBuilder::new(2007, "Dark preview")
        .key("si_switch")
        .checked(false)
        .size(ControlSize::Md)
        .push(&mut t, c_sw);

    let c_tabs = state_labeled_cell(&mut t, r2, 320.0, "Tabs");
    let _ = TabsBuilder::new(2008)
        .key("si_tabs")
        .items(state_items_short())
        .active(0)
        .size(ControlSize::Md)
        .push(&mut t, c_tabs);

    // Row 3: Input & Slider
    let r3 = state_row(&mut t, root, 56.0, 1);
    let c_in = state_labeled_cell(&mut t, r3, 280.0, "Input");
    let _ = InputBuilder::new(2009)
        .key("si_input")
        .hint("Focus me and type...")
        .value("Parity")
        .width(260.0)
        .size(ControlSize::Md)
        .push(&mut t, c_in);

    let c_sl = state_labeled_cell(&mut t, r3, 300.0, "Slider");
    let _ = SliderBuilder::new(2010, "Threshold")
        .key("si_slider")
        .value(45.0)
        .width(280.0)
        .color(SemanticColor::Accent)
        .push(&mut t, c_sl);

    // Row 4: Overlay triggers with generous clear drop zone below (~300px free canvas)
    let r4 = state_row(&mut t, root, 64.0, 0);
    let c_dd = state_labeled_cell(&mut t, r4, 220.0, "Dropdown");
    let _ = DropdownBuilder::new(2011, "Actions")
        .key("si_dropdown")
        .items(vec![
            ItemSpec {
                key: "duplicate".to_owned(),
                label: "Duplicate".to_owned(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "archive".to_owned(),
                label: "Archive".to_owned(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "delete".to_owned(),
                label: "Delete".to_owned(),
                danger: true,
                ..ItemSpec::default()
            },
        ])
        .open(false)
        .width(200.0)
        .push(&mut t, c_dd);

    let c_sel = state_labeled_cell(&mut t, r4, 240.0, "Select");
    let _ = SelectBuilder::new(2012, "Target")
        .key("si_select")
        .items(vec![
            ItemSpec {
                key: "dev".to_owned(),
                label: "Development".to_owned(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "staging".to_owned(),
                label: "Staging".to_owned(),
                ..ItemSpec::default()
            },
            ItemSpec {
                key: "prod".to_owned(),
                label: "Production".to_owned(),
                ..ItemSpec::default()
            },
        ])
        .selected_key(Some("dev".into()))
        .open(false)
        .width(220.0)
        .push(&mut t, c_sel);

    t
}

/// Build the 4 state-and-interaction parity QA pages (`state_variants_buttons`,
/// `state_variants_forms`, `state_variants_display_overlays`, `state_interactions`).
#[must_use]
pub fn qa_state_pages() -> Vec<QaPage> {
    vec![
        build_state_variants_buttons(),
        build_state_variants_forms(),
        build_state_variants_display_overlays(),
        QaPage {
            id: "state_interactions",
            title: "Pora.UI Live State Interactions",
            widget_names: vec![
                "Button",
                "ToggleButton",
                "Chip",
                "Link",
                "CloseButton",
                "Checkbox",
                "Switch",
                "Tabs",
                "Input",
                "Slider",
                "Dropdown",
                "Select",
            ],
            tree: state_interactions_tree(),
        },
    ]
}

#[cfg(test)]
mod tests {
    use super::*;
    use blood_bridge::decode_tree_envelope;

    #[test]
    fn qa_catalog_pages_cover_all_85_widgets() {
        let pages = qa_catalog_pages();
        let mut seen = std::collections::BTreeSet::new();
        for p in &pages {
            for &name in &p.widget_names {
                assert!(seen.insert(name), "duplicate widget in QA pages: {name}");
            }
        }
        let expected: std::collections::BTreeSet<&str> =
            WIDGET_CATALOG.iter().map(|w| w.name).collect();
        assert_eq!(seen, expected, "QA pages must cover 100% of WIDGET_CATALOG");
    }

    #[test]
    fn qa_state_pages_build_valid_unique_trees() {
        let pages = qa_state_pages();
        let mut page_ids = std::collections::BTreeSet::new();
        for p in &pages {
            assert!(page_ids.insert(p.id), "duplicate state page id: {}", p.id);
            assert!(!p.widget_names.is_empty(), "empty widget_names: {}", p.id);
            let mut widget_seen = std::collections::BTreeSet::new();
            for &name in &p.widget_names {
                assert!(
                    widget_seen.insert(name),
                    "duplicate widget name '{name}' in page '{}'",
                    p.id
                );
            }

            let bytes = p.tree.finish();
            let decoded = decode_tree_envelope(&bytes)
                .unwrap_or_else(|| panic!("invalid BWT1 envelope for page {}", p.id));
            assert!(
                decoded.nodes.len() > p.widget_names.len(),
                "page {} appears too small ({} nodes)",
                p.id,
                decoded.nodes.len()
            );

            let mut keys = std::collections::BTreeSet::new();
            let mut action_ids = std::collections::BTreeSet::new();
            for node in &decoded.nodes {
                if !node.key.is_empty() {
                    assert!(
                        keys.insert(node.key),
                        "duplicate explicit key '{}' in page '{}'",
                        node.key,
                        p.id
                    );
                }
                if node.action_id != 0 {
                    assert!(
                        action_ids.insert(node.action_id),
                        "duplicate action_id {} in page '{}'",
                        node.action_id,
                        p.id
                    );
                }
            }
        }
        assert_eq!(
            page_ids,
            std::collections::BTreeSet::from([
                "state_variants_buttons",
                "state_variants_forms",
                "state_variants_display_overlays",
                "state_interactions",
            ])
        );
    }
}
