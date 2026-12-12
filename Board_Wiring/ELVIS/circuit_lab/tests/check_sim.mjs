// Behaviour checks for js/sim.js against the recorded ngspice results (Verification_Report.md)
// and Kirchhoff's current law on every net of the drawn schematic. Run: node tests/check_sim.mjs
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { loadLab } from "./check_netlist.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const LAB = loadLab(["js/layout.js", "js/sim.js"]);
const csv = readFileSync(join(here, "../../../../verification/pin_netlist.csv"), "utf8");
const pinNet = {};
for (const line of csv.trim().split(/\r?\n/).slice(1)) { const [r, p, n] = line.replace(/^﻿/, "").split(","); if (!r.startsWith("#")) pinNet[r + "." + p] = n; }
pinNet["BT.+"] = "VIN"; pinNet["BT.-"] = "GND";

let fails = 0;
const ok = (cond, msg) => { console.log((cond ? "pass  " : "FAIL  ") + msg); if (!cond) fails++; };
const run = (s, sec, every, fn) => { const n = Math.round(sec / every); for (let i = 0; i < n; i++) { s.advance(every); fn && fn(s); } };
const ms = (x) => (x * 1e3).toFixed(2) + " ms";

function kcl(s, label) {
  const m = s.measure();
  const sum = {}, mag = {};
  for (const k in pinNet) {
    if (pinNet[k] === "NO_CONNECT") continue;
    if (!(k in m.I)) { ok(false, `${label}: no current for pin ${k}`); continue; }
    sum[pinNet[k]] = (sum[pinNet[k]] || 0) + m.I[k]; mag[pinNet[k]] = Math.max(mag[pinNet[k]] || 0, Math.abs(m.I[k]));
  }
  let worst = 0, wn = "";
  for (const n in sum) { const r = Math.abs(sum[n]); if (r > worst) { worst = r; wn = n; } }
  ok(worst < 1e-9, `${label}: Kirchhoff per net, worst residual ${worst.toExponential(1)} A on ${wn}`);
  const vn = Object.keys(m.V).length; ok(vn >= 35, `${label}: ${vn} net voltages reported`);
  return m;
}

// 1. armed, door closed
let s = new LAB.Sim();
let m = kcl(s, "armed");
ok(m.state.green && !m.state.red && !m.state.buzz, `armed: green on, red off, buzzer off (VDD ${m.vdd.toFixed(2)} V)`);
ok(m.Itot > 0.012 && m.Itot < 0.024, `armed supply current ${(m.Itot * 1e3).toFixed(1)} mA (guide: 14–24 mA)`);
ok(m.V.SENSE < 0.15, `closed-door SENSE ${m.V.SENSE.toFixed(3)} V (doc ≈ 0.086 V)`);

// 2. ordinary opening -> alarm latency
s.setDoor(true); const t0 = s.t; let tAlarm = null;
run(s, 0.2, 1e-4, (x) => { if (tAlarm == null && x.Q) tAlarm = x.t - t0; });
ok(tAlarm != null && tAlarm > 0.005 && tAlarm < 0.05, `door open -> alarm latched after ${tAlarm != null ? ms(tAlarm) : "never"} (ngspice 14.75–22.25 ms)`);
m = kcl(s, "alarm");
ok(m.state.red && !m.state.green, "alarm: red on, green off");

// 3. beep cadence
const ups = [], downs = [];
let prev = s.u2;
run(s, 6, 2e-4, (x) => { if (x.u2 !== prev) { (x.u2 ? ups : downs).push(x.t); prev = x.u2; } });
const per = (ups[ups.length - 1] - ups[1]) / (ups.length - 2);
const hi = downs.filter((d) => d > ups[1]).slice(0, 3).map((d, i) => d - ups[1 + i]);
const duty = hi.reduce((a, b) => a + b, 0) / hi.length / per;
ok(Math.abs(1 / per - 1.9027) / 1.9027 < 0.03, `beep ${(1 / per).toFixed(3)} Hz (ngspice 1.9027 Hz)`);
ok(Math.abs(duty - 0.5659) < 0.02, `beep duty ${(duty * 100).toFixed(1)} % (ngspice 56.59 %)`);
let maxI = 0; run(s, 1, 1e-3, (x) => { maxI = Math.max(maxI, x.measure().Itot); });
ok(maxI < 0.055, `beeping supply current peak ${(maxI * 1e3).toFixed(1)} mA (guide: up to ≈ 55 mA)`);
s.advance(0.3); while (!s.u2) s.advance(1e-3); s.advance(0.01);
m = kcl(s, "beep on");
ok(m.state.buzz && m.V.BUZZER_LOW < 0.3, `buzzer on, Q3 collector ${m.V.BUZZER_LOW.toFixed(2)} V (< 0.3 V)`);

