"""
Seamless terrain texture sets of the new dorm island (G-29): sea-cliff rock, dry beach sand, wet sand, island grass and a
greyscale macro-variation map. Reuses the numpy helpers of build_dorm_fields_g27 (that file stays untouched).

  blender --background --factory-startup --python Tools/Blender/build_dorm_terrain_tex_g29.py -- cliff beach wet grass macro

Names: cliff beach wet grass macro   (no names = all of them)
Sets are 2048 px (BC sRGB, N DirectX, ORM = AO / roughness / metal) and land in SourceArt/Art/DormIsland/Textures.
2x2 seam previews and 1:1 crops go to the DORM_PREVIEW folder. TERRAIN_TEX=512 makes quick test bakes.
In every picture row 0 is the BOTTOM, so V runs up the cliff and strata stay horizontal.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

import dorm_detail_kit as kit
from build_dorm_fields_g27 import (PI, blur, fnoise, hexc, lerp, save_png, save_set, sm, stamp_lines, stones, wander)

QUICK = int(os.environ.get("TERRAIN_TEX", "0"))
SIZE = QUICK if QUICK else 2048


# ---------------------------------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------------------------------
def grid(n):
    """Pixel centres as tile fractions: x along the columns, y up the picture (row 0 = bottom)."""
    g = (np.arange(n) + 0.5) / n
    return np.meshgrid(g, g)


def fnoise_stretched(n, beta, fx, fy, seed):
    """Wrapping noise limited to the frequency box |fx| in fx[0]..fx[1], |fy| in fy[0]..fy[1] (cycles per tile).
    A narrow fy band with a wide fx band gives streaks that run along the picture's vertical."""
    rng = np.random.default_rng(seed)
    ky = np.abs(np.fft.fftfreq(n)[:, None] * n)
    kx = np.abs(np.fft.rfftfreq(n)[None, :] * n)
    r = np.hypot(kx, ky)
    amp = np.where((kx >= fx[0]) & (kx <= fx[1]) & (ky >= fy[0]) & (ky <= fy[1]), np.maximum(r, 1e-6) ** -beta, 0.0)
    x = np.fft.irfft2(amp * np.exp(2j * PI * rng.random(r.shape)), s=(n, n))
    return ((x - x.mean()) / x.std()).astype(np.float32)


def worley_a(n, cx, cy, seed, warp=None):
    """Wrapping cells on a cx x cy grid (cells are wider than high when cx < cy).
    Returns nearest and second nearest distance in tile fractions, a random number per cell and the offset to the nearest site."""
    rng = np.random.default_rng(seed)
    ox, oy = rng.random((cy, cx)), rng.random((cy, cx))
    idv = rng.random((cy, cx)).astype(np.float32)
    g = (np.arange(n) + 0.5) / n
    gx, gy = np.meshgrid(g * cx, g * cy)
    if warp:
        gx, gy = gx + warp[0], gy + warp[1]
    ix, iy = np.floor(gx).astype(int), np.floor(gy).astype(int)
    f1, f2 = np.full((n, n), 9.0, np.float32), np.full((n, n), 9.0, np.float32)
    ident = np.zeros((n, n), np.float32)
    sx, sy = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            qx, qy = (ix + i) % cx, (iy + j) % cy
            dx, dy = (ix + i + ox[qy, qx] - gx) / cx, (iy + j + oy[qy, qx] - gy) / cy
            d = np.hypot(dx, dy).astype(np.float32)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d))
            ident = np.where(near, idv[qy, qx], ident)
            sx, sy = np.where(near, dx, sx), np.where(near, dy, sy)
            f1 = np.minimum(f1, d)
    return f1, f2, ident, sx, sy


def match(col, target, k=1.0):
    """Scale the picture so its mean colour approaches the target hex colour."""
    m = col.reshape(-1, 3).mean(0)
    return col * (1 + k * (hexc(target) / np.maximum(m, 1e-4) - 1))



def preview_crop(name, rgb, n=1024):
    save_png("crop_" + name, rgb[:n, :n], True, kit.PREVIEW)


def sand_props(h, col, rng, px, count, rmin, rmax, pal):
    """Small rounded pebbles with their own colours."""
    return stones(h, col, rng, count, rmin, rmax, px, pal, 0.4)


