/* Behavioural, time-stepped simulation of the door alarm (rev 1.4).
 * Every capacitor node is integrated exactly for its momentary RC (exponential step), logic uses
 * CD4093 Schmitt hysteresis, both NE555s use their 1/3 and 2/3 comparators, the CD4013 half is an
 * asynchronous set/reset latch. measure() returns every net voltage and the current into every pin,
 * so the page can draw where current flows (Kirchhoff holds per net by construction).
 * Runs in the browser and in Node (tests/check_sim.mjs). */
window.LAB = window.LAB || {};
LAB.Sim = (function () {
  const P = {
    VBAT: 9.0, RBAT: 1.5,
    R1: 100e3, R2: 1e3, R3: 100e3, R4: 1e3, R5: 10e3, R6: 100e3, R7: 1e3, R8: 22e3, R9: 10e3, R10: 33e3,
    R11: 1e3, R12: 100e3, R13: 3.3e3, R14: 3.3e3, R15: 22e3, R16: 22e3, R17: 10e3, R18: 220e3, R19: 1e3, RV1: 80e3,
    C1: 100e-9, C2: 100e-9, C3: 100e-9, C4: 10e-6, C10: 10e-6, C6: 100e-6,
    VD: 0.6, RD: 25,                 // 1N4148 forward drop / dynamic resistance
    VP: 0.59, VN: 0.39,              // CD4093 Schmitt thresholds as a fraction of VDD
    ROUT_4093: 600, ROUT_4013: 500,
    VOH_DROP_555: 1.5, RDIS: 30, VRESET_555: 0.7, IRST_LOW: 0.4e-3, IRST_HIGH: 0.1e-3, IQ_555_PER_V: 0.62e-3,
    IQ_CMOS: 1e-6,
    VBE: 0.68, VCESAT: 0.08, BETA: 150,
    VF_RED: 1.95, VF_GREEN: 2.1, RBZ: 1200, RREED: 0.1,
    H: 20e-6,
  };

  class Sim {
    constructor() { this.P = Object.assign({}, P); this.reset("armed"); }

    reset(mode) {
      const p = this.P;
      this.t = 0; this.on = true; this.door = false; this.btn = false;
      this.vdd = p.VBAT - 0.3; this.Iprev = 0.016;
      this.vS = 0.09; this.vSR = this.vdd; this.vRR = this.vdd; this.vT = 0; this.vG = 0;
      this.sS = 0; this.sRN = 1; this.sSR = 1; this.sGH = 0; this.sRR = 1;
      this.oA = 1; this.oB = 0; this.oC = 1; this.oD = 0;
      this.Q = 0; this.Qb = 1; this.u4 = 0; this.u2 = 0; this.dead = false;
      this.events = []; this.lastEdge = {}; this.nlog = 0; this.calm = 0; this.quiet = false;
      if (mode === "alarm") { this.Q = 1; this.Qb = 0; }
      this.settle(0.05);
      this.t = 0; this.events = [];
    }

    // ---------- inputs ----------
    setDoor(open) { if (this.door !== open) { this.door = open; this.log(open ? "door_open" : "door_close"); } }
    setButton(down) { if (this.btn !== down) { this.btn = down; this.log(down ? "btn_down" : "btn_up"); } }
    setPower(on) { if (this.on !== on) { this.on = on; this.log(on ? "power_on" : "power_off"); } }
    log(name, extra) { this.nlog = (this.nlog || 0) + 1; this.events.push({ t: this.t, name, ...extra }); if (this.events.length > 400) this.events.splice(0, 100); }
    // Everything that can change the circuit's future: the three inputs and every component value.
    inputKey() { return (this.door ? "1" : "0") + (this.btn ? "1" : "0") + (this.on ? "1" : "0") + JSON.stringify(this.P); }

    settle(sec) { const n = Math.round(sec / this.P.H); for (let i = 0; i < n; i++) this.substep(); }
    advance(sec) { // run sim time `sec` (can be fractional of a substep; remainder carried)
      this.acc = (this.acc || 0) + sec; const h = this.P.H;
      let n = Math.floor(this.acc / h); this.acc -= n * h; if (n > 400000) n = 400000;
      // Settled circuit (every node at its fixed point, no edges) and nothing changed since: its future is
      // the same constant state, so time can jump ahead without integrating. Saves battery when idle.
      if (this.quiet) { if (this.quietKey === this.inputKey()) { this.t += n * h; return; } this.quiet = false; this.calm = 0; }
      for (let i = 0; i < n; i++) {
        this.substep();
        if (this.calm >= 500) { this.quiet = true; this.quietKey = this.inputKey(); this.t += (n - 1 - i) * h; return; }
      }
    }

    schmitt(v, prev) { const d = this.vdd; return v > this.P.VP * d ? 1 : v < this.P.VN * d ? 0 : prev; }

    substep() {
      const a0 = this.vdd, a1 = this.vS, a2 = this.vSR, a3 = this.vRR, a4 = this.vG, a5 = this.vT, l0 = this.nlog;
      this.step1();
      const d = Math.abs(this.vdd - a0) + Math.abs(this.vS - a1) + Math.abs(this.vSR - a2) + Math.abs(this.vRR - a3) + Math.abs(this.vG - a4) + Math.abs(this.vT - a5);
      this.calm = d < 1e-9 && this.nlog === l0 ? (this.calm || 0) + 1 : 0;
    }

    step1() {
      const p = this.P, h = p.H;
      // ---- supply: battery -> D1 -> C6
      if (this.on) {
        const target = Math.max(0, p.VBAT - p.RBAT * this.Iprev - this.d1drop(this.Iprev));
        this.vdd += (target - this.vdd) * (1 - Math.exp(-h / 0.4e-3));
      } else {
        const iload = this.vdd > 0.05 ? (this.Iload || 0.015) : 0;
        this.vdd = Math.max(0, this.vdd - iload * h / p.C6);
      }
      const vdd = this.vdd;
      if (vdd < 2.5) {                                // below CMOS/555 operation: everything forgets its state
        if (!this.dead) { this.dead = true; this.log("brownout"); }
        this.oA = this.oB = this.oC = this.oD = 0; this.Q = this.Qb = 0; this.u4 = this.u2 = 0;
        this.vS *= Math.exp(-h / 0.01); this.vSR *= Math.exp(-h / 0.01); this.vRR *= Math.exp(-h / 0.01);
        this.vT *= Math.exp(-h / 0.33); this.vG *= Math.exp(-h / 3);
        this.t += h; this.Iprev = 0; this.Iload = vdd > 0.05 ? 0.002 * vdd / 2.5 : 0; return;
      }
      if (this.dead) {                                  // power came back: latch powers up in a random state
        this.dead = false; this.Q = Math.random() < 0.5 ? 1 : 0; this.Qb = 1 - this.Q; this.u4 = 0; this.u2 = 0;
        this.log("power_up", { q: this.Q });
      }
      const cv = (2 / 3) * vdd, tr = cv / 2;

      // ---- U4 grace timer
      const vBN = this.btn ? 0 : vdd;
      const u4o = this.u4;
      if (vBN < tr) this.u4 = 1; else if (this.vG > cv) this.u4 = 0;
      const vGH = this.u4 ? vdd - p.VOH_DROP_555 : 0.05;
      // ---- U3 gates (inputs from the previous substep = 20 µs propagation, far below every RC here)
      this.sGH = this.schmitt(vGH, this.sGH);
      const oC = this.sGH ? 0 : 1;                      // U3C: RESET_N = NOT GRACE_HIGH
      const vRN = oC ? vdd : 0;
      this.sS = this.schmitt(this.vS, this.sS);
      this.sRN = this.schmitt(vRN, this.sRN);
      const oA = this.sS && this.sRN ? 0 : 1;           // U3A: SAFE_OR_HELD
      this.sSR = this.schmitt(this.vSR, this.sSR);
      const oB = this.sSR ? 0 : 1;                      // U3B: SET_ALARM
      this.sRR = this.schmitt(this.vRR, this.sRR);
      const oD = this.sRR ? 0 : 1;                      // U3D: RESET_ACTIVE
      // ---- U1A asynchronous latch
      const Qo = this.Q, Qbo = this.Qb;
      if (oB && oD) { this.Q = 1; this.Qb = 1; }
      else if (oB) { this.Q = 1; this.Qb = 0; }
      else if (oD) { this.Q = 0; this.Qb = 1; }
      else if (this.Q && this.Qb) { this.Q = Math.random() < 0.5 ? 1 : 0; this.Qb = 1 - this.Q; }  // S and R let go together (power-up): a race, either state
      // ---- Q4 -> TIMER_ENABLE -> U2 astable
      const q4on = this.Qb === 1;
      const vTE = q4on ? p.VCESAT : vdd - p.IRST_HIGH * p.R17;
      const u2o = this.u2;
      if (vTE < p.VRESET_555) this.u2 = 0; else if (this.vT < tr) this.u2 = 1; else if (this.vT > cv) this.u2 = 0;

      // ---- edge log
      const edges = [["GRACE_HIGH", u4o, this.u4], ["RESET_N", this.oC, oC], ["SAFE_OR_HELD", this.oA, oA], ["SET_ALARM", this.oB, oB],
        ["RESET_ACTIVE", this.oD, oD], ["ALARM", Qo, this.Q], ["NORMAL", Qbo, this.Qb], ["BEEP", u2o, this.u2]];
      for (const [n, a, b] of edges) if (a !== b) { this.log(n + (b ? "_up" : "_down")); this.lastEdge[n] = this.t; }
      this.oA = oA; this.oB = oB; this.oC = oC; this.oD = oD;

      // ---- analog nodes: exact exponential step for each node's momentary Norton equivalent
      const step = (v, G, I, C) => { const vinf = I / G; return vinf + (v - vinf) * Math.exp(-h * G / C); };
      // SENSE: R1 from +9V, R2 + reed to GND when the door is closed
      { let G = 1 / p.R1, I = vdd / p.R1; if (!this.door) G += 1 / (p.R2 + p.RREED); this.vS = step(this.vS, G, I, p.C1); }
      // SET_RC: R3 slow + D2/R4 fast from SAFE_OR_HELD
      { const vs = oA ? vdd : 0; let G = 1 / (p.R3 + p.ROUT_4093), I = vs * G;
        if (vs - this.vSR > p.VD) { const g = 1 / (p.R4 + p.ROUT_4093 + p.RD); G += g; I += (vs - p.VD) * g; }
        this.vSR = step(this.vSR, G, I, p.C2); }
      // RESET_RC: R6 slow + D3/R7 fast from RESET_N
      { let G = 1 / (p.R6 + p.ROUT_4093), I = vRN * G;
        if (vRN - this.vRR > p.VD) { const g = 1 / (p.R7 + p.ROUT_4093 + p.RD); G += g; I += (vRN - p.VD) * g; }
        this.vRR = step(this.vRR, G, I, p.C3); }
      // GRACE_RC: R18+RV1 from +9V, D7/R19 to BUTTON_N, U4 DISCH when its output is low
      { let G = 1 / (p.R18 + p.RV1), I = vdd * G;
        if (this.vG - vBN > p.VD) { const g = 1 / (p.R19 + p.RD); G += g; I += (vBN + p.VD) * g; }
        if (!this.u4) G += 1 / p.RDIS;
        this.vG = step(this.vG, G, I, p.C10); }
      // TIMING: Thevenin of DISCHARGE (R9 to +9V, U2 DISCH to GND when on) through R10
      { const dis = !this.u2; const Vth = dis ? vdd * p.RDIS / (p.R9 + p.RDIS) : vdd, Rth = dis ? p.R9 * p.RDIS / (p.R9 + p.RDIS) : p.R9;
        const G = 1 / (p.R10 + Rth); this.vT = step(this.vT, G, Vth * G, p.C4); }

      this.t += h;
      if (((this.t / h) | 0) % 50 === 0) { const r = this.measure(true); this.Iprev = r.Itot; this.Iload = r.Iload; }   // supply current for the D1/battery drop
    }

    d1drop(I) { return 0.2 + 0.03 * Math.log(1 + I / 1e-3); }    // 1N5819 Schottky, ~0.3 V at 15 mA

    // ---------- every net voltage and the current INTO every pin ----------
    measure(fast) {
      const p = this.P, vdd = this.vdd, alive = !this.dead && vdd >= 2.5;
      const V = {}, I = {}, F = new Set();
      const set = (k, v) => { I[k] = v; };
      const iq555 = alive ? p.IQ_555_PER_V * vdd : 0;
      const vBN = this.btn ? 0 : vdd;
      // sensor
      const iR1 = (vdd - this.vS) / p.R1, iR2 = this.door ? 0 : this.vS / (p.R2 + p.RREED);
      V.SENSE = this.vS; V.REED_WIRE = this.door ? this.vS : this.vS * p.RREED / (p.R2 + p.RREED);
      set("R1.1", iR1); set("R1.2", -iR1); set("R2.2", iR2); set("R2.1", -iR2); set("SW2.1", iR2); set("SW2.2", -iR2);
      set("C1.1", iR1 - iR2); set("C1.2", -(iR1 - iR2)); set("J2.1", 0); set("J2.2", 0); set("U3.1", 0);
      // button / grace
      const iR5 = this.btn ? vdd / p.R5 : 0;
      const iD7 = this.vG - vBN > p.VD ? (this.vG - vBN - p.VD) / (p.R19 + p.RD) : 0;
      const iCh = (vdd - this.vG) / (p.R18 + p.RV1);
      const iDis4 = alive && !this.u4 ? this.vG / p.RDIS : 0;
      V.BUTTON_N = vBN; V.GRACE_RC = this.vG; V.GRACE_FEED = vdd - iCh * p.R18; V.GRACE_DISCH = vBN + iD7 * p.R19;
      V.GRACE_CONTROL = alive ? (2 / 3) * vdd : 0;
      const vGH = alive && this.u4 ? vdd - p.VOH_DROP_555 : alive ? 0.05 : 0; V.GRACE_HIGH = vGH;
      set("R5.2", iR5); set("R5.1", -iR5); set("SW1.2", iR5 + iD7); set("SW1.1", -(iR5 + iD7));
      set("D7.2", iD7); set("D7.1", -iD7); set("R19.2", iD7); set("R19.1", -iD7);
      set("R18.1", iCh); set("R18.2", -iCh); set("RV1.1", iCh); set("RV1.2", -iCh); set("RV1.3", 0);
      set("C10.1", iCh - iD7 - iDis4); set("C10.2", -(iCh - iD7 - iDis4)); set("C12.1", 0); set("C12.2", 0);
      const u4pins = { "2": 0, "6": 0, "7": iDis4, "3": 0, "4": 0, "5": 0 };
      // U3 gates (driven nets get the residual current)
      const vs = this.oA ? vdd : 0, vRN = this.oC ? vdd : 0;
      const iR3 = (vs - this.vSR) / (p.R3 + p.ROUT_4093), iD2 = vs - this.vSR > p.VD ? (vs - p.VD - this.vSR) / (p.R4 + p.ROUT_4093 + p.RD) : 0;
      const iR6 = (vRN - this.vRR) / (p.R6 + p.ROUT_4093), iD3 = vRN - this.vRR > p.VD ? (vRN - p.VD - this.vRR) / (p.R7 + p.ROUT_4093 + p.RD) : 0;
      V.SAFE_OR_HELD = alive ? vs - (iR3 + iD2) * p.ROUT_4093 : 0; V.SET_RC = this.vSR; V.SET_FAST = this.vSR + iD2 * p.R4;
      V.RESET_N = alive ? vRN - (iR6 + iD3) * p.ROUT_4093 : 0; V.RESET_RC = this.vRR; V.RESET_FAST = this.vRR + iD3 * p.R7;
      V.SET_ALARM = alive && this.oB ? vdd : 0; V.RESET_ACTIVE = alive && this.oD ? vdd : 0;
      set("R3.1", iR3); set("R3.2", -iR3); set("D2.2", iD2); set("D2.1", -iD2); set("R4.1", iD2); set("R4.2", -iD2);
      set("C2.1", iR3 + iD2); set("C2.2", -(iR3 + iD2));
      set("R6.1", iR6); set("R6.2", -iR6); set("D3.2", iD3); set("D3.1", -iD3); set("R7.1", iD3); set("R7.2", -iD3);
      set("C3.1", iR6 + iD3); set("C3.2", -(iR6 + iD3));
      const u3pins = { "1": 0, "2": 0, "5": 0, "6": 0, "8": 0, "9": 0, "12": 0, "13": 0, "3": -(iR3 + iD2), "10": -(iR6 + iD3), "4": 0, "11": 0 };
      // U1A outputs -> Q1, Q2, Q4 bases
      const vbe = p.VBE;
      let ib1 = 0, ib2 = 0, ib4 = 0;
      if (alive && this.Q) ib1 = (vdd - vbe) / (p.R8 + p.ROUT_4013);
      if (alive && this.Qb) { const vN = (vdd + p.ROUT_4013 * (vbe / p.R15 + vbe / p.R16)) / (1 + p.ROUT_4013 * (1 / p.R15 + 1 / p.R16)); ib2 = (vN - vbe) / p.R15; ib4 = (vN - vbe) / p.R16; }
      V.ALARM_ACTIVE = ib1 ? vdd - ib1 * p.ROUT_4013 : 0; V.NORMAL = ib2 ? vdd - (ib2 + ib4) * p.ROUT_4013 : 0;
      V.RED_BASE = ib1 ? vbe : 0; V.GREEN_BASE = ib2 ? vbe : 0; V.ENABLE_BASE = ib4 ? vbe : 0;
      set("R8.1", ib1); set("R8.2", -ib1); set("R15.1", ib2); set("R15.2", -ib2); set("R16.1", ib4); set("R16.2", -ib4);
      const u1pins = { "1": -ib1, "2": -(ib2 + ib4), "3": 0, "4": 0, "5": 0, "6": 0, "8": 0, "9": 0, "10": 0, "11": 0 };
      // LED drivers
      const led = (ib, vf, R, q, d, rr, nLow, nAnode) => {
        const ic = ib ? Math.min(p.BETA * ib, Math.max(0, (vdd - vf - p.VCESAT) / R)) : 0;
        V[nAnode] = vdd - ic * R; V[nLow] = ib ? p.VCESAT : Math.max(0, vdd - vf * 0.8); if (!ib) F.add(nLow);
        set(rr + ".1", ic); set(rr + ".2", -ic); set(d + ".2", ic); set(d + ".1", -ic);
        set(q + ".2", ib); set(q + ".3", ic); set(q + ".1", -(ib + ic)); return ic;
      };
      const iRed = led(ib1, p.VF_RED, p.R13, "Q1", "D5", "R13", "RED_LOW", "RED_ANODE");
      const iGreen = led(ib2, p.VF_GREEN, p.R14, "Q2", "D6", "R14", "GREEN_LOW", "GREEN_ANODE");
      // Q4 / TIMER_ENABLE / U2 RESET
      const q4 = ib4 > 0;
      const i17 = q4 ? (vdd - p.VCESAT) / p.R17 : alive ? p.IRST_HIGH : 0;
      const irst = q4 && alive ? p.IRST_LOW : 0;
      V.TIMER_ENABLE = q4 ? p.VCESAT : alive ? vdd - p.IRST_HIGH * p.R17 : 0;
      set("R17.1", i17); set("R17.2", -i17); set("Q4.2", ib4); set("Q4.3", q4 ? i17 + irst : 0); set("Q4.1", -(ib4 + (q4 ? i17 + irst : 0)));
      // U2 astable
      const dis = !(alive && this.u2);
      let vDis, iR9, iR10, iDis2;
      if (dis && alive) { vDis = (vdd / p.R9 + this.vT / p.R10) / (1 / p.R9 + 1 / p.R10 + 1 / p.RDIS); iR9 = (vdd - vDis) / p.R9; iR10 = (vDis - this.vT) / p.R10; iDis2 = vDis / p.RDIS; }
      else { iR9 = iR10 = (vdd - this.vT) / (p.R9 + p.R10); vDis = vdd - iR9 * p.R9; iDis2 = 0; }
      V.DISCHARGE = vDis; V.TIMING = this.vT; V.CONTROL = alive ? (2 / 3) * vdd : 0;
      set("R9.1", iR9); set("R9.2", -iR9); set("R10.1", iR10); set("R10.2", -iR10); set("C4.1", iR10); set("C4.2", -iR10); set("C5.1", 0); set("C5.2", 0);
      const on2 = alive && this.u2;
      const vBD = on2 ? vdd - p.VOH_DROP_555 : 0.05 * (alive ? 1 : 0);
      const iR11 = on2 ? (vBD - vbe) / p.R11 : 0, iR12 = on2 ? vbe / p.R12 : 0, ib3 = iR11 - iR12;
      const ic3 = on2 ? Math.min(p.BETA * ib3, (vdd - p.VCESAT) / p.RBZ) : 0;
      V.BUZZER_DRIVE = vBD; V.BUZZER_BASE = on2 ? vbe : vBD * p.R12 / (p.R11 + p.R12); V.BUZZER_LOW = on2 ? p.VCESAT : vdd;
      set("R11.1", iR11); set("R11.2", -iR11); set("R12.1", iR12); set("R12.2", -iR12);
      set("Q3.2", ib3); set("Q3.3", ic3); set("Q3.1", -(ib3 + ic3)); set("BZ1.1", ic3); set("BZ1.2", -ic3);
      set("D4.1", 0); set("D4.2", 0); set("J3.1", 0); set("J3.2", 0);
      const u2pins = { "2": 0, "6": 0, "5": 0, "7": iDis2, "3": -iR11, "4": q4 ? -irst : alive ? p.IRST_HIGH : 0 };
      // decoupling capacitors carry no DC
      for (const c of ["C7", "C8", "C9", "C11"]) { set(c + ".1", 0); set(c + ".2", 0); }
      // IC supply pins by Kirchhoff: VDD = quiescent + everything the outputs source
      const ic = (ref, pins, vccPin, gndPin, iq) => {
        let src = 0, sum = 0; for (const k in pins) { const v = pins[k]; set(ref + "." + k, v); sum += v; if (v < 0) src -= v; }
        const ivcc = (alive ? iq : 0) + src; set(ref + "." + vccPin, ivcc); set(ref + "." + gndPin, -(ivcc + sum));
      };
      ic("U4", u4pins, "8", "1", iq555); ic("U2", u2pins, "8", "1", iq555);
      ic("U3", u3pins, "14", "7", p.IQ_CMOS); ic("U1", u1pins, "14", "7", p.IQ_CMOS);
      // supply: everything drawn from +9V (outside the power block) flows through D1 from the battery
      const loads = ["R1.1", "R5.2", "R9.1", "R13.1", "R14.1", "R17.1", "R18.1", "BZ1.1", "U1.14", "U1.10", "U2.8", "U3.14", "U4.8", "U4.4", "C7.1", "C8.1", "C9.1", "C11.1", "D4.1", "J3.1"];
      let Itot = 0; for (const k of loads) Itot += I[k] || 0; const Iload = Itot;
      const vin = this.on ? p.VBAT - p.RBAT * Itot : vdd;
      V.VIN = vin; V["+9V"] = vdd; V.GND = 0;
      if (!this.on) { Itot = 0; }
      set("C6.1", this.on ? 0 : -(loads.reduce((s, k) => s + (I[k] || 0), 0))); set("C6.2", -I["C6.1"]);
      set("D1.2", Itot); set("D1.1", -Itot); set("BT.+", -Itot); set("BT.-", Itot); set("J1.1", 0); set("J1.2", 0);
      if (fast) return { Itot, Iload };
      return {
        t: this.t, V, I, floating: F, Itot, vdd, alive,
        state: { door: this.door, btn: this.btn, on: this.on, Q: this.Q, Qb: this.Qb, u4: this.u4, u2: this.u2,
          set: this.oB, rst: this.oD, safe: this.oA, rn: this.oC, red: iRed > 1e-4, green: iGreen > 1e-4, buzz: ic3 > 1e-3,
          iRed, iGreen, iBuzz: ic3 },
      };
    }

    // seconds since the last edge of a logged signal, or null
    since(name) { const t = this.lastEdge[name]; return t == null ? null : this.t - t; }
  }
  Sim.P = P;
  return Sim;
})();
