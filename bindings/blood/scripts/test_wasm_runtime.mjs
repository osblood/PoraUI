#!/usr/bin/env node
// Permanent unit & integration tests for the PoraUI reusable Wasm web runtime:
// - 001: gallery-free runtime staging, configurable default font, extension hooks, node --check
// - 002: display-space scrim preservation (`frame.displayScrim`) & floating shadow split trigger
// - 003: grapheme/word paragraph layout, explicit newlines, lineHeight pitch, trimCap elision
// - 004: `withFonts` CSS family & fontGeneration atlas invalidation and cache reuse
// - 016: signed `letterSpacing` and `tabularDigits` decoding & atlas invalidation
// - 021: `syncLocalFrost` bounded backdrop-filter layer lifecycle & `--blood-local-frost`
// - 022: Canvas 2D `destination-out` punch-out for translucent rounded frosted split overlays
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));

function toHalf(v) {
  const f = new Float32Array([v]);
  const u = new Uint32Array(f.buffer)[0];
  const s = (u >>> 16) & 0x8000;
  const e = ((u >>> 23) & 0xff) - 112;
  const m = u & 0x7fffff;
  if (e <= 0) return s;
  return s | (e << 10) | (m >>> 13);
}

function makeFakeDoc() {
  const makeNode = tag => {
    const attrs = new Map();
    const children = [];
    const node = {
      tagName: tag.toUpperCase(),
      style: {},
      parentNode: null,
      children,
      ownerDocument: null,
      setAttribute(k, v) { attrs.set(k, String(v)); },
      getAttribute(k) { return attrs.get(k) ?? null; },
      insertBefore(child, ref) {
        child.remove();
        const idx = ref ? children.indexOf(ref) : children.length;
        children.splice(idx < 0 ? children.length : idx, 0, child);
        child.parentNode = node;
        return child;
      },
      appendChild(child) { return node.insertBefore(child, null); },
      remove() {
        if (!node.parentNode) return;
        const siblings = node.parentNode.children;
        const idx = siblings.indexOf(node);
        if (idx >= 0) siblings.splice(idx, 1);
        node.parentNode = null;
      },
    };
    return node;
  };
  const doc = {
    createElement(tag) {
      const n = makeNode(tag);
      n.ownerDocument = doc;
      return n;
    },
  };
  return doc;
}

