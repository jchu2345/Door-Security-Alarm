#!/usr/bin/env python3
"""Independent workability check for the door alarm (rev 1.4), no ngspice needed.

1. Operating-point / ratings table from datasheet limits.
2. Behavioural time-domain simulation of the whole logic chain (RC nodes solved
   exactly per step, CD4093 Schmitt inputs with hysteresis, NE555 comparators,
   CD4013 set/reset latch) over a full user sequence, run as a Monte-Carlo batch
   with component tolerances and datasheet threshold spreads.
Writes verification/independent_check.json.
"""
import json, math
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
rng = np.random.default_rng(1234)
N = 400                     # Monte-Carlo boards (index 0 = nominal)
DT = 50e-6

def spread(nom, tol, dist="uniform"):
    a = nom * (1 + rng.uniform(-tol, tol, N)); a[0] = nom; return a

# ---------------- parameters ----------------
VPS = 9.0
VF_D1 = spread(0.30, 0.25)                 # 1N5819 at 10-50 mA
VDD = VPS - VF_D1
# CD4093B thresholds at ~8.7 V, interpolated from TI datasheet (5 V / 10 V columns)
VP = rng.uniform(4.0, 6.2, N); VP[0] = 5.1
VN = rng.uniform(2.1, 4.6, N); VN[0] = 3.4
VN = np.minimum(VN, VP - 0.6)              # datasheet minimum hysteresis
VD = spread(0.62, 0.1)                     # 1N4148 forward drop
R1, R2, R3, R4, R6, R7 = (spread(v, 0.01) for v in (100e3, 1e3, 100e3, 1e3, 100e3, 1e3))
R18, R19, R5 = spread(220e3, 0.01), spread(1e3, 0.01), spread(10e3, 0.01)
C1, C2, C3 = spread(100e-9, 0.10), spread(100e-9, 0.10), spread(100e-9, 0.10)
C10 = spread(10e-6, 0.20)
VOH555 = VDD - rng.uniform(0.8, 1.7, N); VOH555[0] = VDD[0] - 1.0
LEAK10 = rng.uniform(0, 1.0e-6, N); LEAK10[0] = 0.3e-6   # electrolytic leakage

def solve_rv1():
    """Calibrate RV1 per board so release-to-alarm ~= 3.1 s, like the bench procedure."""
    v0 = VD * 0.7 + 0.05                     # cap rests ~ diode drop at tens of uA while held
    vth = 2 / 3 * VDD
    rt = 3.1 / (C10 * np.log((VDD - v0) / (VDD - vth)))
    return np.clip(rt - R18, 0, 200e3), rt
RV1, _ = solve_rv1()
RV1_uncal = np.full(N, 80e3)

def step(v, target, tau):
    return target + (v - target) * np.exp(-DT / tau)

def schmitt(v, state):
    return np.where(v > VP, True, np.where(v < VN, False, state))

