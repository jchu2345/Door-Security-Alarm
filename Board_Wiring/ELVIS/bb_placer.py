"""Collision-free hole assignment for breadboard layouts.

Every lead keeps its electrical node (the same 5-hole strip, or the same rail near its planned column),
so the circuit is unchanged. The placer only chooses which hole/row each lead uses so that no two
components' outlines (bodies, bare leads, pads) overlap in plan view. Outlines use real package sizes.
Depth-first search with most-constrained-part-first ordering and backtracking. Wire and flying-lead
ends are assigned afterwards to free holes that are not under any body.
"""
import math

ROWZ = {"a": 3, "b": 4, "c": 5, "d": 6, "e": 7, "f": 10, "g": 11, "h": 12, "i": 13, "j": 14}
RAILZ = {"TP": 0, "TN": 1, "BN": 16, "BP": 17}
TOP, BOT = "abcde", "fghij"
R = 0.2                      # raster resolution in hole pitches
RAIL_WIN = 5                 # a rail lead may move this many columns from its planned column

def _c(x, z): return (int(round(x / R)), int(round(z / R)))

def disc(cx, cz, r):
    out = set()
    for i in range(int(math.floor((cx - r) / R)), int(math.ceil((cx + r) / R)) + 1):
        for j in range(int(math.floor((cz - r) / R)), int(math.ceil((cz + r) / R)) + 1):
            if (i * R - cx) ** 2 + (j * R - cz) ** 2 < r * r: out.add((i, j))
    return out

def capsule(a, b, r):
    out = set(); L = math.dist(a, b); n = max(1, int(L / (R / 2)))
    for k in range(n + 1):
        f = k / n; out |= disc(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, r)
    return out

def orect(c, u, hl, hw):
    """Rectangle centred at c, long axis unit vector u, half length hl, half width hw."""
    out = set(); v = (-u[1], u[0]); ext = math.hypot(hl, hw)
    for i in range(int(math.floor((c[0] - ext) / R)), int(math.ceil((c[0] + ext) / R)) + 1):
        for j in range(int(math.floor((c[1] - ext) / R)), int(math.ceil((c[1] + ext) / R)) + 1):
            dx, dz = i * R - c[0], j * R - c[1]
            if abs(dx * u[0] + dz * u[1]) < hl and abs(dx * v[0] + dz * v[1]) < hw: out.add((i, j))
    return out

BODY = {  # kind -> (body length, half width, min lead distance, max lead distance)
    "res": (2.5, 0.5, 4.0, 10.0),          # flat only, 0.4" (4-hole) bend minimum
    "diode:signal": (1.5, 0.38, 3.0, 8.0),
    "diode:schottky": (2.05, 0.54, 4.0, 8.0),
    "ccap": (2.0, 0.45, 1.0, 3.2),
    "reed": (5.6, 0.42, 8.0, 11.0),     # 14 mm glass + >= 3 mm straight lead each side
}

