// Exercise the shipped adapter, not an independent JS implementation of the components.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { runRuntimeTests, testReusableRuntimeSeparation } from "./test_wasm_runtime.mjs";

const dir = resolve(process.argv[2] ?? "dist/wasm32-web");
const { openWindow } = await import(pathToFileURL(resolve(dir, "window.js")));
const { TextLayout, paintLines } = await import(pathToFileURL(resolve(dir, "atlas.js")));
const { TRI, rasterize } = await import(pathToFileURL(resolve(dir, "triangles.js")));
const { frostOpacity } = await import(pathToFileURL(resolve(dir, "frost.js")));
const { decodeHalf, drawQuads2d } = await import(pathToFileURL(resolve(dir, "render.js")));
const { EV, EDIT_OP, A11Y_ACT, ROLE, QUAD, QUAD_FROST, QUAD_KIND, STRIDE } =
  await import(pathToFileURL(resolve(dir, "abi.js")));
const bytes = await readFile(resolve(dir,"surface.wasm"));
const module = new WebAssembly.Module(bytes);
assert.deepEqual(WebAssembly.Module.imports(module), []);
const scenes = [...(await readFile(new URL("../gallery/scenes.blood",import.meta.url),"utf8"))
  .split("= [")[1].split("]")[0].matchAll(/"([^"]+)"/g)].map(x => x[1]);
