// Proves the hand-drawn teaching schematic (js/layout.js) is electrically identical to the KiCad netlist.
// Run: node tests/check_netlist.mjs      (exit code 1 on any problem)
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import vm from "node:vm";

const here = dirname(fileURLToPath(import.meta.url));
const LAB_DIR = join(here, "..");
export function loadLab(files) {
  const ctx = vm.createContext({ console });
  vm.runInContext("var window = globalThis;", ctx);
  for (const f of files) vm.runInContext(readFileSync(join(LAB_DIR, f), "utf8"), ctx, { filename: f });
  return ctx.LAB;
}

export function connectivity(L) {
  const key = (p) => p[0] + "," + p[1];
  const parent = new Map();
  const find = (a) => { if (!parent.has(a)) parent.set(a, a); while (parent.get(a) !== a) { parent.set(a, parent.get(parent.get(a))); a = parent.get(a); } return a; };
  const uni = (a, b) => parent.set(find(a), find(b));
  const segs = [];
  L.wires.forEach(([net, pts, ext], wi) => { for (let i = 0; i + 1 < pts.length; i++) segs.push({ net, a: pts[i], b: pts[i + 1], wi, ext: !!ext }); });
  const onSeg = (p, s) => {
    const [x, y] = p, [x1, y1] = s.a, [x2, y2] = s.b;
    if (Math.abs((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) > 1e-6) return false;
    return Math.min(x1, x2) - 1e-6 <= x && x <= Math.max(x1, x2) + 1e-6 && Math.min(y1, y2) - 1e-6 <= y && y <= Math.max(y1, y2) + 1e-6;
  };
  const pts = new Map();
  const addPt = (p) => pts.set(key(p), p);
  segs.forEach((s) => { addPt(s.a); addPt(s.b); });
  for (const k in L.pinPos) addPt(L.pinPos[k]);
  L.ports.forEach(([, x, y]) => addPt([x, y]));
  L.nc.forEach((p) => addPt(p));
  segs.forEach((s, i) => { for (const [k, p] of pts) if (onSeg(p, s)) uni("S" + i, "P" + k); });
  return { segs, pts, find, key, onSeg };
}

export function checkLayout(L, csvText) {
  const errors = [], info = [];
  const expected = {};
  for (const line of csvText.trim().split(/\r?\n/).slice(1)) {
    const [ref, pin, net] = line.replace(/^﻿/, "").split(",");
    if (ref.startsWith("#")) continue;
    expected[ref + "." + pin] = net;
  }
  expected["BT.+"] = "VIN"; expected["BT.-"] = "GND";        // battery is off-board, not in KiCad
  const { segs, pts, find, key, onSeg } = connectivity(L);
  // 1. every KiCad pin is drawn, nothing extra
  for (const k in expected) if (!L.pinPos[k]) errors.push(`missing pin ${k}`);
  for (const k in L.pinPos) if (!(k in expected)) errors.push(`extra pin ${k}`);
  // 2. components: one net each
  const comp = new Map();
  const get = (root) => { if (!comp.has(root)) comp.set(root, { nets: new Set(), pins: [], ports: 0, segs: [] }); return comp.get(root); };
  segs.forEach((s, i) => { const c = get(find("S" + i)); c.nets.add(s.net); c.segs.push(i); });
  L.ports.forEach(([net, x, y]) => { const c = get(find("P" + key([x, y]))); c.nets.add(net); c.ports++; });
  for (const k in L.pinPos) { const c = get(find("P" + key(L.pinPos[k]))); c.pins.push(k); }
  for (const [, c] of comp) {
    const wireNets = [...c.nets];
    const pinNets = new Set(c.pins.map((k) => expected[k]).filter(Boolean));
    const all = new Set([...wireNets, ...pinNets]);
    if (all.has("NO_CONNECT")) {
      if (c.segs.length || c.ports || c.pins.length !== 1) errors.push(`NC pin connected: ${c.pins}`);
      else if (!L.nc.some((p) => key(p) === key(L.pinPos[c.pins[0]]))) errors.push(`NC pin without X mark: ${c.pins[0]}`);
      continue;
    }
    if (all.size > 1) errors.push(`short: ${[...all].join(" + ")} at pins ${c.pins.join(" ")}`);
    if (!c.segs.length && !c.ports && c.pins.length) errors.push(`unconnected pin(s) ${c.pins.join(" ")}`);
    if (c.pins.length === 0 && c.segs.length && !c.ports) errors.push(`floating wire on ${wireNets}`);
    const net = [...all][0];
    if ((net === "+9V" || net === "GND") && c.ports !== 1) errors.push(`${net} island with ${c.ports} ports (pins ${c.pins.join(" ")})`);
    if (net !== "+9V" && net !== "GND" && c.ports) errors.push(`port on signal net ${net}`);
    // 3. tree check: split segments at every point lying on them
    const nodes = new Set(), edges = [];
    for (const i of c.segs) {
      const s = segs[i];
      const on = [...pts.values()].filter((p) => onSeg(p, s));
      const t = (p) => (Math.abs(s.b[0] - s.a[0]) > Math.abs(s.b[1] - s.a[1]) ? (p[0] - s.a[0]) / (s.b[0] - s.a[0]) : (p[1] - s.a[1]) / (s.b[1] - s.a[1]));
      on.sort((p, q) => t(p) - t(q));
      for (let j = 0; j + 1 < on.length; j++) { nodes.add(key(on[j])); nodes.add(key(on[j + 1])); edges.push([key(on[j]), key(on[j + 1])]); }
    }
    for (const k of c.pins) nodes.add(key(L.pinPos[k]));
    if (c.segs.length && edges.length !== nodes.size - 1) errors.push(`net ${net} drawing is not a tree (${nodes.size} nodes, ${edges.length} edges)`);
  }
  // 4. each signal net drawn as one piece
  const pieces = {};
  for (const [, c] of comp) { const n = [...c.nets][0] || expected[c.pins[0]]; if (n && n !== "+9V" && n !== "GND" && n !== "NO_CONNECT") pieces[n] = (pieces[n] || 0) + 1; }
  for (const n in pieces) if (pieces[n] > 1) errors.push(`net ${n} drawn in ${pieces[n]} separate pieces`);
  const nets = new Set(Object.values(expected));
  for (const n of nets) if (n !== "+9V" && n !== "GND" && n !== "NO_CONNECT" && !pieces[n]) errors.push(`net ${n} not drawn`);
  // 5. pins of different parts must not sit on top of each other
  const at = {};
  for (const k in L.pinPos) { const kk = key(L.pinPos[k]); (at[kk] = at[kk] || []).push(k); }
  for (const kk in at) if (at[kk].length > 1) errors.push(`pins overlap at ${kk}: ${at[kk]}`);
  // 6. crossings between different nets (allowed, reported)
  let crossings = 0;
  for (let i = 0; i < segs.length; i++) for (let j = i + 1; j < segs.length; j++) {
    const a = segs[i], b = segs[j]; if (a.net === b.net) continue;
    const ha = a.a[1] === a.b[1], hb = b.a[1] === b.b[1];
    if (ha === hb) continue;
    const H = ha ? a : b, V = ha ? b : a;
    const x = V.a[0], y = H.a[1];
    if (Math.min(H.a[0], H.b[0]) < x && x < Math.max(H.a[0], H.b[0]) && Math.min(V.a[1], V.b[1]) < y && y < Math.max(V.a[1], V.b[1])) crossings++;
  }
  info.push(`${Object.keys(L.pinPos).length} pins, ${segs.length} wire segments, ${nets.size} nets, ${crossings} wire crossings`);
  return { errors, info, expected };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const LAB = loadLab(["js/layout.js"]);
  const csv = readFileSync(join(LAB_DIR, "../../../verification/pin_netlist.csv"), "utf8");
  const { errors, info, expected } = checkLayout(LAB.layout, csv);
  // the page derives pin -> net itself (schematic.js geometry); every connected pin must come out on its KiCad net
  const LAB2 = loadLab(["js/layout.js", "js/schematic.js"]);
  const { pinNet } = LAB2.Schematic.prototype.geometry.call({ L: LAB2.layout });
  let nc = 0;
  for (const k in expected) {
    const onNc = LAB2.layout.nc.some(([x, y]) => LAB2.layout.pinPos[k] && LAB2.layout.pinPos[k][0] === x && LAB2.layout.pinPos[k][1] === y);
    if (onNc) { nc++; if (pinNet[k]) errors.push(`page puts no-connect pin ${k} on ${pinNet[k]}`); continue; }
    if (pinNet[k] !== expected[k]) errors.push(`page net for ${k} is ${pinNet[k] || "none"}, KiCad says ${expected[k]}`);
  }
  info.push(`page pin->net map checked: ${Object.keys(expected).length - nc} connected pins, ${nc} no-connect`);
  info.forEach((s) => console.log("info:", s));
  errors.forEach((s) => console.log("ERROR:", s));
  console.log(errors.length ? `FAIL (${errors.length})` : "PASS: schematic matches the KiCad netlist");
  process.exit(errors.length ? 1 : 0);
}