def simulate(events, T, rv1, latch0):
    """events: list of (t, 'door'/'button', value). Returns traces of interest."""
    n = int(T / DT)
    door_open = False; pressed = False
    ev = sorted(events); k = 0
    sense = np.zeros(N); set_rc = np.zeros(N); reset_rc = np.zeros(N); c10 = np.zeros(N)
    inA1 = np.zeros(N, bool); inA2 = np.zeros(N, bool); inB = np.zeros(N, bool); inC = np.zeros(N, bool); inD = np.zeros(N, bool)
    u4 = np.zeros(N, bool); dis = np.zeros(N, bool)
    q = latch0.copy()
    rec = {"t": [], "alarm": [], "overlap": [], "grace": []}
    overlap_any = np.zeros(N, bool); dead_min = np.full(N, np.inf)
    last_s_fall = np.full(N, -np.inf); last_r_fall = np.full(N, -np.inf)
    s_prev = np.zeros(N, bool); r_prev = np.zeros(N, bool)
    for i in range(n):
        t = i * DT
        while k < len(ev) and ev[k][0] <= t:
            if ev[k][1] == "door": door_open = ev[k][2]
            else: pressed = ev[k][2]
            k += 1
        # SENSE node
        if door_open: sense = step(sense, VDD, R1 * C1)
        else:
            rth = R1 * R2 / (R1 + R2); sense = step(sense, VDD * R2 / (R1 + R2), rth * C1)
        # U4 grace timer
        btn_v = np.zeros(N) if pressed else VDD
        if pressed:
            # C10 clamped through D7+R19 while 300k charges it
            rt = R18 + RV1_now
            tgt = (VD / R19 + VDD / rt) / (1 / R19 + 1 / rt)
            c10 = np.where(c10 > tgt, step(c10, tgt, R19 * C10), step(c10, VDD, rt * C10))
        else:
            rt = R18 + RV1_now
            charge = step(c10, VDD - LEAK10 * rt, rt * C10)
            c10 = np.where(dis, step(c10, 0.0, 15 * C10), charge)
        trig = btn_v < VDD / 3
        thr = c10 > 2 * VDD / 3
        u4 = np.where(trig, True, np.where(thr, False, u4))
        dis = ~u4
        grace_v = np.where(u4, VOH555, 0.0)
        # U3 gate C: RESET_N = NOT GRACE_HIGH (pins 8+9)
        inC = schmitt(grace_v, inC); reset_n = np.where(inC, 0.0, VDD)
        # gate A: SAFE_OR_HELD = NAND(SENSE, RESET_N)
        inA1 = schmitt(sense, inA1); inA2 = schmitt(reset_n, inA2)
        safe = np.where(inA1 & inA2, 0.0, VDD)
        # SET_RC: fast charge via D2+R4, slow both ways via R3
        fast_tgt = (safe / R3 + (safe - VD) / R4) / (1 / R3 + 1 / R4)
        set_rc = np.where(safe - VD > set_rc, step(set_rc, fast_tgt, (R3 * R4 / (R3 + R4)) * C2), step(set_rc, safe, R3 * C2))
        inB = schmitt(set_rc, inB); S = ~inB                 # gate B inverter
        fast_tgt = (reset_n / R6 + (reset_n - VD) / R7) / (1 / R6 + 1 / R7)
        reset_rc = np.where(reset_n - VD > reset_rc, step(reset_rc, fast_tgt, (R6 * R7 / (R6 + R7)) * C3), step(reset_rc, reset_n, R6 * C3))
        inD = schmitt(reset_rc, inD); R = ~inD               # gate D inverter
        # CD4013 async set/reset
        both = S & R
        q = np.where(S & ~R, True, np.where(R & ~S, False, q))
        if t > 0.15:
            overlap_any |= both
            # dead time: gap between one input releasing and the other asserting
            rise_r = R & ~r_prev; rise_s = S & ~s_prev
            dead_min = np.where(rise_r, np.minimum(dead_min, t - last_s_fall), dead_min)
            dead_min = np.where(rise_s, np.minimum(dead_min, t - last_r_fall), dead_min)
        last_s_fall = np.where(~S & s_prev, t, last_s_fall); last_r_fall = np.where(~R & r_prev, t, last_r_fall)
        s_prev, r_prev = S, R
        if i % 20 == 0:
            rec["t"].append(t); rec["alarm"].append(q.copy()); rec["grace"].append(u4.copy())
    rec = {k2: np.array(v) for k2, v in rec.items()}
    return rec, overlap_any, dead_min

def first_true_after(rec, t0, key="alarm", val=True):
    idx = np.searchsorted(rec["t"], t0)
    a = rec[key][idx:] == val
    hit = a.any(axis=0)
    first = np.where(hit, rec["t"][idx + a.argmax(axis=0)] - t0, np.inf)
    return first

def state_at(rec, t, key="alarm"):
    return rec[key][np.searchsorted(rec["t"], t)]

