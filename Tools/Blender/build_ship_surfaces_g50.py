"""
G-50: the five repeating surfaces of the walk-in ships (numpy only). Tools and conventions of build_dorm_surfaces_g47.py.

  T_ShipK_Deck     2.0 m  14 oak planks, black caulk, butt ends, nails, wear
  T_ShipK_Paint    2.0 m  12 painted boards, chips to wood, cracks, drips
  T_ShipK_Varnish  1.5 m  polished wood, deep grain, scratches, no joints
  T_ShipK_Fabric   0.6 m  weave with fuzz and stains: velvet, canvas, carpet
  T_ShipK_Brass    1.0 m  pale metal, scratches, tarnish

BC is pale, its colour comes from the vertex colour; BC alpha = where the tint applies. N = DirectX. ORM = occlusion, roughness, metal.
U (x) runs along the boards.

  blender -b --python-exit-code 1 --python Tools/Blender/build_ship_surfaces_g50.py -- [names...] [sheet]
"""
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_surfaces_g47 as g  # noqa: E402
from build_dorm_surfaces_g47 import F, band, blur, cracks, flat, half, hollow, mix, normal, patchy, png, rgb, rng, runs, scratches, step  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
g.OUT = OUT = os.path.join(ROOT, "SourceArt", "Art", "Ships", "G50", "Textures")


def save(name, col, h, rough, metres, metal=0.0, alpha=1.0, size=0.010, depth=0.0014):
    n = h.shape[0]
    full = lambda a: np.broadcast_to(np.asarray(a, F), (n, n))
    png("T_ShipK_%s_BC" % name, np.concatenate([np.clip(col, 0, 1), full(alpha)[..., None]], -1))
    png("T_ShipK_%s_N" % name, normal(h, metres))
    png("T_ShipK_%s_ORM" % name, half(np.stack([hollow(h, metres, size, depth), full(np.clip(rough, 0, 1)), full(metal)], -1)))
    print("[SURF] %s mean colour %s rough %.2f" % (name, np.round(col.mean((0, 1)), 2), float(np.mean(rough))))