// 4. close the door: alarm stays latched
s.setDoor(false); run(s, 1, 1e-3);
ok(s.Q === 1, "door closed again without RESET: alarm stays latched");

// 5. hold RESET with the door open: interlock dead time, then grace after release
s.setDoor(true); run(s, 0.5, 1e-3);
let tSetDown = null, tRstUp = null, both = false; const tb = s.t; s.setButton(true);
run(s, 0.6, 2e-5, (x) => { if (tSetDown == null && !x.oB) tSetDown = x.t; if (tRstUp == null && x.oD) tRstUp = x.t; if (x.oB && x.oD) both = true; });
ok(s.Q === 0, `holding RESET clears the alarm (RESET_ACTIVE after ${ms(tRstUp - tb)})`);
ok(tSetDown != null && tRstUp != null && tRstUp - tSetDown > 0.003, `SET released ${ms(tRstUp - tSetDown)} before RESET asserts (ngspice dead time 7.7 ms)`);
ok(!both, "SET_ALARM and RESET_ACTIVE never high together");
m = kcl(s, "held");
ok(m.V.GRACE_RC < 1.0, `C10 clamped to ${m.V.GRACE_RC.toFixed(2)} V while held (doc 0.3–0.6 V)`);
ok(m.V.TIMER_ENABLE < 0.3, `U2 RESET low ${m.V.TIMER_ENABLE.toFixed(3)} V (< 0.3 V)`);
run(s, 3.0, 1e-3); ok(s.Q === 0, "held longer than 3 s with the door open: still quiet");
s.setButton(false); const tr = s.t; let tGrace = null;
run(s, 5, 1e-4, (x) => { if (tGrace == null && x.Q) tGrace = x.t - tr; });
ok(tGrace != null && tGrace > 3.0 && tGrace < 3.3, `release with door open -> alarm after ${tGrace != null ? tGrace.toFixed(3) + " s" : "never"} (ngspice 3.1378 s)`);
// RESET release ordering on grace expiry: RESET_ACTIVE must fall before SET_ALARM rises
const ev = s.events.filter((e) => e.t > tr);
const rDown = ev.find((e) => e.name === "RESET_ACTIVE_down"), sUp = ev.find((e) => e.name === "SET_ALARM_up");
ok(rDown && sUp && sUp.t - rDown.t > 0.003, `grace expiry: RESET drops ${rDown && sUp ? ms(sUp.t - rDown.t) : "?"} before SET rises`);

// 6. close within grace -> no alarm
s.setButton(true); run(s, 0.3, 1e-3); s.setButton(false); run(s, 1.5, 1e-3); s.setDoor(false); run(s, 4, 1e-3);
ok(s.Q === 0, "door closed 1.5 s into grace: no alarm at expiry");
s.setDoor(true); let tImm = null; const to = s.t; run(s, 0.2, 1e-4, (x) => { if (tImm == null && x.Q) tImm = x.t - to; });
ok(tImm != null && tImm < 0.05, `after grace, an ordinary opening alarms in ${tImm != null ? ms(tImm) : "never"}`);

// 7. repress during grace restarts the full interval
s.setButton(true); run(s, 0.3, 1e-3); s.setButton(false); run(s, 2, 1e-3); s.setButton(true); run(s, 0.3, 1e-3); s.setButton(false);
const tr2 = s.t; let tg2 = null; run(s, 5, 1e-3, (x) => { if (tg2 == null && x.Q) tg2 = x.t - tr2; });
ok(tg2 != null && tg2 > 3.0 && tg2 < 3.3, `RESET pressed again during grace: full new interval ${tg2 != null ? tg2.toFixed(2) + " s" : "?"}`);

// 8. power cycle
s.setPower(false); run(s, 1, 1e-3); ok(s.dead, "power off: supply collapses, states lost");
s.setPower(true); run(s, 0.2, 1e-3); m = kcl(s, "after power-up"); ok(m.alive, `power back: VDD ${m.vdd.toFixed(2)} V, latch random (Q=${s.Q})`);

// 9. speed: 10 s of sim time
const t1 = Date.now(); const z = new LAB.Sim(); z.setDoor(true); z.advance(10); const dt = Date.now() - t1;
ok(dt < 1500, `10 s of simulated time took ${dt} ms`);

console.log(fails ? `FAIL (${fails})` : "PASS: simulation matches the recorded behaviour");
process.exit(fails ? 1 : 0);