def shells(h, col, rng, px, fans, frags, grow=1.0):
    """Shell bits lying on the sand: ribbed fans and flat broken fragments, pale, with a darker rim."""
    S = h.shape[0]
    pal = [hexc(c) for c in ("#F3E8D4", "#EBCDBA", "#DCCBAA", "#FBF4E8", "#E4B9A0")]
    for k in range(fans + frags):
        fan = k < fans
        r = grow * (rng.uniform(0.004, 0.011) if fan else rng.uniform(0.0025, 0.007)) / px
        R = int(r * 1.5 + 3)
        jj, ii = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
        th = rng.uniform(0, 2 * PI)
        u, v = ii * math.cos(th) + jj * math.sin(th), -ii * math.sin(th) + jj * math.cos(th)
        if fan:
            rr = np.hypot(u, v) / r
            ang = np.arctan2(v, u)
            lim = 1 - 0.1 * np.cos(ang * 3 + 1)
            ribs = 0.5 + 0.5 * np.cos(ang * rng.integers(9, 15))
            inside = (v > -0.12 * r) & (rr < lim)
            m = inside * sm(lim - rr, 0.0, 0.12)
            z = (0.0011 * np.sqrt(np.clip(1 - rr * rr, 0, 1)) * (0.75 + 0.25 * ribs) + 0.0004) * m
            shade = 0.92 + 0.12 * ribs
        else:
            sq = rng.uniform(0.3, 0.55)
            rr = np.hypot(u / 1.0, v / sq) / r
            rr = rr * (1 + 0.12 * np.sin(np.arctan2(v, u) * 3 + rng.uniform(0, 6)))
            m = sm(1 - rr, 0.0, 0.2)
            z = (0.0005 + 0.0003 * u / r) * m
            shade = 0.9 + 0.1 * np.cos(rr * 5)
        y0, x0 = rng.integers(0, S, 2)
        yy, xx = np.ix_((np.arange(-R, R + 1) + y0) % S, (np.arange(-R, R + 1) + x0) % S)
        c = pal[rng.integers(0, len(pal))] * rng.uniform(0.9, 1.05)
        rim = sm(1.25 - np.hypot(u, v / (1 if fan else 0.45)) / r, 0.0, 0.5) * (1 - m)
        col[yy, xx] = lerp(col[yy, xx] * (1 - 0.15 * rim)[..., None], (c * shade[..., None]), m)
        h[yy, xx] = np.where(m > 0.02, h[yy, xx] + z, h[yy, xx])


def runs(n, rng, count, length, drift=0.05):
    """Wrapping random walks that run mostly down the picture (water running off the beach)."""
    out = []
    for _ in range(count):
        m = int(length * rng.uniform(0.5, 1.4))
        ang = -PI / 2 + np.cumsum(rng.normal(0, drift, m)) + rng.normal(0, 0.25)
        ang = np.clip(ang, -PI / 2 - 0.9, -PI / 2 + 0.9)
        out.append(np.stack([rng.uniform(0, n) + np.cumsum(np.cos(ang)), rng.uniform(0, n) + np.cumsum(np.sin(ang))], -1))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# T_Dorm_CliffRock: 4 m, layered sea-cliff rock