export async function runRuntimeTests(runtimeDir) {
  const dir = resolve(runtimeDir);
  const { paintLines, TextLayout, withFonts } = await import(pathToFileURL(join(dir, "atlas.js")));
  const { syncLocalFrost } = await import(pathToFileURL(join(dir, "frost.js")));
  const { drawQuads2d, readRuns } = await import(pathToFileURL(join(dir, "render.js")));
  const { QUAD, QUAD_FROST, QUAD_KIND, QUAD_OVERLAY, RUN, RUN_BANDED, RUN_CLIP_INDEX, NO_CLIP, STRIDE } =
    await import(pathToFileURL(join(dir, "abi.js")));

  // 003 + 004: paragraph, grapheme, pitch, trimCap elision and font-generation invalidation.
  {
    const clusters = new Intl.Segmenter(undefined, { granularity: "grapheme" });
    const result = [];
    const ink = {
      measureText(s) {
        return { width: [...clusters.segment(s)].length * 8 };
      },
      fillText(...args) {
        assert.equal(args.length, 3);
        result.push(args);
      },
    };
    const run = {
      text: "one\ntwo",
      w: 48,
      h: 48,
      size: 13,
      lineHeight: 20,
      x: 0,
      y: 0,
      band: 0,
      face: 2,
      overlay: false,
    };
    const lines = (text, expected, extra = {}) => {
      result.length = 0;
      paintLines(ink, { ...run, text, ...extra }, 0, 24, 2);
      assert.deepEqual(result.map(([s]) => s), expected);
    };
    lines("one\ntwo", ["one", "two"]);
    assert.deepEqual(result.map(([, , y]) => y), [14, 34]);
    lines("東京東京東京", ["東京東京", "東京"], { w: 32 });
    const emojiCluster = "👩‍👩‍👧‍👦";
    lines(emojiCluster.repeat(7), [emojiCluster.repeat(3), emojiCluster.repeat(2) + "…"], { w: 24 });
    lines("abcdefghij", ["abcde…"], { trimCap: true, h: 64 });
    lines("one\ntwo\nthree", ["one", "two…"]);

    // Short single-line labels with slight cross-engine shaping overhang (e.g. WebKit CoreText vs InterText)
    // must fit cleanly via maxWidth instead of collapsing to "…" or "".
    const tightCalls = [];
    const tightInk = {
      measureText(s) {
        return { width: s === "7" ? 14.2 : s === "82" ? 29.0 : s === "Surfaces" ? 56.0 : s.length * 8 };
      },
      fillText(...args) {
        tightCalls.push(args);
      },
    };
    paintLines(tightInk, { ...run, text: "7", w: 13.5, h: 28, size: 24, lineHeight: 28 }, 0, 14, 1);
    paintLines(tightInk, { ...run, text: "82", w: 28.0, h: 28, size: 24, lineHeight: 28 }, 0, 14, 1);
    paintLines(tightInk, { ...run, text: "Surfaces", w: 54.0, h: 20, size: 13, lineHeight: 20, trimCap: true }, 0, 10, 1);
    assert.deepEqual(tightCalls.map(([s, , , maxW]) => [s, maxW]), [
      ["7", 13.5],
      ["82", 28.0],
      ["Surfaces", 54.0],
    ]);

    const fonts = (gen, family) => withFonts([run], (face, size) => size + "px " + family, gen);
    const plan = new TextLayout();
    const changed = (gen, family) => plan.layout(fonts(gen, family), 500, 300, 2);
    assert.equal(changed(1, "First"), true);
    assert.equal(changed(1, "First"), false);
    assert.equal(changed(1, "Other"), true);
    assert.equal(changed(2, "Other"), true);
    assert.equal(changed(2, "Other"), false);
    assert.equal(run.cssFont, undefined);
  }

  // 016: retained text atlas layout identity for signed letterSpacing and tabularDigits.
  {
    const layout = new TextLayout();
    const put = (letterSpacing, tabularDigits = false) => layout.layout(
      [
        {
          text: "Options",
          x: 24,
          y: 12,
          w: 120,
          h: 24,
          size: 15,
          face: 2,
          alpha: 255,
          ink: "black",
          scaleY: 1,
          band: 0,
          align: 0,
          overlay: true,
          trimCap: false,
          bounds: [0, 0, 0, 0],
          letterSpacing,
          tabularDigits,
        },
      ],
      390,
      844,
      3,
    );
    assert.equal(put(0), true);
    assert.equal(put(0), false);
    assert.equal(put(-0.15), true);
    assert.equal(put(-0.15), false);
    assert.equal(put(0.75), true);
    assert.equal(put(0.75, true), true);
    assert.equal(put(0.75, true), false);

    // Also verify readRuns decodes styleBits (band, signed tracking, tabularDigits) from RUN.clip + 4.
    const textBytes = new TextEncoder().encode("1234");
    const runOff = 64;
    const textOff = runOff + STRIDE.run;
    const mem = new ArrayBuffer(textOff + textBytes.length);
    new Uint8Array(mem, textOff).set(textBytes);
    const dv = new DataView(mem);
    dv.setFloat32(runOff + RUN.rect + 8, 80, true);
    dv.setFloat32(runOff + RUN.rect + 12, 20, true);
    dv.setUint32(runOff + RUN.clip, NO_CLIP, true);
    // band=3, tracking=64 (64/4096 em), tabularDigits (0x20000), negative sign (0x40000)
    dv.setUint32(runOff + RUN.clip + 4, 3 | (64 << 8) | 0x20000 | 0x40000, true);
    dv.setFloat32(runOff + RUN.clip + 8, 1, true);
    dv.setUint32(runOff + RUN.byteOff, 0, true);
    dv.setUint32(runOff + RUN.byteLen, textBytes.length, true);
    dv.setUint16(runOff + RUN.sizeMilli, 16 * 64, true);
    dv.setUint8(runOff + RUN.face, 4);
    dv.setUint8(runOff + RUN.align, RUN_BANDED | RUN_CLIP_INDEX);
    dv.setUint32(runOff + RUN.rgba, 0xffffffff, true);
    const decoded = readRuns(mem, runOff, 1, textOff, textBytes.length);
    assert.equal(decoded.length, 1);
    assert.equal(decoded[0].band, 3);
    assert.equal(decoded[0].tabularDigits, true);
    assert.ok(Math.abs(decoded[0].letterSpacing - (-0.25)) < 1e-6, `got ${decoded[0].letterSpacing}`);
  }

  // 021: syncLocalFrost lifecycle, DOM ordering, CSS var, invalid entry filtering & cleanup.
  {
    const doc = makeFakeDoc();
    const surface = doc.createElement("div");
    const back = doc.createElement("canvas");
    const overlay = doc.createElement("canvas");
    surface.appendChild(back);
    surface.appendChild(overlay);

    syncLocalFrost(overlay, null);
    assert.equal(surface.children.length, 2);

    syncLocalFrost(overlay, [
      { x: 10, y: 20, w: 120, h: 32, r: 8, a: 0.9 },
      { x: 0, y: 0, w: 100, h: 40, r: 0, a: 1 }, // unrounded -> ignored
      { x: 0, y: 0, w: 100, h: 40, r: 8, a: 0 }, // zero alpha -> ignored
      { x: NaN, y: 0, w: 100, h: 40, r: 8, a: 1 }, // non-finite -> ignored
    ]);
    assert.equal(surface.children.length, 3);
    const frostNode = surface.children[1];
    assert.equal(surface.children[2], overlay, "local frost layer must sit immediately before overlay");
    assert.equal(frostNode.getAttribute("aria-hidden"), "true");
    assert.equal(frostNode.style.pointerEvents, "none");
    assert.equal(frostNode.style.backdropFilter, "var(--blood-local-frost, blur(22px))");
    assert.equal(frostNode.style.left, "10px");
    assert.equal(frostNode.style.top, "20px");
    assert.equal(frostNode.style.width, "120px");
    assert.equal(frostNode.style.height, "32px");
    assert.equal(frostNode.style.borderRadius, "8px");
    assert.equal(frostNode.style.opacity, "0.9");

    // Moving the panel reuses the exact same DOM node without churn.
    syncLocalFrost(overlay, [{ x: 40, y: 50, w: 140, h: 36, r: 10, a: 1.5 }]);
    assert.equal(surface.children[1], frostNode);
    assert.equal(frostNode.style.left, "40px");
    assert.equal(frostNode.style.opacity, "1");

    // Clearing removes all frost nodes cleanly.
    syncLocalFrost(overlay, null);
    assert.deepEqual(surface.children, [back, overlay]);
  }

  // 002: Canvas 2D full-screen black overlay scrim honors `frame.displayScrim`.
  {
    const buf = new Uint8Array(STRIDE.quad);
    const dv = new DataView(buf.buffer);
    dv.setFloat32(QUAD.rect + 8, 200, true);
    dv.setFloat32(QUAD.rect + 12, 120, true);
    dv.setUint32(QUAD.kind, QUAD_KIND.rect, true);
    dv.setUint32(QUAD.flags, QUAD_OVERLAY, true);
    dv.setUint16(QUAD.fill + 6, toHalf(128 / 255), true);

    const captureFill = displayScrim => {
      const fills = [];
      const ctx = {
        canvas: { width: 200, height: 120 },
        setTransform() {}, clearRect() {}, save() {}, restore() {},
        beginPath() {}, rect() {}, roundRect() {}, clip() {}, fill() {}, stroke() {},
        setLineDash() {},
        set fillStyle(v) { fills.push(v); },
        get fillStyle() { return fills.at(-1); },
      };
      drawQuads2d(ctx, { quads: buf, count: 1, clips: new Uint8Array(0), clipCount: 0, displayScrim }, 200, 120, 1);
      return fills[0];
    };
    const displayPaint = captureFill(true);
    const legacyPaint = captureFill(false);
    assert.match(displayPaint, /^rgba\(0,0,0,0\.50/);
    assert.notEqual(displayPaint, legacyPaint, "legacy linear compensation must differ from displayScrim");
  }

  // 022: Canvas 2D destination-out punch-out on translucent rounded frosted split overlays.
  {
    const makeFrostQuad = (fillA, radius = 10, frostA = 1, flags = QUAD_OVERLAY | QUAD_FROST) => {
      const buf = new Uint8Array(STRIDE.quad);
      const dv = new DataView(buf.buffer);
      dv.setFloat32(QUAD.rect, 12, true);
      dv.setFloat32(QUAD.rect + 4, 16, true);
      dv.setFloat32(QUAD.rect + 8, 120, true);
      dv.setFloat32(QUAD.rect + 12, 40, true);
      dv.setUint32(QUAD.kind, QUAD_KIND.rect, true);
      dv.setUint32(QUAD.flags, flags, true);
      for (let i = 0; i < 4; i++) dv.setUint16(QUAD.radii + i * 2, toHalf(radius), true);
      dv.setUint16(QUAD.border + 6, toHalf(frostA), true);
      dv.setUint16(QUAD.fill, toHalf(0.8 * fillA), true);
      dv.setUint16(QUAD.fill + 2, toHalf(0.8 * fillA), true);
      dv.setUint16(QUAD.fill + 4, toHalf(0.8 * fillA), true);
      dv.setUint16(QUAD.fill + 6, toHalf(fillA), true);
      return buf;
    };
    const traceOps = (buf, splitFrost) => {
      const ops = [];
      const stack = [];
      const ctx = {
        canvas: { width: 200, height: 120 },
        globalCompositeOperation: "source-over",
        fillStyle: "",
        setTransform() {}, clearRect() {},
        save() { stack.push({ globalCompositeOperation: ctx.globalCompositeOperation, fillStyle: ctx.fillStyle }); },
        restore() { Object.assign(ctx, stack.pop()); },
        beginPath() {}, rect() {}, roundRect() {}, clip() {}, stroke() {}, setLineDash() {},
        fill() { ops.push({ gco: ctx.globalCompositeOperation, fillStyle: ctx.fillStyle }); },
      };
      drawQuads2d(ctx, { quads: buf, count: 1, clips: new Uint8Array(0), clipCount: 0, splitFrost }, 200, 120, 1);
      return ops;
    };
    const punched = traceOps(makeFrostQuad(0.75), true);
    assert.equal(punched.length, 2, "translucent rounded frosted overlay must punch then fill");
    assert.equal(punched[0].gco, "destination-out");
    assert.equal(punched[0].fillStyle, "#000");
    assert.equal(punched[1].gco, "source-over");

    // Unsplit, opaque, or unrounded overlays must NOT punch out.
    assert.equal(traceOps(makeFrostQuad(0.75), false).length, 1);
    assert.equal(traceOps(makeFrostQuad(1.0), true).length, 1);
    assert.equal(traceOps(makeFrostQuad(0.75, 0), true).length, 1);
    assert.equal(traceOps(makeFrostQuad(0.75, 10, 1, QUAD_OVERLAY), true).length, 1);
  }
}

export function testReusableRuntimeSeparation() {
  const tmp = mkdtempSync(join(tmpdir(), "poraui-runtime-test-"));
  try {
    const rt = join(tmp, "runtime");
    const gal = join(tmp, "gallery");
    execFileSync(
      "python3",
      [
        "-c",
        `import sys
sys.path.insert(0, ${JSON.stringify(HERE)})
import build_wasm, wasm_runtime
wasm_runtime.stage_runtime(${JSON.stringify(rt)}, default_font="CustomSans,system-ui,sans-serif")
wasm_runtime.stage_runtime(${JSON.stringify(gal)}, default_font="BloodInter,system-ui,sans-serif", window_plugin=build_wasm.apply_gallery_window, host_plugin=build_wasm.apply_gallery_host)`,
      ],
      { stdio: "pipe" },
    );
    for (const folder of [rt, gal]) {
      for (const name of readdirSync(folder).filter(n => n.endsWith(".js"))) {
        execFileSync("node", ["--check", join(folder, name)], { stdio: "pipe" });
      }
    }
    const winRt = readFileSync(join(rt, "window.js"), "utf8");
    const hostRt = readFileSync(join(rt, "host.js"), "utf8");
    const renderRt = readFileSync(join(rt, "render.js"), "utf8");
    for (const forbidden of [
      "poraui_configure",
      "poraui_studio",
      "paintTile",
      "teardown.studio",
      "teardown.configure",
      "teardown.captureBatch",
      "e.key.toLowerCase() === 'k'",
    ]) {
      assert.equal(winRt.includes(forbidden), false, `runtime window.js leaked ${forbidden}`);
      assert.equal(hostRt.includes(forbidden), false, `runtime host.js leaked ${forbidden}`);
    }
    assert.ok(hostRt.includes("CustomSans,system-ui,sans-serif"), "runtime host.js must honor default_font");
    assert.ok(renderRt.includes("CustomSans,system-ui,sans-serif"), "runtime render.js must honor default_font");
    assert.ok(hostRt.includes("opts?.onEdit"), "runtime host.js must expose onEdit extension hook");
    assert.ok(hostRt.includes("opts?.onTeardown"), "runtime host.js must expose onTeardown extension hook");
    assert.ok(hostRt.includes("opts?.onStart"), "runtime host.js must expose onStart extension hook");
    assert.ok(winRt.includes("typeof e.poraui_theme === 'function'"), "runtime window.js must guard optional poraui_theme");
    assert.ok(winRt.includes("typeof e.poraui_interaction === 'function'"), "runtime window.js must guard optional poraui_interaction");
    for (const required of [
      "displayScrim",
      "part.displayShadow",
      "paintLines(ink, r, tx, 0, scale)",
      "r.cssFont",
      "syncLocalFrost",
      "frostPunchPipeline",
      "destination-out",
      "letterSpacing",
    ]) {
      assert.ok(renderRt.includes(required), `runtime render.js missing ${required}`);
    }
    const winGal = readFileSync(join(gal, "window.js"), "utf8");
    const hostGal = readFileSync(join(gal, "host.js"), "utf8");
    assert.ok(winGal.includes("poraui_configure") && winGal.includes("poraui_studio"));
    assert.ok(hostGal.includes("paintTile") && hostGal.includes("teardown.captureBatch"));
    return rt;
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  testReusableRuntimeSeparation();
  if (process.argv[2]) {
    await runRuntimeTests(process.argv[2]);
  } else {
    const tmp = mkdtempSync(join(tmpdir(), "poraui-runtime-live-"));
    try {
      execFileSync(
        "python3",
        [
          "-c",
          `import sys
sys.path.insert(0, ${JSON.stringify(HERE)})
import wasm_runtime
wasm_runtime.stage_runtime(${JSON.stringify(tmp)})`,
        ],
        { stdio: "pipe" },
      );
      await runRuntimeTests(tmp);
    } finally {
      rmSync(tmp, { recursive: true, force: true });
    }
  }
  console.log("Passed reusable Wasm runtime, paragraph, font generation, tracking, scrim, local frost and punch-out tests");
}
