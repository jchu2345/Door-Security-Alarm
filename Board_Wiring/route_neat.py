#!/usr/bin/env python3
"""Bend-aware router for the neat (row-based) perfboard placement. Same model and rules as
route_perfboard.py, plus every corner in a solder-bridge trail costs BEND, so trails run straight
along rows and columns and only turn where they must.

(Original description of route_perfboard.py follows.)
Re-route the separate-hole perfboard to minimise jumpers and solder work.

Part placement is taken unchanged from Perfboard_Separate_Holes.json. Each net is a tree on the
hole grid built from two kinds of link:
  * solder bridge between orthogonally adjacent holes (copper side)      cost BR per hop
  * straight insulated jumper along a row or column (component side)     cost JB + JL * length
Rules: a hole belongs to one net only; jumper ends never go into a component pad or a hole covered
by a part body, and a hole never holds two wire ends.

Algorithm: PathFinder negotiated congestion (shared holes get rising present/history penalties
until every net is legal), then rip-up-and-reroute: each net is re-routed against the others with
every pin tried as the tree root, keeping strict improvements. Several seeds; best result wins.
Writes Perfboard_Optimized.json in the same format the viewer and verifier read.
"""
import json, heapq, random, sys, time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(__import__("os").environ.get("SRC", str(HERE / "Perfboard_Neat_Placed.json")))
OUT = HERE / "Perfboard_Neat_Routed.json"
SEEDS = int(sys.argv[1]) if len(sys.argv) > 1 else 6
BR, JB, JL = 1.0, float(sys.argv[2]) if len(sys.argv) > 2 else 2.0, 0.25
BEND = float(__import__("os").environ.get("BEND", "1.5"))      # cost of one corner in a solder-bridge trail
ROOTS = int(__import__("os").environ.get("ROOTS", "0"))       # rip-up: try at most this many tree roots per net (0 = every pin)
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else OUT