# ---------------------------------------------------------------------------------------------------------------------
def tile_cliff():
    S, size = SIZE, 4.0
    px, rng = size / S, np.random.default_rng(71)
    X, Y = grid(S)
    # strata lines wander a little: a gentle waviness, plus a faint wobble
    yw = (Y + 0.016 * fnoise(S, 1.5, 1, 7, 1) + 0.004 * fnoise(S, 1.0, 6, 40, 2) + 0.0005 * fnoise(S, 0.6, 30, 200, 3)) % 1.0
    nb = 17
    th = rng.uniform(0.35, 1.9, nb)
    bounds = np.cumsum(th) / th.sum()
    edges = np.concatenate([[bounds[-1] - 1.0], bounds])
    bed = np.minimum(np.searchsorted(bounds, yw, side="right"), nb - 1)
    lo, up = edges[bed], edges[bed + 1]
    d_strata = np.minimum(yw - lo, up - yw) * size                       # metres to the nearest bed boundary
    bed_off = rng.normal(0, 0.02, nb).astype(np.float32)               # hard beds stand out, soft beds recess
    bed_tone = rng.normal(0, 1, nb).astype(np.float32)
    bed_warm = rng.normal(0, 1, nb).astype(np.float32)
    bed_open = rng.uniform(0.3, 1.0, nb).astype(np.float32)             # how open the boundary groove is
    bed_tilt = rng.normal(0, 0.12, nb).astype(np.float32)
    bed_joint = rng.choice([4, 5, 6, 7, 9], nb)
    bed_phase = rng.random(nb).astype(np.float32)
    # steep joints: per bed an integer number of joints per tile (so the picture wraps), slightly slanted
    nj = bed_joint[bed].astype(np.float32)
    jx = nj * (X + 0.012 * fnoise(S, 1.2, 1, 8, 4)) + bed_phase[bed] + bed_tilt[bed] * (yw - lo) * 6.0
    bid = (np.floor(jx).astype(int) % bed_joint[bed]) + bed * 16
    lx = (jx - np.floor(jx)) - 0.5                                       # -0.5..0.5 across the block
    d_joint = (0.5 - np.abs(lx)) / nj * size
    # oblique fractures crossing the beds (angular blocks)
    wp = (0.06 * fnoise(S, 1.2, 1, 8, 5), 0.10 * fnoise(S, 1.2, 1, 8, 6))
    f1, f2, ident, sx, sy = worley_a(S, 5, 9, 7, wp)
    d_frac = (f2 - f1) * 0.5 * size * 0.8
    frac_on = sm(fnoise(S, 1.0, 1, 6, 8), 0.2, 1.1)                    # these fractures show only in places
    d_frac = d_frac + (1 - frac_on) * 0.5
    d_crack = np.minimum(np.minimum(d_joint, d_strata), d_frac)
    openness = (0.45 + 0.55 * sm(fnoise(S, 1.1, 2, 30, 9), -0.8, 0.9))
    joint_on = 0.3 + 0.7 * sm(fnoise(S, 0.8, 3, 40, 10), -0.7, 0.8)
    crack = np.exp(-(d_crack / 0.011) ** 2) * openness
    crack_wide = np.exp(-(d_crack / 0.022) ** 2)
    # surface height: beds, block planes, rounded edges, fractal roughness, ridged facets
    block_off = rng.normal(0, 0.012, nb * 16 + 16).astype(np.float32)[bid]
    block_tilt = rng.normal(0, 0.03, nb * 16 + 16).astype(np.float32)[bid]
    h = bed_off[bed] + block_off + block_tilt * lx
    facet = 1 - np.abs(fnoise(S, 1.6, 3, 40, 12))
    lam = fnoise_stretched(S, 0.7, (0, 3), (25, 200), 37)   # fine horizontal lamination inside the beds
    h = h + 0.008 * fnoise(S, 1.15, 5, 70, 13) + 0.006 * facet + 0.001 * lam + 0.0016 * fnoise(S, 0.9, 50, 400, 14) + 0.0006 * fnoise(S, 0.3, 250, 1024, 15)
    h = h - 0.0085 * (1 - sm(d_crack, 0.0, 0.035)) - 0.036 * crack * joint_on * (0.4 + 0.6 * bed_open[bed])
    # strata grooves: a recess along some bed boundaries
    h = h - 0.02 * np.exp(-(d_strata / 0.009) ** 2) * bed_open[bed] * sm(fnoise(S, 0.9, 2, 25, 16), -1.0, 0.4)
    # chips: pale chipped breaks near cracks
    chip_n = fnoise(S, 0.7, 25, 220, 17) + 0.5 * fnoise(S, 0.3, 120, 600, 18)
    chip = sm(chip_n, 1.3, 2.0) * sm(0.05 - d_crack, 0.0, 0.04)
    h = h - 0.0035 * chip
    # pitting
    g1, _, gid, _, _ = worley_a(S, 190, 190, 19)
    g1 = g1 * 190
    pit = (gid > 0.62) * (1 - sm(g1, 0.04, 0.10 + 0.14 * gid)) * sm(fnoise(S, 0.8, 2, 30, 20), -0.9, 0.3)
    g1b, _, gidb, _, _ = worley_a(S, 70, 70, 21)
    g1b = g1b * 70
    pit2 = (gidb > 0.78) * (1 - sm(g1b, 0.06, 0.14 + 0.2 * gidb)) * sm(fnoise(S, 0.8, 2, 30, 22), -0.4, 0.8)
    h = h - 0.0028 * pit - 0.0045 * pit2
    # colour
    streak = fnoise_stretched(S, 1.0, (4, 70), (0, 1.5), 23)
    base = hexc("#8C7B68")
    tone = 0.5 + 0.5 * np.tanh(0.6 * bed_tone[bed] + 0.5 * block_off / 0.006 * 0.5 + 0.45 * fnoise(S, 1.0, 2, 16, 24) + 0.22 * streak)
    col = lerp(hexc("#6F6050"), hexc("#A19080"), tone)
    warm = hexc("#9A7C5E") - base
    cool = hexc("#807A72") - base
    wv = (bed_warm[bed] * 0.5 + 0.5 * fnoise(S, 1.0, 2, 12, 25))
    col = col + np.where(wv[..., None] > 0, warm, cool) * np.clip(np.abs(wv), 0, 1)[..., None] * 0.3
    fine = fnoise(S, 0.4, 40, 700, 26) + 0.4 * lam
    col = col * (1 + 0.08 * fine + 0.05 * fnoise(S, 0.2, 300, 1024, 27))[..., None]
    col = lerp(col, np.broadcast_to(hexc("#4A3E32"), col.shape), np.clip(0.9 * crack, 0, 1))
    col = lerp(col, np.broadcast_to(hexc("#58493B"), col.shape), 0.5 * np.clip(crack_wide, 0, 1) * (1 - crack))
    col = lerp(col, np.broadcast_to(hexc("#B3A28C"), col.shape), 0.75 * chip)
    col = lerp(col, np.broadcast_to(hexc("#52463A"), col.shape), 0.6 * np.clip(pit + pit2, 0, 1))
    # lighter ledges: upper bed surface catches light along the lower lip of each bed
    col = col * (1 + 0.12 * np.exp(-(((yw - lo) * size - 0.012) / 0.012) ** 2) * bed_open[bed])[..., None]
    # lichen: thin pale spots, rare
    l1, _, lid, _, _ = worley_a(S, 38, 38, 28, (0.35 * fnoise(S, 0.8, 8, 60, 29), 0.35 * fnoise(S, 0.8, 8, 60, 30)))
    l1 = l1 * 38
    ragged = fnoise(S, 0.6, 20, 200, 31)
    lich = (lid > 0.9) * sm(0.14 + 0.2 * lid - l1 + 0.05 * ragged, 0.0, 0.07) * sm(fnoise(S, 0.8, 3, 20, 32), -0.8, 0.5)
    lich *= 1 - 0.7 * sm(fnoise(S, 0.2, 200, 1024, 33), 0.3, 1.2)
    lcol = lerp(hexc("#A9AB93"), hexc("#BDB79B"), np.clip(0.5 + 0.5 * fnoise(S, 0.8, 4, 40, 34), 0, 1))
    col = lerp(col, lcol, 0.8 * lich)
    h = h + 0.0006 * lich
    # large scale light/dark so the tile does not read as one flat tone, then fit the mean to the target
    col = col * (1 + 0.14 * fnoise(S, 1.3, 1, 6, 35) + 0.08 * fnoise(S, 1.0, 6, 40, 38))[..., None]
    occ = np.clip((blur(h, 7) - h) / 0.008, 0, 1)
    col = match(col * (1 - 0.35 * occ)[..., None], "#8C7B68", 0.95)
    col = np.clip(col, 0, 1)
    rough = 0.84 + 0.05 * fnoise(S, 0.5, 4, 200, 36) + 0.08 * crack - 0.06 * chip + 0.06 * lich
    save_set("CliffRock", size, col, h, rough, ao_px=7, ao_k=1.15, bump=1.5)
    preview_crop("CliffRock", col)


