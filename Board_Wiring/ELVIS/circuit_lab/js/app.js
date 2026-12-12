/* Door alarm circuit animation: wires the simulation to the schematic, perfboard, scope, sound and narration. */
(function () {
  const $ = (id) => document.getElementById(id);
  const L = LAB.layout, C = LAB.content || { parts: {}, nets: {}, blocks: {} };
  const qs = new URLSearchParams(location.search);
  const store = { get: (k, d) => { try { return localStorage.getItem("lab." + k) ?? d; } catch (e) { return d; } }, set: (k, v) => { try { localStorage.setItem("lab." + k, v); } catch (e) {} } };
  const SPEEDS = [1, 0.1, 0.01, 0.001];
  const contentKey = (id) => (id === "U3P" ? "U3PWR" : id);
  const schId = (key) => (key === "U3PWR" ? "U3P" : key);
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");

  const app = {
    lang: qs.get("lang") || store.get("lang", "zh"),
    view: qs.get("view") || store.get("view", "sch"),
    speed: +(qs.get("speed") || 1), paused: false, sound: false, showVals: store.get("vals", "1") === "1", flow: true,
    sel: null, narr: null, hl: null,
  };
  window.app = app;
  const t = (k) => LAB.I18N[app.lang][k] ?? k;
  const tx = (o) => (o ? (typeof o === "string" ? o : o[app.lang] || o.zh || o.en) : "");
  if (qs.get("theme")) document.documentElement.dataset.theme = qs.get("theme");
  else { const th = store.get("theme", ""); if (th) document.documentElement.dataset.theme = th; }

  // ---------- pin ownership ----------
  const pinOwner = {};
  for (const p of L.parts) for (const num in L.partPins[p.id]) pinOwner[p.ref + "." + num] = p.id;

  // ---------- engines ----------
  const sim = new LAB.Sim(); app.sim = sim;
  const sch = new LAB.Schematic($("sch"), app); app.sch = sch;
  const pbv = new LAB.BoardView($("pb"), app); app.pbv = pbv;
  const scope = new LAB.Scope($("scope"), app); app.scope = scope;
  const audio = new LAB.Audio();
  const pinNet = sch.geo.pinNet;
  const netPins = {}; for (const k in pinNet) (netPins[pinNet[k]] = netPins[pinNet[k]] || []).push(k);

  // ---------- floating view controls ----------
  const schCtl = document.createElement("div"); schCtl.className = "vctl"; $("schView").appendChild(schCtl);
  const pbCtl = document.createElement("div"); pbCtl.className = "vctl"; $("pbView").appendChild(pbCtl);
  const style = document.createElement("style");
  style.textContent = `.vctl{position:absolute;left:10px;top:10px;display:flex;gap:6px;z-index:2}.vctl button{font-size:12px;padding:5px 10px;border-radius:999px;background:color-mix(in srgb,var(--panel) 92%,transparent)}.vctl button[aria-pressed="true"]{background:var(--ink);color:var(--panel);border-color:var(--ink)}`;
  document.head.appendChild(style);

  // ---------- chrome ----------
  function renderChrome() {
    LAB.wake && LAB.wake();
    document.documentElement.lang = app.lang === "zh" ? "zh-Hant" : "en";
    document.title = app.lang === "zh" ? "門警報 · 電路原理動畫" : "Door alarm · how the circuit works";
    $("eyebrow").textContent = t("eyebrow"); $("h1").textContent = t("h1");
    $("viewSeg").innerHTML = [["sch", "vSch"], ["pb", "vPb"], ["both", "vBoth"]].map(([k, s]) => `<button type="button" data-v="${k}" aria-pressed="${app.view === k}">${t(s)}</button>`).join("");
    $("viewSeg").querySelectorAll("button").forEach((b) => (b.onclick = () => setView(b.dataset.v)));
    $("speedSeg").title = t("speedTitle");
    $("speedSeg").innerHTML = SPEEDS.map((s, i) => `<button type="button" data-s="${s}" aria-pressed="${app.speed === s}">${t(["sp1", "sp10", "sp100", "sp1000"][i])}</button>`).join("");
    $("speedSeg").querySelectorAll("button").forEach((b) => (b.onclick = () => setSpeed(+b.dataset.s)));
    $("btnTour").textContent = t("tour"); $("btnTour").setAttribute("aria-pressed", !!(app.narr && app.narr.script.id === "tour"));
    $("btnScen").textContent = t("scen") + " ▾";
    $("scenMenu").innerHTML = LAB.scripts.scenarios.map((s, i) => `<button type="button" data-i="${i}">${tx(s.title)}<small>${tx(s.desc)}</small></button>`).join("");
    $("scenMenu").querySelectorAll("button").forEach((b) => (b.onclick = () => { $("scenMenu").hidden = true; startScript(LAB.scripts.scenarios[+b.dataset.i]); }));
    $("btnPause").textContent = app.paused ? "▶" : "⏸"; $("btnPause").title = app.paused ? t("play") : t("pause");
    $("btnSound").textContent = app.sound ? "🔊" : "🔈"; $("btnSound").title = t("sound");
    $("btnFullT").textContent = app.present ? t("exitFull") : t("full");
    for (const b of [$("btnFull"), $("btnFullS")]) { b.title = (app.present ? t("exitFull") : t("full")) + " (F)"; b.setAttribute("aria-label", b.title); b.setAttribute("aria-pressed", !!app.present); }
    $("zFit").title = t("fit") + " (0)"; $("zFit").setAttribute("aria-label", t("fit"));
    $("langSeg").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.l === app.lang));
    $("lampRedT").textContent = t("red"); $("lampGreenT").textContent = t("green"); $("lampBuzzT").textContent = t("buzz");
    $("resetSub").textContent = t("resetSub");
    schCtl.innerHTML = `<button type="button" id="cVals" aria-pressed="${app.showVals}">${app.lang === "zh" ? "顯示電壓" : "Voltages"}</button><button type="button" id="cFlow" aria-pressed="${app.flow}">${app.lang === "zh" ? "電流動畫" : "Current"}</button>`;
    $("cVals").onclick = () => { app.showVals = !app.showVals; store.set("vals", app.showVals ? "1" : "0"); renderChrome(); };
    $("cFlow").onclick = () => { app.flow = !app.flow; renderChrome(); };
    pbCtl.innerHTML = `<button type="button" data-m="volt" aria-pressed="${pbv.mode === "volt"}">${app.lang === "zh" ? "依電壓上色" : "By voltage"}</button><button type="button" data-m="real" aria-pressed="${pbv.mode === "real"}">${app.lang === "zh" ? "實際線色" : "Real colours"}</button>`;
    pbCtl.querySelectorAll("button").forEach((b) => (b.onclick = () => { pbv.mode = b.dataset.m; pbv.applyMode(); renderChrome(); }));
    $("legend").innerHTML = app.view === "pb"
      ? `<span>${t("legPb")}</span><span><i class="grad"></i>${t("legPbV")}</span>`
      : `<span><i class="grad"></i>${t("legV")}</span><span><i class="dots"></i>${t("legI")}</span><span>${t("legClick")}</span>`;
    const vs = $("views"); vs.classList.toggle("split", app.view === "both");
    $("schView").hidden = app.view === "pb"; $("pbView").hidden = app.view === "sch";
  }

  function setView(v) { app.view = v; store.set("view", v); renderChrome(); requestAnimationFrame(() => reframe(0)); }
  function setSpeed(s) { app.speed = s; renderChrome(); LAB.wake(); }
  function setLang(l) { app.lang = l; store.set("lang", l); sch.build(); bindSchHold(); sch.setSelection(app.sel); sch.setHighlight(app.hl); renderChrome(); renderInfo(); if (app.narr) renderNarr(); }

  // ---------- fullscreen presentation mode ----------
  // the stage fills the screen; the bench becomes a strip on the stage and the info card a drawer
  const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement;
  function setPresent(on) {
    app.present = on; $("app").classList.toggle("present", on);
    const stage = $("stage"), side = document.querySelector(".side");
    if (on) { stage.append($("bench"), $("info"), $("infoX")); } else { side.prepend($("bench")); side.append($("info"), $("infoX")); }
    renderChrome(); updateBench(app.m || sim.measure());
    requestAnimationFrame(() => requestAnimationFrame(() => reframe(500)));
  }
  function togglePresent() {
    if (!app.present) {
      const el = document.documentElement, req = el.requestFullscreen || el.webkitRequestFullscreen;
      if (req) { try { const p = req.call(el); if (p && p.catch) p.catch(() => {}); } catch (e) {} }
      setPresent(true);
    } else {
      const ex = document.exitFullscreen || document.webkitExitFullscreen;
      if (fsEl() && ex) { try { const p = ex.call(document); if (p && p.catch) p.catch(() => {}); } catch (e) {} }
      setPresent(false);
    }
  }
  let wasFs = false;
  const onFs = () => { const fs = !!fsEl(); if (wasFs && !fs && app.present) setPresent(false); wasFs = fs; setTimeout(() => reframe(400), 120); };
  document.addEventListener("fullscreenchange", onFs); document.addEventListener("webkitfullscreenchange", onFs);
  $("btnFull").onclick = togglePresent; $("btnFullS").onclick = togglePresent;
  $("infoX").onclick = () => app.select(null);

  // ---------- inputs ----------
  app.toggleDoor = () => { sim.setDoor(!sim.door); };
  app.press = (down) => { sim.setButton(down); $("btnReset").classList.toggle("down", down); };
  $("btnDoor").onclick = app.toggleDoor;
  const rb = $("btnReset");
  rb.addEventListener("pointerdown", (e) => { rb.setPointerCapture(e.pointerId); app.press(true); });
  ["pointerup", "pointercancel", "lostpointercapture"].forEach((ev) => rb.addEventListener(ev, () => app.press(false)));
  rb.addEventListener("keydown", (e) => { if ((e.key === " " || e.key === "Enter") && !e.repeat) { e.preventDefault(); e.stopPropagation(); app.press(true); } });
  rb.addEventListener("keyup", (e) => { if (e.key === " " || e.key === "Enter") { e.stopPropagation(); app.press(false); } });
  $("btnPower").onclick = () => sim.setPower(!sim.on);
  function togglePause() { app.paused = !app.paused; app.autoPaused = false; renderChrome(); if (app.narr) renderNarr(); LAB.wake(); }
  $("btnPause").onclick = togglePause;
  $("btnSound").onclick = () => { app.sound = !app.sound; audio.enable(app.sound); renderChrome(); };
  $("btnTour").onclick = () => (app.narr && app.narr.script.id === "tour" ? endScript() : startScript(LAB.scripts.tour));
  $("btnScen").onclick = (e) => { e.stopPropagation(); $("scenMenu").hidden = !$("scenMenu").hidden; };
  const within = (e, sel) => e.target instanceof Element && !!e.target.closest(sel);
  document.addEventListener("click", (e) => { if (!within(e, ".menuwrap")) $("scenMenu").hidden = true; });
  $("langSeg").querySelectorAll("button").forEach((b) => (b.onclick = () => setLang(b.dataset.l)));
  $("btnTheme").onclick = () => {
    const dark = matchMedia("(prefers-color-scheme: dark)").matches;
    const cur = document.documentElement.dataset.theme || (dark ? "dark" : "light");
    const nt = cur === "dark" ? "light" : "dark"; document.documentElement.dataset.theme = nt; store.set("theme", nt);
    sch.colors(); pbv.last = {}; pbv.jw.forEach((j) => (j._q = null)); pbv.br.forEach((b) => (b._q = null)); pbv.applyMode();
  };
  $("zIn").onclick = () => activePZ().forEach((p) => p.zoomBy(0.8));
  $("zOut").onclick = () => activePZ().forEach((p) => p.zoomBy(1.25));
  $("zFit").onclick = () => { updateInsets(); activePZ().forEach((p) => p.fit()); };
  const activePZ = () => (app.view === "sch" ? [sch.pz] : app.view === "pb" ? [pbv.pz] : [sch.pz, pbv.pz]);
  function bindSchHold() {   // press-and-hold the RESET symbol itself
    const g = sch.partG.SW1; if (!g) return;
    g.addEventListener("pointerdown", (e) => { e.stopPropagation(); g.setPointerCapture(e.pointerId); app.press(true); app.select({ kind: "part", id: "SW1" }); });
    ["pointerup", "pointercancel", "lostpointercapture"].forEach((ev) => g.addEventListener(ev, (e) => { e.stopPropagation(); app.press(false); }));
  }
  bindSchHold();
  { const g = pbv.parts.SW1; if (g) { g.addEventListener("pointerdown", (e) => { e.stopPropagation(); g.setPointerCapture(e.pointerId); app.press(true); app.select({ kind: "part", id: "SW1" }); });
    ["pointerup", "pointercancel", "lostpointercapture"].forEach((ev) => g.addEventListener(ev, (e) => { e.stopPropagation(); app.press(false); })); } }

  document.addEventListener("keydown", (e) => {
    if (e.metaKey || e.ctrlKey || e.altKey || within(e, "input,textarea")) return;
    const k = e.key;
    if (k === "r" || k === "R") { if (!e.repeat) app.press(true); e.preventDefault(); return; }
    if (e.repeat) return;
    if (app.narr && (k === " " || k === "ArrowRight" || k === "PageDown")) { e.preventDefault(); next(); return; }
    if (app.narr && (k === "ArrowLeft" || k === "PageUp")) { e.preventDefault(); prev(); return; }
    if (k === " " && !within(e, "button")) { e.preventDefault(); togglePause(); }
    else if (k === "d" || k === "D") app.toggleDoor();
    else if (k === "p" || k === "P") togglePause();
    else if (k >= "1" && k <= "4") setSpeed(SPEEDS[+k - 1]);
    else if (k === "f" || k === "F") togglePresent();
    else if (k === "0") { updateInsets(); activePZ().forEach((p) => p.fit()); }
    else if (k === "+" || k === "=") activePZ().forEach((p) => p.zoomBy(0.8));
    else if (k === "-") activePZ().forEach((p) => p.zoomBy(1.25));
    else if (k === "t" || k === "T") $("btnTour").click();
    else if (k === "v" || k === "V") setView({ sch: "pb", pb: "both", both: "sch" }[app.view]);
    else if (k === "Escape") { if (app.narr) endScript(); else app.select(null); }
  });
  document.addEventListener("keyup", (e) => { if (e.key === "r" || e.key === "R") app.press(false); });
  window.addEventListener("blur", () => app.press(false));

  // ---------- selection + info card ----------
  app.select = (sel) => {
    app.sel = sel; sch.setSelection(sel); pbv.setSelection(sel); renderInfo();
    $("app").classList.toggle("has-sel", !!sel); if (app.present) updateInsets();
  };

  function blockOfPart(id) { const k = contentKey(id); const c = C.parts[k]; return c && c.block; }
  function renderInfo() {
    const box = $("info"), sel = app.sel;
    if (!sel) { box.innerHTML = `<div class="k">${t("introK")}</div><h2>${t("introH")}</h2><div class="intro">${t("intro")}</div>`; return; }
    if (sel.kind === "part") {
      const multi = { U1: ["U1A", "U1B"], U3: ["U3A", "U3B", "U3C", "U3D", "U3P"] }[sel.id];
      if (multi) {
        box.innerHTML = `<div class="k">${t("part")}</div><h2>${sel.id} ${sel.id === "U1" ? "CD4013" : "CD4093"}</h2><p>${t("boardU")}</p>
          <div class="chips">${multi.map((u) => `<button class="lk" data-part="${u}">${tx(C.parts[contentKey(u)] && C.parts[contentKey(u)][app.lang].name) || u}</button>`).join("")}</div>
          <div class="row"><button type="button" data-find="sch">${t("showSch")}</button></div>`;
        bindInfo(); return;
      }
      const c = C.parts[contentKey(sel.id)], x = c ? c[app.lang] : null, b = c && C.blocks[c.block];
      box.innerHTML = `<div class="k">${t("part")}${b ? ` <span class="chip">${esc(b[app.lang].title)}</span>` : ""}</div>
        <h2>${x ? x.name : sel.id}</h2>
        ${x ? `<h3>${t("role")}</h3><p>${x.role}</p>${LAB.why && LAB.why.parts[contentKey(sel.id)] ? `<h3>${t("why")}</h3><p>${LAB.why.parts[contentKey(sel.id)][app.lang]}</p>` : ""}<h3>${t("how")}</h3><p>${x.how}</p>${x.note ? `<p class="note">${x.note}</p>` : ""}` : `<p>${t("noContent")}</p>`}
        <h3>${t("live")}</h3><div class="live" id="liveBox"></div><table id="pinTbl"></table>
        <div class="row"><button type="button" data-find="pb">${t("showBoard")}</button><button type="button" data-find="sch">${t("showSch")}</button></div>`;
    } else {
      const c = C.nets[sel.net], x = c ? c[app.lang] : null;
      const pins = (netPins[sel.net] || []).slice().sort();
      box.innerHTML = `<div class="k">${t("net")}${c && C.blocks[c.block] ? ` <span class="chip">${esc(C.blocks[c.block][app.lang].title)}</span>` : ""}</div>
        <h2>${x ? x.name : sel.net}</h2>
        ${x ? `<h3>${t("role")}</h3><p>${x.role}</p>${x.high ? `<h3>${t("meaning")}</h3><p><span class="hi">${t("hi")}</span>　${x.high}</p><p><span class="lo">${t("lo")}</span>　${x.low}</p>` : ""}<h3>${t("how")}</h3><p>${x.how}</p>` : ""}
        <h3>${t("live")}</h3><div class="live" id="liveBox"></div>
        <h3>${t("conn")}</h3><div class="chips">${[...new Set(pins.map((k) => pinOwner[k]))].map((id) => `<button class="lk" data-part="${id}">${id === "U3P" ? "U3" : id}</button>`).join("")}</div>
        <div class="row"><button type="button" id="toScope">${scope.has(sel.net) ? t("inScope") : t("toScope")}</button><button type="button" data-find="pb">${t("showBoard")}</button></div>`;
      const ts = $("toScope"); if (ts) ts.onclick = () => { scope.toggleNet(sel.net); ts.textContent = scope.has(sel.net) ? t("inScope") : t("toScope"); };
    }
    bindInfo(); updateLive();
  }
  function bindInfo() {
    $("info").querySelectorAll("[data-part]").forEach((b) => (b.onclick = () => app.select({ kind: "part", id: b.dataset.part })));
    $("info").querySelectorAll("[data-net]").forEach((b) => (b.onclick = () => app.select({ kind: "net", net: b.dataset.net })));
    $("info").querySelectorAll("[data-find]").forEach((b) => (b.onclick = () => find(b.dataset.find)));
  }
  function find(where) {
    const sel = app.sel; if (!sel) return;
    if (where === "pb" && app.view === "sch") setView("both");
    if (where === "sch" && app.view === "pb") setView("both");
    requestAnimationFrame(() => {
      if (sel.kind === "part") {
        if (where === "pb") { const r = pbv.boxOf(sel.id); r && pbv.pz.flyTo(r, 600, 0.6); }
        else { const r = sch.boxOf(LAB.partIds(sel.id)); r && sch.pz.flyTo(r, 600, 0.9); }
      } else if (where === "pb") {
        const els = [...pbv.jw, ...pbv.br].filter((e) => e.dataset.net === sel.net); if (!els.length) return;
        let b = null; for (const e of els) { const r = e.getBBox(); b = b ? [Math.min(b[0], r.x), Math.min(b[1], r.y), Math.max(b[2], r.x + r.width), Math.max(b[3], r.y + r.height)] : [r.x, r.y, r.x + r.width, r.y + r.height]; }
        pbv.pz.flyTo([b[0], b[1], Math.max(40, b[2] - b[0]), Math.max(40, b[3] - b[1])], 600, 0.3);
      }
    });
  }

  // a connector carries the current of the off-board part plugged into it (battery, reed, buzzer);
  // the simulation books that current on the off-board part's pins, so look it up there
  const EXT = { J1: "BT", J2: "SW2", J3: "BZ1" };
  function pinI(m, ref, num) {
    const ext = EXT[ref];
    if (ext) { const n = pinNet[ref + "." + num]; const q = Object.keys(L.partPins[ext] || {}).find((k) => pinNet[ext + "." + k] === n); if (q) return m.I[ext + "." + q] || 0; }
    return m.I[ref + "." + num] || 0;
  }
  function statusLine(id, m) {
    const V = m.V, I = m.I, p = L.parts.find((q) => q.id === id), st = m.state;
    if (!p) return "";
    const pv = (num) => V[pinNet[p.ref + "." + num]] ?? 0, pi = (num) => I[p.ref + "." + num] || 0;
    switch (p.type) {
      case "R": case "RV": { const a = p.type === "RV" ? "1" : "1", b = p.type === "RV" ? "2" : "2"; const dv = pv(a) - pv(b), i = pi(a);
        return `<div class="st">${t("current")} ${LAB.fmtI(Math.abs(i))}</div>${t("across")} ${LAB.fmtV(Math.abs(dv))} · ${t("power_")} ${(Math.abs(dv * i) * 1e3).toFixed(3)} mW`; }
      case "C": case "CP": { const v = pv("1") - pv("2"), i = pi("1"); const s = Math.abs(i) < 5e-8 ? t("steady") : i > 0 ? t("charging") : t("discharging");
        return `<div class="st">${LAB.fmtV(v)} · ${s}</div>${t("current")} ${LAB.fmtI(Math.abs(i))} · ${t("level")} ${Math.round((v / Math.max(m.vdd, 0.1)) * 100)}%`; }
      case "D": case "LED": { const i = pi("2"); const on = i > 1e-6;
        return `<div class="st">${p.type === "LED" ? (on ? t("lit") : t("dark")) : on ? t("fwd") : t("rev")}</div>${t("current")} ${LAB.fmtI(i)} · V<sub>AK</sub> ${LAB.fmtV(pv("2") - pv("1"))}`; }
      case "NPN": { const ib = pi("2"), ic = pi("3"); const on = ib > 1e-6, zh = app.lang === "zh";
        const vce = pv("3") - pv("1"), vbe = pv("2") - pv("1"), ibb = ib * sim.P.BETA;
        const rough = (a) => (a >= 1 ? a.toFixed(1) + " A" : a >= 1e-3 ? Math.round(a * 1e3) + " mA" : Math.round(a * 1e6) + " µA");   // an estimate: 2 digits
        const fx = { Q1: [["紅燈 D5 亮", "紅燈 D5 熄"], ["red D5 on", "red D5 off"]], Q2: [["綠燈 D6 亮", "綠燈 D6 熄"], ["green D6 on", "green D6 off"]],
          Q3: [["蜂鳴器響", "蜂鳴器停"], ["buzzer sounds", "buzzer silent"]], Q4: [["U2 被重置，不嗶", "U2 放開，開始振盪"], ["U2 held in reset, no beeps", "U2 released, oscillating"]] }[p.ref];
        const eff = fx ? " → " + fx[zh ? 0 : 1][on ? 0 : 1] : "";
        const why = !on
          ? (zh ? `像斷開的開關${eff}。V<sub>BE</sub> ${LAB.fmtV(vbe)} 不到約 0.6 V，基極沒有電流，集極也就沒有電流。`
                : `An open switch${eff}. V<sub>BE</sub> ${LAB.fmtV(vbe)} is below about 0.6 V: no base current, so no collector current.`)
          : ibb > ic * 1.05
          ? (zh ? `像閉合的開關${eff}。I<sub>B</sub> × β ≈ ${rough(ibb)}，遠大於實際流過的 I<sub>C</sub> ${LAB.fmtI(ic)}，所以 C–E 完全導通，只剩 ${LAB.fmtV(vce)}。`
                : `A closed switch${eff}. I<sub>B</sub> × β ≈ ${rough(ibb)}, far more than the ${LAB.fmtI(ic)} actually flowing, so C–E is fully on with only ${LAB.fmtV(vce)} left.`)
          : (zh ? `放大區${eff}：I<sub>C</sub> ≈ β × I<sub>B</sub>，C–E 沒有完全導通。` : `Active region${eff}: I<sub>C</sub> ≈ β × I<sub>B</sub>, C–E not fully on.`);
        return `<div class="st">${on ? t("sat") : t("cut")}</div>I<sub>B</sub> ${LAB.fmtI(ib)} · I<sub>C</sub> ${LAB.fmtI(ic)} · V<sub>CE</sub> ${LAB.fmtV(vce)}<div class="x">${why}</div>`; }
      case "SW": return `<div class="st">${st.btn ? t("closed") : t("open")}</div>${t("current")} ${LAB.fmtI(Math.abs(pi("2")))}`;
      case "REED": return `<div class="st">${st.door ? t("open") : t("closed")}</div>${t("current")} ${LAB.fmtI(Math.abs(pi("1")))}`;
      case "BAT": return `<div class="st">${LAB.fmtV(V.VIN)}</div>${t("current")} ${LAB.fmtI(m.Itot)}`;
      case "BZ": { const P = sim.P, tH = 0.693 * (P.R9 + P.R10) * P.C4, tL = 0.693 * P.R10 * P.C4, f = 1 / (tH + tL), zh = app.lang === "zh";
        const x = zh ? `嗶聲節奏 <b>${f.toFixed(1)} Hz</b>（響 ${tH.toFixed(2)} s、停 ${tL.toFixed(2)} s），由 U2 和 R9、R10、C4 決定；警報後第一聲較長。聲音的音調約 2.8 kHz（OBO-35C1），是有源蜂鳴器自己發出的。`
                     : `Beep rate <b>${f.toFixed(1)} Hz</b> (on ${tH.toFixed(2)} s, off ${tL.toFixed(2)} s), set by U2 with R9, R10 and C4; the first beep after an alarm is longer. The pitch, about 2.8 kHz (OBO-35C1), comes from the active buzzer itself.`;
        return `<div class="st">${st.buzz ? "♪ ON" : "OFF"}</div>${t("current")} ${LAB.fmtI(pi("1"))}<div class="x">${x}</div>`; }
      case "NAND": { const y = p.map.y, a = p.map.a, b = p.map.b; const hl = (v) => (v > m.vdd / 2 ? `<span class="hi">${t("hi")}</span>` : `<span class="lo">${t("lo")}</span>`);
        return `<div class="st">OUT ${hl(pv(y))} ${LAB.fmtV(pv(y))}</div>IN ${a}: ${LAB.fmtV(pv(a))} · IN ${b}: ${LAB.fmtV(pv(b))}`; }
      case "IC": {
        if (p.ref === "U4" || p.ref === "U2") { const out = pv("3"); return `<div class="st">OUT ${out > 1 ? `<span class="hi">${t("hi")}</span>` : `<span class="lo">${t("lo")}</span>`} · DIS ${(p.ref === "U4" ? st.u4 : st.u2) ? "off" : "on"}</div>THR ${LAB.fmtV(pv("6"))} / ⅔V ${LAB.fmtV((2 / 3) * m.vdd)} · TRIG ${LAB.fmtV(pv("2"))} / ⅓V ${LAB.fmtV(m.vdd / 3)}${p.ref === "U2" ? ` · RESET ${LAB.fmtV(pv("4"))}` : ""}`; }
        if (id === "U1A") return `<div class="st">Q ${st.Q ? `<span class="hi">${t("hi")}</span>` : `<span class="lo">${t("lo")}</span>`} · Q̅ ${st.Qb ? `<span class="hi">${t("hi")}</span>` : `<span class="lo">${t("lo")}</span>`}</div>S ${LAB.fmtV(pv("6"))} · R ${LAB.fmtV(pv("4"))}`;
        return `<div class="st">VDD ${LAB.fmtV(m.vdd)}</div>${t("current")} ${LAB.fmtI(pi("14"))}`;
      }
      case "J": return `<div class="st">${LAB.fmtV(pv("1"))} / ${LAB.fmtV(pv("2"))}</div>${t("current")} ${LAB.fmtI(Math.abs(pinI(m, p.ref, "1")))}`;
    }
    return "";
  }
  function updateLive() {
    const lb = $("liveBox"); if (!lb || !app.sel) return;
    const m = app.m || sim.measure();
    if (app.sel.kind === "part") {
      const h = statusLine(app.sel.id, m) || "—"; if (lb._h !== h) { lb._h = h; lb.innerHTML = h; }   // rewrite only when a value changed
      const tb = $("pinTbl"); if (!tb) return;
      const ids = LAB.partIds(app.sel.id); let rows = "";
      for (const id of ids) { const p = L.parts.find((q) => q.id === id); if (!p) continue;
        for (const num of Object.keys(L.partPins[id])) { const k = p.ref + "." + num, n = pinNet[k];
          const name = p.type === "IC" ? (p.pins.find((x) => x[0] === num) || [])[1] : p.type === "NPN" ? { 1: "E", 2: "B", 3: "C" }[num] : p.type === "D" || p.type === "LED" ? { 1: "K", 2: "A" }[num] : "";
          rows += `<tr><td>${esc(num)}${name ? " " + esc(name) : ""}</td><td>${n ? `<button class="lk" data-net="${n}">${n}</button>` : "NC"}</td><td class="v">${n ? (m.floating.has(n) ? "~" : "") + LAB.fmtV(m.V[n] ?? 0) : ""}</td><td class="v">${LAB.fmtI(pinI(m, p.ref, num))}</td></tr>`; } }
      const th = `<tr><td style="color:var(--mute)">${t("pins")}</td><td></td><td class="v" style="color:var(--mute)">V</td><td class="v" style="color:var(--mute)">I→</td></tr>` + rows;
      if (tb._h === th) return; tb._h = th; tb.innerHTML = th;
      tb.querySelectorAll("[data-net]").forEach((b) => (b.onclick = () => app.select({ kind: "net", net: b.dataset.net })));
    } else {
      const v = m.V[app.sel.net] ?? 0, fl = m.floating.has(app.sel.net);
      const h = `<div class="st">${fl ? t("floating") : LAB.fmtV(v)}</div>${(netPins[app.sel.net] || []).length} ${app.lang === "zh" ? "個接腳" : "pins"}`;
      if (lb._h !== h) { lb._h = h; lb.innerHTML = h; }
    }
  }

  // ---------- narration (tour / scenarios) ----------
  function startScript(script) { app.narr = { script, i: 0, done: -1 }; $("narr").hidden = false; enterStep(0); renderChrome(); }
  function endScript() { if (app.autoPaused) { app.autoPaused = false; app.paused = false; } app.narr = null; $("narr").hidden = true; app.hl = null; sch.setHighlight(null); pbv.setHighlight(null); sch.showBlock(null); updateInsets(); sch.pz.fit(); pbv.pz.fit(); renderChrome(); }
  function next() { if (!app.narr) return; if (app.narr.i >= app.narr.script.steps.length - 1) { endScript(); return; } enterStep(app.narr.i + 1); }
  function prev() { if (!app.narr || app.narr.i === 0) return; enterStep(app.narr.i - 1, true); }
  function enterStep(i, noAct) {
    const n = app.narr, st = n.script.steps[i]; n.i = i;
    if (app.autoPaused) { app.autoPaused = false; app.paused = false; renderChrome(); }
    if (st.act && !noAct && i > n.done) { st.act(sim); scope.clear(); }
    n.tMark = sim.t; n.untilHit = false;
    n.done = Math.max(n.done, i);
    if (st.speed) setSpeed(st.speed);
    // highlight
    renderNarr();
    let parts = null, nets = null;
    const said = st.why ? { parts: st.why.map(schId), nets: [] } : st.tourBlock ? mentions(C.blocks[st.block][app.lang].tour[st.sub] || "") : null;
    if (st.why) {
      parts = said.parts; nets = new Set();
      for (const id of parts) for (const k of LAB.partIds(id)) { const pp = L.parts.find((q) => q.id === k); if (pp) for (const num in L.partPins[k]) { const nn = pinNet[pp.ref + "." + num]; if (nn && nn !== "GND" && nn !== "+9V") nets.add(nn); } }
    } else if (said && (said.parts.length || said.nets.length)) {
      parts = said.parts.length ? said.parts : C.blocks[st.block].parts.map(schId);
      nets = new Set(said.nets);
      if (said.parts.length) for (const n in netPins) { const owners = new Set(netPins[n].map((k) => pinOwner[k]).filter((id) => said.parts.includes(id))); if (owners.size >= 2 && n !== "GND" && n !== "+9V") nets.add(n); }
    } else if (st.hl) parts = st.hl.map(schId);
    else if (st.block && C.blocks[st.block]) parts = C.blocks[st.block].parts.map(schId);
    if (parts && nets) app.hl = { parts: new Set(parts), nets };
    else if (parts) {
      nets = new Set(st.nets || []);
      if (!st.nets) for (const id of parts) for (const k of LAB.partIds(id)) { const pp = L.parts.find((q) => q.id === k); if (pp) for (const num in L.partPins[k]) { const nn = pinNet[pp.ref + "." + num]; if (nn && nn !== "GND" && nn !== "+9V") nets.add(nn); } }
      app.hl = { parts: new Set(parts), nets };
    } else app.hl = null;
    sch.setHighlight(app.hl); pbv.setHighlight(app.hl);
    n.parts = parts;
    frameCamera(st, parts, 700);
  }
  function reframe(ms) { updateInsets(); if (app.narr) frameCamera(app.narr.script.steps[app.narr.i], app.narr.parts, ms); else { sch.pz.fit(ms); pbv.pz.fit(ms); } }
  function updateInsets() {
    const narrOn = !$("narr").hidden, nh = narrOn ? $("narr").offsetHeight + 24 : 0;
    const bh = app.present ? $("bench").offsetHeight + 20 : 0, iw = app.present && app.sel ? $("info").offsetWidth + 20 : 0;
    $("stage").style.setProperty("--narrH", nh + "px"); $("stage").style.setProperty("--benchH", (bh || 64) + "px");
    for (const pz of [sch.pz, pbv.pz]) { pz.inset = nh; pz.insetT = bh; pz.insetR = 0; }
    // the drawer sits over the right-hand view only
    (app.view === "sch" ? sch.pz : pbv.pz).insetR = iw;
  }
  function frameCamera(st, parts, ms) {   // fly both views to what the step is about, clear of every overlay
    updateInsets();
    const rects = st.block ? L.blocks[st.block] : st.focus ? sch.boxOf(st.focus) : null;
    const title = st.block && C.blocks[st.block] ? C.blocks[st.block][app.lang].title : "";
    sch.showBlock(rects && (st.block ? rects : rects.map((v, k) => (k < 2 ? v - 16 : v + 32))), title);
    if (st.why) {   // zoom to the parts being explained, but not closer than a readable neighbourhood
      const r = sch.boxOf(st.why.map(schId).flatMap((id) => LAB.partIds(id)));
      if (r) { const w = Math.max(r[2], 460), h = Math.max(r[3], 230); sch.pz.flyTo([r[0] + r[2] / 2 - w / 2, r[1] + r[3] / 2 - h / 2, w, h], ms, 0.12); }
    } else if (rects) { let b = null; for (let k = 0; k < rects.length; k += 4) { const r = rects.slice(k, k + 4); b = b ? [Math.min(b[0], r[0]), Math.min(b[1], r[1]), Math.max(b[2], r[0] + r[2]), Math.max(b[3], r[1] + r[3])] : [r[0], r[1], r[0] + r[2], r[1] + r[3]]; }
      sch.pz.flyTo([b[0], b[1] - 30, b[2] - b[0], b[3] - b[1] + 150], ms, 0.08); }
    else sch.pz.fit(ms);
    if (parts && app.view !== "sch") { let b = null; for (const id of parts) { const r = pbv.boxOf(id); if (!r) continue; b = b ? [Math.min(b[0], r[0]), Math.min(b[1], r[1]), Math.max(b[2], r[0] + r[2]), Math.max(b[3], r[1] + r[3])] : [r[0], r[1], r[0] + r[2], r[1] + r[3]]; }
      if (b) pbv.pz.flyTo([b[0], b[1], b[2] - b[0], b[3] - b[1]], ms, 0.15); } else if (app.view !== "sch") pbv.pz.fit(ms);
  }
  const allParts = new Set(L.parts.map((p) => p.id)), allNets = new Set(Object.values(pinNet));
  function mentions(text) {   // part refs and net names a narration sentence talks about
    const plain = text.replace(/<[^>]+>/g, " "), parts = new Set(), nets = new Set();
    for (const m of plain.matchAll(/(?<![A-Za-z0-9_])(U[1-4][A-D]?|R\d{1,2}|RV1|C\d{1,2}|D\d|Q\d|SW\d|J\d|BZ1|BT)(?![A-Za-z0-9_])/g)) {
      const id = m[1]; if (allParts.has(id)) parts.add(id); else if (id === "U1") parts.add("U1A"); else if (id === "U3") ["U3A", "U3B", "U3C", "U3D"].forEach((u) => parts.add(u));
      else if (id === "BT") parts.add("BT"); }
    for (const m of plain.matchAll(/(?<![A-Za-z0-9_])([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+|SENSE|NORMAL|TIMING|VIN)(?![A-Za-z0-9_])/g)) if (allNets.has(m[1])) nets.add(m[1]);
    return { parts: [...parts], nets: [...nets] };
  }
  function partLabel(k) {   // "R1 100k", "U4 NE555", "SW2 Y213"
    if (k === "U3PWR") return "U3 CD4093";
    const p = L.parts.find((q) => q.id === schId(k)); if (!p) return k;
    const v = p.val && typeof p.val === "object" ? p.val[app.lang] : p.val;
    return p.ref + (k === "SW2" ? " Y213" : v ? " " + v : "");
  }
  function renderNarr() {
    const n = app.narr; if (!n) return; const st = n.script.steps[n.i];
    $("narrK").textContent = (n.script.id === "tour" ? t("tourK") : t("scenK")) + " · " + tx(n.script.title);
    $("narrN").textContent = `${n.i + 1} / ${n.script.steps.length}`;
    let html = "";
    if (st.tourBlock && C.blocks[st.block]) { const b = C.blocks[st.block][app.lang];
      const dots = Array.from({ length: st.subN || b.tour.length }, (_, j) => `<i class="${j === st.sub ? "on" : j < st.sub ? "done" : ""}"></i>`).join("");
      const body = st.why
        ? `<p class="narr-q">${t("whyK")}</p><ul class="narr-why">${st.why.map((k) => `<li><b>${esc(partLabel(k))}</b>${(LAB.why.parts[k] || {})[app.lang] || ""}</li>`).join("")}</ul>`
        : `<p>${b.tour[st.sub] || ""}</p>`;
      html = `<p class="narr-blk"><b>${esc(b.title)}</b><span class="dots">${dots}</span></p>${body}`; }
    else html = `<p>${tx(st.say)}</p>`;
    $("narrT").innerHTML = html;
    $("narrPrev").textContent = t("prev"); $("narrPrev").disabled = n.i === 0;
    $("narrNext").textContent = n.i === n.script.steps.length - 1 ? t("done") : t("next");
    $("narrHint").textContent = app.autoPaused ? t("autoPaused") : t("hint");
  }
  $("narrNext").onclick = next; $("narrPrev").onclick = prev; $("narrX").onclick = endScript;

  // ---------- bench panel ----------
  function updateBench(m) {
    const st = m.state;
    $("lampRed").classList.toggle("on", st.red); $("lampGreen").classList.toggle("on", st.green); $("lampBuzz").classList.toggle("on", st.buzz);
    const txt = (id, s) => { const e = $(id); if (e.textContent !== s) e.textContent = s; }, aria = (id, v) => { const e = $(id); if (e.getAttribute("aria-pressed") !== String(v)) e.setAttribute("aria-pressed", v); };
    txt("btnDoor", app.present ? (st.door ? t("doorOpenS") : t("doorClosedS")) : st.door ? t("doorOpen") : t("doorClosed")); aria("btnDoor", st.door);
    txt("resetSub", st.btn ? t("resetHeld") : t("resetSub"));
    txt("btnPower", st.on ? t("powerOn") : t("powerOff")); aria("btnPower", !st.on);
    const P = LAB.Sim.P; let grace = t("graceNone");
    if (m.alive && st.u4 && !st.btn) { const vdd = m.vdd, vg = m.V.GRACE_RC; if (vg < (2 / 3) * vdd) grace = ((P.R18 + P.RV1) * P.C10 * Math.log((vdd - vg) / (vdd / 3))).toFixed(1) + " s"; }
    const state = !m.alive ? t("stOff") : st.btn ? t("stHeld") : st.Q && st.Qb ? t("stBoth") : st.Q ? t("stAlarm") : st.u4 ? t("stGrace") : t("stArmed");
    const html = `<div><span>${t("state")}</span><b>${state}</b></div><div class="grace"><span>${t("grace")}</span><b>${grace}</b></div><div><span>${t("tsim")}</span><b>${sim.t.toFixed(sim.t < 10 ? 3 : 1)} s</b></div>` +
      `<div><span>${t("vdd")}</span><b>${m.vdd.toFixed(2)} V</b></div><div><span>${t("itot")}</span><b>${(m.Itot * 1e3).toFixed(1)} mA</b></div><div><span>${app.lang === "zh" ? "速度" : "Speed"}</span><b>${app.paused ? "❚❚" : app.speed === 1 ? "1×" : "1/" + Math.round(1 / app.speed)}</b></div>`;
    if (html !== lastReadouts) { lastReadouts = html; $("readouts").innerHTML = html; }   // rebuild only when a number changed
  }
  let lastReadouts = "";

  // ---------- main loop ----------
  // Power use: draw at most ~30 frames/s; when nothing on screen can change, slow to 4 ticks/s (only the
  // clock moves) or stop entirely (paused). Any input wakes it again (LAB.wake).
  let last = performance.now(), sinceSample = 0, lastInfo = 0, lastLbl = 0, lastBench = 0, lastDraw = -1e9;
  let mode = "run", rafId = 0, timer = 0;
  const FRAME_MS = 1000 / 30 - 4, SLOW_MS = 250;
  function schedule() {
    if (rafId || timer || document.hidden || mode === "sleep") return;
    if (mode === "slow") timer = setTimeout(() => { timer = 0; rafId = requestAnimationFrame(frame); }, SLOW_MS);
    else rafId = requestAnimationFrame(frame);
  }
  LAB.wake = () => {
    if (mode === "sleep") last = performance.now();          // nothing ran while asleep (paused): no time to catch up
    if (mode !== "run") lastDraw = -1e9;
    mode = "run"; if (timer) { clearTimeout(timer); timer = 0; } schedule();
  };
  LAB.loopState = () => ({ mode, quiet: sim.quiet, flows: sch.nFlow, scopeFlat: scope.drewFlat, scopeDirty: scope.dirty, anim: !!(sch.pz.anim || pbv.pz.anim) });
  for (const ev of ["pointerdown", "pointerup", "keydown", "wheel", "click", "input", "change", "resize", "fullscreenchange"])
    window.addEventListener(ev, LAB.wake, { capture: true, passive: true });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { last = performance.now(); LAB.wake(); } });

  function frame(now) {
    rafId = 0;
    if (document.hidden) return;
    if (now - lastDraw < FRAME_MS) { schedule(); return; }      // 60/120 Hz screens: draw every 2nd/4th refresh
    lastDraw = now;
    const dtReal = Math.min(mode === "slow" ? 0.3 : 0.05, (now - last) / 1000); last = now;
    const win = Math.max(0.008, 8 * app.speed), sampleDt = Math.max(LAB.Sim.P.H, win / 700);
    let rem = app.paused ? 0 : dtReal * app.speed;
    while (rem > 1e-12) { const step = Math.min(rem, sampleDt - sinceSample); sim.advance(step); sinceSample += step; rem -= step;
      if (sinceSample >= sampleDt - 1e-12) { scope.push(sim.t, sim.measure()); sinceSample = 0; } }
    const nr = app.narr, ns = nr && nr.script.steps[nr.i];
    if (ns && ns.until && !nr.untilHit) {
      for (let k = sim.events.length - 1; k >= 0 && sim.events[k].t >= nr.tMark; k--) if (sim.events[k].name === ns.until) {
        nr.untilHit = true; app.paused = true; app.autoPaused = true; renderChrome(); renderNarr(); break; }
    }
    const m = (app.m = sim.measure());
    sch.update(m, app.paused ? 0 : dtReal, app.flow && app.view !== "pb");   // no dots to animate when the schematic is hidden
    pbv.update(m, sch);
    audio.set(m.state.buzz && !app.paused);                                   // paused = time frozen: no endless tone
    sch.pz.tick(now); pbv.pz.tick(now);
    scope.draw(sim.t, win, app.lang);
    // what is still moving?
    const flying = sch.pz.anim || pbv.pz.anim || scope.dirty;
    if (app.paused) mode = flying ? "run" : "sleep";
    else mode = flying || !sim.quiet || m.state.buzz || sch.nFlow > 0 || !scope.drewFlat ? "run" : "slow";
    const full = mode !== "run";                     // last frame before slowing down / sleeping: bring every readout up to date
    if (full || now - lastBench > 90) { lastBench = now; updateBench(m); }
    if (full || now - lastInfo > 150) { lastInfo = now; updateLive(); }
    if (full || now - lastLbl > 200) { lastLbl = now; sch.updateLabels(m, app.showVals); }
    schedule();
  }

  renderChrome(); renderInfo();
  requestAnimationFrame(() => { sch.pz.fit(0); pbv.pz.fit(0); });
  if (qs.get("present")) setPresent(true);
  if (qs.get("tour")) startScript(LAB.scripts.tour);
  const sc = qs.get("scen"); if (sc) { const s = LAB.scripts.scenarios.find((x) => x.id === sc); s && startScript(s); }
  schedule();
  app.api = { setView, setSpeed, setLang, startScript, endScript, next, prev, renderInfo };
})();
