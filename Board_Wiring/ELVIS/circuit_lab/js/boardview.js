/* Perfboard view: the real soldered 52 x 34 board (from the build guide data), component side, live.
 * Jumpers and solder bridges can show their real wire colour or the live voltage of their net. */
window.LAB = window.LAB || {};
LAB.BoardView = class {
  constructor(svg, app) {
    this.svg = svg; this.app = app; this.B = LAB.board; this.P = 10; this.mode = "volt";
    this.build();
    const W = (this.B.cols + 1) * this.P, H = (this.B.rows + 1) * this.P;
    this.pz = new LAB.PanZoom(svg, [-95, -22, W + 170, H + 34], (t) => this.pick(t));
  }
  xy(w) { return [w[0] * this.P, w[1] * this.P]; }
  build() {
    const B = this.B, P = this.P, W = (B.cols + 1) * P, H = (B.rows + 1) * P;
    const col = (x) => String.fromCharCode(65 + ((x - 1) % 26)) + (x > 26 ? "′" : "");
    const realCol = { red: "#D93A2F", black: "#1E1E1E", white: "#F2F2F2", yellow: "#F2C230" };
    let s = `<rect class="boardbg" x="${P * 0.3}" y="${P * 0.3}" width="${W - P * 0.6}" height="${H - P * 0.6}" rx="6"/>`;
    for (let x = 1; x <= B.cols; x++) s += `<text class="collbl" x="${x * P}" y="${-P * 0.15}" text-anchor="middle">${col(x)}</text>`;
    for (let y = 1; y <= B.rows; y++) s += `<text class="collbl" x="${-P * 0.1}" y="${y * P + 2.2}" text-anchor="end">${y}</text>`;
    // holes, grouped by net so a whole net recolours in one write
    const byNet = {};
    for (let x = 1; x <= B.cols; x++) for (let y = 1; y <= B.rows; y++) { const n = B.holeNet[x + "," + y] || ""; (byNet[n] = byNet[n] || []).push([x, y]); }
    for (const n in byNet) {
      s += `<g class="hn" data-net="${n}"${n ? "" : ' style="fill:#E8E4D8"'}>`;
      for (const [x, y] of byNet[n]) s += `<circle class="${n ? "pad" : "hole"}" cx="${x * P}" cy="${y * P}" r="${n ? 3.3 : 2.6}"/>`;
      s += `</g>`;
    }
    s += `<g fill="#173A27" pointer-events="none">`;
    for (let x = 1; x <= B.cols; x++) for (let y = 1; y <= B.rows; y++) s += `<circle cx="${x * P}" cy="${y * P}" r="1.1"/>`;
    s += `</g>`;
    // solder bridges (underneath; drawn see-through) then jumpers
    s += `<g id="bridges">`;
    for (const w of B.wires) if (w.bridge) for (const path of w.copper) {
      if (path.length < 2) continue;
      s += `<polyline class="br" data-net="${w.net}" data-wid="${w.id}" points="${path.map((p) => this.xy(p).join(",")).join(" ")}"/>`;
    }
    s += `</g><g id="jumpers">`;
    for (const w of B.wires) if (!w.bridge) {
      const [x1, y1] = this.xy(w.a), [x2, y2] = this.xy(w.b);
      s += `<line class="jw" data-net="${w.net}" data-wid="${w.id}" data-real="${realCol[w.color] || "#888"}" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/>`;
    }
    s += `</g><g id="pbparts">`;
    for (const p of B.parts) s += this.partSVG(p);
    s += `</g>`;
    s += `<text class="pbtitle" x="${P}" y="${H + 8}">${"52 × 34"}</text>`;
    const glowGrad = (id, c) => `<radialGradient id="${id}"><stop offset="0" style="stop-color:${c};stop-opacity:.95"/><stop offset=".4" style="stop-color:${c};stop-opacity:.6"/><stop offset="1" style="stop-color:${c};stop-opacity:0"/></radialGradient>`;
    s = `<defs>${glowGrad("pbGlowRed", "var(--red)")}${glowGrad("pbGlowGreen", "var(--green)")}</defs>` + s;
    this.svg.innerHTML = s;
    this.hn = {}; this.svg.querySelectorAll(".hn").forEach((g) => (this.hn[g.dataset.net] = g));
    this.br = [...this.svg.querySelectorAll(".br")]; this.jw = [...this.svg.querySelectorAll(".jw")];
    this.parts = {}; this.svg.querySelectorAll(".part").forEach((g) => (this.parts[g.dataset.ref] = g));
    this.glow = { D5: this.svg.querySelector("#pbglow-D5"), D6: this.svg.querySelector("#pbglow-D6") };
    this.snd = this.svg.querySelector("#pbsnd"); this.cap = this.svg.querySelector("#pbcap-SW1"); this.mag = this.svg.querySelector("#pbmag");
    this.last = {};
    this.applyMode();
  }

  partSVG(p) {
    const P = this.P, L = p.leads, pt = (i) => this.xy(L[i].w);
    const cx = L.reduce((s, l) => s + l.w[0], 0) / L.length * P, cy = L.reduce((s, l) => s + l.w[1], 0) / L.length * P;
    const leadLines = (to) => L.map((l) => { const [x, y] = this.xy(l.w); return `<line class="lead" x1="${x}" y1="${y}" x2="${to ? to[0] : cx}" y2="${to ? to[1] : cy}"/>`; }).join("");
    const g = (inner, extra) => `<g class="part" data-ref="${p.ref}"${extra || ""}>${inner}</g>`;
    const two = () => { const [x1, y1] = pt(0), [x2, y2] = pt(1); const a = Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI; const d = Math.hypot(x2 - x1, y2 - y1); return { x1, y1, x2, y2, a, d }; };
    const T = (x, y, s, dark) => `<text x="${x}" y="${y}" text-anchor="middle" class="${dark ? "dark" : ""}">${s}</text>`;
    switch (p.kind) {
      case "res": case "diode": {
        const { x1, y1, x2, y2, a, d } = two(); const len = Math.min(d - 4, 24);
        const body = p.kind === "res" ? `<rect class="body" x="${-len / 2}" y="-3.6" width="${len}" height="7.2" rx="3.2" fill="#E3C79A"/>`
          + [-0.28, -0.12, 0.04].map((k) => `<rect x="${k * len}" y="-3.6" width="2" height="7.2" fill="#6B4A2E" opacity=".75"/>`).join("")
          : `<rect class="body" x="${-len / 2}" y="-3.2" width="${len}" height="6.4" rx="1.6" fill="${p.dtype === "schottky" ? "#222" : "#C4572B"}" fill-opacity="${p.dtype === "schottky" ? 1 : 0.85}"/>`
            + `<rect x="${(L[0].label === "K" ? -len / 2 + 1.5 : len / 2 - 3.5)}" y="-3.2" width="2" height="6.4" fill="${p.dtype === "schottky" ? "#ddd" : "#222"}"/>`;
        return g(`<line class="lead" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/><g transform="translate(${(x1 + x2) / 2} ${(y1 + y2) / 2}) rotate(${a})">${body}</g>`);
      }
      case "ccap": { const { x1, y1, x2, y2 } = two(); return g(`<line class="lead" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/><ellipse class="body" cx="${cx}" cy="${cy}" rx="5.4" ry="4.2" fill="${p.value.startsWith("10n") ? "#3D7FD6" : "#E8B92E"}"/>`); }
      case "ecap": { const r = (p.dia || 5) / 2.54 * P / 2 + 1; const neg = L.find((l) => l.label === "−") || L[1]; const [nx] = this.xy(neg.w);
        return g(leadLines() + `<circle class="body" cx="${cx}" cy="${cy}" r="${r}" fill="#1D2A44"/><path d="M${nx > cx ? cx + r * 0.45 : cx - r * 0.45},${cy - r * 0.9} v${r * 1.8}" stroke="#C9D3E6" stroke-width="2"/>`); }
      case "led": { const color = p.color === "red" ? "var(--red)" : "var(--green)";
        return g(`<circle class="ledglow" id="pbglow-${p.ref}" cx="${cx}" cy="${cy}" r="22" fill="url(#${p.color === "red" ? "pbGlowRed" : "pbGlowGreen"})"/>` + leadLines() + `<circle class="body" cx="${cx}" cy="${cy}" r="6.2" fill="${color}" fill-opacity=".55"/>`); }
      case "npn": { const [x1] = pt(0), [x3] = pt(2);
        return g(leadLines() + `<path class="body" d="M${Math.min(x1, x3) - 3},${cy + 1} h${Math.abs(x3 - x1) + 6} a${(Math.abs(x3 - x1) + 6) / 2},${(Math.abs(x3 - x1) + 6) / 2} 0 0 0 ${-(Math.abs(x3 - x1) + 6)},0z" fill="#222"/>` + T(cx, cy - 4, p.ref)); }
      case "ic": { const xs = L.map((l) => l.w[0]), ys = L.map((l) => l.w[1]);
        const x0 = Math.min(...xs) * P - 4.5, x1 = Math.max(...xs) * P + 4.5, y0 = Math.min(...ys) * P + 2.5, y1 = Math.max(...ys) * P - 2.5;
        const p1 = this.xy(L.find((l) => l.pin === "1").w);
        return g(`<rect class="body" x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" rx="1.5" fill="#262626"/><circle cx="${p1[0] + 2}" cy="${p1[1] - 6}" r="1.5" fill="#bbb"/>` +
          T((x0 + x1) / 2, (y0 + y1) / 2 - 1, p.value) + T((x0 + x1) / 2, (y0 + y1) / 2 + 7, p.ref)); }
      case "pot": { const xs = L.map((l) => l.w[0]), ys = L.map((l) => l.w[1]);
        const x0 = Math.min(...xs) * P - 6, x1 = Math.max(...xs) * P + 6;
        return g(`<rect class="body" x="${x0}" y="${cy - 6}" width="${x1 - x0}" height="12" rx="1.5" fill="#2E66C4"/><circle cx="${x1 - 4}" cy="${cy - 2}" r="2.4" fill="#E9C46A"/>` + T((x0 + x1) / 2, cy + 3, p.ref)); }
      case "reed": { const { x1, y1, x2, y2 } = two(); const len = Math.min(Math.hypot(x2 - x1, y2 - y1) - 6, 56);
        return g(`<line class="lead" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/><rect class="body" x="${cx - len / 2}" y="${cy - 3.5}" width="${len}" height="7" rx="3.5" fill="#CFE7EF" fill-opacity=".8"/>` +
          `<line id="pbreed" x1="${cx - len / 2 + 4}" y1="${cy}" x2="${cx + len / 2 - 4}" y2="${cy}" stroke="#8a7a3a" stroke-width="1.2"/>` +
          `<g id="pbmag" style="transition:transform .4s"><rect x="${cx - 12}" y="${cy - 16}" width="12" height="7" fill="#D6453A"/><rect x="${cx}" y="${cy - 16}" width="12" height="7" fill="#2F64C8"/></g>`); }
      case "tact4": { const xs = L.map((l) => l.w[0]), ys = L.map((l) => l.w[1]);
        const x0 = Math.min(...xs) * P - 2, x1 = Math.max(...xs) * P + 2, y0 = Math.min(...ys) * P - 2, y1 = Math.max(...ys) * P + 2;
        return g(`<rect class="body" x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" rx="2" fill="#3A3A3A"/><circle id="pbcap-SW1" cx="${cx}" cy="${cy}" r="${Math.min(x1 - x0, y1 - y0) * 0.32}" fill="#5A5A5A"/>` + T(cx, y1 + 7, "RESET", true)); }
      case "header": { const xs = L.map((l) => l.w[0]), ys = L.map((l) => l.w[1]);
        return g(`<rect class="body" x="${Math.min(...xs) * P - 4}" y="${Math.min(...ys) * P - 4}" width="${(Math.max(...xs) - Math.min(...xs)) * P + 8}" height="${(Math.max(...ys) - Math.min(...ys)) * P + 8}" rx="1" fill="#111" fill-opacity=".7"/>`); }
      case "battery": { const [ax, ay] = pt(0), [bx, by] = pt(1); const bx0 = -88, by0 = cy - 22;
        return g(`<path d="M${ax},${ay} C${ax - 25},${ay} ${bx0 + 60},${by0 + 14} ${bx0 + 52},${by0 + 14}" stroke="#D93A2F" stroke-width="2.4" fill="none"/>` +
          `<path d="M${bx},${by} C${bx - 25},${by} ${bx0 + 60},${by0 + 30} ${bx0 + 52},${by0 + 30}" stroke="#1E1E1E" stroke-width="2.4" fill="none"/>` +
          `<rect class="body" x="${bx0}" y="${by0}" width="52" height="44" rx="4" fill="#2B3A55"/><rect x="${bx0}" y="${by0}" width="18" height="44" rx="4" fill="#F2C230"/>` + T(bx0 + 32, by0 + 26, "9 V")); }
      case "buzzer": { const off = p.off ? this.xy(p.off) : [cx + 60, cy]; const [ax, ay] = pt(0), [bx, by] = pt(1);
        return g(`<path d="M${ax},${ay} C${ax + 20},${ay} ${off[0] - 30},${off[1] - 6} ${off[0] - 14},${off[1] - 6}" stroke="#D93A2F" stroke-width="2" fill="none"/>` +
          `<path d="M${bx},${by} C${bx + 20},${by} ${off[0] - 30},${off[1] + 6} ${off[0] - 14},${off[1] + 6}" stroke="#1E1E1E" stroke-width="2" fill="none"/>` +
          `<circle class="body" cx="${off[0]}" cy="${off[1]}" r="15" fill="#1A1A1A"/><circle cx="${off[0]}" cy="${off[1]}" r="3" fill="#444"/>` +
          `<g id="pbsnd" fill="none" stroke="var(--accent)" stroke-width="2" stroke-linecap="round" opacity="0"><path d="M${off[0] + 20},${off[1] - 8} q6,8 0,16"/><path d="M${off[0] + 27},${off[1] - 13} q9,13 0,26"/></g>` + T(off[0], off[1] + 26, "BZ1", true)); }
      default: return g(leadLines() + `<circle class="body" cx="${cx}" cy="${cy}" r="4" fill="#888"/>`);
    }
  }

  applyMode() {
    const real = this.mode === "real";
    for (const j of this.jw) if (real) j.style.stroke = j.dataset.real;
    this.last = {};
    if (real) for (const b of this.br) b.style.stroke = "#C98A3A";
    for (const n in this.hn) if (n && real) this.hn[n].style.fill = "#C9C2B0";
  }

  pick(t) {
    const part = t.closest(".part");
    if (part) { this.app.select({ kind: "part", id: part.dataset.ref }); return; }
    const w = t.closest("[data-net]");
    if (w && w.dataset.net) { this.app.select({ kind: "net", net: w.dataset.net }); return; }
    this.app.select(null);
  }

  update(m, sch) {
    if (this.mode === "volt") {
      for (const n in this.hn) { if (!n) continue; const q = Math.round((m.V[n] ?? 0) * 8); if (this.last["h" + n] !== q) { this.last["h" + n] = q; this.hn[n].style.fill = sch.vcol(m.V[n] ?? 0); } }
      for (const j of this.jw) { const n = j.dataset.net, q = Math.round((m.V[n] ?? 0) * 8); if (j._q !== q) { j._q = q; j.style.stroke = sch.vcol(m.V[n] ?? 0); } }
      for (const b of this.br) { const n = b.dataset.net, q = Math.round((m.V[n] ?? 0) * 8); if (b._q !== q) { b._q = q; b.style.stroke = sch.vcol(m.V[n] ?? 0); } }
    }
    const st = m.state, css = (el, p, v) => { if (el && el["_" + p] !== v) { el["_" + p] = v; el.style[p] = v; } };
    css(this.glow.D5, "opacity", st.red ? "0.9" : "0");
    css(this.glow.D6, "opacity", st.green ? "0.9" : "0");
    if (st.buzz && (sch.app && !sch.app.paused)) css(this.snd, "opacity", String(0.4 + 0.6 * (Math.floor(performance.now() / 53) % 3) / 3)); else if (!st.buzz) css(this.snd, "opacity", "0");
    css(this.cap, "fill", st.btn ? "var(--accent)" : "#5A5A5A");
    css(this.mag, "transform", st.door ? "translate(0px,-34px)" : "");
  }

  setSelection(sel) {
    this.svg.querySelectorAll(".sel").forEach((e) => e.classList.remove("sel"));
    if (!sel) return;
    if (sel.kind === "part") { const ref = sel.id.replace(/^(U[13])[A-DP]$/, "$1"); this.parts[ref] && this.parts[ref].classList.add("sel"); }
    if (sel.kind === "net") { for (const e of [...this.jw, ...this.br]) if (e.dataset.net === sel.net) e.classList.add("sel"); }
  }
  setHighlight(hl) {
    for (const ref in this.parts) this.parts[ref].style.opacity = hl && ![...hl.parts].some((id) => id === ref || id.replace(/[A-DP]$/, "") === ref) ? 0.3 : "";
    for (const e of [...this.jw, ...this.br]) e.style.opacity = hl && !hl.nets.has(e.dataset.net) ? 0.2 : "";
  }
  boxOf(ref) {
    const p = this.B.parts.find((q) => q.ref === ref.replace(/^(U[13])[A-DP]$/, "$1")); if (!p) return null;
    const xs = p.leads.map((l) => l.w[0] * this.P), ys = p.leads.map((l) => l.w[1] * this.P);
    return [Math.min(...xs) - 30, Math.min(...ys) - 30, Math.max(...xs) - Math.min(...xs) + 60, Math.max(...ys) - Math.min(...ys) + 60];
  }
};