# ---------------------------------------------------------------------------------------------------------------------
# T_Dorm_BeachSand: 2.5 m, dry warm sand
# ---------------------------------------------------------------------------------------------------------------------
def tile_beach():
    S, size = SIZE, 2.5
    px, rng = size / S, np.random.default_rng(81)
    X, Y = grid(S)
    # ripples: integer wave counts keep the picture seamless; a strong low-frequency phase warp makes them wander
    warp = 2.4 * fnoise(S, 1.5, 1, 5, 1) + 0.7 * fnoise(S, 1.2, 5, 25, 2)
    p = 2 * PI * (2 * X + 15 * Y) + warp
    prof = np.sin(p) - 0.32 * np.sin(2 * p + 0.8)
    amp = 0.0058 * (0.3 + 0.7 * sm(fnoise(S, 1.1, 1, 4, 3), -1.0, 0.8))
    p2 = 2 * PI * (-3 * X + 29 * Y) + 1.8 * fnoise(S, 1.4, 1, 6, 4)
    ripple = amp * prof + 0.0009 * np.sin(p2) * sm(fnoise(S, 1, 1, 4, 5), -0.5, 0.8)
    grain = 0.0005 * fnoise(S, 0.2, 400, 1024, 6) + 0.0005 * fnoise(S, 0.9, 20, 160, 7) + 0.0016 * fnoise(S, 1.2, 2, 12, 8)
    # shallow foot-scuffed dimples erase the ripples where they lie
    dimple, scuff = np.zeros((S, S), np.float32), np.zeros((S, S), np.float32)
    for _ in range(20):
        a, b = rng.uniform(0.03, 0.055) / px, rng.uniform(0.022, 0.04) / px
        R = int(max(a, b) * 1.7 + 3)
        jj, ii = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
        th = rng.uniform(0, 2 * PI)
        u, v = ii * math.cos(th) + jj * math.sin(th), -ii * math.sin(th) + jj * math.cos(th)
        d = np.hypot(u / a, v / b) * (1 + 0.1 * np.sin(np.arctan2(v, u) * 2 + rng.uniform(0, 6)))
        m = sm(1.0 - d, 0.0, 0.5)
        rim = np.exp(-((d - 1.12) / 0.16) ** 2)
        y0, x0 = rng.integers(0, S, 2)
        yy, xx = np.ix_((np.arange(-R, R + 1) + y0) % S, (np.arange(-R, R + 1) + x0) % S)
        dep = rng.uniform(0.004, 0.008)
        dimple[yy, xx] += dep * (-m * (1 - 0.35 * np.cos(d * 2.4)) + 0.38 * rim)
        scuff[yy, xx] = np.maximum(scuff[yy, xx], m)
    h = ripple * (1 - 0.75 * scuff) + grain + dimple
    # colour: warm pale sand with variation, speckled grains, crests slightly paler than troughs
    tone = sm(0.8 * fnoise(S, 1.0, 1, 12, 9) + 0.5 * fnoise(S, 0.9, 10, 120, 10), -1.6, 1.6)
    col = lerp(hexc("#CDAF78"), hexc("#EBD3A0"), tone)
    col = lerp(col, np.broadcast_to(hexc("#E0C48E"), col.shape), 0.35)
    col = col * (1 + 0.035 * (ripple / 0.0058))[..., None]
    sp = rng.random((S, S)).astype(np.float32)
    spk = fnoise(S, 0.0, 600, 1024, 11)
    col = col * (1 + 0.06 * spk)[..., None]
    col = lerp(col, np.broadcast_to(hexc("#6E5842"), col.shape), 0.55 * (sp < 0.018) * 1.0)     # dark mineral grains
    col = lerp(col, np.broadcast_to(hexc("#FFF6E2"), col.shape), 0.5 * ((sp > 0.987) * 1.0))    # bright quartz grains
    col = lerp(col, np.broadcast_to(hexc("#B9966A"), col.shape), 0.4 * scuff)
    pal = [hexc(c) for c in ("#8F8576", "#B7A88C", "#6F6659", "#A9825E", "#D8CDB6", "#7B6E5C", "#C4B091")]
    pm = sand_props(h, col, rng, px, 300, 0.003, 0.009, pal)
    pm = np.maximum(pm, sand_props(h, col, rng, px, 30, 0.009, 0.018, pal))
    shells(h, col, rng, px, 25, 120, 1.7)
    col = match(col, "#E0C48E", 0.6)
    occ = np.clip((blur(h, 4) - h) / 0.004, 0, 1)
    col = np.clip(col * (1 - 0.3 * occ)[..., None], 0, 1)
    rough = 0.9 + 0.04 * fnoise(S, 0.3, 4, 300, 12) - 0.12 * pm
    save_set("BeachSand", size, col, h, rough, ao_px=5, ao_k=0.8, bump=1.0)
    preview_crop("BeachSand", col)


