/* Schematic symbol drawings (local coordinates, before rotation) and label placement. */
window.LAB = window.LAB || {};
LAB.symbols = (function () {
  const f = (n) => Math.round(n * 100) / 100;
  const L = (x1, y1, x2, y2, c) => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"${c ? ` class="${c}"` : ""}/>`;
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");

  // local drawings; `id` is used for parts that animate
  const draw = {
    R: () => L(-30, 0, -18, 0) + L(18, 0, 30, 0) + `<rect class="body" x="-18" y="-6.5" width="36" height="13" rx="2.5"/>`,
    RV: () => L(-30, 0, -18, 0) + L(18, 0, 30, 0) + `<rect class="body" x="-18" y="-6.5" width="36" height="13" rx="2.5"/>` +
      L(0, -25, 0, -9) + `<polygon class="solid" points="0,-7 -4,-14 4,-14"/>` + L(-14, 12, 14, -12),
    C: (p, id) => L(0, -25, 0, -4) + L(0, 4, 0, 25) + L(-13, -4, 13, -4) + L(-13, 4, 13, 4) + level(id),
    CP: (p, id) => L(0, -25, 0, -4) + L(0, 5, 0, 25) + `<rect class="body" x="-13" y="-6" width="26" height="3.5"/>` +
      `<path d="M-13,7.5 Q0,2.5 13,7.5"/>` + `<text x="-18" y="-9" style="font:600 11px var(--sans)">+</text>` + level(id),
    D: () => L(-25, 0, -8, 0) + L(8, 0, 25, 0) + `<polygon class="solid" points="-8,-8 -8,8 8,0"/>` + L(8, -8, 8, 8),
    LED: (p, id) => `<circle class="glow" id="glow-${id}" cx="0" cy="0" r="30" fill="url(#${p.color === "red" ? "glowRed" : "glowGreen"})"/>` +
      L(-25, 0, -8, 0) + L(8, 0, 25, 0) + `<polygon class="body" id="ledb-${id}" points="-8,-8 -8,8 8,0"/>` + L(8, -8, 8, 8) +
      `<path d="M-1,-11 L6,-20 M3,-19.5 L6,-20 L6,-17 M5,-9 L12,-18 M9,-17.5 L12,-18 L12,-15"/>`,
    NPN: (p, id) => `<circle class="body qbody" id="q-${id}" cx="2" cy="0" r="18"/>` + L(-30, 0, -8, 0) + L(-8, -11, -8, 11) +
      L(-8, -5, 10, -16) + L(10, -16, 10, -30) + L(-8, 5, 10, 16) + L(10, 16, 10, 30) + `<polygon class="solid" points="10,16 2.5,15.5 6.5,9.5"/>`,
    SW: (p, id) => L(-30, 0, -14, 0) + L(14, 0, 30, 0) + `<circle class="solid" cx="-14" cy="0" r="2.4"/><circle class="solid" cx="14" cy="0" r="2.4"/>` +
      `<g id="act-${id}" class="press">` + L(-17, -7, 17, -7) + L(0, -7, 0, -17) + L(-8, -17, 8, -17) + `</g>`,
    REED: (p, id) => L(-35, 0, -18, 0) + L(18, 0, 35, 0) + `<rect class="body" x="-23" y="-8" width="46" height="16" rx="8" style="fill-opacity:.55"/>` +
      `<path id="reedA-${id}" d="M-18,0 L4,0"/><path id="reedB-${id}" d="M18,0 L-4,0"/>`,
    BAT: () => L(0, -30, 0, -9) + L(0, 11, 0, 30) + L(-15, -9, 15, -9) + L(-8, -3, 8, -3) + L(-15, 3, 15, 3) + L(-8, 9, 8, 9) +
      `<text x="11" y="-14" style="font:600 12px var(--sans)">+</text>`,
    BZ: (p, id) => L(0, -30, 0, -15) + L(0, 15, 0, 30) + `<rect class="body" x="-13" y="-15" width="26" height="30" rx="5"/>` +
      `<path d="M-6,6 L-6,-6 L0,-6 L6,-12 L6,12 L0,6 Z" class="solid"/>` +
      `<g class="sound" id="snd-${id}"><path d="M20,-7 Q25,0 20,7"/><path d="M26,-12 Q34,0 26,12"/><path d="M32,-17 Q43,0 32,17"/></g>` +
      `<text x="-19" y="-18" style="font:600 11px var(--sans)">+</text>`,
    NAND: () => L(-40, -10, -25, -10) + L(-40, 10, -25, 10) + L(26, 0, 45, 0) +
      `<path class="body" d="M-25,-18 H0 A18,18 0 0 1 0,18 H-25 Z"/><circle class="body" cx="22" cy="0" r="4"/>` +
      `<path d="M-16,5 H-8 L-6,-5 H2 M-14,5 L-12,-5 H-4 L-2,5" style="stroke-width:1.2"/>`,
    J: (p) => `<rect class="body" x="-8" y="${-p.d - 9}" width="16" height="${2 * p.d + 18}" rx="3"/>` +
      `<rect class="solid" x="-3.5" y="${-p.d - 3.5}" width="7" height="7"/><rect class="solid" x="-3.5" y="${p.d - 3.5}" width="7" height="7"/>`,
  };
  function level(id) {
    return `<g class="level"><rect class="bg" x="17" y="-14" width="6" height="28" rx="2"/><rect class="fg" id="lvl-${id}" x="17" y="14" width="6" height="0" rx="2"/></g>`;
  }

  // local extents for the hit box
  const ext = { R: [-30, -9, 30, 9], RV: [-30, -27, 30, 14], C: [-14, -25, 24, 25], CP: [-19, -25, 24, 25], D: [-25, -9, 25, 9],
    LED: [-25, -21, 25, 10], NPN: [-30, -30, 21, 30], SW: [-30, -19, 30, 5], REED: [-35, -10, 35, 10], BAT: [-16, -30, 16, 30],
    BZ: [-20, -30, 44, 30], NAND: [-40, -19, 45, 19] };

  function rotBox(b, r, x, y) {
    const pts = [[b[0], b[1]], [b[2], b[1]], [b[0], b[3]], [b[2], b[3]]].map((p) => LAB.layout.rotp(p, r));
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    return [x + Math.min(...xs), y + Math.min(...ys), x + Math.max(...xs), y + Math.max(...ys)];
  }

  // labels in sheet coordinates (never rotated)
  function labels(p, val) {
    const vertical = ["C", "CP", "BAT", "BZ"].includes(p.type) ? !(p.rot === 90 || p.rot === 270) : p.rot === 90 || p.rot === 270;
    const T = (x, y, cls, s, a) => `<text class="${cls}" x="${f(x)}" y="${f(y)}" text-anchor="${a || "middle"}">${esc(s)}</text>`;
    const name = p.ref + (p.unit && p.unit !== "P" && p.unit !== "B" && p.type === "NAND" ? p.unit : "");
    if (p.type === "NAND") return T(p.x - 3, p.y - 24, "ref", name) + T(p.x - 3, p.y + 32, "val", "CD4093");
    if (p.type === "J") return T(p.x + 13, p.y + 4, "ref", p.ref, "start");
    if (p.type === "NPN") return T(p.x + 25, p.y - 2, "ref", p.ref, "start") + T(p.x + 25, p.y + 12, "val", val, "start");
    if (p.type === "LED") return T(p.x - 14, p.y - 2, "ref", p.ref, "end") + T(p.x - 14, p.y + 12, "val", val, "end");
    if (p.type === "BZ") return T(p.x + 18, p.y + 32, "ref", p.ref, "start") + T(p.x + 18, p.y + 45, "val", val, "start");
    if (p.type === "BAT") return T(p.x - 20, p.y - 2, "ref", "9 V", "end") + T(p.x - 20, p.y + 12, "val", val, "end");
    if (vertical) {
      const dx = p.type === "C" || p.type === "CP" ? 28 : p.type === "RV" ? 32 : 14;
      return T(p.x + dx, p.y - 2, "ref", p.ref, "start") + T(p.x + dx, p.y + 12, "val", val, "start");
    }
    return T(p.x, p.y - 13, "ref", p.ref) + T(p.x, p.y + 22, "val", val);
  }

  function partSVG(p, lang) {
    const id = p.id;
    const val = typeof p.val === "object" ? p.val[lang] : (p.val || "");
    if (p.type === "IC") {
      const [x1, y1, x2, y2] = p.box;
      let s = `<rect class="body" x="${x1}" y="${y1}" width="${x2 - x1}" height="${y2 - y1}" rx="4"/>`;
      for (const [num, nm, px, py] of p.pins) {
        let ex, ey, nx, ny, a = "middle", rot = "";
        if (px < x1) { ex = x1; ey = py; nx = x1 + 5; ny = py + 3.5; a = "start"; }
        else if (px > x2) { ex = x2; ey = py; nx = x2 - 5; ny = py + 3.5; a = "end"; }
        else if (py < y1) { ex = px; ey = y1; nx = px; ny = y1 + 13; }
        else { ex = px; ey = y2; nx = px; ny = y2 - 6; }
        s += L(px, py, ex, ey);
        if (y2 - y1 > 70 || px < x1 || px > x2) s += `<text class="pinname" x="${nx}" y="${ny}" text-anchor="${a}"${rot}>${esc(nm)}</text>`;
        const mx = (px + ex) / 2, my = (py + ey) / 2, horiz = py === ey;
        s += `<text class="pinnum" x="${f(horiz ? mx : mx + 4)}" y="${f(horiz ? my - 3 : my + 3)}" text-anchor="${horiz ? "middle" : "start"}">${num}</text>`;
      }
      const title = typeof p.title === "object" ? p.title[lang] : p.title;
      const label = p.ref + (p.unit && p.unit !== "P" ? p.unit : "");
      s += `<text class="ref" x="${(x1 + x2) / 2}" y="${y1 - 8}" text-anchor="middle">${esc(label)} <tspan class="val">${esc(p.val)}</tspan></text>`;
      if (title) s += `<text class="ictitle" x="${(x1 + x2) / 2}" y="${y2 - (y2 - y1 > 100 ? 22 : -16)}" text-anchor="middle">${esc(title)}</text>`;
      const hit = `<rect class="hit" x="${x1 - 22}" y="${y1 - 24}" width="${x2 - x1 + 44}" height="${y2 - y1 + 48}"/>`;
      return { svg: hit + s, box: [x1 - 22, y1 - 24, x2 + 22, y2 + 24] };
    }
    const local = (draw[p.type] || (() => ""))(p, id);
    const e = p.type === "J" ? [-9, -p.d - 9, 9, p.d + 9] : ext[p.type];
    const box = rotBox(e, p.rot || 0, p.x, p.y);
    const hit = `<rect class="hit" x="${f(box[0] - 6)}" y="${f(box[1] - 6)}" width="${f(box[2] - box[0] + 12)}" height="${f(box[3] - box[1] + 12)}"/>`;
    return { svg: hit + `<g transform="translate(${p.x} ${p.y}) rotate(${p.rot || 0})">${local}</g>` + labels(p, val), box };
  }

  return { partSVG };
})();