assert.equal(new Set(scenes).size,211);
let now = 0;
const win = await openWindow(bytes, 726,420,false);
function viewport(scene) {
  if(scene.startsWith("focused:")) return [726,420];
  return scene.includes(":") ? [624,361] : [1200,800];
}
function step(...args) { now += 16.66667; return win.step(now,...args); }
function show(scene, dark=false) {
  assert.equal(win.configure({scene,dark,reset:true}),true,scene);
  const [w,h] = viewport(scene);
  return step(EV.resize,0,w*16,h*16);
}
function dispatch(id,action) {
  return step(EV.a11yAction,action,Number(id&0xffffffffn),Number(id>>32n));
}
function focus(frame, label) {
  const c = frame.controls.find(control => (control.name||control.value)===label);
  assert.ok(c,"missing control "+label);
  const next=dispatch(c.id,A11Y_ACT.focus);
  assert.equal(next.focus,c.id,label);
  return next;
}
function settle(f) {
  for (let i=0;i<240 && f.wakeup.kind==='now';i++) f=step(EV.tick);
  assert.notEqual(f.wakeup.kind,'now','unsettled frame');
  return f;
}
// Charts paint through three planes: quads for bars, strokes for lines and rings, triangles for areas.
function chartChecks() {
  assert.ok(win.configure({reduced:false}));
  const area=settle(show("focused:areachart"));
  assert.ok(area.triCount>100,"An area chart without a mesh has no fill");
  assert.ok(area.strokeCount>0,"missing chart lines");
  const mesh=new DataView(area.tris.buffer,area.tris.byteOffset,area.triCount*STRIDE.tri);
  for(let i=0;i<area.triCount*STRIDE.tri;i+=STRIDE.tri)
    for(let k=0;k<6;k++) assert.ok(Number.isFinite(mesh.getFloat32(i+TRI.a+k*4,true)),"broken mesh");
  assert.equal(typeof rasterize,"function");
  // The entrance starts on the first frame and always lands.
  const first=show("focused:linechart");
  assert.equal(first.wakeup.kind,"now","A mounted chart must play its entrance");
  const landed=settle(first);
  const plot=landed.controls.find(c=>c.name.startsWith("Visits by source") || c.value.startsWith("Visits by source"));
  assert.ok(plot,"missing chart plot");
  // Arrow keys move the crosshair and speak each reading. Escape releases it.
  let f=dispatch(plot.id,A11Y_ACT.focus);
  f=settle(step(EV.key,0,63235,0));
  const spoken=g=>{ const c=g.controls.find(x=>x.id===plot.id); return c.name+" "+c.value; };
  assert.match(spoken(f),/Jan.*Search.*3\.2K/);
  f=settle(step(EV.key,0,63235,0));
  assert.match(spoken(f),/Feb.*Search.*4\.1K/);
  assert.ok(f.runs.some(r=>r.text==="4.1K"),"missing tooltip");
  // Legend entries are switches. Hiding a series rescales the axis and keeps the rest.
  const legend=f.controls.find(c=>c.role===ROLE.switch && (c.name==="Search" || c.value==="Search"));
  assert.ok(legend && (legend.flags&1),"missing legend switch");
  // The host turns a switch without a value into a check box.
  assert.equal(legend.value,"On");
  f=settle(dispatch(legend.id,A11Y_ACT.press));
  assert.equal(f.controls.find(c=>c.id===legend.id).flags&1,0);
  assert.ok(f.runs.some(r=>r.text==="6K") && !f.runs.some(r=>r.text==="10K"),"axis did not follow the visible series");
  assert.ok(win.configure({reduced:true}));
  console.log(`Charts: ${area.triCount} area triangles, entrance, spoken crosshair and legend switches verified`);
}
try {
  assert.equal(win.configure({scene:"unknown"}),false);
  assert.equal(win.configure({accent:"wrong"}),false);
  assert.equal(win.studio().accent,0xbe1835ff,"The first website frame must use Pora Crimson");
  assert.equal(JSON.parse(win.studio().document).preset,"Default");
  let largest=0, controls=0, labels=0;
  const atlas = new TextLayout();
  let maxAtlas = 0;
  for (const scene of scenes) {
    for (const dark of [false,true]) {
      const f=show(scene,dark);
      assert.equal(f.dark,dark,scene);
      assert.equal(f.preset,1,scene+" must retain the website preset");
      assert.equal(f.focusRGB,dark ? 0xd91e3e : 0xbe1835,scene);
      assert.equal(win.studio().accent,dark ? 0xd91e3eff : 0xbe1835ff,scene);
      assert.ok(f.count + f.strokeCount + f.runs.length > 0,scene);
      const [width,height]=viewport(scene);
      for (const scale of [1, 2, 3]) {
        const w=width*scale,h=height*scale;
        atlas.layout(f.runs,w,h,scale);
        assert.ok(atlas.usedWidth<=8192 && atlas.usedHeight<=8192,scene);
        maxAtlas=Math.max(maxAtlas,atlas.usedWidth*atlas.usedHeight);
        assert.equal(atlas.layout(structuredClone(f.runs),w,h,scale),false,"Unchanged labels uploaded again "+scene);
        let visible=0;
        const byBand=new Map();
        for(const [i,r] of f.runs.entries()) {
          const offset=i*7;
          if(!r.alpha)assert.equal(atlas.boxes[offset+2],0,"Transparent text in atlas "+scene);
          if(!atlas.boxes[offset+2]) continue;
          const [x,y,bw,bh,tx,ty]=atlas.boxes.slice(offset,offset+6);
          assert.ok(x>=0 && y>=0 && x+bw<=w && y+bh<=h,scene);
          assert.ok(tx>=0 && ty>=0 && tx+bw<=atlas.usedWidth && ty+bh<=atlas.usedHeight,scene);
          const key=(r.overlay?256:0)+r.band;
          assert.ok(atlas.counts[key]>0 && atlas.first[key]+atlas.counts[key]<=atlas.size,scene);
          const index=(byBand.get(key)??0);
          const start=(atlas.first[key]+index)*7;
          assert.equal(atlas.instances[start+4],tx-x,scene);
          assert.equal(atlas.instances[start+5],ty-y,scene);
          assert.equal(atlas.instances[start+6],r.pol??0,scene);
          byBand.set(key,index+1);
          visible++;
        }
        assert.equal(atlas.size,visible,scene);
        for(const [key,n] of byBand) assert.equal(atlas.counts[key],n,scene);
      }
      assert.equal(f.quit,false,scene);
      for(const c of f.labels) {
        assert.ok(c.passive && (c.name || c.value),scene);
        if(f.modal) assert.ok(c.overlay,"Hidden content exposed under modal "+scene);
      }
      for (const c of f.controls) {
        assert.ok(c.rect.every(Number.isFinite),scene);
        assert.ok(c.name || c.value,`unnamed control ${scene} ${c.role}`);
      }
      largest=Math.max(largest,f.memoryBytes);
      controls+=f.controls.length;
      labels+=f.runs.length;
    }
  }
  console.log(`Text packing verified at 1×, 2× and 3×. Largest used region ${maxAtlas} pixels`);
  const panel=settle(show("alert-dialog-open"));
  assert.equal(frostOpacity(panel,1200,800,decodeHalf),1);
  const sample=panel.runs.find(r=>r.text.startsWith("This removes"));
  assert.ok(sample);
  const lines=[];
  const ink={measureText:s=>({width:s.length*7}),fillText:(s,x,y)=>lines.push([s,x,y])};
  paintLines(ink,sample,sample.x,sample.y+sample.h/2,2);
  assert.equal(lines.length,2);
  assert.equal(lines.map(g=>g[0]).join(" "),sample.text);
  assert.ok(lines[0][2]<lines[1][2]);
  // Explicit newlines always split into separate paragraphs, even when narrower than w or centered.
  for (const align of [0, 1]) {
    const nlLines=[];
    const nlInk={measureText:s=>({width:s.length*6}),fillText:(s,x,y)=>nlLines.push([s,x,y])};
    paintLines(nlInk,{text:"• Name is required\n• Email address is invalid",w:400,h:48,size:13,align},0,24,2);
    assert.deepEqual(nlLines.map(g=>g[0]),["• Name is required","• Email address is invalid"]);
    assert.ok(nlLines[0][2]<nlLines[1][2]);
  }
  const clipped=panel.quads.slice();
  const data=new DataView(clipped.buffer,clipped.byteOffset,clipped.byteLength);
  for(let i=0;i<panel.count;i++) {
    const p=i*STRIDE.quad;
    if(data.getUint32(p+QUAD.flags,true)&QUAD_FROST) data.setFloat32(p+QUAD.clip+8,80,true);
  }
  assert.equal(frostOpacity({...panel,quads:clipped},1200,800,decodeHalf),0);
  assert.equal(frostOpacity(settle(show("tile:modal")),624,361,decodeHalf),0);
  const cache=new TextLayout();
  const wrap=[structuredClone(sample)];
  assert.equal(cache.layout(wrap,1200,800,2),true);
  assert.equal(cache.layout(structuredClone(wrap),1200,800,2),false);
  for (const change of [{ink:"rgba(0,0,0,1)"},{text:"Edited"},{overlay:false},
    {band:211},{radii:[1,2,3,4]},{bounds:[0,0,1,1]},{x:-0.125},{alpha:0},{pol:2},{trimCap:!wrap[0].trimCap}]) {
    assert.equal(cache.layout([{...wrap[0],...change}],1200,800,2),true);
    assert.equal(cache.layout(wrap,1200,800,2),true);
  }
  assert.equal(cache.layout(structuredClone(wrap),1200,800,2),false);
  cache.invalidate();
  assert.equal(cache.layout(structuredClone(wrap),1200,800,2),true);
  // Canvas 2D interpolates gradients in straight RGBA; alpha-0 stops must inherit the opaque RGB.
  {
    const toHalf = v => {
      const f = new Float32Array([v]), u = new Uint32Array(f.buffer)[0];
      const s = (u >>> 16) & 0x8000, e = ((u >>> 23) & 0xff) - 112, m = u & 0x7fffff;
      if (e <= 0) return s;
      return s | (e << 10) | (m >>> 13);
    };
    const buf = new Uint8Array(STRIDE.quad * 2);
    const dv = new DataView(buf.buffer);
    const writeGrad = (off, c0, c1) => {
      dv.setFloat32(off + QUAD.rect + 8, 100, true);
      dv.setFloat32(off + QUAD.rect + 12, 24, true);
      dv.setUint32(off + QUAD.kind, QUAD_KIND.gradient, true);
      for (let i = 0; i < 4; i++) {
        dv.setUint16(off + QUAD.fill + i * 2, toHalf(c0[i]), true);
        dv.setUint16(off + QUAD.secondInk + i * 2, toHalf(c1[i]), true);
      }
      dv.setUint16(off + QUAD.shadow, toHalf(1), true);
    };
    writeGrad(0, [0, 0, 0, 0], [0.913, 0.913, 0.913, 1]);
    writeGrad(STRIDE.quad, [0.913, 0.913, 0.913, 1], [0, 0, 0, 0]);
    const gradients = [];
    const ctx = {
      canvas: { width: 100, height: 24 },
      setTransform() {}, clearRect() {}, save() {}, restore() {},
      beginPath() {}, rect() {}, roundRect() {}, clip() {}, fill() {}, stroke() {},
      setLineDash() {},
      createLinearGradient() {
        const stops = [];
        gradients.push(stops);
        return { addColorStop(t, col) { stops.push([t, col]); } };
      },
    };
    drawQuads2d(ctx, { quads: buf, count: 2, clips: new Uint8Array(0), clipCount: 0 }, 100, 24, 1);
    assert.deepEqual(gradients, [
      [[0, "rgba(245,245,245,0)"], [1, "rgba(245,245,245,1)"]],
      [[0, "rgba(245,245,245,1)"], [1, "rgba(245,245,245,0)"]],
    ]);
    // Translucent rects must solve sRGB src-over paint matching linear-light blending over the ground below.
    const fills = [];
    const rectBuf = new Uint8Array(STRIDE.quad * 2);
    const rdv = new DataView(rectBuf.buffer);
    const writeRect = (off, w, h, c) => {
      rdv.setFloat32(off + QUAD.rect + 8, w, true);
      rdv.setFloat32(off + QUAD.rect + 12, h, true);
      rdv.setUint32(off + QUAD.kind, QUAD_KIND.rect, true);
      for (let i = 0; i < 4; i++) rdv.setUint16(off + QUAD.fill + i * 2, toHalf(c[i]), true);
    };
    writeRect(0, 100, 100, [0.0017, 0.0017, 0.0022, 1]);
    writeRect(STRIDE.quad, 50, 36, [0.0204, 0.0017, 0.0041, 0.12]);
    const rctx = {
      ...ctx,
      set fillStyle(v) { fills.push(v); },
      get fillStyle() { return fills.at(-1); },
    };
    drawQuads2d(rctx, { quads: rectBuf, count: 2, clips: new Uint8Array(0), clipCount: 0 }, 100, 100, 1);
    const m = /^rgba\((\d+),(\d+),(\d+),([\d.]+)\)$/.exec(fills[1]);
    assert.ok(m, `unexpected fillStyle ${fills[1]}`);
    const [, rr, rg, rb, ra] = m.map(Number);
    assert.deepEqual(
      [Math.round(rr * ra + 6 * (1 - ra)), Math.round(rg * ra + 6 * (1 - ra)), Math.round(rb * ra + 7 * (1 - ra))],
      [41, 11, 18],
    );
  }
  console.log(`Wasm: ${bytes.length} bytes, zero imports, ${scenes.length*2} frames, ${controls} controls, ${labels} text runs, ${largest} bytes of linear memory`);
  assert.ok(settle(show("focused:typography")).labels.some(c=>c.role===5 && c.name.includes("Heading H2")));
  const checks=settle(show("state:checkbox-states")).controls;
  assert.deepEqual(checks.map(c=>[c.role,c.flags,c.value]),[[9,0,""],[9,1,""],[9,0,"mixed"],[9,9,""]]);
  const spinning=show("focused:spinner");
  assert.equal(spinning.wakeup.kind,"now","A mounted indeterminate spinner must stay live");
  assert.equal(spinning.labels.filter(c=>c.value==="Loading"||c.name==="Loading").length,5);
  assert.ok(win.configure({reduced:true}));
  const still=settle(step(EV.tick));
  assert.equal(still.wakeup.kind,"idle");
  assert.equal(still.labels.filter(c=>c.value==="Loading"||c.name==="Loading").length,5);
  assert.ok(win.configure({reduced:false}));
  assert.equal(step(EV.tick).wakeup.kind,"now");
  const radio=settle(show("focused:radiogroup")).controls;
  assert.deepEqual(radio.map(c=>c.flags),[16,21,16]);
  assert.ok(radio.every(c=>c.value==="Radio option"));
  let f=settle(show("focused:button"));
  assert.ok(f.runs.some(r=>r.trimCap===true),"expected UI_RUN_TRIM_CAP run on focused:button");
  assert.ok(f.runs.some(r=>r.trimCap===false),"expected untrimmed run on focused:button");
  // Switching scenes on the same handle must leave zero exiting ghosts from the prior scene.
  for (const reduced of [false, true]) {
    assert.ok(win.configure({reduced}));
    show("focused:calendaryearpicker", true);
    const df = show("focused:datefield", true);
    assert.equal(df.runs.some(r => r.text === "5"), false, "stale year-picker run leaked into datefield");
    show("example:colorfield:states", true);
    const cp = show("example:colorpicker:basic", true);
    assert.equal(cp.runs.some(r => r.text.includes("Enter a valid color value.")), false, "stale colorfield error leaked into colorpicker");
    show("example:disclosuregroup:surface", true);
    const dg = show("example:disclosuregroup:multiple", true);
    assert.equal(dg.runs.some(r => r.text.includes("DisclosureGroup collapses the previous panel")), false, "stale disclosuregroup copy leaked");
  }
  assert.ok(win.configure({reduced:false}));
  f=settle(show("focused:button"));
  let primary=f.controls.find(c=>c.name==="Primary");
  assert.ok(primary);
  const [x,y,w,h]=primary.rect;
  step(EV.down,0,Math.round((x+w/2)*16),Math.round((y+h/2)*16));
  f=step(EV.up,0,Math.round((x+w/2)*16),Math.round((y+h/2)*16));
  assert.ok(f.runs.some(r=>r.text.includes("Presses 1")));
  for (const patch of [{dark:true},{accent:"emerald"},{l:0.65,c:0.12,h:152,radius:14,borderWidth:2,vibrant:true},{pending:true,disabled:true}]) {
    assert.ok(win.configure(patch));
    f=step(EV.tick);
    assert.ok(f.dark);
  }
  assert.ok(f.controls.find(c=>c.name==="Primary").flags&8);
  assert.ok(win.configure({disabled:false,pending:false,reduced:true}));
  f=settle(show("focused:tabs"));
  focus(f,"Overview");
  f=step(EV.key,0,63235,0);
  assert.equal(f.controls.find(c=>c.id===f.focus)?.value,"Metrics");
  assert.ok(f.controls.some(c=>c.value==="Metrics" && c.flags&4));
  f=settle(show("focused:textarea"));
  const unfocused=f.controls.find(c=>c.multiline);
  assert.ok(unfocused);
  assert.equal(unfocused.textAlign,0);
  assert.deepEqual(unfocused.pad,[8,12,8,12]);
  assert.equal(unfocused.hiddenInk,false);
  assert.equal(win.edit(now,unfocused.id,EDIT_OP.type,0,0,"hidden",0n),false);
  f=focus(f,"Share a quick project update…");
  const field=f.controls.find(c=>c.id===f.focus);
  assert.ok(field.multiline && !field.invalid);
  const note="A café\n👩‍💻";
  const oldRev=f.focusRev;
  assert.ok(win.edit(now,f.focus,EDIT_OP.paste,0,Buffer.byteLength(field.value),note,oldRev));
  f=step(EV.tick);
  assert.equal(f.controls.find(c=>c.id===field.id).value,note);
  assert.equal(win.edit(now,f.focus,EDIT_OP.type,0,0,"stale",oldRev),false);
  f=show("focused:input");
  assert.equal(win.edit(now,field.id,EDIT_OP.type,0,0,"stale",oldRev),false);
  for (const [scene, label, wantAlign, wantPad, wantHidden] of [
    ["tile:numberfield", "Width", 1, [9, 0, 9, 0], false],
    ["focused:numberfield", "Width", 1, [9, 0, 9, 0], false],
    ["tile:inputgroup", "Website", 0, [9, 0, 9, 0], false],
    ["tile:input", "Enter your name", 0, [9, 12, 9, 12], false],
    ["tile:searchfield", "Type to search", 0, [9, 32, 9, 36], false],
    ["focused:poraicon", "Find a Lucide icon", 0, [9, 32, 9, 36], false],
    ["tile:colorfield", "Color", 0, [9, 12, 9, 36], false],
    ["tile:inputotp", "One-time code", 0, [0, 0, 0, 0], true],
    ["focused:combobox", "Filter options", 0, [9, 4, 9, 12], false],
  ]) {
    const sf = settle(show(scene));
    const ctrl = sf.controls.find(c => c.name === label);
    assert.ok(ctrl, `missing field ${label} in ${scene}`);
    assert.equal(ctrl.textAlign, wantAlign, `${scene} textAlign`);
    assert.deepEqual(ctrl.pad, wantPad, `${scene} pad`);
    assert.equal(ctrl.hiddenInk, wantHidden, `${scene} hiddenInk`);
    assert.equal(typeof ctrl.rtl, "boolean", `${scene} rtl`);
  }
  assert.ok(win.configure({scene:"focused:button",accent:"rose"}));
  f=settle(step(EV.tick));
  assert.equal(f.dark,false);
  f=settle(show("focused:input"));
  const text=f.controls.find(c=>c.name==="Enter your name");
  assert.equal(text.value,"Ada Lovelace");
  assert.ok(win.configure({invalid:true}));
  f=step(EV.tick);
  assert.equal(f.controls.find(c=>c.id===text.id).value,text.value);
  assert.equal(f.controls.find(c=>c.id===text.id).invalid,true);
  f=focus(f,text.name);
  assert.ok(win.edit(now,text.id,EDIT_OP.type,0,Buffer.byteLength(text.value),"Zoë",f.focusRev));
  f=step(EV.tick);
  assert.equal(f.controls.find(c=>c.id===text.id).value,"Zoë");
  assert.ok(win.configure({invalid:false}));
  f=step(EV.tick);
  assert.equal(f.controls.find(c=>c.id===text.id).value,"Zoë");
  assert.equal(f.controls.find(c=>c.id===text.id).invalid,false);
  for (const slug of ["autocomplete","combobox"]) {
    f=settle(show("focused:"+slug));
    const input=f.controls.find(c=>c.role===text.role);
    assert.ok(input);
    assert.equal(input.value,"");
    f=focus(f,input.name);
    assert.ok(win.edit(now,input.id,EDIT_OP.type,0,0,"e",f.focusRev));
    f=step(EV.tick);
    const open=f.controls.find(c=>c.id===input.id);
    assert.ok(open.flags&2);
    assert.equal(open.value,"e");
  }
  console.log("Field values survive invalid state, focus, IME edits and editable picker expansion");
  const files=await import("node:fs/promises");
  const iconsSrc=await files.readFile(new URL("../packages/theme/icons.blood",import.meta.url),"utf8");
  const iconCountMatch=/pub\s+const\s+ICON_COUNT\s*:\s*u64\s*=\s*(\d+)/.exec(iconsSrc);
  assert.ok(iconCountMatch,"missing ICON_COUNT in packages/theme/icons.blood");
  const expectedIcons=Number(iconCountMatch[1]);
  const expectedPages=Math.ceil(expectedIcons/18);
  const glyphs=new Set((await files.readdir(new URL("../assets/lucide/",import.meta.url)))
      .filter(n=>n.endsWith(".svg")).map(n=>n.slice(0,-4)));
  assert.equal(glyphs.size,expectedIcons);
  f=settle(show("focused:poraicon"));
  for (let page=0;page<expectedPages;page++) {
    for(const c of f.controls) {
      if(c.flags & 16) glyphs.delete(c.value);
    }
    const next=f.controls.find(c=>c.name==="Next icons");
    assert.ok(next, "missing icon pagination");
    if (page<expectedPages-1) f=settle(dispatch(next.id,A11Y_ACT.press));
    else assert.ok(next.flags&8);
  }
  assert.equal(glyphs.size,0,"Missing Lucide symbols: "+Array.from(glyphs).slice(0,4).join());
  chartChecks();
  console.log(`${expectedIcons} Lucide symbols verified through the live icon browser (${expectedPages} pages)`);
  const catalog=JSON.parse(await readFile(new URL("../docs/catalog.json",import.meta.url),"utf8"));
  let stateTests=0;
  function projection(frame) {
    return JSON.stringify([frame.controls.map(c=>[c.name,c.value,c.flags,c.rect,c.multiline,c.textAlign,c.pad,c.hiddenInk]),
      frame.runs.map(r=>r.text),Buffer.from(frame.quads).toString("base64"),
      Buffer.from(frame.strokes).toString("base64"),Buffer.from(frame.tris).toString("base64")]);
  }
  for(const entry of catalog) {
    for(const state of entry.states) {
      const fixture=entry.slug+" · "+state;
      const before=settle(show("focused:"+entry.slug));
      const controlCount=before.controls.length;
      const reference=projection(before);
      assert.ok(win.configure({[state]:true}));
      const active=settle(step(EV.tick));
      assert.notEqual(projection(active)===reference,true,"Missing preview: "+fixture);
      if (state==="disabled") assert.ok(active.controls.length<controlCount||active.controls.some(c=>c.flags&8)||active.labels.some(c=>c.flags&8),fixture);
      if (state==="invalid") assert.ok(active.controls.some(c=>c.invalid),fixture);
      if (state==="pending") assert.ok(active.controls.some(c=>(c.flags&8) && c.value==="Busy"),fixture);
      assert.ok(win.configure({[state]:false}));
      const reset=settle(step(EV.tick));
      assert.equal(projection(reset)===reference,true,"State did not recover: "+fixture);
      stateTests++;
    }
  }
  console.log(stateTests+" live state changes and resets passed");
  const api=JSON.parse(await readFile(new URL("../docs/api.json",import.meta.url),"utf8"));
  assert.equal(api.presets.length,8);
  assert.equal(api.presets[0].id,"default");
  const presetOrder=["blood-red","default","poracode","emerald","rose","amber","violet","cyan"];
  for (const preset of api.presets) {
    const index=presetOrder.indexOf(preset.id);
    assert.ok(index>=0,"unknown preset "+preset.id);
    for(const mode of ["dark","light"]) {
      const request={dark:mode==="dark",accent:preset.id,radius:14,borderWidth:1.5,vibrant:true};
      assert.ok(win.configure(request));
      const displayed=step(EV.tick);
      assert.equal(displayed.preset,index);
      const snapshot=win.studio();
      assert.equal(displayed.focusRGB,snapshot.accent>>>8);
      const sparse=JSON.parse(snapshot.document);
      assert.equal(sparse.appearance,mode==="dark"?"Dark":"Light");
      assert.equal(sparse.preset,preset.symbol);
      assert.equal(sparse.radius,14);
      assert.equal(sparse.border_width,1.5);
      assert.equal(sparse.vibrant,true);
      assert.equal(sparse.accent,undefined);
      assert.ok(snapshot.contrast>=1 && snapshot.contrast<=21);
      assert.notEqual(snapshot.accent,snapshot.pressed);
      assert.ok(win.configure({...request,...preset[mode]}));
      const custom=win.studio();
      assert.equal(custom.accent,snapshot.accent);
      assert.ok(custom.contrast>=4.5);
      if (preset.id==="default" || preset.id==="blood-red") {
        assert.ok(snapshot.contrast>=4.5);
        assert.equal(snapshot.foreground,0xffffffff);
        assert.equal(snapshot.accent, mode === "dark" ? 0xd91e3eff : 0xbe1835ff);
      }
      assert.ok(Number.isFinite(JSON.parse(custom.document).accent.r));
      assert.ok(win.configure({document:snapshot.document}));
      assert.deepEqual(win.studio(),snapshot);
      assert.equal(win.configure({dark:!request.dark,document:'{"radius":"wide"}'}),false);
      assert.deepEqual(win.studio(),snapshot);
      assert.ok(win.configure({document:custom.document}));
      assert.deepEqual(win.studio(),custom);
    }
  }
  console.log("Seven presets × two appearances, Blood Red startup, linear channels and sparse native ThemeDocument exports passed");
  // Verify all 4 embedded live full-app examples render and handle interactive actions cleanly.
  for (const [scene, w, h, expectText] of [
    ["app:hello", 460, 340, "Studio lights"],
    ["app:form", 580, 760, "Create a workspace"],
    ["app:theme-switch", 640, 600, "Theme Studio"],
    ["app:workspace", 1040, 720, "North Star"],
  ]) {
    assert.ok(win.configure({ scene, dark: true, accent: "blood-red", reduced: true }), scene);
    const af = settle(step(EV.resize, 0, w * 16, h * 16));
    assert.ok(af.runs.some(r => r.text.includes(expectText)), `missing ${expectText} in ${scene}`);
  }
  assert.ok(win.configure({ scene: "app:hello", dark: true, accent: "blood-red", reduced: true }));
  let hf = settle(step(EV.resize, 0, 460 * 16, 340 * 16));
  const toggleBtn = hf.controls.find(c => c.name === "Toggle");
  assert.ok(toggleBtn, "missing Toggle button in app:hello");
  hf = settle(dispatch(toggleBtn.id, A11Y_ACT.press));
  assert.ok(hf.runs.some(r => r.text.includes("Presses 1")), "app:hello Toggle did not increment presses");
  // Verify paintLines wraps center-aligned multiline text (e.g. EmptyState description) instead of squishing.
  const drawn = [];
  const fakeInk = {
    measureText: s => ({ width: s.length * 7 }),
    fillText: (text, x, y) => drawn.push({ text, x, y }),
  };
  paintLines(fakeInk, { text: "Create your first PoraUI workspace to start tracking components and themes.", w: 300, h: 40, size: 13, align: 1, trimCap: false }, 150, 20, 2);
  assert.ok(drawn.length >= 2, `centered multiline text must wrap onto >=2 lines, got ${drawn.length}`);
  const btnDrawn = [];
  paintLines({
    measureText: s => ({ width: s.length * 7 }),
    fillText: (text, x, y) => btnDrawn.push({ text, x, y }),
  }, { text: "Clear filters", w: 80, h: 32, size: 13, align: 1, trimCap: true }, 40, 16, 2);
  assert.equal(btnDrawn.length, 1, `single-line trimCap button label must never wrap, got ${btnDrawn.length}`);
  console.log("4 embedded live app examples and centered multiline wrapping verified");
  // Verify pre-compiled WebAssembly.Module instantiation and global cursorPolicy / scrollBehavior exports.
  const sharedWin = await openWindow(module, 726, 420, true);
  try {
    assert.ok(sharedWin.configure({ scene: "focused:button", dark: true, accent: "blood-red" }));
    let sf = sharedWin.step(16.66667, EV.resize, 0, 726 * 16, 420 * 16);
    assert.equal(sf.cursorPolicy, "auto");
    assert.equal(sf.scrollBehavior, "smooth");
    assert.ok(sharedWin.configure({ cursorPolicy: "default", scrollBehavior: "instant" }));
    sf = sharedWin.step(33.33334, 0, 0, 0, 0);
    assert.equal(sf.cursorPolicy, "default");
    assert.equal(sf.scrollBehavior, "instant");
    assert.ok(sharedWin.configure({ cursorPolicy: "pointer", scrollBehavior: "smooth" }));
    sf = sharedWin.step(50.0, 0, 0, 0, 0);
    assert.equal(sf.cursorPolicy, "pointer");
    assert.equal(sf.scrollBehavior, "smooth");
    assert.equal(sharedWin.configure({ cursorPolicy: "bogus" }), false);
    assert.equal(sharedWin.configure({ scrollBehavior: "bogus" }), false);
    // Verify no-op pointermove over empty space skips Wasm projection & JS plane pulls (`unchanged: true`)
    // while moving onto a live button repaints immediately (`unchanged: false`).
    assert.ok(sharedWin.configure({ scene: "overview", dark: true, accent: "blood-red", reduced: true }));
    const ov = settle(sharedWin.step(66.66667, EV.resize, 0, 1200 * 16, 800 * 16));
    assert.equal(ov.unchanged, false);
    const noop1 = sharedWin.step(83.33334, EV.move, 0, 2 * 16, 2 * 16);
    assert.equal(noop1.unchanged, true, "first empty-space move must short-circuit with unchanged=true");
    const noop2 = sharedWin.step(100.0, EV.move, 0, 4 * 16, 4 * 16);
    assert.equal(noop2.unchanged, true, "repeated empty-space moves must stay unchanged=true");
    const btn = ov.controls.find(c => c.role === ROLE.button && !(c.flags & 8) && c.rect[2] > 20 && c.rect[3] > 20);
    assert.ok(btn, "expected enabled button in overview");
    const hov = sharedWin.step(116.66667, EV.move, 0, Math.round((btn.rect[0] + btn.rect[2] / 2) * 16), Math.round((btn.rect[1] + btn.rect[3] / 2) * 16));
    assert.equal(hov.unchanged, false, "hovering a live button must repaint with unchanged=false");
  } finally {
    sharedWin.close();
  }
  console.log("Shared WebAssembly.Module instantiation, CursorPolicy/ScrollBehavior and no-op move fast path verified");
  testReusableRuntimeSeparation();
  await runRuntimeTests(dir);
  console.log("Reusable Wasm runtime, paragraph, font generation, tracking, scrim, local frost and punch-out checks passed");
  console.log("Pointer, focus, arrows, theme, state, multiline edit and stale revision guards passed");
} finally {
  win.close();
}