# ---------------------------------------------------------------------------------------------------------------------
# T_Dorm_WetSand: 2.5 m, dark packed wet sand
# ---------------------------------------------------------------------------------------------------------------------
def tile_wet():
    S, size = SIZE, 2.5
    px, rng = size / S, np.random.default_rng(91)
    X, Y = grid(S)
    # packed and smooth: only the faintest ripples and soft undulation
    p = 2 * PI * (1 * X + 9 * Y) + 2.0 * fnoise(S, 1.5, 1, 4, 1)
    h = 0.0009 * np.sin(p) * sm(fnoise(S, 1.0, 1, 4, 2), -0.3, 1.0) + 0.0014 * fnoise(S, 1.3, 1, 10, 3) + 0.0004 * fnoise(S, 0.7, 20, 200, 4) + 0.00025 * fnoise(S, 0.2, 400, 1024, 5)
    # faint water-run lines: a shallow groove with a thin pale deposit beside it
    rl = stamp_lines(S, runs(S, rng, 60, 700, 0.035), 1.9)
    rl = blur(rl, 0.7)
    rl_side = np.roll(rl, 3, 1)
    h = h - 0.0009 * rl + 0.0005 * rl_side
    # wetness: glossy sheets in places, matt damp elsewhere
    wet = sm(0.9 * fnoise(S, 1.0, 1, 10, 6) + 0.5 * fnoise(S, 0.8, 8, 80, 7), -1.2, 1.2)
    tone = sm(0.8 * fnoise(S, 1.0, 1, 12, 8) + 0.5 * fnoise(S, 0.9, 10, 100, 9), -1.6, 1.6)
    col = lerp(hexc("#7C6642"), hexc("#947A54"), tone)
    col = lerp(col, np.broadcast_to(hexc("#5A4730"), col.shape), 0.3 * wet)
    col = lerp(col, np.broadcast_to(hexc("#B09A74"), col.shape), 0.22 * rl_side + 0.1 * rl)
    sp = rng.random((S, S)).astype(np.float32)
    col = col * (1 + 0.05 * fnoise(S, 0.0, 500, 1024, 10))[..., None]
    col = lerp(col, np.broadcast_to(hexc("#3E3224"), col.shape), 0.5 * (sp < 0.012))
    col = lerp(col, np.broadcast_to(hexc("#CBB890"), col.shape), 0.4 * (sp > 0.992))
    pal = [hexc(c) for c in ("#6E6558", "#8C7E68", "#544B40", "#9A8466", "#B1A58E")]
    pm = sand_props(h, col, rng, px, 200, 0.002, 0.007, pal)
    shells(h, col, rng, px, 14, 20, 1.5)
    col = match(col, "#836B48", 0.7)
    occ = np.clip((blur(h, 4) - h) / 0.0035, 0, 1)
    col = np.clip(col * (1 - 0.3 * occ)[..., None], 0, 1)
    rough = 0.42 - 0.26 * wet + 0.05 * fnoise(S, 0.4, 3, 200, 11) + 0.25 * pm - 0.08 * rl
    save_set("WetSand", size, col, h, rough, ao_px=5, ao_k=0.6, bump=0.9)
    preview_crop("WetSand", col)