def boards(n, rows, seed, ends):
    """Row, board number and distances (0..1 across, pixels to the next butt end). ends: positions where a board may stop."""
    r = rng(seed)
    y, x = np.mgrid[0:n, 0:n].astype(F)
    v = y / n * rows
    row = np.floor(v).astype(int)
    across = v - row
    idn, dend = np.zeros((n, n), int), np.full((n, n), 9999.0, F)
    last, cuts = -1, []
    for k in range(rows):
        pick = [e for e in range(len(ends)) if e != last]
        e = int(r.choice(pick))
        last = e
        cx = [ends[e] * n] + ([ends[(e + len(ends) // 2) % len(ends)] * n] if r.random() < 0.35 else [])
        cuts.append(cx)
        m = row[:, 0] == k
        xs = x[0]
        d = np.min([np.minimum(np.abs(xs - c), n - np.abs(xs - c)) for c in cx], 0)
        b = np.zeros(n, int) if len(cx) == 1 else ((xs > min(cx)) & (xs < max(cx))).astype(int)
        idn[m], dend[m] = b + k * 2, d
    return row, across, idn, dend, cuts


def shifted(a, idn, seed):
    """Every board gets another part of the picture."""
    n = a.shape[0]
    r = rng(seed)
    s = r.integers(0, n, (idn.max() + 1, 2))
    y, x = np.mgrid[0:n, 0:n]
    return a[(y + s[idn, 1]) % n, (x + s[idn, 0]) % n]


def grain(n, seed, idn=None, fine=700):
    """Wood along x: rings (with a few knots) and pores, 0..1 each."""
    slow = band(n, 2, 14, seed, 0.9, ax=5, ay=1)
    rings = 0.5 + 0.5 * np.sin(2 * np.pi * (slow * 9 + band(n, 4, 40, seed + 1, 1.2, ax=8) * 1.4))
    pores = band(n, 90, fine, seed + 2, 0.3, ax=26, ay=1)
    if idn is not None:
        rings, pores = shifted(rings, idn, seed + 3), shifted(pores, idn, seed + 4)
    return rings.astype(F), pores.astype(F)


def nails(n, rows, seed, beams, cuts):
    """(discs, rust stains) of two nails per board and beam, and next to the butt ends."""
    r = rng(seed)
    disc, rust = np.zeros((n, n), F), np.zeros((n, n), F)
    px = n / 2.0 / 1000                                   # pixels per mm at 2 m
    for k in range(rows):
        xs = [b * n for b in beams if min(abs(b * n - c) for c in cuts[k]) > 30 * px] + [c + s * 16 * px for c in cuts[k] for s in (-1, 1)]
        for cx in xs:
            for q in (0.24, 0.76):
                cy, cx2 = (k + q + r.normal(0, 0.02)) * n / rows, cx + r.normal(0, 2.0 * px)
                y0, x0 = int(cy), int(cx2)
                w = int(34 * px)
                yy, xx = np.mgrid[y0 - w:y0 + w, x0 - w:x0 + w].astype(F)
                d = np.hypot(yy - cy, xx - cx2) / px
                iy, ix = np.arange(y0 - w, y0 + w) % n, np.arange(x0 - w, x0 + w) % n
                disc[np.ix_(iy, ix)] = np.maximum(disc[np.ix_(iy, ix)], np.clip(4.8 - d, 0, 1))
                st = np.exp(-np.hypot((yy - cy) / 1.0, (xx - cx2) / 2.6) / px / 6) * (0.3 + 0.7 * r.random())
                rust[np.ix_(iy, ix)] = np.maximum(rust[np.ix_(iy, ix)], st)
    return disc, rust


def deck():
    n, m, k = 2048, 2.0, 14
    beams = [0.125, 0.375, 0.625, 0.875]
    row, a, idn, dend, cuts = boards(n, k, 11, beams)
    r = rng(12)
    look = r.random((2 * k + 2, 4)).astype(F)[idn]
    rings, pores = grain(n, 20, idn)
    fine, mid, slow = band(n, 200, 900, 24, 0.3), band(n, 25, 200, 25, 0.8), band(n, 3, 12, 26, 0.8)
    wob = (band(n, 6, 60, 27, 1.0, ax=3) - 0.5) * 1.2
    edge = np.minimum(a, 1 - a) * (m / k * 1000) + wob                                       # mm to the side of the plank
    end = dend * (m * 1000 / n) + (fine - 0.5) * 0.6
    gap = np.maximum(1 - step(edge, 1.7, 2.7), 1 - step(end, 0.9, 1.7))                          # caulk
    tone = rgb("#CDB08A") * (1 - look[..., :1]) + rgb("#B99870") * look[..., :1]
    tone = np.where(look[..., 1:2] > 0.80, rgb("#C4B7A2"), tone) * (0.84 + 0.26 * look[..., 2:3])
    col = tone * (0.86 + 0.20 * rings[..., None]) * (0.80 + 0.30 * pores[..., None]) * (0.96 + 0.08 * fine[..., None]) * (0.92 + 0.14 * slow[..., None])
    # walked grey, dirt along the joints, stains
    walk = step(slow * 0.55 + mid * 0.45, 0.45, 0.85)
    col = mix(col, rgb("#BDB2A0") * (0.80 + 0.30 * pores[..., None]), walk * 0.34)
    side = np.exp(-np.maximum(np.minimum(edge, end * 1.2) - 2.0, 0) / 7) * (0.35 + 0.65 * mid)
    col = mix(col, rgb("#54422F"), side * 0.52)
    stain = step(band(n, 3, 40, 28, 1.0), 0.70, 0.86)
    ring = np.clip(blur(stain, 10) - stain, 0, 1)
    col = mix(col, rgb("#5E4A36"), np.clip(stain * 0.22 + ring * 0.28, 0, 0.5))
    ck = cracks(n, 0, 1, 1)
    r2 = rng(30)
    for _ in range(46):                                                                        # drying cracks along the grain
        x, y, L = r2.random() * n, r2.random() * n, int(60 + 260 * r2.random() ** 2)
        t = np.arange(L)
        yy = y + np.cumsum(r2.normal(0, 0.10, L))
        w = np.sin(np.pi * t / L)
        for o in (0, 1):
            np.maximum.at(ck, (np.floor(yy + o).astype(int) % n, (int(x) + t) % n), (w * (1 if o == 0 else 0.5)).astype(F))
    ck *= step(edge, 6, 10)
    chip, _ = patchy(n, 31, 40, 0.030, 0.02)
    chip *= step(-np.minimum(edge, end), -11, -3)                                               # splintered edges
    col = mix(col, rgb("#D9C09A") * (0.75 + 0.3 * pores[..., None]), chip * 0.75)
    col = mix(col, rgb("#2E241B"), ck * 0.80)
    rub = np.clip(scratches(n, 420, 32, 130, 0.7) + scratches(n, 200, 33, 300, 0.7, 0.0), 0, 1)
    col = mix(col, rgb("#DCC9A8"), rub * 0.30)
    disc, rust = nails(n, k, 34, beams, cuts)
    col = mix(col, rgb("#5B3A24"), rust * 0.55)
    col = mix(col, rgb("#4A3E36") * (0.8 + 0.5 * fine[..., None]), disc * 0.92)
    col = mix(col, rgb("#1D1A18") * (0.8 + 0.5 * mid[..., None]), gap * 0.96)
    crown = -((a - 0.5) * 2) ** 4 * 0.0010
    h = crown + (look[..., 3] - 0.5) * 0.0011 + rings * 0.00025 + pores * 0.00040 + mid * 0.0002 - gap * 0.0022 - ck * 0.0012 - chip * 0.0011 - disc * 0.0006 - rub * 0.00010
    rough = np.clip(0.60 + 0.12 * walk + 0.08 * (pores - 0.5) + side * 0.12 + gap * 0.2 - stain * 0.08 - disc * 0.1, 0, 1)
    save("Deck", col, h, rough, m, alpha=np.clip(1 - gap - disc * 0.6 - rub * 0.25 - chip * 0.5, 0, 1))


def paint():
    n, m, k = 2048, 2.0, 12
    beams = [0.2, 0.533, 0.867]
    row, a, idn, dend, cuts = boards(n, k, 51, beams)
    look = rng(52).random((2 * k + 2, 4)).astype(F)[idn]
    rings, pores = grain(n, 60, idn)
    fine, mid, slow = band(n, 200, 900, 64, 0.3), band(n, 25, 200, 65, 0.8), band(n, 3, 12, 66, 0.8)
    wob = (band(n, 6, 60, 67, 1.0, ax=3) - 0.5) * 1.0
    dy = np.minimum(a, 1 - a) * (m / k * 1000)
    edge, end = dy + wob, dend * (m * 1000 / n) + (fine - 0.5) * 0.5
    gap = np.maximum(1 - step(edge, 0.9, 2.1), (1 - step(end, 0.4, 1.3)) * 0.8)
    brush = band(n, 120, 800, 68, 0.4, ax=18)
    col = flat(n, np.array([0.815, 0.815, 0.81], F)) * (0.93 + 0.12 * look[..., :1]) * (0.94 + 0.10 * slow[..., None]) * (0.965 + 0.06 * brush[..., None]) * (0.97 + 0.05 * mid[..., None])
    # chips: along the board edges, round the ends and in a few open places; longer than high
    c1 = band(n, 10, 60, 70, 0.8, ax=3.2) * 0.62 + band(n, 50, 420, 71, 1.0, ax=2.2) * 0.38
    near = np.exp(-np.maximum(np.minimum(dy, end), 0) / 9)
    area = step(band(n, 2, 6, 72, 0.6), 0.45, 0.85)
    level = 0.915 - near * 0.17 * (0.35 + 0.65 * area) - area * 0.045
    sd = c1 - level
    chip = step(sd, 0.0, 0.012)
    old = step(sd, -0.018, -0.006) * (1 - chip)                                                  # rim of an older coat
    wood = rgb("#A58764") * (0.78 + 0.30 * pores[..., None]) * (0.85 + 0.22 * rings[..., None]) * (0.85 + 0.25 * look[..., 1:2])
    wood = mix(wood, rgb("#8D8478"), step(slow, 0.4, 0.8) * 0.45)
    r2 = rng(73)
    ck = np.zeros((n, n), F)
    for _ in range(330):                                                                       # the coat splits along the grain
        x, y, L = r2.random() * n, r2.random() * n, int(14 + 130 * r2.random() ** 2)
        t = np.arange(L)
        yy = y + np.cumsum(r2.normal(0, 0.14, L))
        np.maximum.at(ck, (np.floor(yy).astype(int) % n, (int(x) + t) % n), (np.sin(np.pi * t / L) * 0.9).astype(F))
    ck *= step(band(n, 2, 8, 74, 0.6), 0.30, 0.65)
    drip = runs(n, 80, 75, 420, 5)
    under = np.clip(blur(np.roll(gap, 14, 0), 1.0, 12) * 0.9, 0, 1) * step(band(n, 20, 120, 76, 0.6, ay=0.4), 0.45, 0.95)
    dirt = step(band(n, 4, 40, 77, 0.9), 0.55, 1.0)
    disc, rust = nails(n, k, 78, beams, cuts)
    rust = np.maximum(rust, blur(np.roll(disc, 22, 0), 2.4, 16) * 1.6)
    grime = np.clip(drip * 0.34 + under * 0.40 + dirt * 0.07, 0, 0.7)
    col = mix(col, rgb("#6D6048"), grime)
    col = mix(col, rgb("#8A5A36"), np.clip(rust, 0, 1) * 0.42)
    col = mix(col, rgb("#C9BFA9"), old * 0.75)
    col = mix(col, wood, chip * 0.96)
    col = mix(col, rgb("#4B3C2C"), np.clip(blur(1 - chip, 1.6) * chip, 0, 1) * 0.5 + ck * 0.62)
    col = mix(col, col * 0.80, disc)
    col = mix(col, rgb("#2B241C") * (0.8 + 0.5 * mid[..., None]), gap * 0.90)
    bead = -np.exp(-np.maximum(edge, 0) / 3.0) * 0.0016                                          # rounded edges
    h = bead + (look[..., 3] - 0.5) * 0.0012 + brush * 0.00016 + pores * chip * 0.0006 - chip * 0.0011 - old * 0.0004 - gap * 0.0022 - ck * 0.0008 + rings * 0.0002 - disc * 0.0002
    rough = np.clip(0.50 + 0.10 * mid + dirt * 0.12 + chip * 0.32 + gap * 0.3 + grime * 0.15 - look[..., 2] * 0.05, 0, 1)
    save("Paint", col, h, rough, m, alpha=np.clip(1 - np.maximum.reduce([chip, gap, old * 0.65, ck * 0.6]), 0, 1) * (1 - np.clip(drip * 0.22 + under * 0.18 + np.clip(rust, 0, 1) * 0.3, 0, 0.5)))


def varnish():
    n, m = 1024, 1.5
    slow0 = band(n, 2, 9, 101, 0.9, ax=4.5, ay=1)
    rings = (0.5 + 0.5 * np.sin(2 * np.pi * (slow0 * 13 + band(n, 4, 50, 102, 1.1, ax=9) * 1.5))).astype(F)
    pores = band(n, 90, 480, 103, 0.2, ax=22)
    dash = step(band(n, 120, 480, 104, 0.0, ax=14), 0.80, 0.97)                                    # short dark pores
    fine, mid, slow = band(n, 120, 480, 105, 0.2), band(n, 15, 120, 106, 0.8), band(n, 2, 8, 107, 0.7)
    flame = band(n, 3, 30, 108, 0.8, ax=0.35, ay=1.0)                                             # silk across the grain
    col = flat(n, rgb("#DDC9B2")) * (0.86 + 0.17 * rings[..., None] ** 0.8) * (0.84 + 0.24 * pores[..., None]) * (0.94 + 0.10 * flame[..., None]) * (0.95 + 0.10 * slow[..., None])
    col = mix(col, rgb("#5C4030"), dash * 0.50)
    hair = np.clip(scratches(n, 170, 109, 80, 0.7), 0, 1)
    cut = np.clip(scratches(n, 14, 110, 80, 0.8), 0, 1)
    col = mix(col, rgb("#E6D7C2"), hair * 0.22)
    col = mix(col, rgb("#B08E68"), cut * 0.35)
    dent, _ = patchy(n, 111, 12, 0.004, 0.02)
    col = mix(col, rgb("#7C5C42"), dent * 0.5)
    dirt = step(band(n, 4, 40, 114, 0.9), 0.62, 1.0)
    col = mix(col, rgb("#4A382A"), dirt * 0.10)
    h = pores * 0.00010 + rings * 0.00008 - dash * 0.00022 - cut * 0.00030 - hair * 0.00004 - dent * 0.0006 + mid * 0.00016
    rough = np.clip(0.24 + 0.09 * mid + 0.05 * fine + dirt * 0.07 + hair * 0.14 + cut * 0.35 + dash * 0.10 + dent * 0.3 + step(slow, 0.6, 0.95) * 0.07, 0, 1)
    save("Varnish", col, h, rough, m, alpha=np.clip(1 - cut * 0.22 - dent * 0.4, 0, 1), depth=0.0006)


def fabric():
    n, m, k = 1024, 0.6, 204
    y, x = np.mgrid[0:n, 0:n].astype(F)
    wx, wy = (band(n, 6, 60, 201, 1.0) - 0.5) * 2.2, (band(n, 6, 60, 202, 1.0) - 0.5) * 2.2
    u, v = (x + wx) / n * k, (y + wy) / n * k
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    over = ((iu + iv) % 2).astype(F)
    fu, fv = u - iu - 0.5, v - iv - 0.5
    r = rng(203)
    tu, tv = r.random(k).astype(F)[iu % k], r.random(k).astype(F)[iv % k]                              # every thread has its own tone
    warp_ = np.sqrt(np.clip(1 - (fu * 2.0) ** 2, 0, 1)) * (0.55 + 0.45 * np.cos(np.pi * fv))
    weft_ = np.sqrt(np.clip(1 - (fv * 2.0) ** 2, 0, 1)) * (0.55 + 0.45 * np.cos(np.pi * fu))
    th = over * warp_ + (1 - over) * weft_
    tone = over * tu + (1 - over) * tv
    fine, mid, slow = band(n, 150, 500, 204, 0.1), band(n, 14, 120, 205, 0.7), band(n, 2, 7, 206, 0.8)
    fuzz = np.clip(scratches(n, 700, 207, 14, 0.6), 0, 1)
    nap = band(n, 5, 40, 208, 0.9)                                                               # pressed and brushed places
    col = flat(n, np.array([0.80, 0.80, 0.80], F)) * (0.80 + 0.24 * th[..., None]) * (0.92 + 0.13 * tone[..., None]) * (0.96 + 0.07 * nap[..., None]) * (0.95 + 0.10 * fine[..., None]) * (0.95 + 0.09 * slow[..., None])
    col = mix(col, rgb("#E2DED6"), fuzz * 0.10)
    stain, _ = patchy(n, 209, 4, 0.05, 0.05)
    ring = np.clip(blur(stain, 9) - stain, 0, 1)
    dirt = step(mid * 0.4 + slow * 0.6, 0.62, 1.0)
    col = mix(col, rgb("#6B5C49"), np.clip(stain * 0.05 + ring * 0.08 + dirt * 0.10, 0, 0.5))
    h = th * 0.00034 + nap * 0.0007 + fuzz * 0.0002 + fine * 0.00012
    save("Fabric", col, h, np.clip(0.88 + 0.06 * (fine - 0.5) - nap * 0.05, 0, 1), m, alpha=1.0, size=0.004, depth=0.0006)


def brass():
    n, m = 1024, 1.0
    fine, mid, slow = band(n, 120, 500, 301, 0.2), band(n, 20, 120, 302, 0.8), band(n, 2, 8, 303, 0.7)
    brush = band(n, 60, 500, 304, 0.2, ax=12)
    col = flat(n, np.array([0.84, 0.83, 0.81], F)) * (0.94 + 0.08 * slow[..., None]) * (0.96 + 0.06 * brush[..., None]) * (0.97 + 0.05 * mid[..., None])
    film = step(band(n, 4, 60, 305, 1.0), 0.40, 1.0)                                              # brown film
    spot, sd = patchy(n, 306, 12, 0.007, 0.03)
    dots, _ = patchy(n, 316, 80, 0.004, 0.02)
    tar = np.clip(spot * 0.85 + dots * 0.8, 0, 1)
    green = step(sd, 0.02, 0.07) * spot
    col = mix(col, rgb("#7A6A54"), film * 0.20)
    col = mix(col, rgb("#4A3D30") * (0.8 + 0.4 * fine[..., None]), tar * 0.72)
    col = mix(col, rgb("#5E7F70"), green * 0.45)
    hair = np.clip(scratches(n, 420, 307, 60, 0.6) + scratches(n, 120, 308, 170, 0.6), 0, 1)
    col = mix(col, rgb("#EFECE4"), hair * 0.35)
    ding = band(n, 8, 40, 309, 0.6)
    h = brush * 0.00004 + mid * 0.00010 + ding * 0.0008 - tar * 0.00012 - hair * 0.00005 + fine * 0.00003
    rough = np.clip(0.25 + 0.10 * film + tar * 0.34 + hair * 0.12 + 0.08 * mid + green * 0.1, 0, 1)
    save("Brass", col, h, rough, m, metal=np.clip(1 - green * 0.6, 0, 1), alpha=np.clip(1 - tar * 0.45 - green * 0.3, 0, 1), depth=0.0008)


ALL = dict(deck=deck, paint=paint, varnish=varnish, fabric=fabric, brass=brass)


def sheet():
    """Contact sheet: every surface as it is, twice repeated, and under three tints and a slanting light."""
    import bpy
    S, rows = 420, []
    tints = dict(Deck=("#FFFFFF", "#8A5A3A", "#6E7A70"), Paint=("#FFFFFF", "#7E1D20", "#1D4A50"), Varnish=("#FFFFFF", "#7A3A20", "#3A1C14"), Fabric=("#FFFFFF", "#8A1626", "#B79B62"), Brass=("#FFFFFF", "#E0B050", "#C77848"))
    lt = np.array([-0.45, 0.55, 0.70]) / np.linalg.norm([-0.45, 0.55, 0.70])
    for name, ts in tints.items():
        pic = {}
        for s in ("BC", "N", "ORM"):
            im = bpy.data.images.load(os.path.join(OUT, "T_ShipK_%s_%s.png" % (name, s)))
            im.colorspace_settings.name = "Non-Color"
            im.alpha_mode = "CHANNEL_PACKED"
            w = im.size[0]
            a = np.empty(w * w * 4, F)
            im.pixels.foreach_get(a)
            pic[s] = a.reshape(w, w, 4)[::-1]
        bc = pic["BC"]
        n = bc.shape[0]
        orm = np.repeat(np.repeat(pic["ORM"], n // pic["ORM"].shape[0], 0), n // pic["ORM"].shape[0], 1)
        N = pic["N"][..., :3] * 2 - 1
        N[..., 1] *= -1
        L = np.clip(N @ lt, 0, 1)[..., None] / lt[2]
        H = lt + np.array([0, 0, 1.0])
        H /= np.linalg.norm(H)
        sp = (np.clip(N @ H, 0, 1) ** (4 + 200 * (1 - orm[..., 1]) ** 3))[..., None] * (1 - orm[..., 1:2]) ** 2 * 0.5
        tiles = []
        for i, t in enumerate(ts):
            c = bc[..., :3] ** 2.2
            tl = np.minimum(rgb(t) ** 2.2 * (1.2 if i else 1), 1)
            c = c * (1 + (tl - 1) * bc[..., 3:4])
            o = np.clip(c * (0.25 + 0.75 * L) * orm[..., :1] + sp * (c if name == "Brass" else 1), 0, 1) ** (1 / 2.2)
            if i == 0:
                big = np.concatenate([np.concatenate([o, o], 1)] * 2, 0)
                k = big.shape[0] // S
                tiles.append(big[:k * S, :k * S].reshape(S, k, S, k, 3).mean((1, 3)))
            crop = o[:S * (n // 1024), :S * (n // 1024)]
            q = n // 1024
            tiles.append(crop.reshape(S, q, S, q, 3).mean((1, 3)))
        rows.append(np.concatenate(tiles, 1))
    g.OUT = os.path.join(ROOT, "Saved", "G50", "ships")
    png("surfaces_sheet", np.concatenate(rows, 0))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for q in want or list(ALL) + ["sheet"]:
        t = time.time()
        sheet() if q == "sheet" else ALL[q]()
        print("[SURF] %s %.1f s" % (q, time.time() - t), flush=True)