d = json.loads(SRC.read_text())
W, H = d["cols"], d["rows"]
N = W * H
idx = lambda x, y: (y - 1) * W + (x - 1)
xy = lambda n: (n % W + 1, n // W + 1)

pin_net, nets = {}, defaultdict(list)
for net, pins in d["nets"].items():
    for p in pins:
        n = idx(*p["xy"]); pin_net[n] = net; nets[net].append(n)
nets = {k: sorted(set(v)) for k, v in nets.items() if len(set(v)) > 1}

# Component keep-out on the component side: every part body and pad, drawn on a 0.1-pitch raster.
# Jumpers may not cross it and jumper ends may not sit in it.
RES = 10
blocked_px = set()
def _rect(x0, y0, x1, y1):
    for i in range(int(round(x0 * RES)), int(round(x1 * RES)) + 1):
        for j in range(int(round(y0 * RES)), int(round(y1 * RES)) + 1): blocked_px.add((i, j))
def _disc(cx, cy, r):
    for i in range(int((cx - r) * RES), int((cx + r) * RES) + 2):
        for j in range(int((cy - r) * RES), int((cy + r) * RES) + 2):
            if (i / RES - cx) ** 2 + (j / RES - cy) ** 2 <= r * r: blocked_px.add((i, j))
PAD = 0.55          # pad (0.42) + half the insulated jumper wire
WM = 0.15           # extra clearance of a jumper wire around every body
for p in d["parts"]:
    pins = [tuple(v) for v in p["pins"].values()]
    xs = [a for a, _ in pins]; ys = [b for _, b in pins]; k = p["kind"]
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    for a, b in pins: _disc(a, b, PAD)                      # every pad
    if k in ("R", "D", "C", "Reed"):                          # body lies along the pin line (Reed: 2 mm glass tube)
        w = (0.5 if k == "C" else 0.45) + WM
        if min(ys) == max(ys): _rect(min(xs), cy - w, max(xs), cy + w)      # horizontal part
        else: _rect(cx - w, min(ys), cx + w, max(ys))                       # vertical part
    elif k == "DIP": _rect(min(xs) - PAD, min(ys) - PAD, max(xs) + PAD, max(ys) + PAD)
    elif k == "CP": _disc(cx, cy, (1.25 if p["ref"] == "C6" else 1.0) + WM)
    elif k == "LED": _disc(cx, cy, 1.0 + WM)
    elif k == "NPN": _rect(min(xs) - 0.5 - WM, min(ys) - 0.75 - WM, max(xs) + 0.5 + WM, max(ys) + 0.75 + WM)
    elif k == "TP": _disc(cx, cy, 0.7)                                       # test pin + room for the probe clip
    elif k == "Pot": _rect(min(xs) - 0.9, min(ys) - 1.0, max(xs) + 0.9, max(ys) + 1.0) if min(ys) == max(ys) else _rect(min(xs) - 1.0, min(ys) - 0.9, max(xs) + 1.0, max(ys) + 0.9)
    elif k == "Tact4": h = 6.0 / 2.54 + WM; _rect(cx - h, cy - h, cx + h, cy + h)   # 12 x 12 mm square body around the pin centre, either orientation
    elif k == "J": _rect(min(xs) - 0.65, min(ys) - 0.65, max(xs) + 0.65, max(ys) + 0.65)   # real header body depth + wire
covered = {idx(x, y) for x in range(1, W + 1) for y in range(1, H + 1) if (x * RES, y * RES) in blocked_px} - set(pin_net)
def crosses_part(a, b):
    """True if the straight jumper a->b passes over any component keep-out (end holes excluded)."""
    (x1, y1), (x2, y2) = xy(a), xy(b)
    ln = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5; steps = max(2, int(ln * RES * 2))
    for t in range(steps + 1):
        f = t / steps; px, py = x1 + (x2 - x1) * f, y1 + (y2 - y1) * f
        if ((px - x1) ** 2 + (py - y1) ** 2) < 0.3 ** 2 or ((px - x2) ** 2 + (py - y2) ** 2) < 0.3 ** 2: continue
        if (int(round(px * RES)), int(round(py * RES))) in blocked_px: return True
    return False
can_end = [n not in pin_net and n not in covered for n in range(N)]

nbr = []
for n in range(N):
    x, y = xy(n); l = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if 1 <= x + dx <= W and 1 <= y + dy <= H: l.append(idx(x + dx, y + dy))
    nbr.append(l)
RADIUS = 0   # straight jumpers only: every insulated jumper is exactly horizontal or vertical
jmp = []
for n in range(N):
    x, y = xy(n); l = []
    if can_end[n]:
        for m in range(N):
            if m == n or not can_end[m]: continue
            xx, yy = xy(m); dx, dy = xx - x, yy - y
            if abs(dx) + abs(dy) < 2 or (abs(dx) == 1 and abs(dy) == 1 and False): continue
            ln = (dx * dx + dy * dy) ** 0.5
            if ((dx == 0 or dy == 0) or ln <= RADIUS) and m > n and not crosses_part(n, m): l.append((m, ln))
    jmp.append(l)
for n in range(N):                       # mirror the pair list (computed once per pair above)
    for m, ln in [e for e in jmp[n] if e[0] > n]: jmp[m].append((n, ln))

CROSS = float(__import__("os").environ.get("CROSS", "60"))   # penalty per pair of jumpers that cross / overlap
OJ = []      # jumpers of the other nets while one net is being routed
XC = {}      # per-net cache: candidate jumper -> crossings with OJ
def _o(a, b, c):
    v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); return (v > 0) - (v < 0)
def _on(a, b, c):
    return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])
def seg_cross(a, b, c, e):
    """Two straight jumpers cross, touch or overlap when seen from above."""
    o1, o2, o3, o4 = _o(a, b, c), _o(a, b, e), _o(c, e, a), _o(c, e, b)
    if o1 != o2 and o3 != o4: return True
    return (o1 == 0 and _on(a, b, c)) or (o2 == 0 and _on(a, b, e)) or (o3 == 0 and _on(c, e, a)) or (o4 == 0 and _on(c, e, b))
def xcount(u, v):
    k = (u, v) if u < v else (v, u)
    if k not in XC:
        a, b = xy(u), xy(v); XC[k] = sum(seg_cross(a, b, xy(p), xy(q)) for p, q in OJ)
    return XC[k]
def set_others(routes, net):
    global OJ
    OJ = [e for k, r in routes.items() if k != net and r for e in r[3]]; XC.clear()
def self_cross(j):
    return sum(seg_cross(xy(a), xy(b), xy(c), xy(e)) for i, (a, b) in enumerate(j) for c, e in j[i + 1:])
def full_cost(r):
    """Net cost including crossings with the other nets' jumpers (OJ) and with its own."""
    return true_cost(r) + CROSS * sum(xcount(a, c) for a, c in r[3])

