"""Render a KiCad 9 schematic (.kicad_sch) to SVG for the web viewer, without KiCad installed.

Draws library graphics (rectangles, polylines, circles, arcs, pins, text) for every placed symbol,
wires, junctions, labels, no-connect marks and free text. It also rebuilds connectivity from the
geometry (wire ends, T-junctions, pins, same-name labels) and names every wire with the KiCad
netlist net, so the web page can highlight a whole net. The symbol transform (rotation / mirror
convention) is validated by checking that every pin lands on a wire end, junction or other pin.
"""
import math, re, html
from collections import defaultdict

# ---------------- s-expression parser
def parse(text):
    tok = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')
    stack = [[]]
    for m in tok.finditer(text):
        t = m.group(0)
        if t == "(": stack.append([])
        elif t == ")": v = stack.pop(); stack[-1].append(v)
        elif t[0] == '"': stack[-1].append(bytes(t[1:-1], "utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8"))
        else: stack[-1].append(t)
    return stack[0][0]

def kids(node, name): return [c for c in node[1:] if isinstance(c, list) and c and c[0] == name]
def kid(node, name):
    k = kids(node, name); return k[0] if k else None
def f(x): return float(x)

# ---------------- geometry helpers
def lib_xform(at, mirror):
    """Map a library point (y up) to schematic coordinates (y down) for a placed symbol."""
    x0, y0, ang = f(at[1]), f(at[2]), f(at[3]) if len(at) > 3 else 0.0
    a = math.radians(ang)
    c, s = round(math.cos(a)), round(math.sin(a))
    def T(px, py):
        if mirror == "y": px = -px
        if mirror == "x": py = -py
        rx, ry = px * c - py * s, px * s + py * c        # rotate CCW in library (y-up) space
        return (x0 + rx, y0 - ry)                          # then flip y into the sheet
    return T

def P(v): return f"{v:.2f}"