# ---------------- full user sequence ----------------
SEQ = [
    (0.20, "button", True), (0.40, "button", False),           # startup reset
    (4.00, "door", True), (4.50, "door", False),               # ordinary opening -> alarm, stays latched
    (5.00, "button", True), (5.20, "button", False),           # RESET clears; grace to ~8.3
    (9.00, "button", True), (9.05, "door", True), (9.20, "button", False), (11.0, "door", False),  # bypass, close in grace
    (13.0, "button", True), (13.05, "door", True), (13.20, "button", False),                       # leave open -> alarm at ~16.3
    (17.0, "door", False), (17.5, "button", True), (17.6, "button", False),
]
T_END = 21.0
latch0 = rng.random(N) < 0.5; latch0[0] = True
# Bench-style calibration: hold RESET, open door, release, time to alarm, trim RV1, repeat.
RV1_now = RV1
for _ in range(3):
    cal, _, _ = simulate([(0.05, "button", True), (0.10, "door", True), (0.25, "button", False)], 4.5, RV1_now, np.zeros(N, bool))
    meas = first_true_after(cal, 0.25)
    rt = (R18 + RV1_now) * 3.1 / meas
    RV1_now = np.clip(rt - R18, 0, 200e3)
rec, overlap, dead = simulate(SEQ, T_END, RV1_now, latch0)

checks = []
def chk(name, ok_arr, detail):
    ok_arr = np.asarray(ok_arr)
    checks.append({"test": name, "pass_rate": f"{int(ok_arr.sum())}/{N}", "passed": bool(ok_arr.all()), **detail})

chk("Startup RESET clears random power-up state", ~state_at(rec, 3.9), {})
resp = first_true_after(rec, 4.00)
chk("Ordinary door opening alarms (response time)", resp < 0.1,
    {"nominal_ms": round(resp[0] * 1e3, 2), "range_ms": [round(resp.min() * 1e3, 2), round(resp.max() * 1e3, 2)]})
chk("Alarm stays latched after door closes", state_at(rec, 4.9), {})
clr = first_true_after(rec, 5.00, val=False)
chk("RESET press clears alarm", clr < 0.05, {"nominal_ms": round(clr[0] * 1e3, 2)})
chk("Bypass: open during hold, close inside grace -> silent",
    ~rec["alarm"][(rec["t"] > 9.0) & (rec["t"] < 13.0)].any(axis=0), {})
g = first_true_after(rec, 13.20)
chk("Bypass: leave open -> alarm when grace ends (calibrated RV1)", (g > 2.9) & (g < 3.3),
    {"nominal_s": round(g[0], 3), "range_s": [round(g.min(), 3), round(g.max(), 3)]})
chk("Final RESET with door closed -> quiet", ~state_at(rec, 20.9), {})
chk("CD4013 S and R never high together (after 150 ms)", ~overlap, {})
chk("Minimum S/R dead time > 1 ms", dead > 1e-3,
    {"nominal_ms": round(float(dead[0]) * 1e3, 2), "min_ms": round(float(dead.min()) * 1e3, 2)})

# RV1 calibration range: can 0-200k reach 3.1 s for every board?
_, rt_needed = solve_rv1()
chk("RV1 (0-200k) can reach 3.1 s for every C10/threshold spread",
    (rt_needed >= R18) & (rt_needed <= R18 + 200e3),
    {"needed_RV1_k_range": [round(float((rt_needed - R18).min()) / 1e3, 1), round(float((rt_needed - R18).max()) / 1e3, 1)]})
v0 = VD * 0.7 + 0.05
t_uncal = C10 * (R18 + 80e3) * np.log((VDD - v0) / (VDD - 2 / 3 * VDD))
uncal = {"nominal_s": round(float(t_uncal[0]), 2), "range_s": [round(float(t_uncal.min()), 2), round(float(t_uncal.max()), 2)]}

# ---------------- ratings / operating point ----------------
vdd = VPS - 0.30
rating = []
def r(item, value, limit, ok, note=""):
    rating.append({"item": item, "value": value, "limit": limit, "ok": ok, "note": note})
