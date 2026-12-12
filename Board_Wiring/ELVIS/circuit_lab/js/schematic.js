/* Schematic view: draws layout.js, colours every wire by its voltage, animates current as moving dots
 * (per-segment currents from Kirchhoff on each drawn net tree), and animates LEDs, switches, reed, buzzer. */
window.LAB = window.LAB || {};

// ---------- shared pan / zoom for an SVG (wheel, drag, pinch, animated fly-to) ----------
LAB.PanZoom = class {
  constructor(svg, content, onPick) {
    this.svg = svg; this.content = content; this.onPick = onPick; this.vb = content.slice(); this.anim = null;
    // pointer capture retargets pointerup to the <svg>, so remember what was under the finger at pointerdown
    const pts = new Map(); let start = null, moved = false, downTarget = null;
    svg.addEventListener("wheel", (e) => { e.preventDefault(); const k = Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.0022)); this.zoomAt(this.toSvg(e), k); }, { passive: false });
    svg.addEventListener("pointerdown", (e) => {
      if (pts.size === 0) downTarget = e.target;
      svg.setPointerCapture(e.pointerId); pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      start = { x: e.clientX, y: e.clientY, vb: this.vb.slice(), d: this.pinchDist(pts) }; moved = false;
    });
    svg.addEventListener("pointermove", (e) => {
      if (!pts.has(e.pointerId) || !start) return;
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      const r = svg.getBoundingClientRect(), s = this.scale(r);
      if (pts.size === 2) { const d = this.pinchDist(pts); if (start.d && d) { const c = this.mid(pts); this.vb = start.vb.slice(); this.zoomAt(this.toSvg(c), start.d / d, true); } moved = true; return; }
      const dx = e.clientX - start.x, dy = e.clientY - start.y;
      if (Math.abs(dx) + Math.abs(dy) > 5) { moved = true; svg.classList.add("dragging"); }
      if (moved) { this.anim = null; this.vb = [start.vb[0] - dx / s, start.vb[1] - dy / s, start.vb[2], start.vb[3]]; this.apply(); }
    });
    const end = (e) => {
      if (!pts.has(e.pointerId)) return;
      pts.delete(e.pointerId); svg.classList.remove("dragging");
      if (!moved && pts.size === 0 && e.type === "pointerup") this.onPick && this.onPick(downTarget || e.target, e);
      if (pts.size === 0) start = null; else start = { x: [...pts.values()][0].x, y: [...pts.values()][0].y, vb: this.vb.slice(), d: 0 };
    };
    svg.addEventListener("pointerup", end); svg.addEventListener("pointercancel", end);
    new ResizeObserver(() => this.apply()).observe(svg);
    this.apply();
  }
  pinchDist(pts) { if (pts.size !== 2) return 0; const [a, b] = [...pts.values()]; return Math.hypot(a.x - b.x, a.y - b.y); }
  mid(pts) { const [a, b] = [...pts.values()]; return { clientX: (a.x + b.x) / 2, clientY: (a.y + b.y) / 2 }; }
  scale(r) { r = r || this.svg.getBoundingClientRect(); return Math.min(r.width / this.vb[2], r.height / this.vb[3]) || 1; }
  toSvg(e) {
    const r = this.svg.getBoundingClientRect(), s = this.scale(r);
    const ox = (r.width - this.vb[2] * s) / 2, oy = (r.height - this.vb[3] * s) / 2;
    return [this.vb[0] + (e.clientX - r.left - ox) / s, this.vb[1] + (e.clientY - r.top - oy) / s];
  }
  zoomAt([x, y], k, keep) {
    const w = Math.min(Math.max(this.vb[2] * k, this.content[2] * 0.08), this.content[2] * 2.5);
    const kk = w / this.vb[2];
    this.vb = [x - (x - this.vb[0]) * kk, y - (y - this.vb[1]) * kk, this.vb[2] * kk, this.vb[3] * kk];
    this.anim = null; this.apply();
  }
  zoomBy(k) { this.zoomAt([this.vb[0] + this.vb[2] / 2, this.vb[1] + this.vb[3] / 2], k); }
  apply() { const vb = this.vb.map((v) => v.toFixed(2)).join(" "); this.svg.setAttribute("viewBox", vb); if (this.mirror) this.mirror.setAttribute("viewBox", vb); }
  fit(ms) { this.flyTo(this.content, ms); }
  flyTo(rect, ms = 650, pad = 0.06) {
    const r = this.svg.getBoundingClientRect(); if (!r.width) { this.vb = rect.slice(); this.apply(); return; }
    let [x, y, w, h] = rect; x -= w * pad; y -= h * pad; w *= 1 + 2 * pad; h *= 1 + 2 * pad;
    // place the box in the part of the view not covered by overlays: narration (bottom), bench strip (top), info drawer (right)
    const iT = this.insetT || 0, iR = this.insetR || 0;
    const Hv = Math.max(80, r.height - (this.inset || 0) - iT), Wv = Math.max(120, r.width - iR), s = Math.min(Wv / w, Hv / h);
    const cx = x + w / 2, cy = y + h / 2, vw = r.width / s, vh = r.height / s;
    const target = [cx - Wv / 2 / s, cy - (iT + Hv / 2) / s, vw, vh], from = this.vb.slice(), t0 = performance.now();
    this.anim = { from, target, t0, ms }; LAB.wake && LAB.wake();
  }
  tick(now) {
    if (!this.anim) return;
    const { from, target, t0, ms } = this.anim; let u = ms ? Math.min(1, (now - t0) / ms) : 1; u = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
    // keep the aspect of the target box but let preserveAspectRatio centre it
    this.vb = from.map((v, i) => v + (target[i] - v) * u); this.apply();
    if (u >= 1) this.anim = null;
  }
};

