/* Scope strip: a rolling timing diagram of the key signals, in simulated time. */
window.LAB = window.LAB || {};
LAB.Scope = class {
  constructor(canvas, app) {
    this.cv = canvas; this.app = app; this.N = 3000; this.t = new Float64Array(this.N); this.n = 0; this.head = 0;
    this.lanes = [];
    const vdd = (m) => m.vdd;
    const sch = (m) => [LAB.Sim.P.VP * vdd(m), LAB.Sim.P.VN * vdd(m)];
    this.addLane({ id: "door", label: { zh: "門開", en: "Door open" }, dig: true, get: (m) => (m.state.door ? 1 : 0), col: "#E9E9E9" });
    this.addLane({ id: "btn", label: { zh: "RESET 鍵", en: "RESET key" }, dig: true, get: (m) => (m.state.btn ? 1 : 0), col: "#F7B267" });
    this.addLane({ id: "SENSE", net: "SENSE", get: (m) => m.V.SENSE, th: sch, col: "#5AD1E6" });
    this.addLane({ id: "GRACE_RC", net: "GRACE_RC", label: { zh: "C10 (GRACE_RC)", en: "C10 (GRACE_RC)" }, get: (m) => m.V.GRACE_RC, th: (m) => [(2 / 3) * vdd(m)], col: "#F4D35E" });
    this.addLane({ id: "GRACE_HIGH", net: "GRACE_HIGH", dig: true, get: (m) => m.V.GRACE_HIGH, col: "#F4D35E" });
    this.addLane({ id: "SET_ALARM", net: "SET_ALARM", dig: true, get: (m) => m.V.SET_ALARM, col: "#FF6B6B" });
    this.addLane({ id: "RESET_ACTIVE", net: "RESET_ACTIVE", dig: true, get: (m) => m.V.RESET_ACTIVE, col: "#7BD389" });
    this.addLane({ id: "ALARM_ACTIVE", net: "ALARM_ACTIVE", label: { zh: "警報記憶 Q", en: "Alarm latch Q" }, dig: true, get: (m) => m.V.ALARM_ACTIVE, col: "#FF4D4D" });
    this.addLane({ id: "TIMING", net: "TIMING", label: { zh: "C4 (TIMING)", en: "C4 (TIMING)" }, get: (m) => m.V.TIMING, th: (m) => [(2 / 3) * vdd(m), (1 / 3) * vdd(m)], col: "#C792EA" });
    this.addLane({ id: "buzz", label: { zh: "蜂鳴器", en: "Buzzer" }, dig: true, get: (m) => (m.state.buzz ? 1 : 0), col: "#FF9F1C" });
    this.base = this.lanes.length;
    new ResizeObserver(() => this.resize()).observe(canvas); this.resize();
  }
  addLane(l) { l.buf = new Float32Array(this.N); l.thv = 0; this.lanes.push(l); this.dirty = true; return l; }
  has(net) { return this.lanes.some((l) => l.net === net); }
  toggleNet(net) {
    const i = this.lanes.findIndex((l) => l.net === net);
    this.dirty = true;
    if (i >= 0) { this.lanes.splice(i, 1); return false; }
    const l = this.addLane({ id: net, net, get: (m) => m.V[net] ?? 0, col: ["#8ECAE6", "#FFB703", "#B5E48C", "#F28482", "#CDB4DB"][this.lanes.length % 5] });
    for (let k = 0; k < this.N; k++) l.buf[k] = NaN; return true;
  }
  resize() { const r = this.cv.getBoundingClientRect(), d = devicePixelRatio || 1; this.cv.width = Math.max(1, r.width * d); this.cv.height = Math.max(1, r.height * d); this.d = d; this.dirty = true; LAB.wake && LAB.wake(); }
  clear() { this.n = 0; this.head = 0; this.dirty = true; }
  push(t, m) {
    if (this.n && t < this.t[(this.head - 1 + this.N) % this.N]) this.clear();   // simulation was reset: old trace is from another run
    const i = this.head, p = (i - 1 + this.N) % this.N; this.t[i] = t; let ch = this.n === 0 || m.vdd !== this.vdd;
    for (const l of this.lanes) { const v = Math.fround(l.get(m)), o = l.buf[p]; l.buf[i] = v;   // buffers are float32: compare as stored
      if (!ch && !(v === o || (v !== v && o !== o))) ch = true; if (l.th) l.thv = l.th(m); }
    if (ch) this.changeT = t;                       // last time any trace moved
    this.vdd = m.vdd; this.head = (i + 1) % this.N; this.n = Math.min(this.N, this.n + 1);
  }
  draw(now, win, lang) {
    // Flat traces scrolling past a fixed grid draw the same picture: skip the redraw (and the GPU upload).
    const key = win + lang + this.lanes.length + "|" + this.cv.width + "x" + this.cv.height;
    const flat = now - (this.changeT ?? -1e9) > win;
    if (!this.dirty && key === this.key && (now === this.lastNow || (flat && this.drewFlat))) return;
    this.dirty = false; this.key = key; this.lastNow = now; this.drewFlat = flat;
    const c = this.cv.getContext("2d"), d = this.d, W = this.cv.width, H = this.cv.height;
    // first sample inside the window (samples are time-ordered, newest at k = 0)
    let lo = 0, hi = this.n - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1, ti = this.t[(this.head - 1 - mid + this.N * 2) % this.N]; if (now - ti <= win) lo = mid; else hi = mid - 1; }
    const kStart = this.n ? Math.min(this.n - 1, lo + 1) : -1;
    c.clearRect(0, 0, W, H); c.fillStyle = "#111312"; c.fillRect(0, 0, W, H);
    const LW = 118 * d, axis = 16 * d, top = 6 * d, h = H - axis - top;
    const wsum = this.lanes.reduce((s, l) => s + (l.dig ? 1 : 1.7), 0), u = h / wsum;
    const x0 = LW, x1 = W - 8 * d, tx = (t) => x1 - ((now - t) / win) * (x1 - x0);
    // grid
    c.strokeStyle = "rgba(255,255,255,.07)"; c.lineWidth = 1;
    for (let k = 0; k <= 10; k++) { const x = x0 + (k / 10) * (x1 - x0); c.beginPath(); c.moveTo(x, top); c.lineTo(x, top + h); c.stroke(); }
    c.font = `${10.5 * d}px ui-monospace, Menlo, monospace`; c.textBaseline = "middle";
    let y = top; const vmax = Math.max(this.vdd || 9, 1);
    for (const l of this.lanes) {
      const lh = (l.dig ? 1 : 1.7) * u, yb = y + lh - 3 * d, yt = y + 3 * d;
      c.fillStyle = "rgba(255,255,255,.035)"; if ((this.lanes.indexOf(l) & 1) === 0) c.fillRect(0, y, W, lh);
      c.fillStyle = l.col; c.fillText((l.label ? l.label[lang] : l.net).slice(0, 16), 8 * d, y + lh / 2);
      const Y = (v) => (l.dig ? (v > 0.5 * (l.net ? vmax : 1) ? yt : yb) : yb - (Math.max(0, Math.min(vmax, v)) / vmax) * (yb - yt));
      if (l.thv && l.thv.length) { c.setLineDash([3 * d, 4 * d]); c.strokeStyle = "rgba(255,255,255,.25)";
        for (const v of l.thv) { c.beginPath(); c.moveTo(x0, Y(v)); c.lineTo(x1, Y(v)); c.stroke(); } c.setLineDash([]); }
      c.strokeStyle = l.col; c.lineWidth = 1.6 * d; c.beginPath(); let started = false, py = 0;
      for (let k = kStart; k >= 0; k--) {
        const i = (this.head - 1 - k + this.N * 2) % this.N, t = this.t[i]; if (now - t > win) continue;
        const v = l.buf[i]; if (Number.isNaN(v)) { started = false; continue; }
        const x = tx(t), yy = Y(v);
        if (!started) { c.moveTo(x, yy); started = true; } else { if (l.dig) c.lineTo(x, py); c.lineTo(x, yy); }
        py = yy;
      }
      if (started) c.lineTo(x1, py);
      c.stroke();
      y += lh;
    }
    // time axis
    c.fillStyle = "rgba(255,255,255,.55)"; c.textBaseline = "alphabetic";
    const fmt = (s) => (s >= 1 ? s.toFixed(s >= 10 ? 0 : 1) + " s" : s >= 1e-3 ? (s * 1e3).toFixed(s >= 1e-2 ? 0 : 1) + " ms" : (s * 1e6).toFixed(0) + " µs");
    for (let k = 2; k <= 10; k += 2) { const x = x0 + (k / 10) * (x1 - x0); c.textAlign = k === 10 ? "right" : "center"; c.fillText(k === 10 ? (lang === "zh" ? "現在" : "now") : "−" + fmt(win * (1 - k / 10)), x, H - 4 * d); }
    c.textAlign = "left"; c.fillText((lang === "zh" ? "示波器 · 每格 " : "Scope · ") + fmt(win / 10) + (lang === "zh" ? "" : "/div"), 8 * d, H - 4 * d);
  }
};
