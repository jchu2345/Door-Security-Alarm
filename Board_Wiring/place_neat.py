#!/usr/bin/env python3
"""Neat, regular placement for the green 52 x 34 perfboard.

Row-based placement (the standard-cell idea behind TimberWolf-style placers):
  * the parts stand in a few horizontal rows ("bands"); every resistor, diode and capacitor stands
    upright with a lead on the band's top line (short parts may hang from its bottom line instead),
  * every IC lies the same way (pin 1 bottom-left, notch on the left), transistors and the trimmer
    lie along a band line, SW1 lies flat across the band,
  * the Y213 reed switch lies on a long edge (row 1 by default) and the red / green LEDs sit side by
    side right next to it (same edge), so both are at the front of the board for a demo,
  * J1 (battery snap) stays on its short edge, J3 (buzzer leads) on the other one,
  * at least MARGIN empty holes between any two parts.

Simulated annealing over x position, band, 180-degree flips and swaps.
Cost = for every net, the minimum spanning tree of its pins where a link costs its Manhattan length
plus BENDW when the two pins share neither a row nor a column (that link needs at least one bend),
+ BETA x RUDY congestion. The bend term is what lines connected pins up into straight runs.

Usage: [BANDS=6,16,26 EDGE=top ...] python3 place_neat.py SEED OUT.json ITERS
Route the result with: SRC=OUT.json python3 route_neat.py ...
"""
import json, math, os, random, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
E = os.environ.get
SRC = Path(E("SRC", str(HERE / "Perfboard_Optimized.json")))
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 1
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "Perfboard_Neat_Placed.json"
ITERS = int(sys.argv[3]) if len(sys.argv) > 3 else 300000
rng = random.Random(SEED)

d = json.loads(SRC.read_text()); W, H = d["cols"], d["rows"]
BANDS = [int(v) for v in E("BANDS", "6,16,26").split(",")]
BH = int(E("BH", "3"))                     # band height: IC rows and resistor leads are 3 holes apart
ALIGN = E("ALIGN", "both")                 # "both": a part shorter than BH may also hang from the band's bottom line
NPN_V = E("NPN_V", "0") == "1"             # transistors upright instead of along the band line
PASSIVE = E("PASSIVE", "upright")          # "both": resistors / diodes / capacitors may also lie flat along a band line
EDGE = E("EDGE", "top")                    # long edge for the reed switch and the LEDs: top (row 1) or bottom (row H)
REED_Y = 1 if EDGE == "top" else H
LED_Y = int(E("LED_Y", "2")) if EDGE == "top" else H + 1 - int(E("LED_Y", "2"))
MARGIN = int(E("MARGIN", "1"))
BENDW = float(E("BENDW", "3"))
BETA = float(E("BETA", "6"))
T0, T1 = float(E("T0", "6.0")), 0.02
MEDIAN = float(E("MEDIAN", "0"))           # share of "jump to the median of the connected pins" moves

parts = d["parts"]; byref = {p["ref"]: p for p in parts}; KIND = {p["ref"]: p["kind"] for p in parts}
pin_nets = {}
for net, lst in d["nets"].items():
    for q in lst: pin_nets[(q["ref"], q["pin"])] = net
nets = {}
for (ref, pin), net in pin_nets.items(): nets.setdefault(net, []).append((ref, pin))
nets = {n: v for n, v in nets.items() if len(v) > 1}

# ---- geometry: anchor = first pin; pins as offsets; rotation r in 0..3 (90 degrees each)
def rot(dx, dy, r):
    for _ in range(r): dx, dy = -dy, dx
    return dx, dy
shape = {}
for p in parts:
    items = list(p["pins"].items()); ax, ay = items[0][1]
    shape[p["ref"]] = [(k, v[0] - ax, v[1] - ay) for k, v in items]
def offs(ref, r): return {k: rot(a, b, r) for k, a, b in shape[ref]}
def pins_at(ref, x, y, r): return {k: (x + a, y + b) for k, (a, b) in offs(ref, r).items()}