def route_net(net, terms, blocked, occ, hist, pres, root=0, rng=None):
    """Steiner growth: repeatedly connect the cheapest unconnected terminal. Returns (cost, nodes, bridges, jumpers) or None.
    Search state = (hole, arrived by jumper?, axis of the last bridge 0/1=row/2=column): turning costs BEND."""
    tree = {terms[root]}; jends = set(); bridges = []; jumpers = []; todo = set(terms) - tree; cost = 0.0
    def ncost(v):
        return (1 + hist[v]) * (1 + pres * occ[v])
    while todo:
        dist = {}; prev = {}; pq = []
        for n in tree:
            s = (n, 1 if n in jends else 0, 0); dist[s] = 0.0; heapq.heappush(pq, (0.0, s))
        hit = None
        while pq:
            c, s = heapq.heappop(pq)
            if c > dist.get(s, 1e18): continue
            u, vj, ax = s
            if u in todo: hit = s; break
            for v in nbr[u]:
                if v in blocked or (v in pin_net and pin_net[v] != net): continue
                a = 1 if v - u in (1, -1) else 2
                nc = c + BR * (0 if v in tree else ncost(v)) + (BEND if ax and ax != a else 0.0)
                s2 = (v, 0, a)
                if nc < dist.get(s2, 1e18): dist[s2] = nc; prev[s2] = (s, "b"); heapq.heappush(pq, (nc, s2))
            if vj == 0 and can_end[u] and u not in jends:
                for v, ln in jmp[u]:
                    if v in blocked or v in jends: continue
                    nc = c + (JB + JL * ln) * (1 if v in tree else ncost(v)) + CROSS * xcount(u, v)
                    s2 = (v, 1, 0)
                    if nc < dist.get(s2, 1e18): dist[s2] = nc; prev[s2] = (s, "j"); heapq.heappush(pq, (nc, s2))
        if hit is None: return None
        cost += dist[hit]; s = hit
        while s in prev:
            (ps, kind) = prev[s]
            if kind == "b": bridges.append((ps[0], s[0]))
            else: jumpers.append((ps[0], s[0])); jends.add(ps[0]); jends.add(s[0])
            tree.add(s[0]); s = ps
        tree.add(s[0]); todo -= tree
    return cost, tree, bridges, jumpers

def split_segments(r):
    """Break a net tree into segments between branch points / terminals (each a list of links)."""
    _, tree, b, j = r
    adj = defaultdict(list)
    for a, c in b: adj[a].append((c, "b")); adj[c].append((a, "b"))
    for a, c in j: adj[a].append((c, "j")); adj[c].append((a, "j"))
    return adj