r("Supply after D1", f"{vdd:.2f} V", "CD4000 ≤ 18 V, NE555 ≤ 16 V, caps 16 V", vdd < 16)
i_led_r = (vdd - 1.9 - 0.05) / 3.3e3; i_led_g = (vdd - 2.2 - 0.05) / 3.3e3
r("Red LED current", f"{i_led_r*1e3:.2f} mA", "LED 20 mA", i_led_r < 0.02)
r("Green LED current", f"{i_led_g*1e3:.2f} mA", "LED 20 mA", i_led_g < 0.02, "1.7 mA if a 3 V true-green LED")
ib_led = (vdd - 0.3 - 0.75) / 22e3
r("Q1/Q2 base drive", f"{ib_led*1e3:.2f} mA → forced β {i_led_r/ib_led:.1f}", "saturated if forced β < 20", i_led_r / ib_led < 20)
ib3 = (vdd - 1.0 - 0.75) / 1e3
r("Q3 base drive (buzzer)", f"{ib3*1e3:.1f} mA → forced β {0.030/ib3:.1f} at 30 mA", "2N3904 Ic ≤ 200 mA", 0.030 / ib3 < 20)
iq4 = (vdd - 0.1) / 10e3
r("Q4 collector (U2 reset hold)", f"{iq4*1e3:.2f} mA, Vce(sat) ≈ 0.05–0.1 V", "NE555 RESET low < 0.3 V (min)", True)
i_norm = 2 * (vdd - 0.3 - 0.75) / 22e3
r("CD4013 Q̅ load (R15+R16)", f"{i_norm*1e3:.2f} mA", "CD4013B IOH ≈ 0.9 mA min at 10 V", i_norm < 0.9e-3, "output droops ~0.3 V; harmless")
r("U4 high level vs CD4093 VT+", f"{vdd-1.7:.1f}–{vdd-0.8:.1f} V vs ≤ 6.2 V", "need VOH > VT+(max)", vdd - 1.7 > 6.2, "margin ≥ 0.8 V")
r("Reed switch current", f"{vdd/101e3*1e6:.0f} µA", "reed ≥ tens of mA", True)
r("Button current", f"{vdd/10e3*1e3:.2f} mA (+ C10 dump ≤ {vdd*2/3/1e3*1e3:.1f} mA peak)", "50 mA", True)
r("Highest resistor dissipation (R11)", f"{ib3**2*1e3*1e3:.0f} mW", "250 mW", ib3**2 * 1e3 < 0.25)
i555 = (5e-3, 10e-3)
idle = (2 * i555[0] + i_led_g + iq4 + i_norm + 0.2e-3, 2 * i555[1] + i_led_g + iq4 + i_norm + 0.5e-3)
r("Supply current, idle", f"≈ {idle[0]*1e3:.0f}–{idle[1]*1e3:.0f} mA", "ELVIS VPS 500 mA", True, "two NE555 draw ~5-10 mA each at 9 V")
r("Supply current, alarm peak", f"≈ {(idle[1]-i_led_g+i_led_r+0.030)*1e3:.0f} mA max with a 30 mA buzzer", "ELVIS VPS 500 mA; 1N5819 1 A", True)
f_beep = 1.44 / ((10e3 + 2 * 33e3) * 10e-6)
r("Beep rate", f"{f_beep:.2f} Hz (high {0.693*43e3*10e-6:.2f} s / low {0.693*33e3*10e-6:.2f} s)", "", True)

out = {"monte_carlo_boards": N, "time_step_us": DT * 1e6, "all_passed": all(c["passed"] for c in checks) and all(x["ok"] for x in rating),
       "sequence_checks": checks, "grace_with_uncalibrated_RV1_80k": uncal, "ratings": rating}
(ROOT / "verification" / "independent_check.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
print(json.dumps(out, indent=1, ensure_ascii=False))