def footprint(kind, pts, p):
    """Plan-view outline cells of a component whose leads sit at pts (world coords)."""
    cells = set()
    for x, z in pts: cells |= disc(x, z, 0.3)
    if kind in ("res", "diode") and math.dist(*pts) < 2.6:      # stood upright on lead 1, lead 2 folded back
        a, b = pts; cells |= disc(a[0], a[1], 0.6) | capsule(a, b, 0.14)
    elif kind in ("res", "diode", "ccap", "reed"):
        a, b = pts; L = math.dist(a, b); key = kind if kind != "diode" else "diode:" + p.get("dtype", "signal")
        bl, hw, _, _ = BODY[key]; u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        cells |= capsule(a, b, 0.14) | orect(m, u, bl / 2, hw)
    elif kind == "ecap":
        m = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2); cells |= disc(m[0], m[1], p.get("dia", 5) / 2 / 2.54 + 0.05)
    elif kind == "led":
        m = ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2); cells |= disc(m[0], m[1], 1.15)
    elif kind in ("npn", "pot", "hall"):
        a, b = pts[0], pts[-1]; L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        cells |= orect(pts[1], u, {"npn": 0.95, "pot": 1.9, "hall": 0.85}[kind], {"npn": 0.75, "pot": 0.95, "hall": 0.45}[kind])
    elif kind == "ic":
        xs = [q[0] for q in pts]; zs = [q[1] for q in pts]
        cells |= orect(((min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2), (1, 0), (max(xs) - min(xs)) / 2 + 0.45, (max(zs) - min(zs)) / 2 + 0.3)
    elif kind == "tact4":
        xs = [q[0] for q in pts]; zs = [q[1] for q in pts]; cells |= orect((sum(xs) / 4, sum(zs) / 4), (1, 0), 2.36, 2.36)
    return cells

def body_only(kind, pts, p):
    """Cells a wire end may not sit in (the outline minus the component's own pads)."""
    f = footprint(kind, pts, p)
    for x, z in pts: f -= disc(x, z, 0.3)
    return f

class Board:
    def __init__(self, boards): self.z0 = dict(boards)
    def parse(self, loc):
        b, rest = loc.split("|")
        if ":" in rest:
            rail, c = rest.split(":"); return {"b": b, "rail": rail, "col": int(c.rstrip("!")), "fixed": c.endswith("!")}
        half, body = rest[0], rest[1:]; row = body[-1] if body[-1].isalpha() else None
        return {"b": b, "half": half, "col": int(body.rstrip("abcdefghij")), "row": row}
    def holes(self, loc, win=RAIL_WIN):
        """All holes of the electrical node a planned location belongs to: (loc string, x, z, node)."""
        q = self.parse(loc); z0 = self.z0[q["b"]]
        if "rail" in q:
            return [(f"{q['b']}|{q['rail']}:{c}", c, z0 + RAILZ[q["rail"]], f"{q['b']}.{q['rail']}")
                    for c in ([q["col"]] if q.get("fixed") else range(max(1, q["col"] - win), min(63, q["col"] + win) + 1))]
        rows = [q["row"]] if q["row"] else (TOP if q["half"] == "T" else BOT)
        return [(f"{q['b']}|{q['half']}{q['col']}{r}", q["col"], z0 + ROWZ[r], f"{q['b']}.{q['half']}{q['col']}") for r in rows]

def place_layout(L, boards, max_nodes=200000):
    """Rewrite lead 'loc' strings so that no component outlines overlap. Returns list of problems."""
    B = Board(boards); problems = []
    comps = [p for p in L.parts if p["kind"] != "wire" and p.get("off") is None]
    wire_like = [p for p in L.parts if p["kind"] == "wire" or p.get("off") is not None]
    # how many wire / flying-lead ends each strip must still accept
    need = {}
    for p in wire_like:
        for l in p["leads"]:
            if l["loc"].startswith("ELVIS:"): continue
            q = B.parse(l["loc"])
            if "half" in q: need[f"{q['b']}.{q['half']}{q['col']}"] = need.get(f"{q['b']}.{q['half']}{q['col']}", 0) + 1
    cap = {}
    def strip_free(node): return cap.get(node, 5)
    # strips not used by anything: a passive may extend its net into one of them with a short jumper
    taken = set()
    for q0 in L.parts:
        for l in q0["leads"]:
            if l["loc"].startswith("ELVIS:"): continue
            q = B.parse(l["loc"])
            if "half" in q: taken.add(f"{q['b']}.{q['half']}{q['col']}")
    claimed = {}; extra_need = {}
    EXT_WIN, EXT_COST = 6, 3.0
    def strip_holes(node):
        b, rest = node.split("."); return [(h[0], _c(h[1], h[2])) for h in B.holes(f"{b}|{rest}")]
    _sh = {}
    def holes_of(node):
        if node not in _sh: _sh[node] = strip_holes(node)
        return _sh[node]
    _fpc = {}
    def fpt(kind, pts, p):
        key = (kind, tuple(pts), p.get("dtype"), p.get("dia"))
        if key not in _fpc: _fpc[key] = footprint(kind, list(pts), p)
        return _fpc[key]

    def candidates(p):
        k = p["kind"]; opts = [B.holes(l["loc"]) for l in p["leads"]]
        out = []
        if k in ("ic", "tact4"):
            out.append(tuple(o[0] for o in opts))
        elif k in ("npn", "led", "pot", "hall"):
            if all(len(o) == 5 for o in opts):          # all legs in strips: same row for every leg
                for r in range(5): out.append(tuple(o[r] for o in opts))
            else:
                for combo in _product(opts): out.append(combo)
        else:
            key = k if k != "diode" else "diode:" + p.get("dtype", "signal")
            lo, hi = (BODY[key][2], BODY[key][3]) if key in BODY else (0.9, 3.2)   # electrolytic: leads may be bent apart
            for a in opts[0]:
                for b in opts[1]:
                    d = math.dist(a[1:3], b[1:3])
                    if lo - 1e-6 <= d <= hi + 1e-6: out.append((a, b))
            # extension: one lead moves to a free strip nearby, joined to its own strip by a short jumper
            for i in (0, 1):
                q = B.parse(p["leads"][i]["loc"])
                if "half" not in q: continue
                S = f"{q['b']}.{q['half']}{q['col']}"; Sloc = f"{q['b']}|{q['half']}{q['col']}"; z0 = B.z0[q["b"]]
                for col in range(max(1, q["col"] - EXT_WIN), min(63, q["col"] + EXT_WIN) + 1):
                    for half in ("T", "B"):
                        E = f"{q['b']}.{half}{col}"
                        if E in taken: continue
                        for r in (TOP if half == "T" else BOT):
                            eh = (f"{q['b']}|{half}{col}{r}", col, z0 + ROWZ[r], E, S, Sloc, half != q["half"])
                            for oh in opts[1 - i]:
                                d = math.dist(eh[1:3], oh[1:3])
                                if lo - 1e-6 <= d <= hi + 1e-6: out.append((eh, oh) if i == 0 else (oh, eh))
        def cost(c):
            pts = [h[1:3] for h in c]; d = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            skew = 0 if len(pts) != 2 or pts[0][0] == pts[1][0] or pts[0][1] == pts[1][1] else 0.6
            ext = sum(EXT_COST + (0.8 if h[6] else 0) for h in c if len(h) > 4)
            return d + skew + ext
        out.sort(key=cost)
        return out

    cand = {p["ref"]: candidates(p) for p in comps}
    for p in comps:
        if not cand[p["ref"]]: problems.append(f"{L.key}: {p['ref']} has no legal hole combination")
    if problems: return problems
    occ = set(); used = set(); chosen = {}; fp = {}
    def ok(p, c):
        locs = [h[0] for h in c]
        if any(x in used for x in locs) or len(set(locs)) != len(locs): return None
        add = {}
        for h in c:
            node = h[3]
            if ":" in h[0]: continue
            add[node] = add.get(node, 0) + 1
            if len(h) > 4:                                   # extension strip: + jumper end there and at the home strip
                if node in claimed: return None
                add[node] += 1; add[h[4]] = add.get(h[4], 0) + 1
        wire_add = {}
        for h in c:
            if len(h) > 4: wire_add[h[3]] = wire_add.get(h[3], 0) + 1; wire_add[h[4]] = wire_add.get(h[4], 0) + 1
        f = fpt(p["kind"], tuple(h[1:3] for h in c), p)
        if f & occ: return None
        # every strip must keep enough holes that are empty AND not under a body for its wire ends
        mine = {h[0] for h in c}; cover = occ | f
        for node in set(need) | set(extra_need) | set(wire_add):
            want = need.get(node, 0) + extra_need.get(node, 0) + wire_add.get(node, 0)
            if not want: continue
            free = sum(1 for loc, cell in holes_of(node) if loc not in used and loc not in mine and cell not in cover)
            if free < want: return None
        return f, add
    order_fixed = [p for p in comps if p["kind"] in ("ic", "tact4")]
    rest = [p for p in comps if p["kind"] not in ("ic", "tact4")]
    for p in order_fixed:
        r = ok(p, cand[p["ref"]][0])
        if r is None: problems.append(f"{L.key}: fixed part {p['ref']} collides"); return problems
        f, add = r; occ |= f; fp[p["ref"]] = f; chosen[p["ref"]] = cand[p["ref"]][0]
        for h in cand[p["ref"]][0]: used.add(h[0])
        for node, n in add.items(): cap[node] = strip_free(node) - n
    nodes = [0]
    def dfs(remaining):
        nonlocal occ
        if not remaining: return True
        nodes[0] += 1
        if nodes[0] > max_nodes: return False
        best = None
        for p in remaining:                          # most constrained first
            valid = []
            for c in cand[p["ref"]]:
                r = ok(p, c)
                if r: valid.append((c, r))
                if len(valid) > 6: break
            if not valid: return False
            if best is None or len(valid) < len(best[1]): best = (p, valid)
            if len(valid) == 1: break
        p = best[0]
        valid = [(c, r) for c in cand[p["ref"]] for r in [ok(p, c)] if r]      # branch over every legal spot
        rem = [q for q in remaining if q is not p]
        for c, (f, add) in valid:
            occ |= f; fp[p["ref"]] = f; chosen[p["ref"]] = c
            for h in c:
                used.add(h[0])
                if len(h) > 4:
                    claimed[h[3]] = p["ref"]
                    for nd in (h[3], h[4]): extra_need[nd] = extra_need.get(nd, 0) + 1
            for node, n in add.items(): cap[node] = strip_free(node) - n
            if dfs(rem): return True
            occ -= f; del fp[p["ref"]]; del chosen[p["ref"]]
            for h in c:
                used.discard(h[0])
                if len(h) > 4:
                    claimed.pop(h[3], None)
                    for nd in (h[3], h[4]): extra_need[nd] -= 1
            for node, n in add.items(): cap[node] = strip_free(node) + n
        return False
    if not dfs(rest):
        problems.append(f"{L.key}: placer found no collision-free arrangement (searched {nodes[0]} nodes)"); return problems
    # write back component holes; add one extension jumper per moved lead, as the step just before its part
    ext_wires = []
    for p in comps:
        for l, h in zip(p["leads"], chosen[p["ref"]]):
            l["loc"] = h[0]
            if len(h) > 4:
                L.wn += 1; ref = f"W{L.wn}"; b, rest = h[0].split("|"); eloc = f"{b}|{rest[0]}{h[1]}"
                desc = lambda loc: f"{loc.split('|')[0]} col {loc.split('|')[1][1:]} {'top' if loc.split('|')[1][0] == 'T' else 'bottom'}"
                descz = lambda loc: f"{loc.split('|')[0]} 板第 {loc.split('|')[1][1:]} 欄{'上半' if loc.split('|')[1][0] == 'T' else '下半'}"
                w = {"id": ref, "ref": ref, "kind": "wire", "value": "", "role": None, "color": "green", "ext": p["ref"],
                     "leads": [{"pin": "1", "label": "", "loc": h[5]}, {"pin": "2", "label": "", "loc": eloc}],
                     "text": {"en": f"Extension jumper so {p['ref']} can lie flat: joins {desc(h[5])} to {desc(eloc)}.",
                              "zh": f"延伸跳線，讓 {p['ref']} 可以平放：連接 {descz(h[5])} 與 {descz(eloc)}。"}}
                if "zone" in p: w["zone"] = p["zone"]
                L.parts.append(w); ext_wires.append(w)
                k = next(i for i, st in enumerate(L.steps) if st.get("part") == p["ref"])
                st = {"type": "part", "part": ref}
                if "zone" in L.steps[k]: st["zone"] = L.steps[k]["zone"]
                L.steps.insert(k, st)
    wire_like += ext_wires
    # wire / flying-lead ends: free holes, not under any body
    bodies = set()
    for p in comps: bodies |= body_only(p["kind"], [h[1:3] for h in chosen[p["ref"]]], p)
    for p in sorted(wire_like, key=lambda w: w["ref"]):
        ends = []
        for i, l in enumerate(p["leads"]):
            if l["loc"].startswith("ELVIS:"): ends.append(None); continue
            other = p["leads"][1 - i]["loc"] if len(p["leads"]) == 2 else None
            opts = [h for h in B.holes(l["loc"], 12) if h[0] not in used and _c(h[1], h[2]) not in bodies]
            if not opts: problems.append(f"{L.key}: no free hole for {p['ref']} end {l['pin']}"); ends.append(None); continue
            tgt = None
            if other and not other.startswith("ELVIS:"):
                oh = B.holes(other); tgt = (sum(h[1] for h in oh) / len(oh), sum(h[2] for h in oh) / len(oh))
            # prefer the hole nearest the other end; for strips prefer rows away from the centre gap is not needed
            h = min(opts, key=lambda h: (math.dist(h[1:3], tgt) if tgt else 0) + (0.15 * abs(h[1] - B.parse(l["loc"])["col"]) if ":" in h[0] else 0))
            used.add(h[0]); l["loc"] = h[0]; ends.append(h)
    L.bodies_cells = bodies
    L.part_cells = fp
    return problems

def _product(opts):
    out = [()]
    for o in opts: out = [x + (h,) for x in out for h in o]
    return out
