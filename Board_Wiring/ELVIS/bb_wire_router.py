"""Route breadboard jumper wires flat on the board so they never pass over a component.

Every component body and pad is drawn onto a 0.5-pitch grid as a keep-out. Each wire is found with
A* (8 directions, turn penalty, extra cost for running on top of wires already placed) between its two
holes; only the small area around its own end holes is exempt. Off-board flying leads (reed switch,
button, buzzer) are routed from their hole to the board edge the same way. The routes are polylines in
world units (x = column, z = row position), stored on the parts for the 3D viewer.
"""
import heapq, math

RES = 0.5

def _cells_disc(cx, cz, r):
    out = set()
    for i in range(int(math.floor((cx - r) / RES)), int(math.ceil((cx + r) / RES)) + 1):
        for j in range(int(math.floor((cz - r) / RES)), int(math.ceil((cz + r) / RES)) + 1):
            if (i * RES - cx) ** 2 + (j * RES - cz) ** 2 <= r * r: out.add((i, j))
    return out

def _cells_seg(a, b, half):
    """Capsule around segment a-b."""
    out = set(); (x1, z1), (x2, z2) = a, b
    ln = math.hypot(x2 - x1, z2 - z1); n = max(1, int(ln / (RES / 2)))
    for k in range(n + 1):
        f = k / n; out |= _cells_disc(x1 + (x2 - x1) * f, z1 + (z2 - z1) * f, half)
    return out

def _cells_rect(x0, z0, x1, z1):
    return {(i, j) for i in range(int(math.floor(x0 / RES)), int(math.ceil(x1 / RES)) + 1)
            for j in range(int(math.floor(z0 / RES)), int(math.ceil(z1 / RES)) + 1)}

def keepout(parts):
    cells = set()
    for p in parts: cells |= part_cells(p)
    return cells

def collisions(parts):
    """Pairs of on-board components whose outlines overlap."""
    fp = [(p["ref"], part_cells(p)) for p in parts if p["kind"] != "wire" and p.get("off") is None]
    return [(a, b) for i, (a, ca) in enumerate(fp) for b, cb in fp[i + 1:] if ca & cb]

def part_cells(p):
    cells = set()
    for _ in (0,):
        k = p["kind"]
        if k in ("wire",) or p.get("off") is not None: return cells
        W = [tuple(l["w"]) for l in p["leads"]]
        for w in W: cells |= _cells_disc(w[0], w[1], 0.35)
        if k in ("res", "diode", "ccap"):
            a, b = W[0], W[1]; d = math.dist(a, b)
            if d >= 2.6 or k == "ccap": cells |= _cells_seg(a, b, 0.6 if k == "ccap" else 0.55)
            else: cells |= _cells_disc(a[0], a[1], 0.65) | _cells_seg(a, b, 0.3)
            if k == "ccap": cells |= _cells_disc((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 1.0)
        elif k == "ecap":
            m = ((W[0][0] + W[1][0]) / 2, (W[0][1] + W[1][1]) / 2); cells |= _cells_disc(m[0], m[1], (p.get("dia", 5) / 2 / 2.54) + 0.2)
        elif k == "led":
            m = ((W[0][0] + W[1][0]) / 2, (W[0][1] + W[1][1]) / 2); cells |= _cells_disc(m[0], m[1], 1.25)
        elif k == "npn": cells |= _cells_disc(W[1][0], W[1][1], 1.25)
        elif k == "ic":
            xs = [w[0] for w in W]; zs = [w[1] for w in W]; cells |= _cells_rect(min(xs) - 0.55, min(zs) - 0.45, max(xs) + 0.55, max(zs) + 0.45)
        elif k == "pot":
            xs = [w[0] for w in W]; zs = [w[1] for w in W]; cells |= _cells_rect(min(xs) - 1.0, min(zs) - 1.05, max(xs) + 1.0, max(zs) + 1.05)
        elif k == "tact4":
            xs = [w[0] for w in W]; zs = [w[1] for w in W]; cx, cz = sum(xs) / 4, sum(zs) / 4; cells |= _cells_rect(cx - 2.45, cz - 2.45, cx + 2.45, cz + 2.45)
    return cells

DIRS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.42), (1, -1, 1.42), (-1, 1, 1.42), (-1, -1, 1.42)]