# ---------------------------------------------------------------------------------------------------------------------
# T_Dorm_IslandGrass: 2.5 m, lush short grass seen from above
# ---------------------------------------------------------------------------------------------------------------------
def blades(col, hgt, S, rng, bx, by, ang, L, W, top, bend, tone, chunk=8000, nl=64, nw=9, rib=0.1, edge=0.2):
    """Draw curved tapering blades (pixels). Higher blades win; the colour runs from a dark root to a light tip."""
    t = np.linspace(0, 1, nl, dtype=np.float32)
    for c0 in range(0, bx.size, chunk):
        sl = slice(c0, c0 + chunk)
        n = bx[sl].size
        a = ang[sl][:, None] + bend[sl][:, None] * t
        cx = bx[sl][:, None] + L[sl][:, None] * t * np.cos(a)
        cy = by[sl][:, None] + L[sl][:, None] * t * np.sin(a)
        z0 = top[sl][:, None] * np.sin(PI * (0.1 + 0.62 * t))
        xs, ys, zs, ms, cs = [], [], [], [], []
        for q in np.linspace(-1, 1, nw, dtype=np.float32):
            w = W[sl][:, None] * q * (1 - 0.8 * t ** 2.5)
            xs.append((cx - np.sin(a) * w).ravel())
            ys.append((cy + np.cos(a) * w).ravel())
            zs.append((z0 + 0.0004 * (1 - q * q)).ravel())
            m = (0.55 + 0.6 * t) * (1 - edge * q * q) + rib * np.exp(-(q / 0.22) ** 2)
            ms.append(np.broadcast_to(m, cx.shape).ravel())
            cs.append(np.broadcast_to(np.arange(n)[:, None], cx.shape).ravel())
        xs, ys, zs, ms, cs = (np.concatenate(v) for v in (xs, ys, zs, ms, cs))
        o = np.argsort(zs, kind="stable")
        xi, yi = np.floor(xs[o]).astype(int) % S, np.floor(ys[o]).astype(int) % S
        z = np.maximum(zs[o], 0.0012)
        ok = z >= hgt[yi, xi]
        xi, yi, z = xi[ok], yi[ok], z[ok]
        col[yi, xi] = tone[sl][cs[o][ok]] * ms[o][ok][:, None]
        hgt[yi, xi] = z