LAB.Schematic = class {
  constructor(svg, app) {
    this.svg = svg; this.app = app; this.L = LAB.layout;
    // The moving current dots live in their own transparent <svg> on top, on its own compositor layer: animating
    // them then repaints only the dots, not the whole schematic (much less GPU work every frame).
    this.fsvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    this.fsvg.setAttribute("class", "flowlayer"); this.fsvg.setAttribute("aria-hidden", "true");
    svg.after(this.fsvg);
    this.build();
    this.pz = new LAB.PanZoom(svg, [0, 20, this.L.W, this.L.H - 10], (t, e) => this.pick(t, e));
    this.pz.mirror = this.fsvg; this.pz.apply();
  }

  // ---------- geometry: nets, sub-edges, trees ----------
  geometry() {
    const L = this.L, key = (p) => p[0] + "," + p[1];
    const onSeg = (p, a, b) => {
      if (Math.abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) > 1e-6) return false;
      return Math.min(a[0], b[0]) - 1e-6 <= p[0] && p[0] <= Math.max(a[0], b[0]) + 1e-6 && Math.min(a[1], b[1]) - 1e-6 <= p[1] && p[1] <= Math.max(a[1], b[1]) + 1e-6;
    };
    const byNet = {};
    for (const [net, pts, ext] of L.wires) (byNet[net] = byNet[net] || []).push({ pts, ext: !!ext });
    // which net each pin / port sits on
    const pinNet = {};
    for (const k in L.pinPos) {
      const p = L.pinPos[k];
      for (const net in byNet) if (byNet[net].some((w) => w.pts.some((q, i) => i && onSeg(p, w.pts[i - 1], q)))) { pinNet[k] = net; break; }
      if (!(k in pinNet)) { const port = L.ports.find((q) => Math.abs(q[1] - p[0]) < 1e-6 && Math.abs(q[2] - p[1]) < 1e-6); if (port) pinNet[k] = port[0]; }   // pin drawn straight onto a +9V / GND symbol
    }
    const trees = [];
    for (const net in byNet) {
      const pts = new Map();
      for (const w of byNet[net]) for (const q of w.pts) pts.set(key(q), q);
      const pins = Object.keys(pinNet).filter((k) => pinNet[k] === net);
      for (const k of pins) pts.set(key(L.pinPos[k]), L.pinPos[k]);
      const ports = L.ports.filter((p) => p[0] === net).map((p) => [p[1], p[2]]);
      for (const p of ports) pts.set(key(p), p);
      const edges = [];
      for (const w of byNet[net]) for (let i = 1; i < w.pts.length; i++) {
        const a = w.pts[i - 1], b = w.pts[i];
        const on = [...pts.values()].filter((p) => onSeg(p, a, b));
        const t = (p) => (Math.abs(b[0] - a[0]) > Math.abs(b[1] - a[1]) ? (p[0] - a[0]) / (b[0] - a[0]) : (p[1] - a[1]) / (b[1] - a[1]));
        on.sort((p, q) => t(p) - t(q));
        for (let j = 1; j < on.length; j++) edges.push({ a: on[j - 1], b: on[j], ext: w.ext });
      }
      // connected components -> trees rooted at the port (power) or the first node
      const adj = new Map();
      for (const e of edges) { for (const [u, v] of [[e.a, e.b], [e.b, e.a]]) { const k = key(u); if (!adj.has(k)) adj.set(k, []); adj.get(k).push({ to: key(v), e }); } }
      const seen = new Set();
      const nodePins = {}; for (const k of pins) (nodePins[key(L.pinPos[k])] = nodePins[key(L.pinPos[k])] || []).push(k);
      const portKeys = new Set(ports.map(key));
      const starts = [...portKeys, ...adj.keys()];
      for (const s of starts) {
        if (seen.has(s) || !adj.has(s)) continue;
        const order = [s], parent = { [s]: null }, pedge = {}; seen.add(s);
        for (let i = 0; i < order.length; i++) for (const { to, e } of adj.get(order[i]) || []) if (!seen.has(to)) { seen.add(to); parent[to] = order[i]; pedge[to] = e; order.push(to); }
        const deg = {}; for (const n of order) deg[n] = (adj.get(n) || []).length;
        trees.push({ net, order, parent, pedge, nodePins, port: portKeys.has(s) ? s : null, deg, pts });
      }
    }
    return { byNet, pinNet, trees, key };
  }

  build() {
    const L = this.L, lang = this.app.lang;
    const G = this.geo = this.geometry();
    const glowGrad = (id, c) => `<radialGradient id="${id}"><stop offset="0" style="stop-color:${c};stop-opacity:.95"/><stop offset=".4" style="stop-color:${c};stop-opacity:.6"/><stop offset="1" style="stop-color:${c};stop-opacity:0"/></radialGradient>`;
    let s = `<defs><pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="var(--line)"/></pattern>${glowGrad("glowRed", "var(--red)")}${glowGrad("glowGreen", "var(--green)")}</defs>`;
    s += `<rect x="-2000" y="-2000" width="${L.W + 4000}" height="${L.H + 4000}" fill="url(#grid)" opacity=".7"/>`;
    s += `<g id="blkLayer"></g>`;
    // door
    s += `<g class="door" id="door"><line class="frame" x1="181" y1="140" x2="181" y2="410"/>
      <g id="doorPanel" style="transition:transform .45s cubic-bezier(.3,.7,.2,1);transform-origin:40px 275px">
        <rect class="panel" x="40" y="150" width="128" height="250" rx="3"/><circle cx="148" cy="282" r="5" fill="#7A6A52"/>
        <rect class="mag" x="160" y="248" width="14" height="22" fill="#D6453A"/><rect class="mag" x="160" y="270" width="14" height="22" fill="#2F64C8"/>
        <text x="104" y="190" text-anchor="middle" style="font:700 20px var(--sans);fill:#7A6A52" id="doorWord"></text></g>
      <g id="field"><path class="field" d="M174,252 C190,236 205,228 214,240"/><path class="field" d="M174,288 C190,304 205,312 214,300"/></g>
      <text x="104" y="430" text-anchor="middle" id="doorHint"></text></g>`;
    // wires per net
    s += `<g id="wires">`;
    for (const net in G.byNet) {
      s += `<g class="net" data-net="${net}">`;
      for (const w of G.byNet[net]) {
        const d = "M" + w.pts.map((p) => p.join(",")).join("L");
        s += `<path class="w${w.ext ? " ext" : ""}" d="${d}"/><path class="hitw" d="${d}"/>`;
      }
      for (const t of G.trees.filter((t) => t.net === net)) for (const n of t.order) if (t.deg[n] >= 3) s += `<circle class="j" cx="${n.split(",")[0]}" cy="${n.split(",")[1]}" r="4.2"/>`;
      s += `</g>`;
    }
    s += `</g>`;
    // ports and NC
    for (const [net, x, y] of L.ports) {
      s += net === "+9V" ? `<g class="port" data-net="+9V"><line x1="${x - 10}" y1="${y}" x2="${x + 10}" y2="${y}"/><text x="${x}" y="${y - 6}" text-anchor="middle">+9V</text></g>`
        : `<g class="port" data-net="GND"><line x1="${x - 10}" y1="${y}" x2="${x + 10}" y2="${y}"/><line x1="${x - 6}" y1="${y + 4.5}" x2="${x + 6}" y2="${y + 4.5}"/><line x1="${x - 2.5}" y1="${y + 9}" x2="${x + 2.5}" y2="${y + 9}"/></g>`;
    }
    for (const [x, y] of L.nc) s += `<g class="nc"><line x1="${x - 5}" y1="${y - 5}" x2="${x + 5}" y2="${y + 5}"/><line x1="${x - 5}" y1="${y + 5}" x2="${x + 5}" y2="${y - 5}"/></g>`;
    // parts
    this.boxes = {};
    s += `<g id="parts">`;
    for (const p of L.parts) {
      const { svg, box } = LAB.symbols.partSVG(p, lang);
      this.boxes[p.id] = box;
      s += `<g class="sym" data-id="${p.id}">${svg}</g>`;
    }
    s += `</g>`;
    // logic badges on outputs
    this.badgePins = { "U3.3": "safe", "U3.4": "set", "U3.10": "rn", "U3.11": "rst", "U1.1": "Q", "U1.2": "Qb", "U4.3": "u4", "U2.3": "u2" };
    for (const k in this.badgePins) { const [x, y] = L.pinPos[k]; s += `<text class="badge" id="bd-${k.replace(".", "_")}" x="${x + 3}" y="${y - 6}"></text>`; }
    // net labels
    s += `<g id="nlabels">`;
    this.labelAt = {};
    for (const net in G.byNet) {
      if (net === "+9V" || net === "GND") continue;
      let best = null;
      for (const t of G.trees.filter((t) => t.net === net)) for (const n of t.order) { const e = t.pedge[n]; if (!e || e.ext) continue;
        const horiz = e.a[1] === e.b[1], len = Math.abs(e.a[0] - e.b[0]) + Math.abs(e.a[1] - e.b[1]);
        const score = len * (horiz ? 1.6 : 1); if (!best || score > best.score) best = { score, e, horiz }; }
      if (!best) continue;
      const o = (L.labelAt || {})[net];
      const x = o ? o[0] : best.horiz ? (best.e.a[0] + best.e.b[0]) / 2 : best.e.a[0] + 6;
      const y = o ? o[1] : best.horiz ? best.e.a[1] - 6 : (best.e.a[1] + best.e.b[1]) / 2;
      const anchor = o ? o[2] || "middle" : best.horiz ? "middle" : "start";
      this.labelAt[net] = [x, y];
      s += `<text class="nlabel" data-net="${net}" x="${x}" y="${y}" text-anchor="${anchor}">${net}<tspan class="v" id="nv-${net}"> </tspan></text>`;
    }
    s += `</g>`;
    this.svg.innerHTML = s;
    // flow segments
    this.fsvg.innerHTML = `<g id="flows"></g>`;
    const fl = this.fsvg.querySelector("#flows");
    this.flows = [];
    const NS = "http://www.w3.org/2000/svg";
    for (const t of G.trees) for (const n of t.order) {
      const pn = t.parent[n]; if (pn == null) continue;
      const [x1, y1] = n.split(",").map(Number), [x2, y2] = pn.split(",").map(Number);
      const el = document.createElementNS(NS, "line");
      el.setAttribute("x1", x1); el.setAttribute("y1", y1); el.setAttribute("x2", x2); el.setAttribute("y2", y2); el.setAttribute("class", "flow");
      el.style.display = "none"; fl.appendChild(el);
      this.flows.push({ t, n, el, off: Math.random() * 13, shown: false });
    }
    this.netG = {}; this.svg.querySelectorAll("#wires .net").forEach((g) => (this.netG[g.dataset.net] = g));
    this.partG = {}; this.svg.querySelectorAll("#parts .sym").forEach((g) => (this.partG[g.dataset.id] = g));
    this.q = (sel) => this.svg.querySelector(sel);
    this.dyn = {
      glow: {}, ledb: {}, q: {}, lvl: {}, nv: {}, badge: {},
      act: this.q("#act-SW1"), reedA: this.q("#reedA-SW2"), reedB: this.q("#reedB-SW2"), snd: this.q("#snd-BZ1"),
      door: this.q("#doorPanel"), field: this.q("#field"),
    };
    for (const id of ["D5", "D6"]) { this.dyn.glow[id] = this.q("#glow-" + id); this.dyn.ledb[id] = this.q("#ledb-" + id); }
    for (const id of ["Q1", "Q2", "Q3", "Q4"]) this.dyn.q[id] = this.q("#q-" + id);
    for (const id of ["C1", "C2", "C3", "C4", "C10", "C6", "C5", "C7", "C8", "C9", "C11", "C12"]) this.dyn.lvl[id] = this.q("#lvl-" + id);
    for (const net in this.labelAt) this.dyn.nv[net] = this.q("#nv-" + CSS.escape(net));
    for (const k in this.badgePins) this.dyn.badge[k] = this.q("#bd-" + k.replace(".", "_"));
    this.svg.querySelector("#door").addEventListener("click", () => {});
    this.lastCol = {}; this.wr = new WeakMap(); this.sndP = null; this.sndK = null;
    this.relabel();
  }

  relabel() {
    const t = (k) => LAB.I18N[this.app.lang][k];
    this.q("#doorWord").textContent = this.app.lang === "zh" ? "門" : "DOOR";
    this.q("#doorHint").textContent = this.app.lang === "zh" ? "點門：開／關" : "click the door";
  }

  pick(target) {
    if (target.closest("#door")) { this.app.toggleDoor(); return; }
    const sym = target.closest(".sym");
    if (sym) { if (sym.dataset.id === "SW1") { return; } this.app.select({ kind: "part", id: sym.dataset.id }); return; }
    const n = target.closest("[data-net]");
    if (n) { this.app.select({ kind: "net", net: n.dataset.net }); return; }
    this.app.select(null);
  }

  // ---------- per-frame update ----------
  colors() {
    const cs = getComputedStyle(document.documentElement);
    const hex = (v) => { v = cs.getPropertyValue(v).trim(); const m = v.match(/^#(..)(..)(..)$/); return m ? m.slice(1).map((h) => parseInt(h, 16)) : [128, 128, 128]; };
    this.c0 = hex("--v0"); this.cm = hex("--vmid"); this.c1 = hex("--v1"); this.lastCol = {};
  }
  vcol(v) {
    if (!this.c0) this.colors();
    let u = Math.max(0, Math.min(1, v / 9)); let a = this.c0, b = this.cm;
    if (u > 0.5) { a = this.cm; b = this.c1; u = (u - 0.5) * 2; } else u *= 2;
    return `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * u)).join(",")})`;
  }

  // set a style property / attribute only when its value really changes (an unchanged write still costs a repaint)
  css(el, prop, v) { const k = el; let o = this.wr.get(k); if (!o) this.wr.set(k, (o = {})); if (o[prop] !== v) { o[prop] = v; el.style[prop] = v; } }
  attr(el, name, v) { let o = this.wr.get(el); if (!o) this.wr.set(el, (o = {})); if (o["@" + name] !== v) { o["@" + name] = v; el.setAttribute(name, v); } }

  update(m, dt, showFlow) {
    const V = m.V, I = m.I;
    // wire colours (quantised so we only touch the DOM when it changes)
    for (const net in this.netG) {
      const v = V[net] ?? 0; const q = Math.round(v * 8);
      if (this.lastCol[net] !== q) { this.lastCol[net] = q; const c = this.vcol(v); this.netG[net].style.stroke = c; this.netG[net].style.fill = c; }
    }
    // currents on every drawn segment
    for (const t of this.geo.trees) {
      const sub = {};
      for (let i = t.order.length - 1; i >= 0; i--) {
        const n = t.order[i];
        let inj = 0; for (const k of t.nodePins[n] || []) inj -= I[k] || 0;
        sub[n] = (sub[n] || 0) + inj;
        const p = t.parent[n]; if (p != null) sub[p] = (sub[p] || 0) + sub[n];
      }
      t.cur = sub;
    }
    this.nFlow = 0;
    for (const f of this.flows) {
      const i = f.t.cur[f.n] || 0, a = Math.abs(i);
      const show = showFlow && a > 3e-7 && m.alive !== false;
      if (show !== f.shown) { f.el.style.display = show ? "" : "none"; f.shown = show; }
      if (!show) continue;
      this.nFlow++;
      const big = a > 2e-3; if (big !== f.big) { f.big = big; f.el.classList.toggle("big", big); }
      if (!dt) continue;                                      // paused: the dots stand still
      const speed = 20 * Math.log10(1 + a / 1e-6);          // user units per second
      f.off = (f.off - Math.sign(i) * speed * dt) % 1300;
      f.el.style.strokeDashoffset = f.off.toFixed(1);
    }
    // parts
    const st = m.state;
    const led = (id, i, on) => { this.css(this.dyn.glow[id], "opacity", on ? String(Math.round(Math.min(1, 0.35 + i / 2.2e-3 * 0.65) * 20) / 20) : "0");
      this.css(this.dyn.ledb[id], "fill", on ? (id === "D5" ? "var(--red)" : "var(--green)") : ""); };
    led("D5", st.iRed, st.red); led("D6", st.iGreen, st.green);
    const qOn = { Q1: I["Q1.3"] > 1e-5, Q2: I["Q2.3"] > 1e-5, Q3: I["Q3.3"] > 1e-5, Q4: I["Q4.3"] > 1e-5 };
    for (const id in qOn) this.css(this.dyn.q[id], "fill", qOn[id] ? "var(--accent-soft)" : "");
    this.attr(this.dyn.act, "transform", st.btn ? "translate(0 6)" : "");
    const closed = !st.door;
    this.attr(this.dyn.reedA, "d", closed ? "M-18,0 L4,0" : "M-18,0 L3,-4.5");
    this.attr(this.dyn.reedB, "d", closed ? "M18,0 L-4,0" : "M18,0 L-3,4.5");
    // open door: a flat 2D shear that looks like the old 3D swing. A 3D transform made Chrome re-layer the whole
    // page on every frame (≈20 % of a CPU core) while the door was open.
    this.css(this.dyn.door, "transform", st.door ? "skewY(-43.6deg) scale(.42,.98)" : "skewY(0deg) scale(1,1)");
    this.css(this.dyn.field, "opacity", closed ? "1" : "0");
    const snd = this.dyn.snd, ph = Math.floor(performance.now() / 160);   // sound waves step ~6×/s, frozen while paused
    if (!this.sndP) this.sndP = [...snd.querySelectorAll("path")];
    this.sndP.forEach((p, k) => this.css(p, "opacity", st.buzz ? (dt || !this.sndK ? String(0.35 + 0.65 * ((ph + k) % 3) / 3) : this.sndK[k]) : "0"));
    if (st.buzz && dt) this.sndK = this.sndP.map((p, k) => String(0.35 + 0.65 * ((ph + k) % 3) / 3));
    const vdd = Math.max(m.vdd, 0.01);
    const capNet = { C1: "SENSE", C2: "SET_RC", C3: "RESET_RC", C4: "TIMING", C10: "GRACE_RC", C6: "+9V", C5: "CONTROL", C12: "GRACE_CONTROL", C7: "+9V", C8: "+9V", C9: "+9V", C11: "+9V" };
    for (const id in this.dyn.lvl) { const el = this.dyn.lvl[id]; if (!el) continue; const v = V[capNet[id]] || 0; const h = Math.round(Math.max(0, Math.min(28, (28 * v) / 9)) * 2) / 2;
      this.attr(el, "height", h.toFixed(1)); this.attr(el, "y", (14 - h).toFixed(1)); this.css(el, "fill", this.vcol(Math.round(v * 8) / 8)); }
    const logic = { safe: st.safe, set: st.set, rn: st.rn, rst: st.rst, Q: st.Q, Qb: st.Qb, u4: st.u4, u2: st.u2 };
    for (const k in this.dyn.badge) { const b = this.dyn.badge[k], v = m.alive ? logic[this.badgePins[k]] : 0; const s = v ? "H" : "L"; if (b.textContent !== s) { b.textContent = s; b.setAttribute("class", "badge " + (v ? "h" : "l")); } }
  }

  updateLabels(m, show) {
    for (const net in this.dyn.nv) { const el = this.dyn.nv[net]; if (!el) continue;
      const fl = m.floating.has(net), s = show ? " " + (fl ? "~" : "") + LAB.fmtV(m.V[net] ?? 0) : ""; if (el.textContent !== s) el.textContent = s; }
  }

  // ---------- selection / highlight ----------
  setSelection(sel) {
    this.svg.querySelectorAll(".sel").forEach((e) => e.classList.remove("sel"));
    if (!sel) return;
    if (sel.kind === "part") for (const id of LAB.partIds(sel.id)) this.partG[id] && this.partG[id].classList.add("sel");
    if (sel.kind === "net" && this.netG[sel.net]) this.netG[sel.net].classList.add("sel");
  }
  setHighlight(hl) {   // hl = {parts:Set, nets:Set} or null
    for (const id in this.partG) this.partG[id].classList.toggle("dim", !!hl && !hl.parts.has(id) && !hl.parts.has(id.replace(/[A-DP]$/, "")));
    for (const net in this.netG) this.netG[net].classList.toggle("dim", !!hl && !hl.nets.has(net));
    this.svg.querySelectorAll(".nlabel").forEach((e) => (e.style.opacity = hl && !hl.nets.has(e.dataset.net) ? 0.25 : ""));
  }
  showBlock(rects, title) {
    const lay = this.q("#blkLayer");
    if (!rects) { lay.innerHTML = ""; return; }
    let s = "";
    for (let i = 0; i < rects.length; i += 4) s += `<rect class="blk" x="${rects[i]}" y="${rects[i + 1]}" width="${rects[i + 2]}" height="${rects[i + 3]}" rx="14"/>`;
    if (title) s += `<text class="blktitle" x="${rects[0] + 10}" y="${rects[1] - 8}">${title}</text>`;
    lay.innerHTML = s;
  }
  boxOf(ids) {   // union box of parts (for fly-to)
    let b = null;
    for (const id of ids) { const x = this.boxes[id]; if (!x) continue; b = b ? [Math.min(b[0], x[0]), Math.min(b[1], x[1]), Math.max(b[2], x[2]), Math.max(b[3], x[3])] : x.slice(); }
    return b && [b[0], b[1], b[2] - b[0], b[3] - b[1]];
  }
};

LAB.fmtV = (v) => (Math.abs(v) >= 1 ? v.toFixed(2) : v.toFixed(3)) + " V";
LAB.fmtI = (i) => { const a = Math.abs(i); return a >= 1e-3 ? (i * 1e3).toFixed(2) + " mA" : a >= 1e-6 ? (i * 1e6).toFixed(1) + " µA" : a >= 1e-9 ? (i * 1e9).toFixed(0) + " nA" : "0"; };
// a schematic part id or a board ref -> the schematic part ids it covers
LAB.partIds = (id) => { const u = LAB.layout.parts.filter((p) => p.id === id || p.ref === id).map((p) => p.id); return u.length ? u : [id]; };