def astar(start, goal, blocked, used, bounds, exempt):
    (i0, j0), (i1, j1) = start, goal
    imin, imax, jmin, jmax = bounds
    def h(i, j): return math.hypot(i - i1, j - j1)
    pq = [(h(i0, j0), 0.0, i0, j0, -1)]; best = {(i0, j0, -1): 0.0}; prev = {}
    while pq:
        f, g, i, j, d = heapq.heappop(pq)
        if (i, j) == (i1, j1):
            path = [(i, j)]; s = (i, j, d)
            while s in prev: s = prev[s]; path.append((s[0], s[1]))
            return path[::-1]
        if g > best.get((i, j, d), 1e18): continue
        for k, (di, dj, c) in enumerate(DIRS):
            ni, nj = i + di, j + dj
            if not (imin <= ni <= imax and jmin <= nj <= jmax): continue
            if (ni, nj) in blocked and (ni, nj) not in exempt: continue
            if di and dj and (((i + di, j) in blocked and (i + di, j) not in exempt) or ((i, j + dj) in blocked and (i, j + dj) not in exempt)): continue
            ng = g + c + (0.6 if d not in (-1, k) else 0) + 1.5 * used.get((ni, nj), 0)
            s = (ni, nj, k)
            if ng < best.get(s, 1e18):
                best[s] = ng; prev[s] = (i, j, d); heapq.heappush(pq, (ng + h(ni, nj), ng, ni, nj, k))
    return None

def simplify(cells):
    pts = [cells[0]]
    for k in range(1, len(cells) - 1):
        a, b, c = pts[-1], cells[k], cells[k + 1]
        if (b[0] - a[0]) * (c[1] - b[1]) != (b[1] - a[1]) * (c[0] - b[0]): pts.append(b)
    pts.append(cells[-1])
    return [[round(i * RES, 2), round(j * RES, 2)] for i, j in pts]

def route_layout(L, zmax):
    """Attach p['route'] to wires and p['leadRoutes'] to off-board parts. Returns list of problems."""
    if getattr(L, "part_cells", None):          # exact outlines from the placer (0.2 grid) -> router grid
        blocked = {(int(round(i * 0.2 / RES)), int(round(j * 0.2 / RES))) for f in L.part_cells.values() for i, j in f}
    else:
        blocked = keepout(L.parts)
    used = {}; problems = []
    bounds = (int(-8 / RES), int(66 / RES), int(-3 / RES), int((zmax + 4) / RES))
    cell = lambda w: (int(round(w[0] / RES)), int(round(w[1] / RES)))
    def ex(w, r=0.55): return _cells_disc(w[0], w[1], r)
    def run(a, b, owner):
        exempt = ex(a) | ex(b)
        path = astar(cell(a), cell(b), blocked, used, bounds, exempt)
        if path is None: problems.append(f"{L.key}: no clear route for {owner}"); return [list(a), list(b)]
        for c in path: used[c] = used.get(c, 0) + 1
        bad = [c for c in path if c in blocked and c not in exempt]
        if bad: problems.append(f"{L.key}: {owner} crosses a component")
        pts = simplify(path); pts[0] = list(a); pts[-1] = list(b); return pts
    wires = sorted([p for p in L.parts if p["kind"] == "wire"], key=lambda p: math.dist(p["leads"][0]["w"], p["leads"][1]["w"]))
    for p in wires:
        p["route"] = run(tuple(p["leads"][0]["w"]), tuple(p["leads"][1]["w"]), p["ref"])
    for p in L.parts:
        if p.get("off") is None: continue
        ox, oz = p["off"]; out = []
        for i, l in enumerate(p["leads"]):
            exit_pt = (l["w"][0] + (i - 0.5) * 1.0, zmax + 2.0)       # just past the lower board edge
            out.append(run(tuple(l["w"]), exit_pt, f"{p['ref']} lead {l['pin']}"))
        p["leadRoutes"] = out
    return problems