def tile_grass():
    S, size = SIZE, 2.5
    px, rng = size / S, np.random.default_rng(101)
    sc = S / 2048.0
    # earth between the blades
    soil_n = fnoise(S, 0.5, 40, 800, 1) + 0.6 * fnoise(S, 1.0, 4, 40, 2)
    col = lerp(hexc("#3A2C1E"), hexc("#5A4630"), sm(soil_n, -1.5, 1.5))
    hgt = (0.0006 * fnoise(S, 0.5, 40, 800, 3)).astype(np.float32)
    # low-frequency fields: where the grass is yellow-green, dry, thin
    yel = fnoise(S, 1.1, 2, 14, 4)
    sample = lambda f, x, y: f[(y.astype(int)) % S, (x.astype(int)) % S]
    pal = np.stack([hexc(c) for c in ("#6FA24A", "#5E9440", "#7DB04F", "#4C7F33", "#86B852", "#689B45", "#3E6B2B")])
    wgt = np.array([3.0, 2.5, 1.8, 1.5, 1.0, 2.2, 0.8])
    wgt /= wgt.sum()

    def tones(x, y, n, dark=1.0, brighten=1.0):
        c = pal[rng.choice(len(pal), n, p=wgt)]
        y_g = sm(sample(yel, x, y) + rng.normal(0, 0.35, n), 0.2, 1.7)[:, None]
        c = lerp(c, np.broadcast_to(hexc("#A2BB52"), c.shape), 0.55 * y_g)
        return c * (rng.uniform(0.82, 1.18, n)[:, None] * dark * brighten)

    # 1) dense dark under-layer
    n1 = int(52000 * sc * sc)
    bx, by = rng.uniform(0, S, n1), rng.uniform(0, S, n1)
    blades(col, hgt, S, rng, bx, by, rng.uniform(0, 2 * PI, n1), rng.uniform(26, 44, n1) * sc, rng.uniform(1.3, 1.9, n1) * sc,
           rng.uniform(0.007, 0.013, n1), rng.normal(0, 0.45, n1), tones(bx, by, n1, 0.62))
    # 2) clumps: blades fan out from a base, clumps are culled where the earth shows through
    cn = 38
    gx, gy = np.meshgrid((np.arange(cn) + 0.5) / cn, (np.arange(cn) + 0.5) / cn)
    cxs = ((gx + rng.normal(0, 0.3 / cn, gx.shape)) * S).ravel() % S
    cys = ((gy + rng.normal(0, 0.3 / cn, gx.shape)) * S).ravel() % S
    thin = fnoise(S, 0.9, 3, 30, 5)
    keep = sample(thin, cxs, cys) + rng.normal(0, 0.45, cxs.size) < 1.45
    cxs, cys = cxs[keep], cys[keep]
    per = rng.integers(55, 100, cxs.size)
    k = np.repeat(np.arange(cxs.size), per)
    n2 = k.size
    ca = rng.uniform(0, 2 * PI, n2)
    r0 = rng.uniform(0, 5, n2) * sc
    bx, by = cxs[k] + np.cos(ca) * r0, cys[k] + np.sin(ca) * r0
    ang = ca + rng.normal(0, 0.35, n2)
    clump_tone = rng.uniform(0.88, 1.15, cxs.size)[k][:, None]
    L2 = rng.uniform(30, 58, n2) * sc
    tn = tones(bx, by, n2, 0.9) * clump_tone
    blades(col, hgt, S, rng, bx, by, ang, L2, rng.uniform(1.3, 2.1, n2) * sc, rng.uniform(0.012, 0.025, n2), rng.normal(0, 0.55, n2), tn)
    # 3) a few long upper blades with bright tips
    n3 = int(16000 * sc * sc)
    bx, by = rng.uniform(0, S, n3), rng.uniform(0, S, n3)
    blades(col, hgt, S, rng, bx, by, rng.uniform(0, 2 * PI, n3), rng.uniform(40, 66, n3) * sc, rng.uniform(1.4, 2.1, n3) * sc,
           rng.uniform(0.02, 0.032, n3), rng.normal(0, 0.7, n3), tones(bx, by, n3, 1.0, 1.08))
    # 4) dry blades: tan, thin, lying over the green
    n4 = int(2600 * sc * sc)
    bx, by = rng.uniform(0, S, n4), rng.uniform(0, S, n4)
    dry = np.stack([hexc(c) for c in ("#B8A25F", "#A38E4B", "#C2AE70", "#8E7A44")])[rng.integers(0, 4, n4)]
    blades(col, hgt, S, rng, bx, by, rng.uniform(0, 2 * PI, n4), rng.uniform(36, 62, n4) * sc, rng.uniform(1.0, 1.5, n4) * sc,
           rng.uniform(0.024, 0.034, n4), rng.normal(0, 0.5, n4), dry * rng.uniform(0.85, 1.1, n4)[:, None], rib=0.05, edge=0.15)
    # 5) small clover-like leaves: three round leaflets with a pale chevron
    nleaf = int(260 * sc * sc)
    for _ in range(nleaf):
        r = rng.uniform(5, 8.5) * sc
        R = int(r * 2.6 + 3)
        jj, ii = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
        th = rng.uniform(0, 2 * PI)
        u, v = ii * math.cos(th) + jj * math.sin(th), -ii * math.sin(th) + jj * math.cos(th)
        m = np.zeros(u.shape, np.float32)
        chev = np.zeros(u.shape, np.float32)
        for k3 in range(3):
            a3 = k3 * 2 * PI / 3 + PI / 2
            lx, ly = u - math.cos(a3) * r * 0.95, v - math.sin(a3) * r * 0.95
            d = np.hypot(lx, ly) / r
            m = np.maximum(m, sm(1 - d, 0.0, 0.12))
            ang3 = np.arctan2(ly, lx) - a3
            chev = np.maximum(chev, np.exp(-((np.abs(ang3) * 0.75 * r - np.clip(d, 0, 1) * r * 0.55) / (0.9 * sc + 0.4)) ** 2) * (d < 0.8) * (d > 0.15))
        y0, x0 = rng.integers(0, S, 2)
        yy, xx = np.ix_((np.arange(-R, R + 1) + y0) % S, (np.arange(-R, R + 1) + x0) % S)
        lc = lerp(hexc("#6FA94B"), hexc("#8FC05C"), np.float32(rng.random())) * rng.uniform(0.9, 1.1)
        cc = lerp(np.broadcast_to(lc, u.shape + (3,)), np.broadcast_to(hexc("#C9DC9B"), u.shape + (3,)), 0.65 * chev)
        z = 0.018 + 0.002 * m
        win = (m > 0.4) & (z > hgt[yy, xx] - 0.002)
        col[yy, xx] = np.where(win[..., None], cc * (1 - 0.2 * (1 - m))[..., None], col[yy, xx])
        hgt[yy, xx] = np.where(win, z, hgt[yy, xx])
    # shading between blades, a little sun on top, and a fit to the target colour
    occ = np.clip((blur(hgt, 5) - hgt) / 0.006, 0, 1)
    col = col * (1 - 0.5 * occ)[..., None] * (1 + 0.35 * np.clip(hgt - 0.018, 0, 0.02) / 0.02)[..., None]
    col = match(col, "#669A44", 0.8)
    col = np.clip(col, 0, 1)
    rough = 0.62 + 0.12 * sm(fnoise(S, 0.4, 4, 200, 6), -1, 1) - 0.1 * (hgt > 0.015)
    save_set("IslandGrass", size, col, hgt, rough, ao_px=6, ao_k=0.9, bump=0.4)
    preview_crop("IslandGrass", col)