# ---------------- render
def render(sch_path, pin_net):
    root = parse(open(sch_path, encoding="utf-8").read())
    libs = {s[1]: s for s in kids(kid(root, "lib_symbols"), "symbol")}
    out, comps, pins_at, problems = [], {}, defaultdict(list), []
    W = {"body": "#8c1c13", "pin": "#8c1c13", "wire": "#0a7a3b", "text": "#1d2622", "label": "#1d2622", "fill": "#fbf6e0"}

    # --- symbols
    for sym in kids(root, "symbol"):
        lib_id = kid(sym, "lib_id")[1]; lib = libs.get(lib_id)
        if lib is None: problems.append(f"missing lib {lib_id}"); continue
        at = kid(sym, "at"); unit = int(kid(sym, "unit")[1]) if kid(sym, "unit") else 1
        mir = kid(sym, "mirror"); mirror = mir[1] if mir else None
        T = lib_xform(at, mirror)
        props = {p[1]: p for p in kids(sym, "property")}
        ref = props.get("Reference", [None, None, "?"])[2]; val = props.get("Value", [None, None, ""])[2]
        hide_names = any(c[0] == "pin_names" and any(isinstance(z, list) and z[0] == "hide" and z[1] == "yes" for z in c[1:]) for c in lib if isinstance(c, list))
        hide_nums = any(c[0] == "pin_numbers" and any(isinstance(z, list) and z[0] == "hide" and z[1] == "yes" for z in c[1:]) for c in lib if isinstance(c, list))
        g, xs, ys = [], [], []
        def pt(px, py):
            x, y = T(f(px), f(py)); xs.append(x); ys.append(y); return x, y
        short = lib_id.split(":")[1]
        for sub in kids(lib, "symbol"):
            m = re.match(rf"{re.escape(short)}_(\d+)_(\d+)$", sub[1])
            if not m or int(m.group(1)) not in (0, unit) or int(m.group(2)) > 1: continue
            for e in sub[1:]:
                if not isinstance(e, list): continue
                tag = e[0]; fill = kid(e, "fill"); filled = fill is not None and kid(fill, "type") and kid(fill, "type")[1] in ("outline", "background")
                fc = W["body"] if fill is not None and kid(fill, "type") and kid(fill, "type")[1] == "outline" else (W["fill"] if filled else "none")
                if tag == "rectangle":
                    (x1, y1), (x2, y2) = pt(*kid(e, "start")[1:3]), pt(*kid(e, "end")[1:3])
                    g.append(f'<rect x="{P(min(x1,x2))}" y="{P(min(y1,y2))}" width="{P(abs(x2-x1))}" height="{P(abs(y2-y1))}" fill="{fc}" stroke="{W["body"]}" stroke-width="0.254"/>')
                elif tag == "polyline":
                    ps = [pt(*q[1:3]) for q in kids(kid(e, "pts"), "xy")]
                    g.append(f'<polyline points="{" ".join(P(x)+","+P(y) for x, y in ps)}" fill="{fc if fc != W["fill"] else "none"}" stroke="{W["body"]}" stroke-width="0.254" stroke-linejoin="round"/>')
                elif tag == "circle":
                    x, y = pt(*kid(e, "center")[1:3]); r = f(kid(e, "radius")[1]); xs += [x - r, x + r]; ys += [y - r, y + r]
                    g.append(f'<circle cx="{P(x)}" cy="{P(y)}" r="{P(r)}" fill="{fc}" stroke="{W["body"]}" stroke-width="0.254"/>')
                elif tag == "arc":
                    (sx, sy), (mx, my), (ex, ey) = pt(*kid(e, "start")[1:3]), pt(*kid(e, "mid")[1:3]), pt(*kid(e, "end")[1:3])
                    # circle through 3 points
                    d = 2 * (sx * (my - ey) + mx * (ey - sy) + ex * (sy - my))
                    if abs(d) < 1e-9: g.append(f'<line x1="{P(sx)}" y1="{P(sy)}" x2="{P(ex)}" y2="{P(ey)}" stroke="{W["body"]}" stroke-width="0.254"/>'); continue
                    ux = ((sx*sx+sy*sy)*(my-ey)+(mx*mx+my*my)*(ey-sy)+(ex*ex+ey*ey)*(sy-my))/d
                    uy = ((sx*sx+sy*sy)*(ex-mx)+(mx*mx+my*my)*(sx-ex)+(ex*ex+ey*ey)*(mx-sx))/d
                    r = math.hypot(sx-ux, sy-uy)
                    cross = (mx-sx)*(ey-sy)-(my-sy)*(ex-sx); sweep = 1 if cross > 0 else 0
                    g.append(f'<path d="M{P(sx)},{P(sy)} A{P(r)},{P(r)} 0 0 {sweep} {P(ex)},{P(ey)}" fill="none" stroke="{W["body"]}" stroke-width="0.254"/>')
                elif tag == "text" and len(e) > 1:
                    x, y = pt(*kid(e, "at")[1:3])
                    g.append(f'<text x="{P(x)}" y="{P(y)}" font-size="1.27" text-anchor="middle" dominant-baseline="central" fill="{W["text"]}">{html.escape(e[1])}</text>')
                elif tag == "pin":
                    pat = kid(e, "at"); px, py, pa = f(pat[1]), f(pat[2]), f(pat[3]) if len(pat) > 3 else 0
                    L = f(kid(e, "length")[1]) if kid(e, "length") else 2.54
                    dx, dy = math.cos(math.radians(pa)), math.sin(math.radians(pa))
                    (x1, y1), (x2, y2) = pt(px, py), pt(px + dx * L, py + dy * L)
                    num = kid(e, "number")[1] if kid(e, "number") else ""; nm = kid(e, "name")[1] if kid(e, "name") else ""
                    hidden = any(isinstance(z, list) and z[0] == "hide" and z[1] == "yes" for z in e) or "hide" in e
                    if not hidden:
                        g.append(f'<line x1="{P(x1)}" y1="{P(y1)}" x2="{P(x2)}" y2="{P(y2)}" stroke="{W["pin"]}" stroke-width="0.254"/>')
                        if num and not hide_nums and L > 0:
                            mx_, my_ = (x1 + x2) / 2, (y1 + y2) / 2; horiz = abs(x2 - x1) > abs(y2 - y1)
                            g.append(f'<text x="{P(mx_)}" y="{P(my_ - 0.45 if horiz else my_)}" font-size="1.0" text-anchor="middle" {"" if horiz else f"transform=\"rotate(-90 {P(mx_ - 0.45)} {P(my_)})\""} fill="{W["pin"]}">{html.escape(num)}</text>')
                        if nm and nm != "~" and not hide_names and L > 0:
                            ex_, ey_ = x2 + (x2 - x1) / max(L, 1e-6) * 0.6, y2 + (y2 - y1) / max(L, 1e-6) * 0.6
                            anchor = "start" if x2 > x1 + 0.01 else "end" if x2 < x1 - 0.01 else "middle"
                            g.append(f'<text x="{P(ex_)}" y="{P(ey_)}" font-size="1.0" text-anchor="{anchor}" dominant-baseline="central" fill="{W["text"]}">{html.escape(nm.replace("~{", "").replace("}", "̅"))}</text>')
                    pins_at[(round(x1, 2), round(y1, 2))].append((ref, num))
        # visible reference / value
        for key in ("Reference", "Value"):
            p = props.get(key)
            if not p or ref.startswith("#") and key == "Reference": continue
            eff = kid(p, "effects")
            if eff and any(isinstance(z, list) and z[0] == "hide" and z[1] == "yes" for z in eff): continue
            pa = kid(p, "at"); x, y, ang = f(pa[1]), f(pa[2]), f(pa[3]) if len(pa) > 3 else 0
            just = kid(eff, "justify") if eff else None; jl = just[1:] if just else []
            anchor = "start" if "left" in jl else "end" if "right" in jl else "middle"
            base = "hanging" if "top" in jl else "auto" if "bottom" in jl else "central"
            size = f(kid(kid(eff, "font"), "size")[1]) if eff and kid(eff, "font") and kid(kid(eff, "font"), "size") else 1.27
            rot = f' transform="rotate(-90 {P(x)} {P(y)})"' if round(ang) % 180 == 90 else ""
            g.append(f'<text x="{P(x)}" y="{P(y)}" font-size="{P(size)}" text-anchor="{anchor}" dominant-baseline="{base}"{rot} class="{"ref" if key == "Reference" else "val"}" fill="{W["text"]}">{html.escape(p[2])}</text>')
        if not xs: continue
        bb = [min(xs), min(ys), max(xs), max(ys)]
        hit = f'<rect class="hit" x="{P(bb[0]-0.8)}" y="{P(bb[1]-0.8)}" width="{P(bb[2]-bb[0]+1.6)}" height="{P(bb[3]-bb[1]+1.6)}" fill="transparent"/>'
        cls = "sym pwr" if ref.startswith("#") else "sym"
        out.append(f'<g class="{cls}" data-ref="{html.escape(ref)}" data-val="{html.escape(val)}">{hit}{"".join(g)}</g>')
        if not ref.startswith("#"): comps.setdefault(ref, bb)

    # --- connectivity
    wires = [(f(a[1]), f(a[2]), f(b[1]), f(b[2])) for w in kids(root, "wire") for a, b in [kids(kid(w, "pts"), "xy")[:2]]]
    juncs = [(f(kid(j, "at")[1]), f(kid(j, "at")[2])) for j in kids(root, "junction")]
    labels = [(l[1], f(kid(l, "at")[1]), f(kid(l, "at")[2]), f(kid(l, "at")[3]) if len(kid(l, "at")) > 3 else 0) for l in kids(root, "label")]
    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def uni(a, b): parent[find(a)] = find(b)
    key = lambda x, y: (round(x, 2), round(y, 2))
    def on_wire(x, y, w):
        x1, y1, x2, y2 = w
        if abs((x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)) > 0.02: return False
        return min(x1, x2) - 0.01 <= x <= max(x1, x2) + 0.01 and min(y1, y2) - 0.01 <= y <= max(y1, y2) + 0.01
    for i, w in enumerate(wires):
        uni(("w", i), key(w[0], w[1])); uni(("w", i), key(w[2], w[3]))
    points = set(key(x, y) for x, y in juncs) | set(pins_at) | {key(x, y) for _, x, y, _ in labels} | {key(w[0], w[1]) for w in wires} | {key(w[2], w[3]) for w in wires}
    for p in points:
        for i, w in enumerate(wires):
            if on_wire(p[0], p[1], w): uni(("w", i), p)
    byname = defaultdict(list)
    for name, x, y, _ in labels: byname[name].append(key(x, y))
    for name, ks in byname.items():
        for k in ks[1:]: uni(ks[0], k)
    # power symbols (#PWR) join their value name, like global labels
    netname = {}
    for p, lst in pins_at.items():
        for ref, num in lst:
            n = pin_net.get((ref, num))
            if n: netname.setdefault(find(p), n)
    for name, x, y, _ in labels: netname.setdefault(find(key(x, y)), name)
    # check: every visible symbol pin must touch a wire end / wire / other pin
    loose = []
    for p, lst in pins_at.items():
        for ref, num in lst:
            if ref.startswith("#"): continue
            touches = any(on_wire(p[0], p[1], w) for w in wires) or len(lst) > 1
            if not touches and pin_net.get((ref, num)) not in (None, "NO_CONNECT"): loose.append(f"{ref}.{num}")
    if loose: problems.append(f"pins not on a wire: {loose[:10]}")

    for i, (x1, y1, x2, y2) in enumerate(wires):
        n = netname.get(find(("w", i)), "")
        out.append(f'<line class="w" data-net="{html.escape(n)}" x1="{P(x1)}" y1="{P(y1)}" x2="{P(x2)}" y2="{P(y2)}" stroke="{W["wire"]}" stroke-width="0.3" stroke-linecap="round"/>')
    for x, y in juncs:
        out.append(f'<circle class="j" data-net="{html.escape(netname.get(find(key(x, y)), ""))}" cx="{P(x)}" cy="{P(y)}" r="0.55" fill="{W["wire"]}"/>')
    for nc in kids(root, "no_connect"):
        x, y = f(kid(nc, "at")[1]), f(kid(nc, "at")[2]); d = 0.9
        out.append(f'<path d="M{P(x-d)},{P(y-d)} L{P(x+d)},{P(y+d)} M{P(x-d)},{P(y+d)} L{P(x+d)},{P(y-d)}" stroke="#2456b8" stroke-width="0.3"/>')
    for name, x, y, ang in labels:
        rot = f' transform="rotate(-90 {P(x)} {P(y)})"' if round(ang) % 180 == 90 else ""
        anchor = "end" if round(ang) % 360 in (180, 270) else "start"
        out.append(f'<text class="lbl" data-net="{html.escape(name)}" x="{P(x)}" y="{P(y-0.35)}" font-size="1.15" text-anchor="{anchor}"{rot} fill="{W["label"]}">{html.escape(name)}</text>')
    for t in kids(root, "text"):
        at = kid(t, "at"); x, y = f(at[1]), f(at[2])
        eff = kid(t, "effects"); size = f(kid(kid(eff, "font"), "size")[1]) if eff and kid(eff, "font") else 1.27
        lines = t[1].split("\n")
        tsp = "".join(f'<tspan x="{P(x)}" dy="{P(size*1.2) if k else 0}">{html.escape(s)}</tspan>' for k, s in enumerate(lines))
        out.append(f'<text class="note" x="{P(x)}" y="{P(y)}" font-size="{P(size)}" fill="#5d6a64">{tsp}</text>')

    allx = [b for bb in comps.values() for b in (bb[0], bb[2])] + [w[0] for w in wires] + [w[2] for w in wires]
    ally = [b for bb in comps.values() for b in (bb[1], bb[3])] + [w[1] for w in wires] + [w[3] for w in wires]
    vb = [min(allx) - 8, min(ally) - 8, max(allx) - min(allx) + 16, max(ally) - min(ally) + 16]
    named = sum(1 for i in range(len(wires)) if netname.get(find(("w", i))))
    return {"svg": "".join(out), "viewBox": vb, "comps": comps, "problems": problems,
            "stats": {"symbols": len(kids(root, "symbol")), "wires": len(wires), "wires_named": named, "junctions": len(juncs), "labels": len(labels)}}

if __name__ == "__main__":
    import json, sys, xml.etree.ElementTree as ET
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    pn = {}
    for n in ET.parse(root / "verification/KiCad_netlist.xml").iter("net"):
        for nd in n.iter("node"): pn[(nd.get("ref"), nd.get("pin"))] = n.get("name").lstrip("/")
    r = render(root / "Door_Security_Alarm.kicad_sch", pn)
    print(json.dumps(r["stats"]), r["problems"] or "no problems", len(r["svg"]) // 1024, "KB")
    Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/sch.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(map(str, r["viewBox"]))}" style="background:#fff;font-family:sans-serif">{r["svg"]}</svg>')