def reconnect(net, r, blocked):
    """Remove one segment (path between key nodes) and reconnect the two parts as cheaply as possible."""
    terms = set(nets[net]); best = r; bestc = full_cost(r)
    adj = split_segments(r)
    key = {n for n in adj if n in terms or len(adj[n]) != 2}
    segs, seen = [], set()
    for k in key:
        for v, kind in adj[k]:
            e = frozenset((k, v))
            if e in seen: continue
            path = [(k, v, kind)]; seen.add(e); cur, prev = v, k
            ok = True
            while cur not in key:
                nx = [(w, kd) for w, kd in adj[cur] if w != prev and frozenset((cur, w)) not in seen]
                if not nx: ok = False; break          # loop or duplicate link: skip this segment
                nxt = nx[0]
                seen.add(frozenset((cur, nxt[0]))); path.append((cur, nxt[0], nxt[1])); prev, cur = cur, nxt[0]
            if ok: segs.append(path)
    for seg in segs:
        drop = {frozenset((a, c)) for a, c, _ in seg}
        inner = {a for a, _, _ in seg[1:]}
        b2 = [(a, c) for a, c in r[2] if frozenset((a, c)) not in drop]
        j2 = [(a, c) for a, c in r[3] if frozenset((a, c)) not in drop]
        # components after removal
        g = defaultdict(list)
        for a, c in b2 + j2: g[a].append(c); g[c].append(a)
        nodes = (r[1] - inner)
        start = seg[0][0]; comp = {start}; stack = [start]
        while stack:
            u = stack.pop()
            for w in g[u]:
                if w not in comp: comp.add(w); stack.append(w)
        other = nodes - comp
        if not other: continue
        jends = {x for a, c in j2 for x in (a, c)}
        # Dijkstra from comp to any node of other
        dist, prev, pq = {}, {}, []
        for n in comp:
            s0 = (n, 1 if n in jends else 0, 0); dist[s0] = 0.0; heapq.heappush(pq, (0.0, s0))
        hit = None
        while pq:
            c0, s = heapq.heappop(pq)
            if c0 > dist.get(s, 1e18): continue
            u, vj, ax = s
            if u in other: hit = s; break
            if c0 >= bestc: break
            for v in nbr[u]:
                if v in blocked or (v in pin_net and pin_net[v] != net) or (v in comp): continue
                a = 1 if v - u in (1, -1) else 2
                nc = c0 + BR + (BEND if ax and ax != a else 0.0)
                s1 = (v, 1 if (v in other and v in jends) else 0, a)
                if nc < dist.get(s1, 1e18): dist[s1] = nc; prev[s1] = (s, "b"); heapq.heappush(pq, (nc, s1))
            if vj == 0 and can_end[u] and u not in jends:
                for v, ln in jmp[u]:
                    if v in blocked or v in jends or v in comp: continue
                    s1 = (v, 1, 0); nc = c0 + JB + JL * ln + CROSS * xcount(u, v)
                    if nc < dist.get(s1, 1e18): dist[s1] = nc; prev[s1] = (s, "j"); heapq.heappush(pq, (nc, s1))
        if hit is None: continue
        nb, nj, s1 = list(b2), list(j2), hit; added = {hit[0]}
        while s1 in prev:
            ps, kind = prev[s1]
            (nb if kind == "b" else nj).append((ps[0], s1[0])); added.add(ps[0]); s1 = ps
        cand = (0, (r[1] - inner) | added, nb, nj)
        # a jumper end must not hold two wires
        ends = [x for a, c in nj for x in (a, c)]
        if len(ends) != len(set(ends)): continue
        cc = full_cost(cand)
        if cc < bestc - 1e-9: best, bestc = cand, cc
    return best

def corners(b):
    """Corners in the solder-bridge trails: holes where exactly two bridges meet at a right angle."""
    ax, deg = defaultdict(set), defaultdict(int)
    for a, c in b:
        k = 1 if abs(a - c) == 1 else 2
        ax[a].add(k); ax[c].add(k); deg[a] += 1; deg[c] += 1
    return sum(1 for n in deg if deg[n] == 2 and len(ax[n]) == 2)
def true_cost(r):
    _, _, b, j = r
    return BR * len(b) + BEND * corners(b) + sum(JB + JL * ((xy(a)[0] - xy(c)[0]) ** 2 + (xy(a)[1] - xy(c)[1]) ** 2) ** 0.5 for a, c in j) + CROSS * self_cross(j)

def all_crossings(routes):
    J = [e for r in routes.values() for e in r[3]]
    return sum(seg_cross(xy(a), xy(b), xy(c), xy(e)) for i, (a, b) in enumerate(J) for c, e in J[i + 1:])
def total_cost(routes):
    return sum(BR * len(r[2]) + BEND * corners(r[2]) + sum(JB + JL * ((xy(a)[0] - xy(c)[0]) ** 2 + (xy(a)[1] - xy(c)[1]) ** 2) ** 0.5 for a, c in r[3]) for r in routes.values()) + CROSS * all_crossings(routes)

def solve(seed):
    rng = random.Random(seed)
    order = sorted(nets, key=lambda k: (-len(nets[k]), rng.random()))
    occ = [0] * N; hist = [0.0] * N; routes = {}; pres = 0.5
    for it in range(60):
        for net in order:
            if net in routes:
                for n in routes[net][1]: occ[n] -= 1
            set_others(routes, net)
            r = route_net(net, nets[net], set(), occ, hist, pres)
            if r is None: return None                     # a pin is boxed in: this placement cannot be routed
            routes[net] = r
            for n in r[1]: occ[n] += 1
        over = [n for n in range(N) if occ[n] > 1]
        if not over: break
        for n in over: hist[n] += 0.6
        pres *= 1.6; rng.shuffle(order)
    else:
        return None
    # rip-up and reroute with hard obstacles, trying every root
    owner = {}
    for net, r in routes.items():
        for n in r[1]: owner[n] = net
    best_total = total_cost(routes)
    improved = True; rounds = 0
    while improved and rounds < 8:
        improved = False; rounds += 1
        ns = list(nets); rng.shuffle(ns)
        for net in ns:
            blocked = {n for n, o in owner.items() if o != net}
            set_others(routes, net)
            old = routes[net]; oldc = full_cost(old)
            cand = []
            roots = list(range(len(nets[net])))
            if ROOTS and len(roots) > ROOTS: roots = [0] + rng.sample(roots[1:], ROOTS - 1)
            for root in roots:
                r = route_net(net, nets[net], blocked, [0] * N, [0.0] * N, 0.0, root)
                if r: cand.append((full_cost(r), r))
            if not cand: continue
            c, r = min(cand, key=lambda t: t[0])
            if c >= oldc - 1e-9: r, c = old, oldc
            while True:   # segment reconnection until no gain
                r2 = reconnect(net, r, blocked); c2 = full_cost(r2)
                if c2 >= c - 1e-9: break
                r, c = r2, c2
            if c < oldc - 1e-9:
                for n in old[1]: owner.pop(n, None)
                for n in r[1]: owner[n] = net
                routes[net] = r; improved = True
        best_total = total_cost(routes)
    return best_total, routes