# ---------------------------------------------------------------------------------------------------------------------
# T_Dorm_Macro: 1024 px greyscale-in-RGB variation map
# ---------------------------------------------------------------------------------------------------------------------
def tile_macro():
    n = 1024
    r = sm(fnoise(n, 1.7, 1, 7, 41) + 0.25 * fnoise(n, 1.2, 6, 20, 42), -1.7, 1.7)           # soft clouds
    g = sm(fnoise(n, 1.5, 5, 28, 43) + 0.2 * fnoise(n, 1.2, 20, 60, 44), -2.2, 2.2)         # medium blotches
    st = fnoise_stretched(n, 1.2, (3, 45), (0, 2.0), 45) + 0.4 * fnoise_stretched(n, 1.0, (15, 90), (0, 3), 46)
    long_mod = sm(fnoise_stretched(n, 1.0, (1, 14), (0, 1.0), 47), -1.0, 1.0)                  # some streaks run long and some fade
    b = blur(sm(st * (0.55 + 0.9 * long_mod), 0.0, 2.4), 1.2)                                              # streaky vertical stains
    save_png("T_Dorm_Macro", np.stack([r, g, b], -1), False)
    print("[TERRAIN] macro done")


JOBS = {"cliff": tile_cliff, "beach": tile_beach, "wet": tile_wet, "grass": tile_grass, "macro": tile_macro}

if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for key in want or list(JOBS):
        JOBS[key]()
