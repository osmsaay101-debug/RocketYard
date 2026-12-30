"""
G-338, G-339: broken rock that is made of planes, without the wobbly contour lines and the brushed threads of the first picture.
  T_Mine_Rock      (4 m per tile) cave, workshop, boulders     -> SourceArt/Art/MainIsland/Mine/Textures
  T_Main_Volcano   (4.3 m per tile) the mountain and the rocket's cave -> SourceArt/Art/MainIsland/Nature/Textures
Every stone face is a plane; where planes meet there is an edge, so the relief has creases and no steps. _BC / _N / _ORM (blue = height).

  blender --background --factory-startup --python Tools/Blender/build_rock_tex_g338.py -- [mine] [volcano]      (TERRAIN_TEX=512: quick)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import dorm_detail_kit as kit  # noqa: E402
from build_dorm_fields_g27 import blur, fnoise, hexc, lerp, save_png, sm  # noqa: E402
from build_dorm_terrain_tex_g29 import SIZE, fnoise_stretched, grid, match  # noqa: E402

ART = os.path.join(kit.ROOT, "SourceArt", "Art", "MainIsland")
S = SIZE


def stones(X, Y, cx, cy, seed, steep, lean, jit=0.42):
    """Overlapping blunt stones cut by planes: at every spot the highest plane wins -> height (cells), how near the next plane is, number of the stone"""
    rng = np.random.default_rng(seed)
    jx, jy, up = rng.uniform(-jit, jit, (cy, cx)), rng.uniform(-jit, jit, (cy, cx)), rng.normal(0, 0.22, (cy, cx))
    N = 5                                                                          # planes per stone, their directions and slopes
    ang = rng.uniform(0, 2 * math.pi, (cy, cx, 1)) + np.arange(N) * 2 * math.pi / N + rng.uniform(-0.45, 0.45, (cy, cx, N))
    slope = steep * rng.uniform(0.45, 1.5, (cy, cx, N))
    dep = rng.uniform(0.02, 0.22, (cy, cx, N))
    tx, ty = rng.normal(0, lean, (cy, cx)), rng.normal(0, lean, (cy, cx))
    u, v = X * cx, Y * cy
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    best, second = np.full(X.shape, -9.0, np.float32), np.full(X.shape, -9.0, np.float32)
    who = np.zeros(X.shape, np.float32)
    for oy in range(-2, 3):
        for ox in range(-2, 3):
            gx, gy = (iu + ox) % cx, (iv + oy) % cy
            dx, dy = u - (iu + ox + 0.5 + jx[gy, gx]), v - (iv + oy + 0.5 + jy[gy, gx])
            h = np.full(X.shape, 9.0, np.float32)
            for k in range(N):
                a = ang[gy, gx, k]
                h = np.minimum(h, dep[gy, gx, k] - slope[gy, gx, k] * (dx * np.cos(a) + dy * np.sin(a)))
            h = np.minimum(h, 0.10 + tx[gy, gx] * dx + ty[gy, gx] * dy) + up[gy, gx]
            new = h > best
            second = np.where(new, best, np.maximum(second, h))
            who = np.where(new, ((gy * 131 + gx * 17 + 7) * 0.61803 % 1.0).astype(np.float32), who)
            best = np.where(new, h, best)
    return best.astype(np.float32), (best - second).astype(np.float32), who


def seam(g, cells):
    """The gap between the two highest planes -> distance to their seam in cells, so that a crack is as wide between flat stones as between steep ones"""
    gx, gy = np.roll(g, -1, 1) - np.roll(g, 1, 1), np.roll(g, -1, 0) - np.roll(g, 1, 0)
    return g / np.maximum(blur(np.sqrt(gx * gx + gy * gy), 2.0) * S / 2 / cells, 0.25)


def rock(name, out, tile, seed, dark, light, warm, cold, edge, crackc, mean, beds, rust):
    px = tile / S
    X, Y = grid(S)
    X, Y = np.broadcast_to(X, (S, S)).astype(np.float32), np.broadcast_to(Y, (S, S)).astype(np.float32)
    wx, wy = 0.010 * fnoise(S, 1.6, 1, 14, seed + 1), 0.010 * fnoise(S, 1.6, 1, 14, seed + 2)
    x, y = (X + wx) % 1.0, (Y + wy) % 1.0
    h1, g1, i1 = stones(x, y, 4, 6, seed + 10, 0.62, 0.16)
    h2, g2, i2 = stones((x + 0.004 * fnoise(S, 1.2, 6, 40, seed + 3)) % 1, y, 11, 16, seed + 20, 0.55, 0.20)
    h3, g3, i3 = stones(x, y, 34, 46, seed + 30, 0.5, 0.22)
    h = 0.42 * h1 * tile / 5 + 0.46 * h2 * tile / 13 * (0.35 + 0.65 * sm(fnoise(S, 1, 1, 9, seed + 4), -0.8, 0.5)) + 0.30 * h3 * tile / 40 * sm(fnoise(S, 1, 2, 14, seed + 5), -0.5, 0.9)
    # level beds: the rock steps back a little above each
    rng = np.random.default_rng(seed + 6)
    ed = np.cumsum(rng.uniform(0.6, 1.6, beds))
    ed = ed / ed[-1]
    yw = (Y + 0.022 * fnoise(S, 1.7, 1, 6, seed + 7) + 0.010 * (i2 - 0.5)) % 1.0
    b = np.searchsorted(ed, yw).clip(0, beds - 1)
    lo = np.concatenate([[0], ed[:-1]])[b]
    t = (yw - lo) / (ed[b] - lo)
    under = np.exp(-((yw - lo) * tile / 0.045) ** 2)                               # the shadow gap under the next bed
    hold = sm(fnoise(S, 1.0, 1, 8, seed + 8), -0.7, 0.5)
    h = h + hold * (0.035 * t - 0.040 * under)
    bt = rng.normal(0, 1, beds)[b]
    h = h + 0.0045 * fnoise(S, 1.3, 6, 160, seed + 9) + 0.0013 * fnoise(S, 0.6, 100, 900, seed + 11)
    pits = sm(fnoise(S, 0.5, 60, 260, seed + 12), 1.5, 2.6) * sm(fnoise(S, 1.0, 2, 14, seed + 13), 0.0, 1.0)
    # cracks run along the seams of the big stones and here and there of the middle ones
    c1 = np.exp(-(seam(g1, 5) * tile / 5 / 0.016) ** 2) * sm(fnoise(S, 1.0, 2, 10, seed + 14), -0.5, 0.5)
    c2 = np.exp(-(seam(g2, 13) * tile / 13 / 0.009) ** 2) * sm(fnoise(S, 1.0, 2, 12, seed + 15), 0.5, 1.2)
    crack = np.maximum(c1, 0.8 * c2)
    h = h - 0.026 * crack - 0.004 * pits
    cav = blur(h, max(1, 10 * S / 2048)) - h
    fine = h - blur(h, max(1, 4 * S / 2048))
    big = h - blur(h, max(1, 60 * S / 2048))
    q = blur(h, max(1, 9 * S / 2048))                                              # light from above lies in the picture: the planes read from far away too
    face = np.clip((np.roll(q, 1, 0) - np.roll(q, -1, 0)) / (2 * px) + 0.35 * (np.roll(q, 1, 1) - np.roll(q, -1, 1)) / (2 * px), -0.45, 0.24)
    tone = 0.5 + 0.5 * np.tanh(1.1 * (i1 - 0.5) + 1.0 * (i2 - 0.5) + 0.5 * (i3 - 0.5) + 0.25 * bt + 0.45 * fnoise(S, 1.1, 2, 60, seed + 16) + 9.0 * big)
    col = lerp(hexc(dark), hexc(light), tone)
    col = lerp(col, np.broadcast_to(hexc(warm), col.shape), 0.42 * sm(fnoise(S, 1.1, 1, 14, seed + 17) + 0.5 * bt, 0.2, 1.5))
    col = lerp(col, np.broadcast_to(hexc(cold), col.shape), 0.40 * sm(fnoise(S, 1.1, 1, 14, seed + 18), 0.3, 1.5))
    col = col * (1 + 0.075 * fnoise(S, 0.6, 30, 700, seed + 19))[..., None]
    col = lerp(col, np.broadcast_to(hexc(edge), col.shape), 0.60 * sm(fine, 0.0010, 0.0070) * (1 - crack))                  # worn edges
    col = lerp(col, np.broadcast_to(hexc(crackc), col.shape), np.clip(0.80 * crack + 0.50 * hold * under + 0.35 * pits, 0, 0.90))
    col = col * (1 + 0.62 * face)[..., None]
    seep = sm(fnoise_stretched(S, 1.0, (3, 30), (0, 2.2), seed + 21), 0.9, 2.1) * sm(fnoise(S, 1.0, 1, 8, seed + 22), 0.3, 1.0) * rust
    col = lerp(col, col * hexc("#D08A52") * 1.25, 0.5 * seep)
    occ = np.clip(cav / 0.022, 0, 1)
    col = match(np.clip(col * (1 - 0.42 * occ)[..., None], 0, 1), mean, 0.9)
    rough = 0.85 + 0.05 * fnoise(S, 0.6, 4, 200, seed + 23) + 0.08 * crack - 0.06 * sm(fine, 0.001, 0.007) - 0.08 * seep
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)
    ln = np.sqrt(dx * dx + dy * dy + 1)
    nrm = np.stack([-dx / ln, dy / ln, 1 / ln], -1) * 0.5 + 0.5                     # DirectX
    ao = 1 - occ * 0.75
    hh = np.clip((h - np.percentile(h, 1)) / (np.percentile(h, 99) - np.percentile(h, 1)), 0, 1)
    col = np.clip(col, 0, 1)
    save_png(name + "_BC", col, True, out)
    save_png(name + "_N", nrm, False, out)
    save_png(name + "_ORM", np.stack([ao, np.clip(rough, 0.05, 1), hh], -1), False, out)
    lit = col * np.clip(0.8 + 1.2 * (nrm[..., :1] - 0.5) - 1.0 * (nrm[..., 1:2] - 0.5), 0, 1.4) * ao[..., None]
    save_png("tile2x2_" + name, np.tile(lit, (2, 2, 1))[::2, ::2], True, kit.PREVIEW)
    lin = np.where(col <= 0.04045, col / 12.92, ((col + 0.055) / 1.055) ** 2.4)
    print("[ROCK] %s mean linear %s, grey %.4f" % (name, [round(float(q), 4) for q in lin.reshape(-1, 3).mean(0)], float((lin * [0.35, 0.45, 0.2]).sum(-1).mean())))


if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not want or "mine" in want:
        rock("T_Mine_Rock", os.path.join(ART, "Mine", "Textures"), 4.0, 300, "#635B54", "#A0978B", "#8D7157", "#5F666B", "#C2B8A8", "#352E29", "#857B70", 6, 1.0)
    if not want or "volcano" in want:
        rock("T_Main_Volcano", os.path.join(ART, "Nature", "Textures"), 4.3, 700, "#5C544E", "#A89A88", "#9A7350", "#62625F", "#CDBFAA", "#332B26", "#867867", 8, 0.6)