def allowed(ref):
    k = KIND[ref]; out = []
    for r in range(4):
        o = offs(ref, r); xs = [a for a, _ in o.values()]; ys = [b for _, b in o.values()]
        vert, horiz = len(set(xs)) == 1, len(set(ys)) == 1
        if k == "J": ok = vert
        elif k in ("R", "D", "C", "CP"): ok = vert or (horiz and PASSIVE == "both")   # flat parts lie ON a band line, in line with the IC pin rows
        elif k == "NPN": ok = vert if NPN_V else horiz
        elif k in ("Pot", "Reed", "LED"): ok = horiz
        elif k == "DIP":
            n = len(o); p1, ph, pn = o["1"], o[str(n // 2)], o[str(n)]
            ok = ph[0] > p1[0] and ph[1] == p1[1] and pn[1] < p1[1]       # pin 1 bottom-left, notch left
        elif k == "Tact4": ok = max(xs) - min(xs) > max(ys) - min(ys)
        else: ok = True
        if ok: out.append(r)
    assert out, ref
    return out
ROTS = {r: allowed(r) for r in byref}

PAIR = ("D5", "D6", 4)                     # D6 sits 4 holes right of D5, same row, same rotation: all four LED legs in one row
EDGEJ = {r: (1 if byref[r]["pins"]["1"][0] <= W / 2 else W) for r in byref if KIND[r] == "J"}   # J1 left edge, J3 right edge
BAND_KINDS = {"R", "D", "C", "CP", "DIP", "NPN", "Pot", "Tact4"}
BTN = E("BTN", "")                         # "front": the RESET button SW1 sits on the same long edge, right beside the reed switch
BTN_GAP = int(E("BTN_GAP", "2"))           # at most this many empty holes between SW1 and the reed switch
FRONT = [r for r in byref if KIND[r] == "Tact4"] if BTN == "front" else []
band_parts = [r for r in byref if KIND[r] in BAND_KINDS and r not in FRONT]
def front_pose(ref, r, x):
    ys = [b for _, b in offs(ref, r).values()]
    return (x, 2 - min(ys), r) if EDGE == "top" else (x, H - 1 - max(ys), r)     # pins on rows 2 and 4 (or H-3 and H-1)
def span_x(ref, pose):
    xs = [a for a, _ in pins_at(ref, *pose).values()]; return min(xs), max(xs)
PWR_DIST = int(E("PWR_DIST", "0"))         # the battery input J1 stays at least this many holes (Manhattan) from the reed switch
PWR = [r for r in byref if KIND[r] == "J" and any(q["ref"] == r for q in d["nets"].get("VIN", []))]
def pwr_ok():
    if not PWR_DIST: return True
    R = list(pins_at("SW2", *pos["SW2"]).values())
    return all(abs(a - c) + abs(b - e) >= PWR_DIST for j in PWR for a, b in pins_at(j, *pos[j]).values() for c, e in R)
def btn_ok():
    for b_ in FRONT:
        (a0, a1), (r0, r1) = span_x(b_, pos[b_]), span_x("SW2", pos["SW2"])
        if max(a0 - r1, r0 - a1) - 1 > BTN_GAP: return False
    return True
def height(ref, r):
    ys = [b for _, b in offs(ref, r).values()]; return max(ys) - min(ys)
def band_pose(ref, r, band, cx, mode):
    o = offs(ref, r); xs = [a for a, _ in o.values()]; ys = [b for _, b in o.values()]
    x = int(round(cx - (min(xs) + max(xs)) / 2))
    y = BANDS[band] - min(ys) if mode == 0 else BANDS[band] + BH - max(ys)
    return (x, y, r)
def center_x(ref, pose):
    xs = [a for a, _ in pins_at(ref, *pose).values()]; return (min(xs) + max(xs)) / 2
def modes(ref, r): return (0, 1) if ALIGN == "both" and height(ref, r) < BH else (0,)

def cells(ref, P):
    """Holes a part occupies: pins, body and keep-out ring (same rules as place_perfboard.py)."""
    k = KIND[ref]; pts = list(P.values()); xs = [a for a, _ in pts]; ys = [b for _, b in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if k in ("CP", "LED", "Pot", "NPN", "J", "TP"): x0, x1, y0, y1 = x0 - 1, x1 + 1, y0 - 1, y1 + 1
    elif k == "Tact4":
        if x1 - x0 < y1 - y0: x0, x1 = x0 - 1, x1 + 1
        else: y0, y1 = y0 - 1, y1 + 1
    C = {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}
    if k in ("J", "LED"): C = {(x, y) for x, y in C if 1 <= x <= W and 1 <= y <= H}   # edge parts may overhang the board edge
    return C
def grow(C):
    if not MARGIN: return C
    return {(x + dx, y + dy) for x, y in C for dx in range(-MARGIN, MARGIN + 1) for dy in range(-MARGIN, MARGIN + 1)}
def inside(C, P):
    return all(1 <= x <= W and 1 <= y <= H for x, y in C) and all(1 <= x <= W and 1 <= y <= H for x, y in P.values())

# ---- state
pos, bm, cur = {}, {}, {}           # pose (x, y, r); band parts: (band, mode); occupied cells
occ = {}
def put(ref):
    cur[ref] = cells(ref, pins_at(ref, *pos[ref]))
    for c in cur[ref]: occ[c] = ref
def take(ref):
    for c in cur.get(ref, ()):
        if occ.get(c) == ref: del occ[c]
def fits(ref, pose, ignore=()):
    P = pins_at(ref, *pose); C = cells(ref, P)
    if not inside(C, P): return None
    for c in grow(C):
        o = occ.get(c)
        if o is not None and o != ref and o not in ignore: return None
    return C

# ---- INIT=keep: start from SRC as it is (it must already obey the rows / edges), to refine a good placement
KEEP = E("INIT") == "keep"
if KEEP:
    for p in parts:
        r_ = p["ref"]; pos[r_] = (*list(p["pins"].values())[0], 0); assert 0 in ROTS[r_], r_
        if r_ in band_parts:
            P = pins_at(r_, *pos[r_]); ys = [y for _, y in P.values()]
            bm[r_] = next((b_, m_) for b_ in range(len(BANDS)) for m_ in modes(r_, 0) if (min(ys) if m_ == 0 else max(ys) - BH) == BANDS[b_])
    PAIR = (PAIR[0], PAIR[1], pos[PAIR[1]][0] - pos[PAIR[0]][0])      # the pair offset in this file's own frame
    for r_ in pos:
        if r_ not in FRONT: put(r_)
    def relocate(ref, poses, fixed, ok):
        """Move ref to the legal pose that displaces the fewest parts (then nearest to its old spot); re-place those nearby."""
        best = None
        for key2, pose in poses:
            pos[ref] = pose; P = pins_at(ref, *pose); C = cells(ref, P)
            if not inside(C, P) or not ok(): continue
            hit = {occ[c] for c in grow(C) if c in occ and occ[c] != ref}
            if hit & fixed: continue
            key = (len(hit), key2)
            if best is None or key < best[0]: best = (key, pose, hit)
        _, pos[ref], hit = best
        for h in hit: take(h)
        put(ref)
        for h in sorted(hit):
            cx0 = center_x(h, pos[h]); cands = []
            for bb in range(len(BANDS)):
                for r_ in ROTS[h]:
                    for m_ in modes(h, r_):
                        for x in range(1, W + 1):
                            pose = band_pose(h, r_, bb, x, m_)
                            cands.append((abs(center_x(h, pose) - cx0) + abs(BANDS[bb] - BANDS[bm[h][0]]), pose, (bb, m_)))
            for _, pose, bmm in sorted(cands, key=lambda t: t[0]):
                if fits(h, pose) is not None: pos[h] = pose; bm[h] = bmm; put(h); break
            else: sys.exit(f"no room to re-place {h}")
        print(ref, "moved to", sorted(pins_at(ref, *pos[ref]).values()), "re-placed", sorted(hit), flush=True)
    FIXED = {"SW2", PAIR[0], PAIR[1]} | set(EDGEJ)
    for b_ in FRONT:          # the button goes to the front edge beside the reed
        rc = center_x("SW2", pos["SW2"])
        relocate(b_, [(abs(center_x(b_, front_pose(b_, r_, x)) - rc), front_pose(b_, r_, x)) for r_ in ROTS[b_] for x in range(1, W + 1)], FIXED, btn_ok)
    for j in PWR:             # the battery input moves along its edge, away from the reed
        if pwr_ok(): continue
        take(j); y0 = pos[j][1]
        relocate(j, [(abs(y - y0), (pos[j][0], y, r_)) for r_ in ROTS[j] for y in range(1, H + 1)], FIXED - {j} | set(FRONT), pwr_ok)
# ---- initial legal placement: reed, LEDs and connectors first, then band parts widest first
def place_first(ref, cands):
    for pose in cands:
        if fits(ref, pose) is not None: pos[ref] = pose; put(ref); return True
    return False
def led_cands():
    for o_ in ROTS[PAIR[0]]:
        for x in xs_mid:
            yield (x, LED_Y, o_)
def led_pair_pose(pose):
    x, y, o_ = pose; ddx, ddy = rot(PAIR[2], 0, o_); return (x + ddx, y + ddy, o_)
def width(ref):
    xs = [a for a, _ in offs(ref, ROTS[ref][0]).values()]; return max(xs) - min(xs)
if not KEEP:
    xs_mid = sorted(range(1, W + 1), key=lambda x: abs(x - W / 2))
    r0 = ROTS["SW2"][0]; o = offs("SW2", r0); dy = -min(b for _, b in o.values())
    assert place_first("SW2", [(x, REED_Y + dy, r0) for x in range(1, W + 1)])
    for b_ in FRONT:
        cands = sorted([front_pose(b_, r_, x) for r_ in ROTS[b_] for x in range(1, W + 1)], key=lambda q: abs(q[0] - pos["SW2"][0]))
        for pose in cands:
            pos[b_] = pose
            if btn_ok() and fits(b_, pose) is not None: put(b_); break
        else: sys.exit("button does not fit beside the reed")
    for pose in led_cands():
        Ca, Cb = fits(PAIR[0], pose), fits(PAIR[1], led_pair_pose(pose))
        if Ca is not None and Cb is not None and not (Ca & Cb):
            pos[PAIR[0]] = pose; pos[PAIR[1]] = led_pair_pose(pose); put(PAIR[0]); put(PAIR[1]); break
    else: sys.exit("LEDs do not fit")
    for j, ex in EDGEJ.items():
        y0 = byref[j]["pins"]["1"][1]
        cands = [(ex, y, r) for y in sorted(range(1, H + 1), key=lambda y: abs(y - y0)) for r in ROTS[j]]
        for pose in cands:
            pos[j] = pose
            if pwr_ok() and fits(j, pose) is not None: put(j); break
        else: sys.exit(f"no legal spot for {j}")
    for ref in sorted(band_parts, key=lambda r: (-width(r), r)):
        cands = []
        for b in sorted(range(len(BANDS)), key=lambda b: sum(1 for c in occ if BANDS[b] - 1 <= c[1] <= BANDS[b] + BH + 1)):
            for x in range(1, W + 1):
                for r in ROTS[ref]: cands.append(band_pose(ref, r, b, x, 0) + (b,))
        for c in cands:
            if fits(ref, c[:3]) is not None:
                pos[ref] = c[:3]; bm[ref] = (c[3], 0); put(ref); break
        else: sys.exit(f"no room for {ref}: add a band or widen the board")

# ---- cost: bend-aware MST per net + RUDY congestion
COSTMODEL = E("COST", "bend")       # "router": score a link the way route_neat.py will build it (bridges vs one straight jumper)
RB, RJ, RL, RBEND, RLAM = 1.0, float(E("JB", "2.0")), 0.25, float(E("RBEND", "1.5")), float(E("RLAM", "0.2"))
def linkcost(dx, dy):
    if COSTMODEL != "router": return dx + dy + (BENDW if dx and dy else 0.0)
    if not dx or not dy:
        L = dx + dy; return min(L * RB, RJ + RL * L) + RLAM * L
    return min(dx + dy + RBEND, RJ + RL * dx + dy, RJ + RL * dy + dx, 2 * RJ + RL * (dx + dy)) + RLAM * (dx + dy) + (BENDW if BENDW else 0) * 0.5
def mst(points):
    pts = list(set(points)); n = len(pts)
    if n < 2: return 0.0
    inT = [False] * n; dist = [1e18] * n; dist[0] = 0.0; tot = 0.0
    for _ in range(n):
        u = -1; best = 1e19
        for i in range(n):
            if not inT[i] and dist[i] < best: best = dist[i]; u = i
        inT[u] = True; tot += dist[u]; ux, uy = pts[u]
        for v in range(n):
            if not inT[v]:
                dx, dy = abs(ux - pts[v][0]), abs(uy - pts[v][1])
                w = linkcost(dx, dy)
                if w < dist[v]: dist[v] = w
    return tot
net_of_ref = {}
for n, lst in nets.items():
    for r, _ in lst: net_of_ref.setdefault(r, set()).add(n)
def net_points(n): return [pins_at(r, *pos[r])[k] for r, k in nets[n]]
dens = np.zeros((H + 2, W + 2)); cap = np.full((H + 2, W + 2), 0.9)
def rudy(n, sign):
    pts = net_points(n); xs = [a for a, _ in pts]; ys = [b for _, b in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); w, h = x1 - x0 + 1, y1 - y0 + 1
    dens[y0:y1 + 1, x0:x1 + 1] += sign * (w + h) / (w * h)
def paint(ref, on):
    pins = set(pins_at(ref, *pos[ref]).values())
    for (x, y) in cur[ref]: cap[y, x] = (0.2 if (x, y) in pins else 0.55) if on else 0.9
def cong(): return float(np.sum(np.maximum(0, dens - cap) ** 2))
net_len = {n: mst(net_points(n)) for n in nets}
for n in nets: rudy(n, +1)
for r in pos: paint(r, True)
def total(): return sum(net_len.values()) + BETA * cong()
start_len, start_cong = sum(net_len.values()), cong(); cost = total()

# every pin keeps at least one orthogonal neighbour that is not another net's pin
pinpos = {}
def set_pins(ref, on):
    for k, xy in pins_at(ref, *pos[ref]).items():
        n = pin_nets.get((ref, k))
        if on: pinpos[xy] = n
        elif pinpos.get(xy) == n: del pinpos[xy]
for r in pos: set_pins(r, True)
def access_ok(points):
    for (x, y) in points:
        n = pinpos.get((x, y))
        if n is None: continue
        if not any(1 <= x + dx <= W and 1 <= y + dy <= H and pinpos.get((x + dx, y + dy), n) == n for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))): return False
    return True
def near(points):
    return {(x + dx, y + dy) for (x, y) in points for dx in (-1, 0, 1) for dy in (-1, 0, 1)}

def try_move(prop, newbm):
    """prop: {ref: pose}. Apply if legal and return the undo record, else None."""
    refs = list(prop)
    old = {r: (pos[r], cur[r], bm.get(r)) for r in refs}
    oldpins = set().union(*[set(pins_at(r, *pos[r]).values()) for r in refs])
    for r in refs: paint(r, False); take(r); set_pins(r, False)
    newc = {}
    ok = True
    for r in refs:
        P = pins_at(r, *prop[r]); C = cells(r, P)
        if not inside(C, P) or any(c in occ for c in grow(C)): ok = False; break
        pair = {PAIR[0], PAIR[1]}
        for rr, cc in newc.items():
            if ({r, rr} == pair and C & cc) or ({r, rr} != pair and grow(C) & cc): ok = False; break
        if not ok: break
        newc[r] = C
    if ok:
        for r in refs: pos[r] = prop[r]; cur[r] = newc[r]
        for r in refs:
            for c in cur[r]: occ[c] = r
            paint(r, True); set_pins(r, True)
        for r, v in newbm.items(): bm[r] = v
        newpins = set().union(*[set(pins_at(r, *pos[r]).values()) for r in refs])
        if access_ok(near(newpins | oldpins)) and btn_ok() and pwr_ok(): return old
        undo(old); return None
    for r in refs:
        for c in old[r][1]: occ[c] = r
        paint(r, True); set_pins(r, True)
    return None
def undo(old):
    for r in old: paint(r, False); take(r); set_pins(r, False)
    for r, (p0, c0, b0) in old.items():
        pos[r] = p0; cur[r] = c0
        if b0 is not None: bm[r] = b0
    for r in old:
        for c in cur[r]: occ[c] = r
        paint(r, True); set_pins(r, True)

def propose(T):
    mv = rng.random(); span = max(1, int(round(1 + 10 * T / T0)))
    if mv < 0.06:                                            # slide the reed switch along its edge
        x, y, r = pos["SW2"]
        return {"SW2": (x + rng.randint(-span, span), y, rng.choice(ROTS["SW2"]) if rng.random() < 0.2 else r)}, {}
    if mv < 0.12:                                            # slide the LED pair along the edge
        x, y, o_ = pos[PAIR[0]]; o2 = rng.choice(ROTS[PAIR[0]]) if rng.random() < 0.2 else o_
        p = (x + rng.randint(-span, span), y, o2); return {PAIR[0]: p, PAIR[1]: led_pair_pose(p)}, {}
    if FRONT and 0.17 <= mv < 0.21:                          # slide the button along the front edge (it stays beside the reed)
        b_ = FRONT[0]; x, y, r = pos[b_]; r2 = rng.choice(ROTS[b_]) if rng.random() < 0.2 else r
        return {b_: front_pose(b_, r2, x + rng.randint(-span, span))}, {}
    if mv < 0.17:                                            # slide a connector along its edge (or swap its two pads)
        j = rng.choice(list(EDGEJ)); x, y, r = pos[j]
        return {j: (x, y + rng.randint(-span, span), rng.choice(ROTS[j]) if rng.random() < 0.2 else r)}, {}
    a = rng.choice(band_parts); x, y, r = pos[a]; b, m = bm[a]; cx = center_x(a, pos[a])
    if mv < 0.30:                                            # swap with another band part
        c = rng.choice(band_parts)
        if c == a: return None
        bc, mc = bm[c]; cc = center_x(c, pos[c]); rc = pos[c][2]
        ma = mc if mc in modes(a, r) else 0; mcc = m if m in modes(c, rc) else 0
        return {a: band_pose(a, r, bc, cc, ma), c: band_pose(c, rc, b, cx, mcc)}, {a: (bc, ma), c: (b, mcc)}
    if mv < 0.42:                                            # flip end for end (or turn a transistor round)
        r2 = rng.choice(ROTS[a])
        m2 = m if m in modes(a, r2) else 0
        return {a: band_pose(a, r2, b, cx, m2)}, {a: (b, m2)}
    if mv < 0.47 and rng.random() < MEDIAN:                  # jump towards the median of the pins it connects to
        xs, ys = [], []
        for n in net_of_ref.get(a, ()):
            for rr, k in nets[n]:
                if rr != a: q = pins_at(rr, *pos[rr])[k]; xs.append(q[0]); ys.append(q[1])
        if xs:
            xs.sort(); ys.sort(); mx, my = xs[len(xs) // 2], ys[len(ys) // 2]
            b2 = min(range(len(BANDS)), key=lambda bb: abs(BANDS[bb] + BH / 2 - my) + rng.random() * 3)
            r2 = rng.choice(ROTS[a]); m2 = rng.choice(modes(a, r2))
            return {a: band_pose(a, r2, b2, mx + rng.randint(-2, 2), m2)}, {a: (b2, m2)}
    if mv < 0.52:                                            # move to another band (and maybe hang from its bottom line)
        b2 = rng.randrange(len(BANDS)); m2 = rng.choice(modes(a, r))
        return {a: band_pose(a, r, b2, cx + rng.randint(-span, span), m2)}, {a: (b2, m2)}
    if mv < 0.58:
        m2 = rng.choice(modes(a, r)); return {a: band_pose(a, r, b, cx, m2)}, {a: (b, m2)}
    return {a: band_pose(a, r, b, cx + rng.randint(-span, span), m)}, {}

t0 = time.time(); accepted = 0
for it in range(ITERS):
    T = T0 * (T1 / T0) ** (it / ITERS)
    pr = propose(T)
    if pr is None: continue
    prop, newbm = pr
    if all(prop[r] == pos[r] for r in prop): continue
    aff = set().union(*[net_of_ref.get(r, set()) for r in prop])
    for n in aff: rudy(n, -1)
    old = try_move(prop, newbm)
    if old is None:
        for n in aff: rudy(n, +1)
        continue
    old_len = {n: net_len[n] for n in aff}
    for n in aff: net_len[n] = mst(net_points(n)); rudy(n, +1)
    new_cost = total(); dlt = new_cost - cost
    if dlt <= 0 or rng.random() < math.exp(-dlt / T):
        cost = new_cost; accepted += 1
    else:
        for n in aff: rudy(n, -1)
        undo(old)
        for n in aff: net_len[n] = old_len[n]; rudy(n, +1)
    if it % 25000 == 0:
        print(f"  it {it:6d}  T {T:5.2f}  wire {sum(net_len.values()):7.1f}  congestion {cong():7.2f}  {time.time()-t0:5.0f}s", flush=True)

# ---- polish (greedy detailed placement): every single-part pose in a window, then every pairwise swap, until no gain
def evaluate(prop, newbm):
    aff = set().union(*[net_of_ref.get(r, set()) for r in prop])
    for n in aff: rudy(n, -1)
    old = try_move(prop, newbm)
    if old is None:
        for n in aff: rudy(n, +1)
        return None
    old_len = {n: net_len[n] for n in aff}
    for n in aff: net_len[n] = mst(net_points(n)); rudy(n, +1)
    return old, aff, old_len, total()
def revert(res):
    old, aff, old_len, _ = res
    for n in aff: rudy(n, -1)
    undo(old)
    for n in aff: net_len[n] = old_len[n]; rudy(n, +1)
def candidates(a):
    cx = center_x(a, pos[a])
    if a in band_parts:
        for b2 in range(len(BANDS)):
            for r2 in ROTS[a]:
                for m2 in modes(a, r2):
                    for dx in range(-WIN, WIN + 1): yield {a: band_pose(a, r2, b2, cx + dx, m2)}, {a: (b2, m2)}
    elif a == PAIR[0]:
        for o_ in ROTS[a]:
            for x in range(1, W + 1): p = (x, LED_Y, o_); yield {a: p, PAIR[1]: led_pair_pose(p)}, {}
    elif a == "SW2":
        for r2 in ROTS[a]:
            for x in range(1, W + 1): yield {a: (x, pos[a][1], r2)}, {}
    elif a in FRONT:
        for r2 in ROTS[a]:
            for x in range(1, W + 1): yield {a: front_pose(a, r2, x)}, {}
    elif a in EDGEJ:
        for r2 in ROTS[a]:
            for y in range(1, H + 1): yield {a: (pos[a][0], y, r2)}, {}
WIN = int(E("WIN", "10")); POLISH = int(E("POLISH", "6"))
t1 = time.time(); start_polish = cost
for sweep in range(POLISH):
    gain = 0
    for a in rng.sample(band_parts + [PAIR[0], "SW2"] + list(EDGEJ) + FRONT, len(band_parts) + 2 + len(EDGEJ) + len(FRONT)):
        best = None
        for prop, newbm in candidates(a):
            if all(prop[r] == pos[r] for r in prop): continue
            res = evaluate(prop, newbm)
            if res is None: continue
            c = res[3]; revert(res)
            if c < cost - 1e-9 and (best is None or c < best[0]): best = (c, prop, newbm)
        if best:
            res = evaluate(best[1], best[2]); gain += cost - res[3]; cost = res[3]
    for i, a in enumerate(band_parts):
        for c_ in band_parts[i + 1:]:
            (ba, ma), (bc, mc) = bm[a], bm[c_]; ra, rc = pos[a][2], pos[c_][2]
            prop = {a: band_pose(a, ra, bc, center_x(c_, pos[c_]), mc if mc in modes(a, ra) else 0),
                    c_: band_pose(c_, rc, ba, center_x(a, pos[a]), ma if ma in modes(c_, rc) else 0)}
            res = evaluate(prop, {a: (bc, mc if mc in modes(a, ra) else 0), c_: (ba, ma if ma in modes(c_, rc) else 0)})
            if res is None: continue
            if res[3] < cost - 1e-9: gain += cost - res[3]; cost = res[3]
            else: revert(res)
    print(f"  polish sweep {sweep + 1}: gain {gain:.1f}  cost {cost:.1f}  {time.time()-t1:4.0f}s", flush=True)
    if gain < 1e-6: break

# ---- sanity: margins, bands, edges
bad = [(a, b) for i, a in enumerate(pos) for b in list(pos)[i + 1:] if grow(cur[a]) & cur[b] and {a, b} != {PAIR[0], PAIR[1]}]
assert not bad, bad
for r in band_parts:
    ys = [y for _, y in pins_at(r, *pos[r]).values()]; b, m = bm[r]
    assert (min(ys) == BANDS[b]) if m == 0 else (max(ys) == BANDS[b] + BH), (r, pos[r], bm[r])
assert all(y == REED_Y for _, y in pins_at("SW2", *pos["SW2"]).values())
assert all(y == LED_Y for r in PAIR[:2] for _, y in pins_at(r, *pos[r]).values())
assert pwr_ok(), "battery input too close to the reed"
assert btn_ok() and all(pos[b_] == front_pose(b_, pos[b_][2], pos[b_][0]) for b_ in FRONT)

out = json.loads(json.dumps(d))
for p in out["parts"]:
    P = pins_at(p["ref"], *pos[p["ref"]]); p["pins"] = {k: list(P[k]) for k in p["pins"]}
for net, lst in out["nets"].items():
    for q in lst: q["xy"] = list(pins_at(q["ref"], *pos[q["ref"]])[q["pin"]])
out["wires"] = []; out.pop("routing", None)
out["placement"] = {"algorithm": "row-based simulated annealing (" + ("router-cost MST" if COSTMODEL == "router" else "bend-aware MST") + " + RUDY congestion) + greedy polish", "seed": SEED, "iterations": ITERS,
                    "bands": BANDS, "band_height": BH, "edge": EDGE, "bend_weight": BENDW,
                    "wire_before": round(start_len, 1), "wire_after": round(sum(net_len.values()), 1),
                    "congestion_before": round(start_cong, 2), "congestion_after": round(cong(), 2),
                    "cost_before_polish": round(start_polish, 1), "cost_after": round(cost, 1)}
OUT.write_text(json.dumps(out, indent=1))
print(json.dumps(out["placement"]))