def chains(edges):
    """Split bridge edges into maximal straight-through paths for build steps."""
    adj = defaultdict(list)
    for a, b in edges: adj[a].append(b); adj[b].append(a)
    used = set(); out = []
    starts = [n for n in adj if len(adj[n]) != 2] + list(adj)
    for s in starts:
        for t in adj[s]:
            e = frozenset((s, t))
            if e in used: continue
            path = [s, t]; used.add(e)
            while len(adj[path[-1]]) == 2:
                nxt = [v for v in adj[path[-1]] if frozenset((path[-1], v)) not in used]
                if not nxt: break
                used.add(frozenset((path[-1], nxt[0]))); path.append(nxt[0])
            out.append(path)
    return out

def metrics_from_wires(wires):
    import math
    jumpers = [w for w in wires if not w["bridge"]]
    hops = sum(len(w["copperPath"]) - 1 for w in wires if w["bridge"]) + sum(len(p) - 1 for w in jumpers for p in w.get("paths", []))
    jl = sum(math.dist(w["paths"][0][-1], w["paths"][1][-1]) for w in jumpers)
    segs = [(tuple(w["paths"][0][-1]), tuple(w["paths"][1][-1])) for w in jumpers]
    crossings = sum(seg_cross(a, b, c, e) for i, (a, b) in enumerate(segs) for c, e in segs[i + 1:])
    per = defaultdict(list)
    for w in wires:
        if w["bridge"]:
            cp = [idx(*q) for q in w["copperPath"]]; per[w["net"]] += list(zip(cp, cp[1:]))
    bends = sum(corners(b) for b in per.values())
    return {"jumpers": len(jumpers), "jumper_length_holes": round(jl), "jumper_length_cm": round(jl * 0.254, 1),
            "bridge_hops": hops, "bridge_bends": bends, "jumper_crossings": crossings, "score": round(hops * BR + len(jumpers) * JB + jl * JL, 1)}

t0 = time.time(); best = None
SEED0 = int(__import__("os").environ.get("SEED0", "0"))
for seed in range(SEED0, SEED0 + SEEDS):
    r = solve(seed)
    if r and (best is None or r[0] < best[0]): best = r
    print(f"seed {seed}: {r[0] if r else 'no legal routing'}  (best {best[0] if best else '-'})  {time.time()-t0:.0f}s", flush=True)
if not best: sys.exit("no legal routing found")
total, routes = best
wires = []
for net in sorted(routes):
    _, _, b, j = routes[net]
    for path in chains(b):
        wires.append({"net": net, "a": list(xy(path[0])), "b": list(xy(path[-1])), "bridge": True, "copperPath": [list(xy(n)) for n in path]})
    for a, c in j:
        wires.append({"net": net, "a": list(xy(a)), "b": list(xy(c)), "bridge": False, "paths": [[list(xy(a))], [list(xy(c))]]})
before = metrics_from_wires(d["wires"]); after = metrics_from_wires(wires)
out = dict(d); out["wires"] = wires
out["routing"] = {"algorithm": "bend-aware PathFinder negotiated congestion + rip-up-and-reroute (all roots), %d seeds" % SEEDS,
                  "weights": {"bridge_hop": BR, "bridge_bend": BEND, "jumper": JB, "jumper_per_hole": JL, "jumper_crossing": CROSS}, "before": before, "after": after}
OUT.write_text(json.dumps(out, indent=1))
print(json.dumps({"before": before, "after": after}, indent=1))
