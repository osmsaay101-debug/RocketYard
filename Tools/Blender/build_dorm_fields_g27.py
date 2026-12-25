"""
Football pitch, basketball half court and gym mat of the dorm island (G-27).

  blender --background --factory-startup --python Tools/Blender/build_dorm_fields_g27.py -- goal hoop football ...

Names: goal hoop football basketball bench flag   (props, baked with dorm_detail_kit)
       turf dirt asphalt courtpaint rubber        (seamless tiling sets, 1024 px)
       masks grounds                              (2048 px masks; large meshes with a 0..1 UV)
       pitch                                      (mask and mesh of the football pitch only)
       fields                                     (masks and meshes of the two pitches only: what the layout editor needs, G-129)
       look_pitch look_court look_gym             (pictures of everything together, made from the exported files)
Without names everything is built. FIELD_TEX=512 makes quick bakes of the props while shaping.

Ground UV: u = 0..1 along Blender +x, v = 0..1 along Blender +y, so the FIRST (top) row of a mask picture is the +y edge
in Blender, which is the -Y edge in Unreal. In Unreal: u = (X - Xmin) / size, v = (Y - Ymin) / size.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

import dorm_detail_kit as kit
from dorm_detail_kit import Asset, OUT, TEX, lin, shoot, style

QUICK = int(os.environ.get("FIELD_TEX", "0"))
PI = math.pi


def tex_size(final):
    return min(final, QUICK) if QUICK else final


# ---------------------------------------------------------------------------------------------------------------------
# numpy helpers
# ---------------------------------------------------------------------------------------------------------------------
def sm(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def fnoise(n, beta, lo=1.0, hi=1e9, seed=0):
    """Wrapping noise, mean 0 and deviation 1. Band lo..hi in cycles per tile; amplitude falls with frequency^beta."""
    rng = np.random.default_rng(seed)
    f = np.hypot(np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None, :] * n)
    amp = np.where((f >= lo) & (f <= hi), np.maximum(f, 1e-6) ** -beta, 0.0)
    x = np.fft.irfft2(amp * np.exp(2j * PI * rng.random(f.shape)), s=(n, n))
    return ((x - x.mean()) / x.std()).astype(np.float32)


def blur(h, sigma):
    """Wrapping Gaussian, sigma in pixels."""
    n = h.shape[0]
    f2 = np.fft.fftfreq(n)[:, None] ** 2 + np.fft.rfftfreq(n)[None, :] ** 2
    return np.fft.irfft2(np.fft.rfft2(h) * np.exp(-2 * (PI * sigma) ** 2 * f2), s=h.shape).astype(np.float32)


def half(a):
    """2x2 mean: everything is drawn at double size for clean edges."""
    return 0.25 * (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2])


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def lerp(a, b, t):
    return a + (b - a) * (t[..., None] if np.ndim(t) == 2 and t.shape[1] > 1 else t)


def save_png(name, rgb, srgb=False, folder=TEX):
    """rgb[0] is the BOTTOM row, as in Blender."""
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    px = np.ones((h, w, 4), dtype=np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.update()
    os.makedirs(folder, exist_ok=True)
    im.filepath_raw, im.file_format = os.path.join(folder, name + ".png"), "PNG"
    im.save()
    bpy.data.images.remove(im)


def save_set(name, size, bc, h, rough, metal=None, ao_px=6, ao_k=1.0, bump=1.0):
    """bc sRGB values, h height in metres (both at the final size), size = metres per tile."""
    n = h.shape[0]
    px = size / n
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px) * bump
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px) * bump
    l = np.sqrt(dx * dx + dy * dy + 1)
    nrm = np.stack([-dx / l, dy / l, 1 / l], -1) * 0.5 + 0.5  # DirectX: green looks down the picture
    low = blur(h, ao_px) - h
    ao = 1 - np.clip(low / (3 * low.std() + 1e-9), 0, 1) * 0.65 * ao_k
    orm = np.stack([ao, np.clip(rough, 0.05, 1), np.zeros_like(h) if metal is None else metal], -1)
    save_png("T_Dorm_%s_BC" % name, bc, True)
    save_png("T_Dorm_%s_N" % name, nrm)
    save_png("T_Dorm_%s_ORM" % name, orm)
    # a 2x2 picture to judge the seams
    t = np.tile(bc * (0.45 + 0.55 * np.clip(0.75 + 1.1 * (nrm[..., :1] - 0.5) - 0.9 * (nrm[..., 1:2] - 0.5), 0, 1.3)) * (0.5 + 0.5 * ao[..., None]), (2, 2, 1))
    save_png("tile2x2_" + name, t, True, kit.PREVIEW)
    print("[FIELD] tiling set", name)


def worley(n, cells, seed, warp=None):
    """Wrapping cells: distance to the nearest and second nearest point (in cell sizes) and a random number per cell."""
    rng = np.random.default_rng(seed)
    ox, oy, idv = rng.random((cells, cells)), rng.random((cells, cells)), rng.random((cells, cells)).astype(np.float32)
    g = (np.arange(n) + 0.5) / n * cells
    gx, gy = np.meshgrid(g, g)
    if warp:
        gx, gy = gx + warp[0], gy + warp[1]
    ix, iy = np.floor(gx).astype(int), np.floor(gy).astype(int)
    f1, f2, ident = np.full((n, n), 9.0, np.float32), np.full((n, n), 9.0, np.float32), np.zeros((n, n), np.float32)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            cx, cy = (ix + i) % cells, (iy + j) % cells
            d = np.hypot(ix + i + ox[cy, cx] - gx, iy + j + oy[cy, cx] - gy).astype(np.float32)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d))
            ident = np.where(near, idv[cy, cx], ident)
            f1 = np.minimum(f1, d)
    return f1, f2, ident


def wander(n, rng, count, length, turn=0.22, step=1.0):
    """Wrapping random walks on an n x n picture -> list of (N, 2) pixel arrays."""
    out = []
    for _ in range(count):
        m = int(length * rng.uniform(0.6, 1.4) / step)
        ang = rng.uniform(0, 2 * PI) + np.cumsum(rng.normal(0, turn, m)) * 0.35 + 0.5 * np.repeat(rng.normal(0, 0.8, m // 18 + 1), 18)[:m]
        out.append(np.stack([rng.uniform(0, n) + np.cumsum(np.cos(ang)) * step, rng.uniform(0, n) + np.cumsum(np.sin(ang)) * step], -1))
    return out


def stamp_lines(n, lines, width):
    """Mask of thin strands, tapering to their ends."""
    m = np.zeros((n, n), np.float32)
    r = int(width + 1)
    for p in lines:
        t = np.linspace(0, 1, len(p))
        w = width * np.minimum(1, 4 * np.minimum(t, 1 - t) + 0.15)
        for j in range(-r, r + 1):
            for i in range(-r, r + 1):
                v = np.clip(w + 0.5 - math.hypot(i, j), 0, 1)
                np.maximum.at(m, ((p[:, 1].astype(int) + j) % n, (p[:, 0].astype(int) + i) % n), v.astype(np.float32))
    return m


# ---------------------------------------------------------------------------------------------------------------------
# tiling sets
# ---------------------------------------------------------------------------------------------------------------------
def tile_turf():
    S, size = 2048, 1.5
    px, rng = size / S, np.random.default_rng(5)
    # what lies between the blades: sand and dark backing
    grain, lowf = fnoise(S, 0.0, 180, 1000, 1), fnoise(S, 1.0, 5, 40, 2)
    base = lerp(hexc("#4A4430"), hexc("#8A7A56"), sm(grain + 0.7 * lowf, -0.8, 1.4))
    col, hgt = base.copy(), 0.0012 * grain * 0.4 + 0.001 * lowf
    # tufts in rough rows, 3-4 blades each, leaning where feet pushed them
    rows = 150
    gx, gy = np.meshgrid((np.arange(rows) + 0.5) / rows, (np.arange(rows) + 0.5) / rows)
    tx = (gx + rng.normal(0, 0.28, gx.shape) / rows).ravel() % 1
    ty = (gy + rng.normal(0, 0.28, gx.shape) / rows).ravel() % 1
    at = lambda f: f[(ty * S).astype(int) % S, (tx * S).astype(int) % S]
    lean = at(fnoise(S, 1.2, 4, 24, 3)) * 1.5 + 0.9 * at(fnoise(S, 1.0, 10, 60, 8))
    dry = at(fnoise(S, 0.9, 6, 60, 4)) + rng.normal(0, 0.55, tx.shape)
    bald = at(fnoise(S, 0.8, 7, 70, 6)) + rng.normal(0, 0.3, tx.shape) > 1.55
    flat = sm(at(fnoise(S, 1.0, 5, 30, 7)), -0.2, 1.4)
    per = 4
    k = np.repeat(np.arange(tx.size)[~bald], per)
    B = k.size
    ang = lean[k] + rng.normal(0, 0.75, B)
    L = rng.uniform(0.013, 0.026, B) / px * (1 + 0.25 * flat[k])
    W = rng.uniform(1.5, 2.3, B)
    top = rng.uniform(0.007, 0.014, B) * (1 - 0.55 * flat[k])
    bend = rng.normal(0, 0.35, B)
    pal = np.stack([hexc(c) for c in ("#3D5A2C", "#4E6E38", "#647E45", "#2E4824", "#587043", "#6F8350")])
    tone = pal[rng.integers(0, len(pal), B)]
    tan = np.stack([hexc(c) for c in ("#9A8C5E", "#857A4C", "#B0A276")])[rng.integers(0, 3, B)]
    tone = lerp(tone, tan, np.clip(sm(dry[k], 0.75, 1.9) + (rng.random(B) < 0.05) * 0.8, 0, 1)[:, None])
    tone = tone * rng.uniform(0.82, 1.16, B)[:, None]
    nl, nw = 40, 5
    t = np.linspace(0, 1, nl, dtype=np.float32)
    s = np.linspace(-1, 1, nw, dtype=np.float32)
    P = {"x": [], "y": [], "z": [], "c": [], "m": []}
    bx, by = tx[k] * S + rng.normal(0, 2.0, B), ty[k] * S + rng.normal(0, 2.0, B)
    a = ang[:, None] + bend[:, None] * t
    cx = bx[:, None] + L[:, None] * t * np.cos(a)
    cy = by[:, None] + L[:, None] * t * np.sin(a)
    z0 = top[:, None] * np.sin(PI * (0.12 + 0.68 * t))
    for q in s:
        w = W[:, None] * q * (1 - 0.75 * t ** 3)
        P["x"].append(cx - np.sin(a) * w)
        P["y"].append(cy + np.cos(a) * w)
        P["z"].append(z0 + 0.0007 * (1 - q * q) + 0 * w)
        P["c"].append(np.broadcast_to(np.arange(B)[:, None], cx.shape))
        P["m"].append(np.broadcast_to((0.62 + 0.46 * t) * (1.0 - 0.16 * abs(q) + 0.05 * (q > 0.4)), cx.shape))
    f = {q: np.concatenate([v.ravel() for v in P[q]]) for q in P}
    order = np.argsort(f["z"], kind="stable")  # the highest blade is written last
    xi, yi = f["x"][order].astype(int) % S, f["y"][order].astype(int) % S
    col[yi, xi] = tone[f["c"][order]] * f["m"][order][:, None]
    hgt[yi, xi] = np.maximum(f["z"][order], 0.0015)
    # loose sand on top, dust, fluff
    sand = (fnoise(S, 0.0, 300, 1024, 9) + 0.5 * fnoise(S, 1.0, 6, 50, 10)) > 2.95
    col[sand] = lerp(hexc("#B8A27A"), hexc("#8E7A55"), rng.random(int(sand.sum()))[:, None])
    hgt[sand] += 0.0015
    col, h = np.stack([half(col[..., i]) for i in range(3)], -1), half(hgt)
    col = lerp(col, np.broadcast_to(hexc("#8C8060"), col.shape), np.clip(0.11 + 0.05 * half(lowf), 0, 0.3))
    occ = np.clip((blur(h, 5) - h) / 0.005, 0, 1)
    col = col * (1 - 0.45 * occ)[..., None] * 1.12
    save_set("Turf", size, col, h, 0.86 + 0.05 * half(grain), ao_px=6, bump=0.42)


def stones(h, col, rng, count, rmin, rmax, px, pal, sink=0.45):
    """Half-buried stones, each stamped with wrapping; returns the mask."""
    S, mask = h.shape[0], np.zeros_like(h)
    for _ in range(count):
        r = rmin * (rmax / rmin) ** (rng.random() ** 2.2) / px
        R = int(r * 1.6 + 3)
        jj, ii = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
        th, sq = rng.uniform(0, PI), rng.uniform(0.6, 1.0)
        u, v = ii * math.cos(th) + jj * math.sin(th), (-ii * math.sin(th) + jj * math.cos(th)) / sq
        a = np.arctan2(v, u)
        rr = r * (1 + 0.10 * np.sin(2 * a + rng.uniform(0, 6)) + 0.08 * np.sin(3 * a + rng.uniform(0, 6)) + 0.04 * np.sin(7 * a + rng.uniform(0, 6)))
        d = np.hypot(u, v) / rr
        dome = np.sqrt(np.clip(1 - d * d, 0, 1)) ** 0.8
        y0, x0 = rng.integers(0, S, 2)
        yy, xx = np.ix_((np.arange(-R, R + 1) + y0) % S, (np.arange(-R, R + 1) + x0) % S)
        m = sm(1.0 - d, 0.0, 0.14)
        c = pal[rng.integers(0, len(pal))] * rng.uniform(0.8, 1.2)
        col[yy, xx] = lerp(col[yy, xx] * (1 - 0.35 * sm(1.45 - d, 0, 0.45) * (1 - m))[..., None], c[None, None] * (0.75 + 0.3 * dome)[..., None], m)
        h[yy, xx] = np.maximum(h[yy, xx], h[y0, x0] + (dome - sink) * r * px * 0.75 * (m > 0) - 9 * (m <= 0))
        mask[yy, xx] = np.maximum(mask[yy, xx], m)
    return mask


def tile_dirt():
    S, size = 2048, 2.0
    px, rng = size / S, np.random.default_rng(12)
    big, mid, fine, grit = fnoise(S, 1.4, 3, 20, 21), fnoise(S, 1.1, 12, 160, 22), fnoise(S, 0.5, 120, 700, 23), fnoise(S, 0, 350, 1024, 24)
    h = 0.0035 * big + 0.0022 * mid + 0.0007 * fine + 0.0004 * grit
    # soft shoe prints, trodden over each other
    scuff = np.zeros((S, S), np.float32)
    for _ in range(46):
        R = int(0.19 / px)
        jj, ii = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32) * px
        th = rng.uniform(0, 2 * PI)
        u, v = ii * math.cos(th) + jj * math.sin(th), -ii * math.sin(th) + jj * math.cos(th)
        sole = np.minimum(np.hypot((u - 0.045) / 0.085, v / 0.048), np.hypot((u + 0.085) / 0.045, v / 0.036))
        m = sm(1.12 - sole, 0.0, 0.22)
        rim = np.exp(-((sole - 1.15) / 0.12) ** 2)
        tread = 0.5 + 0.5 * np.sin(u * 2 * PI / 0.016 + 1.5 * np.sin(v * 60))
        y0, x0 = rng.integers(0, S, 2)
        ix = np.ix_((np.arange(-R, R + 1) + y0) % S, (np.arange(-R, R + 1) + x0) % S)
        d = rng.uniform(0.35, 1.0)
        h[ix] += d * (-0.0045 * m + 0.0018 * rim + 0.0011 * m * tread)
        scuff[ix] = np.maximum(scuff[ix], d * m)
    tone = sm(0.6 * big + 0.6 * mid + 0.45 * fine, -1.7, 1.7)
    col = lerp(hexc("#7C6344"), hexc("#AC9069"), tone)
    col = lerp(col, np.broadcast_to(hexc("#C2AA80"), col.shape), 0.5 * sm(fnoise(S, 1.0, 8, 90, 25) + 0.4 * grit, 0.6, 1.8))
    col = lerp(col, np.broadcast_to(hexc("#6B553A"), col.shape), 0.32 * scuff)
    col *= (1 + 0.07 * grit + 0.06 * fine)[..., None]
    pal = [hexc(c) for c in ("#8C8375", "#A79C88", "#74695A", "#9B8466", "#B5AC9B", "#6A625A")]
    stones(h, col, rng, 5200, 0.0012, 0.004, px, pal, 0.3)
    stones(h, col, rng, 620, 0.004, 0.017, px, pal, 0.45)
    # dead roots and straw
    straw = stamp_lines(S, wander(S, rng, 150, 55, 0.08), 1.3)
    col = lerp(col, np.broadcast_to(hexc("#B89F6B"), col.shape), 0.8 * straw)
    h += 0.0012 * straw
    col, h = np.stack([half(col[..., i]) for i in range(3)], -1), half(h)
    save_set("Dirt", size, col, h, 0.93 + 0.03 * half(fine), ao_px=5, bump=0.8)


def asphalt_base():
    """Height and colour of the old court at double size; the paint set uses the same stones."""
    S, size = 2048, 2.0
    px, rng = size / S, np.random.default_rng(31)
    f1, f2, ident = worley(S, 230, 32)     # 9 mm stones
    g1, g2, ident2 = worley(S, 460, 33)    # 4 mm chips between them
    fine, big = fnoise(S, 0.2, 250, 1024, 34), fnoise(S, 1.0, 4, 40, 35)
    big_stone = sm(f2 - f1, 0.06, 0.28) * (ident > 0.34)
    small = sm(g2 - g1, 0.06, 0.30) * (ident2 > 0.3)
    h = 0.0011 * big_stone * (0.5 + 0.7 * ident) + 0.0005 * small * (1 - big_stone) + 0.00012 * fine + 0.0005 * big
    tar = lerp(hexc("#4B4742"), hexc("#69635A"), sm(big + 0.5 * fine, -1.5, 1.6))
    pal = np.stack([hexc(c) for c in ("#837C72", "#978E80", "#6E6963", "#A59B89", "#7B6C5C", "#8E877F")])
    sc, sc2 = pal[(ident * 997).astype(int) % 6], pal[(ident2 * 991).astype(int) % 6]
    col = lerp(tar, sc2 * 0.86, 0.75 * small)
    col = lerp(col, sc, 0.85 * big_stone)
    col *= (0.96 + 0.05 * fine)[..., None]
    dust = sm(fnoise(S, 0.9, 5, 200, 36) + 0.5 * fine, 0.1, 1.7) * (1 - 0.6 * big_stone)
    col = lerp(col, np.broadcast_to(hexc("#8F8069"), col.shape), 0.45 * dust)
    # hairline cracks: pieces of a warped cell net, fading in and out
    w1, w2 = 0.055 * fnoise(S, 1.5, 6, 90, 37), 0.055 * fnoise(S, 1.5, 6, 90, 38)
    c1, c2, _ = worley(S, 8, 39, (w1, w2))
    part = fnoise(S, 1.0, 4, 30, 40)
    cracks = sm(0.017 * sm(part, 0.0, 1.0) - (c2 - c1), 0.0, 0.006) * sm(part, 0.1, 0.7)
    col = lerp(col, np.broadcast_to(hexc("#2C2823"), col.shape), 0.6 * cracks)
    h -= 0.0022 * cracks
    return S, size, h, col, big_stone, small, fine, cracks, dust


def tile_asphalt():
    S, size, h, col, *_rest = asphalt_base()
    fine = _rest[2]
    col, h = np.stack([half(col[..., i]) for i in range(3)], -1), half(h)
    save_set("Asphalt", size, col, h, 0.9 + 0.04 * half(fine), ao_px=3, ao_k=0.9, bump=0.8)


def tile_courtpaint():
    S, size, h, under, big_stone, small, fine, cracks, dust = asphalt_base()
    blotch, speck, brush = fnoise(S, 1.0, 4, 60, 41), fnoise(S, 0.35, 60, 700, 42), fnoise(S, 0.8, 5, 80, 43)
    # the paint goes first on the tops of the stones, then flakes in specks
    rub = 1.0 * big_stone + 0.4 * small + 0.22 * blotch + 0.85 * speck
    bare = sm(rub, 1.65, 2.2)
    thin = sm(rub, 0.7, 1.9) * 0.4
    paint = lerp(hexc("#8E4A37"), hexc("#B0664D"), sm(brush + 0.5 * speck, -1.6, 1.7))
    paint = lerp(paint, np.broadcast_to(hexc("#C48E77"), paint.shape), 0.55 * sm(0.5 * blotch + 0.8 * fine + 0.5 * brush, -0.3, 2.2))  # bleached
    paint *= (0.97 + 0.035 * fine)[..., None]
    paint = lerp(paint, np.broadcast_to(hexc("#8F7C64"), paint.shape), 0.28 * dust)
    col = lerp(paint, under, np.clip(bare + thin * 0.5, 0, 1))
    col = lerp(col, np.broadcast_to(hexc("#3A2A23"), col.shape), 0.65 * cracks)
    smooth = blur(h, 2.2)
    hh = np.where(cracks > 0.2, h, smooth * 0.75 + h * 0.25 + 0.00035 * (1 - bare))
    col, hh = np.stack([half(col[..., i]) for i in range(3)], -1), half(hh)
    save_set("CourtPaint", size, col, hh, 0.72 + 0.2 * half(bare) + 0.04 * half(fine), ao_px=3, ao_k=0.8, bump=0.9)


def tile_rubber():
    S, size = 2048, 1.0
    px, rng = size / S, np.random.default_rng(51)
    cells = 40  # 25 mm coin pattern
    g = (np.arange(S) + 0.5) * px * cells
    X, Y = np.meshgrid(g, g)
    d = np.hypot(X % 1 - 0.5, Y % 1 - 0.5)
    coin = sm(0.37 - d, 0.0, 0.07)
    d2 = np.hypot((X + 0.5) % 1 - 0.5, (Y + 0.5) % 1 - 0.5)
    dot = sm(0.10 - d2, 0.0, 0.05)  # a small stud between four coins
    fine, mid, low = fnoise(S, 0.2, 200, 1024, 52), fnoise(S, 0.9, 10, 200, 53), fnoise(S, 1.0, 3, 16, 54)
    wearc = np.random.default_rng(55).random((cells, cells))[(Y.astype(int)) % cells, (X.astype(int)) % cells]
    h = 0.0011 * coin * (1 - 0.35 * (wearc > 0.86)) + 0.0006 * dot + 0.00006 * fine + 0.00012 * mid
    scr = stamp_lines(S, wander(S, rng, 120, 260, 0.02), 0.9)
    scr2 = stamp_lines(S, wander(S, rng, 46, 420, 0.05), 2.2)
    col = lerp(hexc("#1F1F20"), hexc("#2E2D2D"), sm(mid + 0.5 * fine, -1.4, 1.6))
    col *= (1 + 0.05 * fine)[..., None]
    ring = coin * (1 - sm(0.31 - d, 0.0, 0.08))
    grey = np.clip(coin * (0.16 + 0.22 * wearc + 0.16 * sm(mid + 0.5 * fine, -0.5, 2.0)) + 0.22 * ring + 0.45 * scr * coin + 0.5 * scr2 * coin * sm(fine, -0.6, 0.6), 0, 1)
    col = lerp(col, np.broadcast_to(hexc("#77746F"), col.shape), grey)
    # chalk and dust collect between the coins and lie on top in smears
    edge = sm(0.47 - d, 0, 0.06) * (1 - coin)
    chalk = np.clip((0.35 * (1 - coin) + 0.35 * edge) * (0.35 + 0.5 * sm(mid + 0.4 * low, -0.6, 2.0)) + 0.45 * sm(fnoise(S, 0.8, 7, 400, 56) + 0.4 * fine, 1.5, 2.6), 0, 1)
    col = lerp(col, np.broadcast_to(hexc("#A9A294"), col.shape), 0.62 * chalk)
    h -= 0.00015 * scr + 0.0002 * scr2
    col, h = np.stack([half(col[..., i]) for i in range(3)], -1), half(h)
    save_set("Rubber", size, col, h, np.clip(0.72 + 0.2 * half(chalk) - 0.08 * half(grey), 0, 1), ao_px=5, ao_k=0.8, bump=0.9)


# ---------------------------------------------------------------------------------------------------------------------
# masks (R paint line, G worn, B dark stain)
# ---------------------------------------------------------------------------------------------------------------------
MASK = 2048
# G-129: the two sizes come from the layout editor. Worn spots, puddles and cracks were drawn for 13 x 21 and 13 x 11 m and spread with the field (PK, CK)
LAYOUT = json.load(open(os.environ.get("RY_DORM_LAYOUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "DormEditor", "layout.json"), encoding="utf-8"))
PITCH, COURT = [(LAYOUT[k]["w"] / 100.0, LAYOUT[k]["l"] / 100.0) for k in ("football", "basketball")]
GYM = (5.4, 10.4)
PK, CK = (PITCH[0] / 13.0, PITCH[1] / 21.0), (COURT[0] / 13.0, COURT[1] / 11.0)
GOAL_LINE = 1.65                                                                 # G-151: from the pitch's end to the goal line: the net stands before the wall. The same in Tools/UE5/dorm_layout_g129.py and Tools/DormEditor/index.html
RING_X = -COURT[0] / 2 + 1.25                                                    # the middle of the ring on the court
BREAK = (Vector((COURT[0] / 2 - 1.75, -COURT[1] / 2)), Vector((COURT[0] / 2, -COURT[1] / 2 + 2.15)))  # the sunken corner


def plane_xy(size, n=MASK):
    x = ((np.arange(n) + 0.5) / n - 0.5) * size[0]
    y = ((np.arange(n) + 0.5) / n - 0.5) * size[1]
    return [a.astype(np.float32) for a in np.meshgrid(x, y)]


def metric_noise(size, beta, lo, hi, seed, n=MASK):
    """Noise that is as wide as it is high in metres on an uneven picture; lo..hi in cycles per metre."""
    rng = np.random.default_rng(seed)
    f = np.hypot(np.fft.fftfreq(n)[:, None] * n / size[1], np.fft.rfftfreq(n)[None, :] * n / size[0])
    amp = np.where((f >= lo) & (f <= hi), np.maximum(f, 1e-6) ** -beta, 0.0)
    x = np.fft.irfft2(amp * np.exp(2j * PI * rng.random(f.shape)), s=(n, n))
    return ((x - x.mean()) / x.std()).astype(np.float32)


def seg_dist(X, Y, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    L = (bx - ax) ** 2 + (by - ay) ** 2
    t = np.clip(((X - ax) * (bx - ax) + (Y - ay) * (by - ay)) / max(L, 1e-9), 0, 1)
    return np.hypot(X - ax - t * (bx - ax), Y - ay - t * (by - ay))


def rect_dist(X, Y, x0, y0, x1, y1):
    q = np.maximum(np.maximum(x0 - X, X - x1), np.maximum(y0 - Y, Y - y1))
    out = np.hypot(np.maximum(np.maximum(x0 - X, X - x1), 0), np.maximum(np.maximum(y0 - Y, Y - y1), 0))
    return np.where(q > 0, out, np.abs(q))


def blob(X, Y, cx, cy, rx, ry, wob):
    return sm(1.35 - np.hypot((X - cx) / rx, (Y - cy) / ry) + 0.28 * wob, 0.0, 0.9)


def puddle(X, Y, cx, cy, rx, ry, wob):
    """Dried water: faint inside, darker along the tide mark."""
    d = np.hypot((X - cx) / rx, (Y - cy) / ry) - 0.22 * wob
    return np.clip(0.45 * sm(1.02 - d, 0, 0.12) + 0.4 * np.exp(-((d - 0.97) / 0.035) ** 2) + 0.2 * np.exp(-((d - 0.72) / 0.03) ** 2), 0, 1)


def crack_path(rng, a, b, rough=0.12, n=7):
    P = [Vector(a), Vector(b)]
    for k in range(n):
        Q = [P[0]]
        for p, q in zip(P, P[1:]):
            d = q - p
            Q += [(p + q) * 0.5 + Vector((-d.y, d.x)) * rng.gauss(0, rough), q]
        P = Q
    return P


def draw_path(D, X, Y, P, size, pad=0.12):
    """Distance to a path, updated only near each piece (D starts large)."""
    n = D.shape[0]
    for a, b in zip(P, P[1:]):
        i0, i1 = (int(((v / size[0]) + 0.5) * n) for v in (min(a[0], b[0]) - pad, max(a[0], b[0]) + pad))
        j0, j1 = (int(((v / size[1]) + 0.5) * n) for v in (min(a[1], b[1]) - pad, max(a[1], b[1]) + pad))
        sl = np.s_[max(j0, 0):max(min(j1 + 1, n), 0), max(i0, 0):max(min(i1 + 1, n), 0)]
        if D[sl].size:
            D[sl] = np.minimum(D[sl], seg_dist(X[sl], Y[sl], a, b))


def pitch_wear():
    X, Y = plane_xy(PITCH)
    wob, mid, fine = metric_noise(PITCH, 1.2, 0.15, 2.5, 61), metric_noise(PITCH, 0.9, 0.8, 14, 62), metric_noise(PITCH, 0.3, 8, 80, 63)
    g = np.zeros_like(X)
    for s in (-1, 1):
        g = np.maximum(g, blob(X, Y, 0.15 * s, s * (PITCH[1] / 2 - GOAL_LINE - 0.45), 2.15, 1.1, wob))
        g = np.maximum(g, 0.8 * blob(X, Y, -0.3 * s, s * (PITCH[1] / 2 - GOAL_LINE - 2.3), 1.35, 1.3, wob))
    g = np.maximum(g, 0.85 * blob(X, Y, 0.1, 0.0, 1.35, 1.15, wob))
    # the short cut everybody takes across the pitch
    bow = 0.55 * np.sin((Y / PK[1] + 10.5) / 21 * PI) + 0.12 * wob
    path = np.abs((X - Y * 0.52 * PK[0] / PK[1] + bow) * 0.887)
    g = np.maximum(g, 0.9 * sm(0.62 - path + 0.12 * wob + 0.07 * mid, 0.0, 0.5))
    for cx, cy, r in ((-4.6, 5.4, 0.7), (3.9, -5.8, 0.85), (-3.6, -3.1, 0.5), (4.9, 2.4, 0.5), (-5.7, -8.9, 0.6)):
        g = np.maximum(g, 0.75 * blob(X, Y, cx * PK[0], cy * PK[1], r, r * 0.8, wob))
    edge = np.minimum(PITCH[0] / 2 - np.abs(X), PITCH[1] / 2 - np.abs(Y))
    g = np.maximum(g, 0.85 * sm(0.20 + 0.09 * wob + 0.05 * mid - edge, 0.0, 0.16))
    g = np.clip(g * (0.94 + 0.13 * mid) + 0.10 * sm(mid + 0.6 * wob, 0.9, 2.2) + 0.05 * fine * (g > 0.05), 0, 1)
    return X, Y, g, wob, mid, fine


def make_pitch_mask():
    X, Y, g, wob, mid, fine = pitch_wear()
    sx, sy = metric_noise(PITCH, 1.4, 0.2, 2.0, 64), metric_noise(PITCH, 1.4, 0.2, 2.0, 65)
    x, y = X + 0.014 * sx, Y + 0.014 * sy
    hx, hy = PITCH[0] / 2 - 0.25, PITCH[1] / 2 - GOAL_LINE
    d = rect_dist(x, y, -hx, -hy, hx, hy)
    d = np.minimum(d, np.where(np.abs(x) < hx, np.abs(y), 9))
    r = np.hypot(x, y)
    d = np.minimum(d, np.abs(r - 1.8))
    d = np.minimum(d, np.maximum(r - 0.06, 0))
    inside = (np.abs(x) < hx) & (np.abs(y) < hy)
    for s in (-1, 1):
        d = np.minimum(d, rect_dist(x, y * s, -3.1, hy - 2.7, 3.1, hy))
        for q in (-1, 1):
            d = np.minimum(d, np.where(inside, np.abs(np.hypot(x - q * hx, y - s * hy) - 0.6), 9))
    line = sm(0.040 + 0.005 * mid - d, -0.005, 0.007)
    fade = sm(0.46 - 0.8 * g + 0.30 * mid + 0.22 * wob + 0.20 * fine, 0.0, 0.5)
    brush = 0.82 + 0.14 * fine
    b = np.zeros_like(X)
    for cx, cy, rx, ry in ((4.6, 7.6, 1.15, 0.8), (-4.9, -6.3, 0.9, 1.2), (0.9, -9.3, 0.8, 0.5), (-3.0, 2.2, 0.55, 0.4)):
        b = np.maximum(b, puddle(X, Y, cx * PK[0], cy * PK[1], rx, ry, wob + 0.35 * mid))
    b = np.clip(b + 0.18 * sm(wob, 0.8, 2.2) + 0.06 * sm(fine, 1.2, 2.4), 0, 1)
    save_png("T_Dorm_PitchMask", np.stack([np.clip(line * fade * brush, 0, 1), g, b], -1))


def make_court_mask():
    X, Y = plane_xy(COURT)
    wob, mid, fine = metric_noise(COURT, 1.2, 0.15, 2.5, 71), metric_noise(COURT, 0.8, 1.0, 20, 72), metric_noise(COURT, 0.2, 12, 90, 73)
    x, y = X + 0.006 * wob, Y + 0.006 * metric_noise(COURT, 1.4, 0.2, 2.0, 74)
    bx, sy = COURT[0] / 2 - 0.15, COURT[1] / 2 - 0.15
    d = rect_dist(x, y, -bx, -sy, bx, sy)
    R3, ft, lane = min(4.9, sy - 0.45), RING_X + 3.5, 1.8
    d = np.minimum(d, np.where(x >= RING_X, np.abs(np.hypot(x - RING_X, y) - R3), 9))                       # three points
    for s in (-1, 1):
        d = np.minimum(d, seg_dist(x, y, (-bx, s * R3), (RING_X, s * R3)))
        d = np.minimum(d, seg_dist(x, y, (-bx, s * lane), (ft, s * lane)))
        for k in range(3):                                                                                  # rebound marks
            d = np.minimum(d, seg_dist(x, y, (RING_X + 0.6 + 0.85 * k, s * lane), (RING_X + 0.6 + 0.85 * k, s * (lane + 0.14))))
    d = np.minimum(d, seg_dist(x, y, (ft, -lane), (ft, lane)))
    rf = np.abs(np.hypot(x - ft, y) - 1.35)
    dash = np.sin(np.arctan2(y, x - ft) * 13) > -0.1
    d = np.minimum(d, np.where((x >= ft) | dash, rf, 9))                                                    # free-throw circle
    d = np.minimum(d, np.where(x >= RING_X, np.abs(np.hypot(x - RING_X, y) - 0.95), 9))
    d = np.minimum(d, np.where(x < bx, np.abs(np.hypot(x - bx, y) - 1.5), 9))                               # half of the centre circle
    line = sm(0.025 + 0.002 * mid - d, -0.004, 0.004)
    g = blob(X, Y, RING_X + 0.25, 0.1, 1.45, 1.35, wob)
    g = np.maximum(g, 0.72 * blob(X, Y, ft - 0.1, -0.1, 0.8, 0.95, wob))
    for cx, cy, r in ((-3.9, 3.7, 0.75), (-4.2, -3.8, 0.65), (0.2, 2.1, 0.6), (3.1, -2.6, 0.9), (4.7, 3.3, 1.0), (1.4, -4.4, 0.5)):
        g = np.maximum(g, 0.62 * blob(X, Y, cx * CK[0], cy * CK[1], r, r * 0.75, wob))
    edge = np.minimum(COURT[0] / 2 - np.abs(X), COURT[1] / 2 - np.abs(Y))
    g = np.maximum(g, 0.8 * sm(0.09 + 0.06 * wob + 0.03 * mid - edge, 0, 0.12))
    # long cracks through the slab and the break at the sunken corner
    rng = random.Random(8)
    D = np.full_like(X, 9.0)
    cut = BREAK[1] - BREAK[0]
    for a, b, q in (((-6.5, 2.9), (0.6, 5.5), 0.10), ((-1.7, 4.65), (1.2, 0.9), 0.14), ((1.2, 0.9), (6.5, 1.9), 0.11), ((1.2, 0.9), (2.4, -5.5), 0.10),
                    ((-6.5, -2.4), (-2.8, -5.5), 0.12), ((2.0, -2.3), (4.3, -3.2), 0.14), ((3.9, 1.4), (5.0, 5.5), 0.12), ((-4.4, -4.1), (-2.6, -2.2), 0.16)):
        P = crack_path(rng, (a[0] * CK[0], a[1] * CK[1]), (b[0] * CK[0], b[1] * CK[1]), q)
        draw_path(D, X, Y, P, COURT)
        for _ in range(3):  # side branches
            p = P[rng.randrange(len(P) // 5, len(P) - 5)]
            e = p + Vector((rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8)))
            draw_path(D, X, Y, crack_path(rng, p, e, 0.18, 5), COURT)
    crack = sm(0.0085 + 0.0035 * mid - D, -0.003, 0.004)
    brk = seg_dist(X, Y, BREAK[0] - cut * 0.02, BREAK[1] + cut * 0.02)
    flake = sm(0.035 + 0.05 * mid + 0.02 * wob - np.minimum(D, brk), 0, 0.05)
    g = np.clip(np.maximum(g * (0.93 + 0.14 * mid), 0.85 * flake) + 0.09 * sm(mid + 0.5 * wob, 0.9, 2.2), 0, 1)
    fade = sm(0.50 - 0.70 * g + 0.26 * mid + 0.20 * wob + 0.22 * fine, 0.0, 0.5)
    b = np.zeros_like(X)
    for cx, cy, rx, ry in ((5.7, -4.6, 1.5, 1.3), (-1.6, 3.5, 0.75, 0.55), (3.6, 4.4, 0.9, 0.6), (-5.6, -4.6, 0.8, 0.65), (-5.95, 0.2, 0.55, 0.75)):
        b = np.maximum(b, puddle(X, Y, cx * CK[0], cy * CK[1], rx, ry, wob + 0.3 * mid))
    b = np.clip(np.maximum(b + 0.15 * sm(wob, 0.7, 2.2), np.maximum(crack, sm(0.026 + 0.012 * mid - brk, 0, 0.018))), 0, 1)
    save_png("T_Dorm_CourtMask", np.stack([np.clip(line * fade * (0.84 + 0.12 * fine), 0, 1), g, b], -1))


def make_gym_mask():
    X, Y = plane_xy(GYM)
    wob, mid, fine = metric_noise(GYM, 1.2, 0.25, 4, 81), metric_noise(GYM, 0.8, 1.5, 25, 82), metric_noise(GYM, 0.2, 15, 150, 83)
    d = rect_dist(X + 0.002 * wob, Y + 0.002 * mid, -GYM[0] / 2 + 0.12, -GYM[1] / 2 + 0.12, GYM[0] / 2 - 0.12, GYM[1] / 2 - 0.12)
    g = np.zeros_like(X)
    for cx, cy, rx, ry in ((-1.2, 3.1, 0.75, 0.5), (1.1, 1.2, 0.6, 0.8), (-0.7, -1.0, 0.9, 0.55), (1.3, -3.3, 0.7, 0.6), (-1.5, -3.9, 0.45, 0.7), (0.2, 4.6, 0.6, 0.35)):
        g = np.maximum(g, 0.85 * blob(X, Y, cx, cy, rx, ry, wob))
    g = np.clip(g * (0.85 + 0.2 * mid) + 0.12 * sm(mid + 0.6 * wob, 0.6, 2) + 0.05 * fine * (g > 0.1), 0, 1)
    line = sm(0.022 - d, -0.003, 0.003) * sm(0.75 - 0.7 * g + 0.3 * mid + 0.2 * fine + 0.15 * wob, 0, 0.45)
    b = np.zeros_like(X)
    for cx, cy, r in ((0.6, 3.4, 0.28), (-1.9, 1.4, 0.22), (1.8, -0.9, 0.3), (-0.4, -2.9, 0.35), (2.0, 4.2, 0.2), (-1.0, 4.6, 0.16)):
        b = np.maximum(b, puddle(X, Y, cx, cy, r, r * 0.8, wob + 1.1 * mid))
    rng = np.random.default_rng(84)
    for _ in range(60):  # drips
        cx, cy, r = rng.uniform(-2.6, 2.6), rng.uniform(-5.1, 5.1), rng.uniform(0.006, 0.02)
        b = np.maximum(b, 0.7 * sm(r - np.hypot(X - cx, Y - cy), -0.003, 0.004))
    save_png("T_Dorm_GymMask", np.stack([np.clip(line * (0.88 + 0.1 * fine), 0, 1), g, np.clip(b + 0.1 * sm(wob, 0.8, 2), 0, 1)], -1))


# ---------------------------------------------------------------------------------------------------------------------
# large ground meshes
# ---------------------------------------------------------------------------------------------------------------------
def export_ground(name, mat, bm, size):
    """bm.faces keep their smooth flags; side faces carry a layer "in" that pulls their UV inwards by the depth."""
    ins = bm.verts.layers.float_vector.get("in")
    uvl = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            p = l.vert.co + (l.vert[ins] if ins else Vector())
            l[uvl].uv = (min(max(p.x / size[0] + 0.5, 0), 1), min(max(p.y / size[1] + 0.5, 0), 1))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new(mat))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    lo = [round(min(v.co[i] for v in me.vertices), 3) for i in range(3)]
    hi = [round(max(v.co[i] for v in me.vertices), 3) for i in range(3)]
    print("[FIELD] %s: %d tris, %s..%s" % (name, sum(len(p.vertices) - 2 for p in me.polygons), lo, hi))


def ground_grid(size, step):
    """A flat grid whose rim has three times more points than the inside."""
    bm = bmesh.new()
    nx, ny = round(size[0] / step), round(size[1] / step)
    V = [[bm.verts.new(((i / nx - 0.5) * size[0], (j / ny - 0.5) * size[1], 0)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i])).smooth = True
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.is_boundary], cuts=2)
    return bm


def add_rim(bm, steps, bottom=-0.15):
    """Side faces with their own points below every open edge. steps: (outwards, down) of the rounded shoulder."""
    ins = bm.verts.layers.float_vector.new("in")
    bm.normal_update()
    edges = [e for e in bm.edges if e.is_boundary]
    out = {}
    for e in edges:
        l = e.link_loops[0]
        a, b = l.vert, l.link_loop_next.vert
        d = (b.co - a.co)
        n = Vector((d.y, -d.x, 0)).normalized()
        for v in (a, b):
            out[v] = out.get(v, Vector()) + n
    rings = {}
    for v, n in out.items():
        n = n.normalized()
        col = []
        for k, (o, z) in enumerate([(0.0, 0.0)] + steps + [(steps[-1][0] + 0.02, None)]):
            w = bm.verts.new((v.co.x + n.x * o, v.co.y + n.y * o, bottom if z is None else v.co.z - z))
            depth = v.co.z - w.co.z
            w[ins] = -n * (o + depth + 0.001)
            col.append(w)
        rings[v] = col
    for e in edges:
        l = e.link_loops[0]
        A, B = rings[l.vert], rings[l.link_loop_next.vert]
        for k in range(len(A) - 1):
            bm.faces.new((B[k], A[k], A[k + 1], B[k + 1])).smooth = k < len(A) - 2


def make_pitch_ground():
    _, _, g, wob, mid, _ = pitch_wear()
    bm = ground_grid(PITCH, 0.25)
    rng = random.Random(3)
    pick = lambda f, v: float(f[min(max(int((v.co.y / PITCH[1] + 0.5) * MASK), 0), MASK - 1), min(max(int((v.co.x / PITCH[0] + 0.5) * MASK), 0), MASK - 1)])
    hx, hy = PITCH[0] / 2, PITCH[1] / 2
    for v in bm.verts:
        z = 0.027 - 0.016 * pick(g, v) + 0.0035 * pick(wob, v) + 0.0015 * pick(mid, v)
        rim = v.is_boundary
        e = min(hx - abs(v.co.x), hy - abs(v.co.y))
        v.co.z = min(max(z, 0.005), 0.035) if not rim else rng.uniform(0.005, 0.016)
        if rim:
            cut = 0.10 * rng.random() ** 2
            if abs(v.co.x) > hx - 1e-4:
                v.co.x -= math.copysign(cut, v.co.x)
            if abs(v.co.y) > hy - 1e-4:
                v.co.y -= math.copysign(cut, v.co.y)
        elif e > 0.1:
            v.co.x += rng.uniform(-0.03, 0.03)
            v.co.y += rng.uniform(-0.03, 0.03)
    add_rim(bm, [(0.006, 0.006)])
    for v in bm.verts:  # the shoulder may not leave the 13 x 21 m
        v.co.x, v.co.y = min(max(v.co.x, -hx), hx), min(max(v.co.y, -hy), hy)
    export_ground("SM_Dorm_PitchGround", "M_Dorm_Pitch", bm, PITCH)


def make_court_ground():
    bm = ground_grid(COURT, 0.5)
    rng = random.Random(4)
    hx, hy = COURT[0] / 2, COURT[1] / 2
    wob = metric_noise(COURT, 1.2, 0.15, 1.2, 75)
    for v in bm.verts:
        v.co.z = 0.030 + 0.0012 * float(wob[min(int((v.co.y / COURT[1] + 0.5) * MASK), MASK - 1), min(int((v.co.x / COURT[0] + 0.5) * MASK), MASK - 1)])
    # break off the corner: cut, split, then let the piece tilt down
    a, b = BREAK
    d = (b - a).normalized()
    no = Vector((d.y, -d.x, 0))  # points to the corner
    side = lambda p: (p.x - a.x) * no.x + (p.y - a.y) * no.y
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(a.x, a.y, 0.03), plane_no=no, dist=1e-4)
    cut = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    cut = [x for x in bmesh.ops.subdivide_edges(bm, edges=cut, cuts=2)["geom_inner"] if isinstance(x, bmesh.types.BMVert)] and \
        [e for e in bm.edges if all(abs(side(v.co)) < 1e-3 for v in e.verts)]
    for v in {v for e in cut for v in e.verts if not v.is_boundary}:
        j = rng.uniform(-0.035, 0.035)
        v.co.x += no.x * j
        v.co.y += no.y * j
    bmesh.ops.split_edges(bm, edges=cut)
    piece = {v for f in bm.faces if side(f.calc_center_median()) > 0 for v in f.verts}
    far = max(side(v.co) for v in piece)
    for v in piece:
        s = max(side(v.co), 0)
        v.co.z -= 0.009 + 0.016 * s / far
        v.co.x += no.x * 0.020 - d.x * 0.004
        v.co.y += no.y * 0.020 - d.y * 0.004
    # chips along the rim
    for v in bm.verts:
        if not v.is_boundary:
            continue
        outer = abs(v.co.x) > hx - 0.03 or abs(v.co.y) > hy - 0.03
        c = 0.012 * rng.random() + (rng.uniform(0.03, 0.075) if rng.random() < 0.16 else 0)
        if abs(v.co.x) > hx - 0.03:
            v.co.x = math.copysign(hx - c, v.co.x)
        if abs(v.co.y) > hy - 0.03:
            v.co.y = math.copysign(hy - c * rng.uniform(0.6, 1), v.co.y)
        if outer:
            v.co.z -= 0.15 * c
    add_rim(bm, [(0.004, 0.003), (0.008, 0.010)])
    for v in bm.verts:
        v.co.x, v.co.y = min(max(v.co.x, -hx), hx), min(max(v.co.y, -hy), hy)
    export_ground("SM_Dorm_CourtGround", "M_Dorm_Court", bm, COURT)


def make_gym_mat():
    bm = bmesh.new()
    rng = random.Random(6)
    hx, hy, T, gap = GYM[0] / 2, GYM[1] / 2, 0.02, 0.0016
    xs = [-hx + i for i in range(6)] + [hx]
    ys = [-hy + j for j in range(11)] + [hy]
    missing = (0, 6)
    curl = {(0, 10): (-1, 1, 0.050), (0, 5): (-1, 1, 0.032)}  # which corner lifts, and how high

    def edge(a, b, flip):
        """Jigsaw line from a to b; the same for both neighbours. flip: this tile walks it backwards."""
        a, b = Vector(a), Vector(b)
        d = b - a
        L = d.length
        t, n = d / L, Vector((d.y, -d.x)) / L
        P, teeth = [a], max(1, round(L / 0.25))
        for k in range(teeth):
            m, s = (k + 0.5) / teeth * L, 1 if k % 2 else -1
            if L < 0.2:
                continue
            for u, h in ((-0.045, 0.0), (-0.058, 0.032), (0.058, 0.032), (0.045, 0.0)):
                P.append(a + t * (m + u) + n * h * s)
        P.append(b)
        return P[::-1] if flip else P

    tris = 0
    for i in range(6):
        for j in range(11):
            if (i, j) == missing:
                continue
            x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
            plain = lambda a, b: [Vector(a), Vector(b)]
            S = edge((x0, y0), (x1, y0), False) if j > 0 else plain((x0, y0), (x1, y0))
            E = edge((x1, y0), (x1, y1), False) if i < 5 else plain((x1, y0), (x1, y1))
            N = edge((x0, y1), (x1, y1), True) if j < 10 else plain((x1, y1), (x0, y1))
            W = edge((x0, y0), (x0, y1), True) if i > 0 else plain((x0, y1), (x0, y0))
            loop = [p for s in (S, E, N, W) for p in s[:-1]]
            c = len(loop)

            def off(k, o):
                a, p, b = loop[k - 1], loop[k], loop[(k + 1) % c]
                n1 = Vector(((p - a).y, -(p - a).x)).normalized()
                n2 = Vector(((b - p).y, -(b - p).x)).normalized()
                m = n1 + n2
                return p - m * (o / max(m.dot(n1), 0.35))

            t = bmesh.new()
            ink = t.verts.layers.float_vector.new("in")
            top = [t.verts.new((*off(k, gap + 0.0025), T)) for k in range(c)]
            t.faces.new(top)
            jit = rng.uniform(-0.0012, 0.0004)
            if (i, j) in curl:
                sx, sy, lift = curl[(i, j)]
                cx, cy = (x0 if sx < 0 else x1), (y1 if sy > 0 else y0)
                for k in range(1, 9):  # cuts across the corner so that it can bend
                    q = Vector((cx - sx * 0.085 * k, cy - sy * 0.085 * k, 0))
                    bmesh.ops.bisect_plane(t, geom=t.verts[:] + t.edges[:] + t.faces[:], plane_co=q, plane_no=(sx, sy, 0), dist=1e-5)
            rim = [(e.link_loops[0].vert, e.link_loops[0].link_loop_next.vert) for e in t.edges if e.is_boundary]
            nxt, prv = {a: b for a, b in rim}, {b: a for a, b in rim}
            ring = {}
            for v in list(nxt):
                n1 = v.co - prv[v].co
                n2 = nxt[v].co - v.co
                n1, n2 = Vector((n1.y, -n1.x, 0)).normalized(), Vector((n2.y, -n2.x, 0)).normalized()
                m = n1 + n2
                o = m / max(m.dot(n1), 0.35)
                A, B, C = t.verts.new(v.co), t.verts.new(v.co + o * 0.0025 - Vector((0, 0, 0.0025))), t.verts.new(v.co + o * 0.0025 - Vector((0, 0, T)))
                B[ink], C[ink] = -o * 0.006, -o * 0.024
                ring[v] = (A, B, C)
            for a, b in rim:
                for k in range(2):
                    t.faces.new((ring[b][k], ring[a][k], ring[a][k + 1], ring[b][k + 1]))
            if (i, j) in curl:
                under = [f for f in t.faces if f.normal.z > 0.9 or len(f.verts) > 4]  # the underside shows where it lifts
                t.normal_update()
                for f in [f for f in t.faces if all(abs(v.co.z - T) < 1e-6 for v in f.verts)]:
                    t.faces.new([t.verts.new((v.co.x, v.co.y, 0.0005)) for v in reversed(f.verts)])
                for v in t.verts:
                    s = 0.70 * 1.0 - (abs(v.co.x - cx) + abs(v.co.y - cy))
                    if s > 0:
                        v.co.z += lift * (s / 0.70) ** 2
                for f in t.faces:
                    f.smooth = len(f.verts) >= 3 and abs(f.normal.z) > 0.9
            else:
                for v in t.verts:
                    if v.co.z > 0.001:
                        v.co.z += jit
            me = bpy.data.meshes.new("t")
            t.to_mesh(me)
            t.free()
            bm.from_mesh(me)
    export_ground("SM_Dorm_GymMat", "M_Dorm_GymMat", bm, GYM)


# ---------------------------------------------------------------------------------------------------------------------
# extra materials on top of the kit's
# ---------------------------------------------------------------------------------------------------------------------
class Nodes:
    """Small helper to paint more on a kit material. Make it after Asset(), which clears the file."""

    def __init__(self, name):
        self.mat = kit._material(name)
        self.nt = self.mat.node_tree
        self.bs = next(x for x in self.nt.nodes if x.type == "BSDF_PRINCIPLED")
        self.pos = self.n("ShaderNodeNewGeometry").outputs["Position"]
        self.pc = self.n("ShaderNodeAttribute", attribute_name="pc").outputs["Vector"]
        xyz = self.n("ShaderNodeSeparateXYZ", {0: self.pos})
        self.x, self.y, self.z = xyz.outputs

    def n(self, t, ins=None, **props):
        x = self.nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            if hasattr(v, "is_output"):
                self.nt.links.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x

    def m(self, op, a, b=0.0, clamp=False):
        return self.n("ShaderNodeMath", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def ramp(self, v, lo, hi):
        return self.n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi}).outputs[0]

    def noise(self, vec, scale, detail=6.0, rough=0.6, stretch=None):
        if stretch:
            vec = self.n("ShaderNodeVectorMath", {0: vec, 1: stretch}, operation="MULTIPLY").outputs[0]
        return self.n("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough}).outputs[0]

    def edge(self, radius=0.01, lo=0.995, hi=0.92):
        b = self.n("ShaderNodeBevel", {"Radius": radius}, samples=8).outputs[0]
        g = self.n("ShaderNodeNewGeometry").outputs["Normal"]
        return self.ramp(self.n("ShaderNodeVectorMath", {0: b, 1: g}, operation="DOT_PRODUCT").outputs["Value"], lo, hi)

    def decal(self, img, u, v):
        """img laid by position: u and v are sockets 0..1."""
        vec = self.n("ShaderNodeCombineXYZ", {0: u, 1: v}).outputs[0]
        return self.n("ShaderNodeTexImage", {0: vec}, image=img, extension="CLIP").outputs[0]

    def get(self, sock):
        s = self.bs.inputs[sock]
        if s.is_linked:
            return s.links[0].from_socket
        v = s.default_value
        return tuple(v) if hasattr(v, "__len__") else v

    def tint(self, fac, colour):
        x = self.n("ShaderNodeMix", data_type="RGBA")
        cols = [i for i in x.inputs if i.type == "RGBA"]
        for s, v in ((x.inputs[0], fac), (cols[0], self.get("Base Color")), (cols[1], lin(colour) if isinstance(colour, str) else colour)):
            if hasattr(v, "is_output"):
                self.nt.links.new(v, s)
            else:
                s.default_value = v
        self.nt.links.new(next(o for o in x.outputs if o.type == "RGBA"), self.bs.inputs["Base Color"])

    def bump(self, height, dist):
        b = self.n("ShaderNodeBump", {"Strength": 1.0, "Distance": dist, "Height": height})
        old = self.bs.inputs["Normal"]
        if old.is_linked:
            self.nt.links.new(old.links[0].from_socket, b.inputs["Normal"])
        self.nt.links.new(b.outputs[0], old)

    def rough(self, fac, value):
        r = self.get("Roughness")
        self.nt.links.new(self.m("ADD", self.m("MULTIPLY", r, self.m("SUBTRACT", 1.0, fac)), self.m("MULTIPLY", fac, value)), self.bs.inputs["Roughness"])


def picture(name, rgb):
    """A decal image that lives only while baking."""
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h)
    im.colorspace_settings.name = "Non-Color"
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = rgb if rgb.ndim == 3 else rgb[..., None]
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    return im


def painted_wood(name, like, a, b, keep=0.5, decal=None, front=None):
    """Weathered wood with old brushed paint that flakes along the grain. decal(N) -> list of (factor, colour)."""
    style(name, like=like)
    N = Nodes(name)
    flake = N.noise(N.pc, 2.6, 10, 0.68, (3.0, 15.0, 15.0))
    broad = N.noise(N.pos, 3.2, 4, 0.5)
    f = N.m("ADD", N.m("MULTIPLY", flake, 0.72), N.m("MULTIPLY", broad, 0.28))
    has = N.ramp(f, 0.60 - 0.30 * keep, 0.62 - 0.30 * keep)
    has = N.m("MULTIPLY", has, N.m("SUBTRACT", 1.0, N.m("MULTIPLY", N.edge(0.009), N.ramp(N.noise(N.pos, 45, 6), 0.35, 0.5)), True), True)
    if front is not None:  # only the side that looks along + this axis was painted
        nrm = N.n("ShaderNodeSeparateXYZ", {0: N.n("ShaderNodeNewGeometry").outputs["Normal"]}).outputs[front]
        has = N.m("MULTIPLY", has, N.ramp(nrm, -0.5, 0.2), True)
    tone = N.n("ShaderNodeMix", {0: N.ramp(N.noise(N.pc, 2.0, 8, 0.65, (1.5, 22, 22)), 0.35, 0.65)}, data_type="RGBA")
    cols = [i for i in tone.inputs if i.type == "RGBA"]
    cols[0].default_value, cols[1].default_value = lin(a), lin(b)
    N.tint(N.m("MULTIPLY", has, 0.93), next(o for o in tone.outputs if o.type == "RGBA"))
    for fac, c in (decal(N) if decal else []):
        N.tint(N.m("MULTIPLY", fac, N.m("MULTIPLY", has, N.ramp(N.noise(N.pos, 22, 9, 0.7), 0.36, 0.54))), c)
    N.tint(N.m("MULTIPLY", N.ramp(N.noise(N.pos, 2.0, 8, 0.6, (9.0, 9.0, 0.9)), 0.55, 0.78), 0.45), "#6A5136")  # rain marks
    N.rough(N.m("MULTIPLY", has, 0.8), 0.62)
    N.bump(has, 0.0012)
    return N


# ---------------------------------------------------------------------------------------------------------------------
# part builders
# ---------------------------------------------------------------------------------------------------------------------
def strands(a, runs, r, mat, sides=3):
    """Many thin cords as one part. runs: lists of points."""
    t, along = bmesh.new(), {}
    for P in runs:
        P = [Vector(p) for p in P]
        if len(P) < 2:
            continue
        rings, up, run = [], None, random.Random(len(along)).uniform(0, 9)
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
            s = d.cross(up)
            run += (p - P[i - 1]).length if i else 0
            ring = []
            for k in range(sides):
                q = 2 * PI * k / sides
                v = t.verts.new(p + (up * math.cos(q) + s * math.sin(q)) * r)
                along[v] = (run, math.cos(q) * r, math.sin(q) * r)
                ring.append(v)
            rings.append(ring)
        for A, B in zip(rings, rings[1:]):
            for k in range(sides):
                t.faces.new((A[k], A[(k + 1) % sides], B[(k + 1) % sides], B[k])).smooth = True
        t.faces.new(rings[0])
        t.faces.new(rings[-1])
    a.add(t, mat, pc=lambda v: along[v])


def knots(a, pts, r, mat):
    t = bmesh.new()
    for i, p in enumerate(pts):
        p, q = Vector(p), Euler((i * 1.7, i * 2.3, i)).to_matrix()
        v = [t.verts.new(p + q @ Vector(c) * r) for c in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        for k in range(4):
            t.faces.new((v[k], v[(k + 1) % 4], v[4])).smooth = True
            t.faces.new((v[(k + 1) % 4], v[k], v[5])).smooth = True
    a.add(t, mat)


def cut_runs(nodes, edges_ok, lines):
    """Split rows and columns of a net where a piece is missing."""
    out = []
    for L in lines:
        cur = [L[0]]
        for p, q in zip(L, L[1:]):
            if edges_ok(p, q):
                cur.append(q)
            else:
                out.append(cur)
                cur = [q]
        out.append(cur)
    return [[nodes[k] for k in r] for r in out if len(r) > 1]


def coil(a, centre, axis, r, turns, pitch, cord, mat, sides=4, per=9, seed=0):
    """A few turns of wire or rope round a bar."""
    ax = Vector(axis).normalized()
    u = ax.orthogonal().normalized()
    v = ax.cross(u)
    n = int(turns * per)
    c, rr = Vector(centre), random.Random(seed)
    strands(a, [[c + ax * ((i / n - 0.5) * turns * pitch + rr.uniform(-0.15, 0.15) * pitch) + (u * math.cos(2 * PI * i / per) + v * math.sin(2 * PI * i / per)) * r
                 for i in range(n + 1)]], cord, mat, sides)


def weld(a, centre, axis, r, bead=0.005, mat="weld", seed=0, n=14):
    ax = Vector(axis).normalized()
    u = ax.orthogonal().normalized()
    v, rr, c = ax.cross(u), random.Random(seed), Vector(centre)
    P = [c + (u * math.cos(2 * PI * i / n) + v * math.sin(2 * PI * i / n)) * (r + rr.uniform(0, 0.0025)) + ax * rr.uniform(-0.002, 0.002) for i in range(n)]
    a.tube(P, bead, mat, segs=5, closed=True)


def cloth(a, fn, nu, nv, thick, mat, keep=None, loc=(0, 0, 0), smooth=True):
    """A bent sheet with two sides. fn(u, v) -> point; keep(i, j) -> False leaves a hole."""
    t = bmesh.new()
    P = [[Vector(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    lay = [[], []]
    for j in range(nv + 1):
        for s in (0, 1):
            lay[s].append([])
        for i in range(nu + 1):
            du = P[j][min(i + 1, nu)] - P[j][max(i - 1, 0)]
            dv = P[min(j + 1, nv)][i] - P[max(j - 1, 0)][i]
            n = du.cross(dv).normalized() * thick * 0.5
            lay[0][j].append(t.verts.new(P[j][i] + n))
            lay[1][j].append(t.verts.new(P[j][i] - n))
    ok = lambda i, j: 0 <= i < nu and 0 <= j < nv and (keep is None or keep(i, j))
    for j in range(nv):
        for i in range(nu):
            if not ok(i, j):
                continue
            for s in (0, 1):
                q = [lay[s][j][i], lay[s][j][i + 1], lay[s][j + 1][i + 1], lay[s][j + 1][i]]
                t.faces.new(q if s == 0 else q[::-1]).smooth = smooth
            for di, dj, p, q in ((0, -1, (j, i), (j, i + 1)), (0, 1, (j + 1, i), (j + 1, i + 1)), (-1, 0, (j, i), (j + 1, i)), (1, 0, (j, i + 1), (j + 1, i + 1))):
                if not ok(i + di, j + dj):
                    t.faces.new((lay[0][p[0]][p[1]], lay[0][q[0]][q[1]], lay[1][q[0]][q[1]], lay[1][p[0]][p[1]]))
    bmesh.ops.delete(t, geom=[v for v in t.verts if not v.link_faces], context="VERTS")
    a.add(t, mat, loc)


def cinder(a, loc, rot, seed=0, size=(0.39, 0.19, 0.19), mat="concrete"):
    """Hollow concrete block (holes along its own Z) with knocked-off corners."""
    rr = random.Random(seed)
    hx, hy, hz, w = size[0] / 2, size[1] / 2, size[2] / 2, 0.032
    xs, ys = [-hx, -hx + w, -w / 2, w / 2, hx - w, hx], [-hy, -hy + w, hy - w, hy]
    t = bmesh.new()
    V = [[t.verts.new((x, y, -hz)) for x in xs] for y in ys]
    fs = [t.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i])) for j in range(3) for i in range(5) if not (j == 1 and i in (1, 3))]
    ex = bmesh.ops.extrude_face_region(t, geom=fs)
    bmesh.ops.translate(t, vec=(0, 0, 2 * hz), verts=[v for v in ex["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    for _ in range(3):  # broken corners
        c = Vector((rr.choice((-hx, hx)), rr.choice((-hy, hy)), rr.choice((-hz, hz))))
        n = Vector((math.copysign(rr.uniform(0.5, 1), c.x), math.copysign(rr.uniform(0.5, 1), c.y), math.copysign(rr.uniform(0.5, 1), c.z))).normalized()
        bmesh.ops.bisect_plane(t, geom=t.verts[:] + t.edges[:] + t.faces[:], plane_co=c - n * rr.uniform(0.012, 0.03), plane_no=n, clear_outer=True)
        bmesh.ops.holes_fill(t, edges=[e for e in t.edges if e.is_boundary], sides=0)
    es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.5]
    bmesh.ops.bevel(t, geom=es, offset=0.004, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    a.add(t, mat, loc, rot)


def sandbag(a, loc, rot, seed, size=(0.42, 0.25, 0.13)):
    """A filled sack, flat below, with a tied neck."""
    rr = random.Random(seed)
    p = [rr.uniform(0, 6) for _ in range(6)]
    t = bmesh.new()
    bmesh.ops.create_uvsphere(t, u_segments=22, v_segments=12, radius=1)
    bmesh.ops.rotate(t, matrix=Matrix.Rotation(PI / 2, 3, "Y"), verts=t.verts)
    sg = lambda v, e: math.copysign(abs(v) ** e, v)
    for v in t.verts:
        x, y, z = sg(v.co.x, 0.62), sg(v.co.y, 0.75), sg(v.co.z, 0.8)
        k = 1 + 0.05 * math.sin(5 * x + p[0]) * math.cos(4 * y + p[1]) + 0.035 * math.sin(11 * x + 7 * y + p[2])
        wr = 0.05 * math.sin(16 * y + p[3]) * max(0, abs(x) - 0.55) * 2
        v.co = Vector((x * size[0] / 2, y * size[1] / 2 * k * (1 - 0.18 * max(0, abs(x) - 0.6)), max(z * k + wr, -0.82) * size[2] / 2 - 0.02 * math.cos(2.5 * x) * size[2]))
    lo = min(v.co.z for v in t.verts)
    bmesh.ops.translate(t, vec=(0, 0, -lo), verts=t.verts)
    M = Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4()
    a.add(t, "sack", (0, 0, 0), M, smooth=True)
    h = size[2] * 0.42
    neck = [(size[0] / 2 - 0.02, 0.024), (size[0] / 2 + 0.012, 0.013), (size[0] / 2 + 0.05, 0.036)]
    t = bmesh.new()
    rings = [[t.verts.new((x, r * math.cos(2 * PI * k / 12) * (1 + 0.25 * math.sin(3 * k) * (i == 2)), h + r * 0.7 * math.sin(2 * PI * k / 12))) for k in range(12)]
             for i, (x, r) in enumerate(neck)]
    for A, B in zip(rings, rings[1:]):
        for k in range(12):
            t.faces.new((A[k], A[(k + 1) % 12], B[(k + 1) % 12], B[k])).smooth = True
    t.faces.new(rings[0])
    t.faces.new(rings[-1])
    a.add(t, "sack", (0, 0, 0), M)
    c = M @ Vector((size[0] / 2 + 0.012, 0, h))
    coil(a, c, M.to_3x3() @ Vector((1, 0, 0)), 0.014, 2.5, 0.005, 0.003, "rope", seed=seed)


# ---------------------------------------------------------------------------------------------------------------------
# props
# ---------------------------------------------------------------------------------------------------------------------
def export_with_hulls(ob, hulls):
    """The FBX once more with its collision: UCX_<name>_nn, one convex hull each"""
    made = []
    for i, pts in enumerate(hulls):
        b = bmesh.new()
        for p in pts:
            b.verts.new(p)
        bmesh.ops.convex_hull(b, input=b.verts)
        bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context="VERTS")
        me = bpy.data.meshes.new("UCX_%s_%02d" % (ob.name, i))
        b.to_mesh(me)
        b.free()
        o = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(o)
        made.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in made + [ob]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[KIT] %s: %d hulls" % (ob.name, len(made)))
    for o in made:
        bpy.data.objects.remove(o)


GOAL = (1.75, 2.25, 0.04, 1.0)                                                   # posts' middle, height of the bar's middle, radius, depth of the net


def goal_bar(x):
    """The crossbar with the dent of a hundred pull-ups"""
    return Vector((x, 0.012 * math.exp(-((x - 0.3) / 0.35) ** 2), GOAL[1] - 0.036 * math.exp(-((x - 0.3) / 0.46) ** 2) - 0.007 * math.cos(x * 0.88)))


def goal_post(s):
    W, H = GOAL[:2]
    return [(s * W, 0, 0.006), (s * W + 0.003, 0.004, 0.6), (s * W + (0.008 if s > 0 else -0.002), 0.006, 1.35), (s * W, 0, H - 0.008)]


def goal_hulls(W, H, R, D, roof):
    """G-151, collision: round posts and bar, and the net as closed walls that begin at the cords and are thick to the outside, so a hard shot neither goes through nor hangs in it.
    roof: (y, z) of the net from behind the bar over the rear edge to the ground."""
    T, out = 0.05, []
    ring = lambda r: [(r * math.cos(PI * (k + 0.5) / 4), r * math.sin(PI * (k + 0.5) / 4)) for k in range(8)]
    for s in (-1, 1):
        out.append([(s * W + u, v, z) for u, v in ring(R * 1.08) for z in (0.0, H)])
        out.append([(s * (W + t), y, z) for y, z in [(R, 0.0)] + [(R, roof[0][1])] + roof[1:] for t in (0.012, 0.012 + T)])
    out.append([(x, u, H + v) for u, v in ring(R * 1.08) for x in (-W - R, W + R)])
    for x0, x1, y0 in ((-1.55, -0.96, D - 0.13), (1.09, 1.51, D - 0.05)):          # the sandbags and the cinder block
        out.append([(x, y, z) for x in (x0, x1) for y in (y0, D + 0.15) for z in (0.0, 0.22)])
    for (y0, z0), (y1, z1) in zip(roof, roof[1:]):
        n = Vector((0, z0 - z1, y1 - y0)).normalized() * T
        out.append([(x, y + k * n.y, max(0.0, z + k * n.z)) for y, z in ((y0, z0), (y1, z1)) for x in (-W - T, W + T) for k in (0, 1)])
    return out


def build_goal():
    """G-151: 3.5 m wide and 2.3 m high (it was 2.8 x 1.9), the net's cords and cells as before. The weights lie so that nothing reaches further back than 1.18 m."""
    a = Asset("SM_Dorm_Goal", seed=11)
    style("goal_paint", like="paint_white", a="#DAD5C7", b="#B9B19D", wear=0.85, rust=0.6, rough=0.5, streaks=0.8, edge=0.01)
    style("weld", like="steel_rusty", a="#5A4436", b="#3E332C", bump=0.25)
    style("sack", like="cloth_canvas", a="#A0895F", b="#7D6845", bump=0.35, grime=0.9)
    style("net_old", like="rope", a="#BDB49C", b="#978C72", under="#D6CFBC", dust=0.75, bump=0.1)
    style("net_blue", like="rope", a="#4A7391", b="#38586F", under="#8CA5B5", bump=0.1)
    N = Nodes("sack")
    N.bump(N.m("MULTIPLY", N.m("SINE", N.m("MULTIPLY", N.n("ShaderNodeSeparateXYZ", {0: N.pc}).outputs[0], 900.0)),
               N.m("SINE", N.m("MULTIPLY", N.n("ShaderNodeSeparateXYZ", {0: N.pc}).outputs[1], 900.0))), 0.0007)
    (W, H, R, D), bar, rnd = GOAL, goal_bar, random.Random(2)

    a.tube([bar(-W - R + (2 * W + 2 * R) * i / 32) for i in range(33)], R, "goal_paint", segs=16)
    for s in (-1, 1):
        a.tube(goal_post(s), R, "goal_paint", segs=16, smooth_path=4)
        weld(a, (s * W, 0, H - R - 0.004), (0, 0, 1), R - 0.001, 0.006, seed=s + 5)
        # foot plate with two spikes
        a.box((0.17, 0.15, 0.009), (s * W, 0, 0.0045), "steel_rusty", bevel=0.002)
        weld(a, (s * W, 0, 0.011), (0, 0, 1), R, 0.005, seed=s + 8)
        for q in (-1, 1):
            a.bolt((s * W + q * 0.064, 0.053 * q, 0.009), r=0.012)
        # corner gusset
        t = bmesh.new()
        tri = [(0, 0), (0.20, 0), (0.18, -0.02), (0.02, -0.18), (0, -0.20)]
        A, B = [[t.verts.new((-s * x, y, z)) for x, z in tri] for y in (-0.003, 0.003)]
        t.faces.new(A)
        t.faces.new(B)
        for k in range(5):
            t.faces.new((A[k], A[(k + 1) % 5], B[(k + 1) % 5], B[k]))
        a.add(t, "goal_paint", (s * (W - R + 0.004), 0, H - R + 0.004))
        # stay: back from the corner, then down to the ground bar
        dent = 0.03 if s < 0 else 0.0
        stay = [(s * W, 0.0, H - 0.02), (s * W, 0.30, H - 0.04), (s * W, 0.56, H - 0.075), (s * W, 0.66, H - 0.16), (s * (W - 0.004), 0.71, H - 0.34),
                (s * (W - dent), 0.835, 1.15), (s * W, 0.95, 0.34), (s * W, D, 0.03)]
        a.tube(stay, 0.020, "goal_paint", segs=10, smooth_path=3)
        weld(a, (s * W, R + 0.001, H - 0.021), (0, 1, 0), 0.018, 0.005, seed=s + 12, n=10)
        a.tube([(s * W, R - 0.004, 0.024), (s * W, D, 0.024)], 0.018, "steel_rusty" if s > 0 else "goal_paint", segs=10)
        weld(a, (s * W, R + 0.001, 0.024), (0, 1, 0), 0.018, 0.004, seed=s + 17, n=10)
        # a brace half way
        a.tube([(s * W, R - 0.006, 1.12), (s * W, 0.836 if s > 0 else 0.841, 1.15)], 0.012, "steel_rusty", segs=8)
    a.tube([(-W - 0.018, D, 0.024), (-0.6, D + 0.006, 0.026), (0.5, D - 0.008, 0.022), (W + 0.018, D, 0.024)], 0.018, "goal_paint", segs=10, smooth_path=4)
    # splint over the dent, held by wire
    c = bar(0.3)
    a.box((0.46, 0.034, 0.005), c + Vector((0, 0, -R - 0.002)), "steel_rusty", bevel=0.0015)
    a.box((0.46, 0.005, 0.034), c + Vector((0, -0.0165, -R - 0.004 + 0.0)), "steel_rusty", bevel=0.0015)
    for q in (-0.17, 0.0, 0.175):
        coil(a, bar(0.3 + q) + Vector((0, -0.001, -0.004)), (1, 0, 0), R + 0.0085, 4.2, 0.0055, 0.0022, "steel_dark", sides=4, per=12, seed=int(q * 100))

    # -- the net ------------------------------------------------------------------------------------------------------
    nx, nv = 28, 22
    path = [Vector((0, 0.034, H - 0.012)), Vector((0, 0.30, H - 0.024)), Vector((0, 0.575, H - 0.06)), Vector((0, 0.68, H - 0.15)), Vector((0, 0.727, H - 0.34)), Vector((0, 0.852, 1.15)), Vector((0, 0.967, 0.34)), Vector((0, D + 0.012, 0.045))]
    cum = [0.0]
    for p, q in zip(path, path[1:]):
        cum.append(cum[-1] + (q - p).length)

    def on_path(v):
        s = v * cum[-1]
        k = max(i for i in range(len(path) - 1) if cum[i] <= s + 1e-9)
        return path[k].lerp(path[k + 1], (s - cum[k]) / (cum[k + 1] - cum[k]))

    nodes, lines = {}, []
    for i in range(nx + 1):
        for j in range(nv + 1):
            u, v = i / nx, j / nv
            p = on_path(v)
            s = math.sin(PI * u) ** 0.7
            top = math.exp(-((v - 0.20) / 0.12) ** 2)
            mid = math.sin(PI * min(1, max(0, (v - 0.12) / 0.88)))
            x = (2 * u - 1) * (W - 0.004)
            p = Vector((x, p.y, p.z))
            scal = abs(math.sin(u * nx / 3.5 * PI))  # it hangs between its ties
            p.z -= s * (0.13 * top + 0.025) + 0.03 * scal * max(0, 1 - 7 * v)
            p.y += s * mid * (0.035 * math.sin(5 * u + 1) - 0.05 * math.sin(2.5 * PI * v)) - 0.02 * s * top
            if v > 0.8:  # torn off the ground bar on one side and lying in folds
                loose = math.exp(-((u - 0.66) / 0.13) ** 2) * (v - 0.8) / 0.2
                p.z += 0.10 * loose
                p.y -= 0.17 * loose
            p += Vector((rnd.uniform(-0.011, 0.011), rnd.uniform(-0.006, 0.006) * (0 < j < nv), rnd.uniform(-0.011, 0.011) * (0 < j < nv)))
            p.y = min(p.y, D + 0.025)
            nodes[i, j] = p
    lines += [[(i, j) for j in range(nv + 1)] for i in range(nx + 1)] + [[(i, j) for i in range(nx + 1)] for j in range(nv + 1)]
    holes = [((7.6, 8.2), (2.3, 2.6)), ((18.5, 13.5), (1.6, 2.2)), ((14.5, 5.0), (1.0, 1.2))]
    gone = lambda k: any(math.hypot((k[0] - c[0]) / r[0], (k[1] - c[1]) / r[1]) < 1 for c, r in holes)
    single = {((3, 14), (4, 14)), ((11, 11), (11, 12)), ((21, 7), (22, 7)), ((16, 17), (16, 18)), ((12, 15), (13, 15)), ((5, 4), (5, 5))}
    ok = lambda p, q: not gone(p) and not gone(q) and (p, q) not in single
    runs = cut_runs(nodes, ok, lines)
    for (p, q) in [(p, q) for L in lines for p, q in zip(L, L[1:])]:  # frayed ends hang round the holes
        if gone(p) != gone(q) and rnd.random() < 0.8:
            s, e = (nodes[q], nodes[p]) if gone(p) else (nodes[p], nodes[q])
            l = rnd.uniform(0.4, 0.9)
            runs.append([s, s.lerp(e, 0.5 * l) + Vector((0, rnd.uniform(-0.01, 0.015), -0.018)), s.lerp(e, 0.62 * l) + Vector((rnd.uniform(-0.01, 0.01), rnd.uniform(-0.01, 0.02), -0.018 - 0.07 * l))])
    for s in (-1, 1):
        sn, rows, cs = {}, 19, 7
        for j in range(rows + 1):
            z = 0.045 + (H - 0.10) * j / rows
            k = next((i for i in range(1, len(path)) if path[i].z <= z), len(path) - 1)
            p, q = path[k - 1], path[k]
            ym = p.y + (q.y - p.y) * min(1, max(0, (p.z - z) / max(p.z - q.z, 1e-6)))
            for i in range(cs + 1):
                w = i / cs
                bulge = 0.03 * math.sin(PI * w) * math.sin(PI * j / rows) * (1 + 0.4 * math.sin(j))
                sn[i, j] = Vector((s * (W + 0.0 + bulge) + rnd.uniform(-0.004, 0.004), 0.03 + (ym - 0.03) * w + rnd.uniform(-0.007, 0.007) * (0 < i < cs), z - 0.025 * math.sin(PI * w) + rnd.uniform(-0.008, 0.008)))
        bad = (lambda k: math.hypot((k[0] - 4) / 1.6, (k[1] - 5) / 2.2) < 1) if s > 0 else (lambda k: math.hypot((k[0] - 3) / 1.2, (k[1] - 12) / 1.6) < 1)
        ln = [[(i, j) for j in range(rows + 1)] for i in range(cs + 1)] + [[(i, j) for i in range(cs + 1)] for j in range(rows + 1)]
        runs += cut_runs(sn, lambda p, q: not bad(p) and not bad(q), ln)
    a.density = 0.8
    strands(a, runs, 0.0034, "net_old")
    knots(a, [v for k, v in nodes.items() if not gone(k) and k[1] > 0], 0.0075, "net_old")
    # the big hole is closed with a piece of blue fishing net, sewn on by hand
    at = lambda i, j: nodes[min(max(int(i), 0), nx - 1), min(max(int(j), 0), nv - 1)].lerp(nodes[min(int(i) + 1, nx), min(max(int(j), 0), nv - 1)], i % 1).lerp(
        nodes[min(max(int(i), 0), nx - 1), min(int(j) + 1, nv)].lerp(nodes[min(int(i) + 1, nx), min(int(j) + 1, nv)], i % 1), j % 1)
    pn, m = {}, 11
    for i in range(m + 1):
        for j in range(m + 1):
            pi, pj = 4.7 + 5.9 * i / m + 0.25 * math.sin(j), 5.1 + 6.3 * j / m + 0.25 * math.sin(i * 1.3)
            pn[i, j] = at(pi, pj) + Vector((rnd.uniform(-0.006, 0.006), 0.011 + 0.02 * math.sin(PI * i / m) * math.sin(PI * j / m), rnd.uniform(-0.006, 0.006)))
    ln = [[(i, j) for j in range(m + 1)] for i in range(m + 1)] + [[(i, j) for i in range(m + 1)] for j in range(m + 1)]
    lost = lambda k: k[0] + k[1] < 1 or (k[0] > 9 and k[1] > 9)
    strands(a, cut_runs(pn, lambda p, q: not lost(p) and not lost(q), ln), 0.0026, "net_blue")
    sew = [pn[0, j] for j in range(1, m + 1)] + [pn[i, m] for i in range(1, 10)]
    for p in sew[::2]:
        coil(a, p + Vector((0, -0.005, 0)), (0.6, 0.2, 1), 0.010, 2.2, 0.006, 0.0022, "rope", sides=3, per=7, seed=int(p.x * 99))
    # the second hole was only laced shut
    L = []
    for k in range(8):
        j, d = 11 + k // 2 + k % 2, 1 if k % 2 else -1
        i = 18
        while gone((i, j)):
            i += d
        L.append(nodes[i + (i == 18) * d, j] + Vector((0, 0.006, 0)))
    strands(a, [L], 0.0032, "net_blue", sides=4)
    # ties on the crossbar and along the stays and the ground bar
    for k in range(17):
        x = -W + 0.07 + (2 * W - 0.14) * k / 16
        if abs(x - 0.3) > 0.2:
            coil(a, bar(x) + Vector((0, 0, 0)), (1, 0.1 * math.sin(k), 0), R + 0.003, 1.6 + (k % 3) * 0.5, 0.008, 0.003, "rope" if k % 4 else "net_blue", sides=3, per=9, seed=k)
    for s in (-1, 1):
        for z0, y0 in ((H - 0.040, 0.30), (1.62, 0.762), (1.00, 0.856), (0.45, 0.935)):
            coil(a, (s * W, y0, z0), (0, 0.15, 1) if z0 < 1.5 else (0, 1, 0), 0.021, 2.0, 0.007, 0.0028, "rope", sides=4, per=8, seed=int(z0 * 50))
    for x in (-1.60, -0.80, -0.30, 0.55):
        coil(a, (x, D, 0.025), (1, 0, 0), 0.021, 2.0, 0.007, 0.0028, "rope", sides=4, per=8, seed=int(x * 50))
    # weights: sacks on one side, a concrete block on the other
    a.density = 0.75
    sandbag(a, (-1.28, D + 0.01, 0.0), (0.0, 0.02, 0.07), 3, (0.50, 0.27, 0.14))
    sandbag(a, (-1.19, D - 0.005, 0.111), (0.03, -0.05, 3.03), 4, (0.44, 0.24, 0.12))
    tilt, c = -0.358, Vector((1.30, D + 0.046, 0.122))  # one edge on the ground, leaning on the bar
    cinder(a, c, (tilt, 0, 0), 5)
    sq = [c + Vector((x, y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt))) for x, y, z in
          ((0.0, -0.098, -0.098), (0.004, 0.098, -0.098), (0.006, 0.098, 0.098), (0.002, -0.098, 0.098), (-0.005, -0.098, -0.098))]
    strands(a, [sq, [p + Vector((0.010, 0, 0)) for p in sq]], 0.0035, "rope", 5)
    knots(a, [sq[3]], 0.011, "rope")
    ob = a.finish(tex=tex_size(2048), cam=(0.75, -1.25, 0.45))
    export_with_hulls(ob, goal_hulls(W, H, R, D, [(R, H + 0.012), (0.56, H - 0.050), (0.72, H - 0.18), (D + 0.02, 0.0)]))
    shoot("SM_Dorm_Goal_back", ((-1.2, 0.3, 0.0), (0.8, 1.2, 1.5)), (-0.6, 1.2, 0.5))
    shoot("SM_Dorm_Goal_corner", ((0.0, -0.1, 1.75), (0.8, 0.2, 2.3)), (0.3, -1.2, 0.1))
    return ob


def build_hoop():
    a = Asset("SM_Dorm_Hoop", seed=21)
    style("weld", like="steel_rusty", a="#5A4436", b="#3E332C", bump=0.25)
    style("pole", like="paint_green", a="#5F7A6C", b="#4A6256", wear=0.75, rust=0.68)
    style("rim_orange", like="paint_orange", wear=0.6, rust=0.45, edge=0.006)
    style("net_old", like="rope", a="#CFC7B2", b="#A79C82", bump=0.1)
    style("ticking", like="cloth_canvas", a="#B8AE97", b="#9A8E74", grime=0.9)
    style("foam", like="cloth_canvas", a="#C79A45", b="#A57A30", bump=0.8)
    style("concrete_foot", like="concrete", a="#7C766B", b="#5E5950", under="#8B857A", bump=1.2, wear=0.4)
    rnd = random.Random(4)
    n = 512
    u, v = np.meshgrid((np.arange(n) + 0.5) / n * 1.5 - 0.75, (np.arange(n) + 0.5) / n * 1.0)  # y and z - 2.9
    d = np.minimum(rect_dist(u, v, -0.295, 0.17, 0.295, 0.62), 9)
    sq = sm(0.026 - d, -0.002, 0.002)
    frame = sm(0.021 - rect_dist(u, v, -0.71, 0.04, 0.71, 0.96), -0.002, 0.002)

    def target(N):
        im = picture("target", np.stack([sq, frame, np.zeros_like(sq)], -1).astype(np.float32))
        c = N.n("ShaderNodeSeparateColor", {0: N.decal(im, N.m("DIVIDE", N.m("ADD", N.y, 0.75), 1.5), N.m("SUBTRACT", N.z, 2.9))})
        return [(c.outputs[0], "#A8382B"), (c.outputs[1], "#35506B")]

    painted_wood("board", "wood_weathered", "#D3CEC0", "#B4AD9A", 0.52, target, front=0)
    N = Nodes("concrete_foot")
    N.tint(N.m("MULTIPLY", N.ramp(N.n("ShaderNodeTexVoronoi", {"Vector": N.pos, "Scale": 55.0}).outputs["Distance"], 0.32, 0.24), 0.45), "#A39A88")
    N.tint(N.m("MULTIPLY", N.ramp(N.m("ABSOLUTE", N.m("SUBTRACT", N.noise(N.pos, 6, 4, 0.5), 0.5)), 0.006, 0.002), N.ramp(N.noise(N.pos, 5), 0.5, 0.56)), "#39342D")  # cracks
    N = Nodes("ticking")  # blue mattress stripes round the pole
    PX, fx = -0.90, -0.375
    ang = N.m("ARCTAN2", N.y, N.m("SUBTRACT", N.x, PX))
    N.tint(N.m("MULTIPLY", N.ramp(N.m("SINE", N.m("MULTIPLY", ang, 18.0)), 0.35, 0.5), N.ramp(N.noise(N.pos, 12, 8, 0.7), 0.3, 0.5)), "#586A80")
    N.tint(N.m("MULTIPLY", N.ramp(N.noise(N.pos, 4, 7, 0.6), 0.52, 0.66), 0.6), "#5E4A31")

    # an old truck tyre, filled with concrete
    tyre = [(0.175, 0.030), (0.200, 0.008), (0.250, 0.002), (0.288, 0.014), (0.302, 0.045), (0.305, 0.10), (0.302, 0.155), (0.288, 0.186), (0.250, 0.198), (0.200, 0.192), (0.175, 0.170)]
    a.lathe(tyre + [tyre[0]], (PX, 0, 0), "rubber", segs=40)
    for r, z in ((0.215, 0.1975), (0.272, 0.1945)):  # ribs on the side wall
        a.tube([(PX + r * math.cos(2 * PI * k / 36), r * math.sin(2 * PI * k / 36), z) for k in range(36)], 0.0028, "rubber", segs=4, closed=True)
    for k in range(30):
        q = 2 * PI * k / 30
        for s in (-1, 1):
            a.box((0.016, 0.036, 0.062), (PX + 0.303 * math.cos(q + s * 0.05), 0.303 * math.sin(q + s * 0.05), 0.10 + s * 0.037), "rubber", (s * 0.35, 0, q + s * 0.05), bevel=0.003)
    t, rings = bmesh.new(), []
    for i, (r, z) in enumerate(((0.185, 0.10), (0.188, 0.165), (0.160, 0.196), (0.12, 0.212), (0.085, 0.225), (0.05, 0.238))):
        rings.append([t.verts.new(((r + (rnd.uniform(-0.007, 0.007) if i > 1 else 0)) * math.cos(2 * PI * k / 20), r * math.sin(2 * PI * k / 20), z + rnd.uniform(-0.006, 0.006) * (i > 0))) for k in range(20)])
    for A, B in zip(rings, rings[1:]):
        for k in range(20):
            t.faces.new((A[k], A[(k + 1) % 20], B[(k + 1) % 20], B[k])).smooth = i > 1
    t.faces.new(rings[-1])
    a.add(t, "concrete_foot", (PX, 0, 0))
    for q, r, s in ((0.6, 0.12, 0.03), (2.4, 0.13, 0.022), (4.4, 0.125, 0.026)):  # stones in the mix
        a.sphere(s, (PX + r * math.cos(q), r * math.sin(q), 0.205), "concrete", (1.2, 0.9, 0.6), (0, 0.2, q), 8, 6)

    # pole: a water pipe with a thinner one pushed in and welded
    a.density = 0.8
    a.tube([(PX, 0, 0.12), (PX + 0.004, 0.003, 0.8), (PX - 0.003, 0.002, 1.5), (PX, 0, 2.08)], 0.057, "pole", segs=18, smooth_path=3)
    a.tube([(PX, 0, 2.02), (PX, 0, 2.8), (PX, 0, 3.74)], 0.045, "pole", segs=16)
    a.cyl(0.064, 0.12, (PX, 0, 2.05), "steel_rusty", segs=18, bevel=0.003)
    weld(a, (PX, 0, 2.113), (0, 0, 1), 0.047, 0.007, seed=1)
    weld(a, (PX, 0, 1.988), (0, 0, 1), 0.058, 0.006, seed=2)
    for q in (0.5, 2.6, 4.7):
        a.bolt((PX + 0.064 * math.cos(q), 0.064 * math.sin(q), 2.05), normal=(math.cos(q), math.sin(q), 0), r=0.011)
    a.cyl(0.049, 0.008, (PX, 0, 3.742), "steel_rusty", segs=16, bevel=0.002)
    # mattress padding tied on
    t, rings, H0, H1, sg = bmesh.new(), [], 0.62, 1.72, 26
    ties = (0.74, 0.98, 1.22, 1.44, 1.63)
    zs = sorted([H0, 0.645, 0.67, 0.86, 0.92, 1.04, 1.10, 1.16, 1.29, 1.34, 1.39, 1.53, 1.56, 1.69, H1] + [q + d for q in ties for d in (-0.035, -0.014, 0.014, 0.035)])
    rows = len(zs) - 1
    for j in range(rows + 1):
        z = zs[j]
        pinch = sum(math.exp(-((z - q) / 0.030) ** 4) for q in ties)
        ring = []
        for k in range(sg):
            q = 2 * PI * k / sg
            r = 0.108 - 0.022 * pinch + (1 - min(1, pinch)) * (0.006 * math.sin(3 * q + 5 * z) + 0.005 * math.sin(5 * q - 13 * z)) - 0.02 * (j in (0, rows))
            if abs(k - 4) < 1:
                r -= 0.016 * (1 - min(1, pinch))  # the open seam
            ring.append(t.verts.new((PX + r * math.cos(q), r * math.sin(q), z + 0.010 * math.sin(2 * q + 1) * (j in (0, 1, rows - 1, rows)))))
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        for k in range(sg):
            t.faces.new((A[k], A[(k + 1) % sg], B[(k + 1) % sg], B[k])).smooth = True
    inner = [[t.verts.new((PX + 0.056 * math.cos(2 * PI * k / sg), 0.056 * math.sin(2 * PI * k / sg), z)) for k in range(sg)] for z in (H0 + 0.004, H1 - 0.004)]
    for R0, R1 in ((rings[0], inner[0]), (rings[-1], inner[1])):
        for k in range(sg):
            t.faces.new((R0[k], R0[(k + 1) % sg], R1[(k + 1) % sg], R1[k]))
    a.add(t, "ticking")
    for k, z in enumerate(ties):
        coil(a, (PX, 0, z), (0.06 * math.sin(k * 2), 0.05, 1), 0.0905, 2.15, 0.011, 0.0048, "rope", sides=5, per=16, seed=k)
        q = k * 1.3 - 0.6
        p = Vector((PX + 0.096 * math.cos(q), 0.096 * math.sin(q), z))
        knots(a, [p], 0.014, "rope")
        o = Vector((math.cos(q), math.sin(q), 0))
        strands(a, [[p, p + o * 0.018 + Vector((0, 0.01, -0.03)), p + o * 0.012 + Vector((0.01, 0.02, -0.085))], [p, p + o * 0.016 + Vector((0, -0.015, -0.02)), p + o * 0.01 + Vector((0, -0.03, -0.06))]], 0.004, "rope", 5)
    a.sphere(0.032, (PX + 0.088 * math.cos(0.4), 0.088 * math.sin(0.4), 1.33), "foam", (0.6, 1.0, 1.7), (0, 0, 0.4), 10, 8)

    # backboard: six planks, one new, one split and mended
    th, ph, z0 = 0.028, 1.0 / 6, 2.90
    cx = fx - th / 2
    for k in range(6):
        z = z0 + ph * (k + 0.5)
        w = ph - 0.007 - rnd.uniform(0, 0.003)
        dy, dx = rnd.uniform(-0.008, 0.008), rnd.uniform(-0.0015, 0.0015)
        if k == 3:  # split with a jagged gap
            jag = [0.0, 0.012, -0.006, 0.016, 0.004, -0.010]
            for s in (-1, 1):
                t = bmesh.new()
                far = s * (0.75 + dy * s)
                prof = [(0.24 + j + s * 0.0035, -w / 2 + w * i / 5) for i, j in enumerate(jag)]
                F = [[t.verts.new((x, y, q)) for y, q in prof] + [t.verts.new((x, far, w / 2)), t.verts.new((x, far, -w / 2))] for x in (-th / 2, th / 2)]
                t.faces.new(F[0])
                t.faces.new(F[1])
                m = len(F[0])
                for i in range(m):
                    t.faces.new((F[0][i], F[0][(i + 1) % m], F[1][(i + 1) % m], F[1][i]))
                bmesh.ops.recalc_face_normals(t, faces=t.faces)
                bmesh.ops.bevel(t, geom=[e for e in t.edges if e.calc_face_angle(0) > 1.2], offset=0.003, segments=1, affect="EDGES", clamp_overlap=True)
                a.add(t, "board", (cx, 0, z), (0.004 * s, 0, 0))
            a.box((0.004, 0.22, 0.045), (fx + 0.0022, 0.245, z + 0.02), "steel_rusty", (0.06, 0, 0), bevel=0.001)
            for y in (0.155, 0.195, 0.295, 0.335):
                a.bolt((fx + 0.004, y, z + 0.02 + (y - 0.245) * 0.06), "steel", (1, 0, 0), 0.007)
        else:
            a.box((th, 1.5 + rnd.uniform(-0.02, 0.0), w), (cx + dx, dy, z), "wood_pale" if k == 5 else "board", (rnd.uniform(-0.003, 0.003), 0, 0), bevel=0.0045, warp=0.0025, cuts=6)
        for y in (-0.52, 0.52):
            for q in (-0.04, 0.04):
                a.bolt((fx + 0.001, y + rnd.uniform(-0.008, 0.008), z + q), "steel_rusty", (1, 0, 0), 0.006)
    a.density = 0.55
    bx = fx - th - 0.021
    for y in (-0.52, 0.52):
        a.box((0.042, 0.07, 0.98), (bx, y, 3.40), "wood_weathered", (0.01 * y, 0, 0), bevel=0.004, warp=0.0015, cuts=3)
    for z in (3.12, 3.62):  # steel rails behind, carried by the arms
        a.box((0.038, 1.20, 0.038), (bx - 0.040, 0, z), "steel_rusty", bevel=0.003)
        for y in (-0.52, 0.52):
            a.bolt((bx - 0.059, y, z), "steel", (-1, 0, 0), 0.012)
        L = bx - 0.058 - PX
        a.box((L, 0.040, 0.040), (PX + L / 2, 0.0, z), "pole", bevel=0.003)
        weld(a, (PX + 0.046, 0, z), (1, 0, 0), 0.026, 0.006, seed=int(z * 7), n=10)
        for s in (-1, 1):  # side braces
            a.tube([(PX + 0.03, s * 0.030, z), (bx - 0.055, s * 0.46, z)], 0.011, "pole", segs=8)
    a.tube([(PX + 0.035, 0, 2.56), (PX + 0.20, 0, 2.80), (bx - 0.045, 0, 3.10)], 0.016, "pole", segs=10)
    weld(a, (PX + 0.044, 0, 2.565), (1, 0, 1), 0.016, 0.005, seed=40, n=9)
    # the rail is tied to the pole with wire where a weld broke
    coil(a, (PX, 0, 3.12), (0.1, 0, 1), 0.049, 5.2, 0.006, 0.0022, "steel", sides=4, per=12, seed=3)

    # ring, plate, braces, hooks
    a.density = 1.0
    rr, rt, rz = 0.225 + 0.0085, 0.0085, 3.05
    a.tube([(rr * math.cos(2 * PI * k / 40), rr * math.sin(2 * PI * k / 40), rz) for k in range(40)], rt, "rim_orange", segs=10, closed=True)
    a.box((0.010, 0.20, 0.13), (fx + 0.006, 0, rz - 0.035), "rim_orange", bevel=0.002)
    for y in (-0.08, 0.08):
        for z in (-0.083, 0.012):
            a.bolt((fx + 0.011, y, rz + z), "steel_rusty", (1, 0, 0), 0.010)
    a.box((0.155, 0.10, 0.007), (fx + 0.08, 0, rz + 0.001), "rim_orange", bevel=0.001)
    for s in (-1, 1):
        a.tube([(fx + 0.010, s * 0.075, rz - 0.085), (-0.262, s * 0.085, rz - 0.055), (-0.205, s * 0.112, rz - 0.006)], 0.007, "rim_orange", segs=8, smooth_path=3)
        a.tube([(fx + 0.010, s * 0.07, rz), (-0.215, s * 0.09, rz)], 0.007, "rim_orange", segs=8)
    hooks = []
    for k in range(12):
        q = 2 * PI * (k + 0.5) / 12
        o, tn = Vector((math.cos(q), math.sin(q), 0)), Vector((-math.sin(q), math.cos(q), 0))
        c = o * (rr - 0.001) + Vector((0, 0, rz - rt + 0.001))
        hooks.append(c + Vector((0, 0, -0.019)) - o * 0.002)
        if k != 7:
            strands(a, [[c - tn * 0.012, c - tn * 0.009 - Vector((0, 0, 0.015)), c - Vector((0, 0, 0.021)), c + tn * 0.009 - Vector((0, 0, 0.015)), c + tn * 0.012]], 0.0025, "rim_orange", 5)
    # rope net, torn on one side
    rows, N2 = 6, {}
    R = (0.222, 0.205, 0.182, 0.165, 0.156, 0.160)
    for j in range(rows):
        for k in range(12):
            q = 2 * PI * (k + 0.5 + 0.5 * (j % 2)) / 12
            sw = 0.012 * j
            N2[j, k] = hooks[k] if j == 0 else Vector((R[j] * math.cos(q) + sw * 0.5, R[j] * math.sin(q) - sw * 0.4, rz - 0.028 - 0.078 * j + rnd.uniform(-0.006, 0.006)))
    gone = {(5, 8), (5, 9), (4, 8), (3, 8), (5, 10), (4, 9), (5, 3), (0, 7)}
    runs, used = [], []
    for j in range(rows - 1):
        for k in range(12):
            for k2 in ((k, k - 1) if j % 2 == 0 else (k, k + 1)):
                p, q = (j, k), (j + 1, k2 % 12)
                A, B = N2[p], N2[q]
                if p in gone and q in gone:
                    continue
                if p in gone or q in gone:
                    s, e = (B, A) if p in gone else (A, B)
                    l = rnd.uniform(0.04, 0.12)
                    runs.append([s, s + (e - s) * 0.25 + Vector((0, 0, -0.02)), s + Vector((rnd.uniform(-0.015, 0.015), rnd.uniform(-0.015, 0.015), -l))])
                    continue
                mid = (A + B) * 0.5
                runs.append([A, mid + Vector((mid.x, mid.y, 0)) * 0.03 + Vector((0, 0, -0.004)), B])
    strands(a, runs, 0.0042, "net_old", 5)
    knots(a, [p for k, p in N2.items() if k not in gone and k[0] > 0], 0.0095, "net_old")
    knots(a, [p for k, p in N2.items() if k not in gone and k[0] == 0], 0.008, "net_old")
    ob = a.finish(tex=tex_size(2048), cam=(1.0, -0.9, 0.12))
    shoot("SM_Dorm_Hoop_board", ((-0.7, -0.6, 2.75), (0.25, 0.6, 3.8)), (1.0, -0.65, -0.18))
    shoot("SM_Dorm_Hoop_back", ((-1.0, -0.5, 2.7), (-0.1, 0.5, 3.7)), (-0.9, -0.9, 0.05))
    shoot("SM_Dorm_Hoop_foot", ((-1.2, -0.3, 0.0), (-0.6, 0.3, 1.1)), (0.9, -0.8, 0.5))
    return ob


def leather(name, pebble, depth):
    """Grain, scuffs and dirt that fit the size of a ball."""
    N = Nodes(name)
    if pebble:
        v = N.n("ShaderNodeTexVoronoi", {"Vector": N.pos, "Scale": pebble}).outputs["Distance"]
        N.bump(N.m("SUBTRACT", 0.7, v), depth)
    N.bump(N.noise(N.pos, 160, 5, 0.7), 0.0008)
    N.tint(N.m("MULTIPLY", N.ramp(N.noise(N.pos, 42, 10, 0.75), 0.54, 0.66), 0.55), "#A58F70")
    N.tint(N.m("MULTIPLY", N.ramp(N.noise(N.pos, 20, 9, 0.7), 0.55, 0.72), 0.5), "#5C4630")
    return N


def build_football():
    a = Asset("SM_Dorm_Football", seed=31)
    style("ball_white", like="leather_ball", a="#D2CAB6", b="#AFA58D", under="#8F7B5E", wear=0.45, dust=0.35, edge=0.004, streaks=0.0)
    style("ball_black", like="leather_black", a="#33302D", b="#24211F", under="#85745C", wear=0.6, dust=0.3, edge=0.004, streaks=0.0)
    style("ball_patch", like="leather_ball", a="#8C5A34", b="#6E4426", under="#B08A62", dust=0.3, edge=0.004, streaks=0.0)
    for s in ("ball_white", "ball_black", "ball_patch"):
        leather(s, 0, 0)
    R, g = 0.11, (1 + 5 ** 0.5) / 2
    V = [Vector(p) for s in (-1, 1) for t in (-g, g) for p in ((0, s, t), (s, t, 0), (t, 0, s))]
    nb = {i: [j for j in range(12) if j != i and (V[i] - V[j]).length < 2.1] for i in range(12)}
    faces = [(i, j, k) for i in range(12) for j in nb[i] for k in nb[i] if i < j < k and k in nb[j]]

    def around(pts):
        c = sum(pts, Vector()) / len(pts)
        n = c.normalized()
        u = (pts[0] - c).normalized()
        w = n.cross(u)
        return sorted(pts, key=lambda p: math.atan2((p - c).dot(w), (p - c).dot(u)))

    panels = [(around([V[i].lerp(V[j], 1 / 3) for j in nb[i]]), "ball_black") for i in range(12)]
    panels += [(around([V[p].lerp(V[q], 1 / 3) for p in f for q in f if p != q]), "ball_white") for f in faces]
    for idx, (pts, mat) in enumerate(panels):
        if idx == 17:
            mat = "ball_patch"
        c = sum(pts, Vector()) / len(pts)
        rim = [pts[i].lerp(pts[(i + 1) % len(pts)], k / 3) for i in range(len(pts)) for k in range(3)]
        t = bmesh.new()
        puff = a.rng.uniform(-0.0004, 0.0006)
        rings = [[t.verts.new(c.lerp(p, s).normalized() * (R + dr + puff * (s < 1))) for p in rim] for s, dr in ((1.0, -0.0034), (0.945, -0.0006), (0.62, 0.0))]
        mid = t.verts.new(c.normalized() * (R + puff))
        m = len(rim)
        for A, B in zip(rings, rings[1:]):
            for k in range(m):
                t.faces.new((A[k], A[(k + 1) % m], B[(k + 1) % m], B[k]))
        for k in range(m):
            t.faces.new((rings[-1][k], rings[-1][(k + 1) % m], mid))
        a.add(t, mat, smooth=True)
    # stitches across one seam that was sewn again, and the valve
    p, q = panels[17][0][0].normalized(), panels[17][0][1].normalized()
    nrm = (p + q).normalized()
    side = (q - p).cross(nrm).normalized()
    for k in range(7):
        c = p.lerp(q, (k + 0.6) / 7.2).normalized() * (R - 0.0004)
        strands(a, [[c - side * 0.006 - nrm * 0.0012, c + nrm * 0.0008, c + side * 0.006 - nrm * 0.0012 + (q - p) * 0.004]], 0.0011, "rope", 4)
    panels_outward(a)
    return a.finish(tex=tex_size(512), cam=(1.0, -1.2, 0.5))


def panels_outward(a):
    """Panels are open sheets: make them look outwards. Stitches are closed and already right."""
    for f in a.bm.faces:
        f.normal_update()
        if f.calc_area() > 4e-6 and abs(f.normal.dot(f.calc_center_median().normalized())) > 0.6 and f.normal.dot(f.calc_center_median()) < 0:
            f.normal_flip()


def build_basketball():
    a = Asset("SM_Dorm_Basketball", seed=32)
    R = 0.12
    style("ball_orange", like="leather_ball", a="#B7602C", b="#8F4A20", under="#CB9468", wear=0.4, dust=0.3, edge=0.004, streaks=0.0)
    N = leather("ball_orange", 330, 0.0011)
    # seams: two great circles and two ovals, as grooves in height and colour
    x, y, z = (N.m("DIVIDE", s, R) for s in (N.x, N.y, N.z))
    oval = N.m("SUBTRACT", N.m("SQRT", N.m("ADD", N.m("POWER", N.m("ABSOLUTE", N.m("DIVIDE", y, 0.80)), 2.0), N.m("POWER", N.m("ABSOLUTE", N.m("DIVIDE", z, 0.60)), 2.0))), 1.0)
    d = N.m("MINIMUM", N.m("MINIMUM", N.m("ABSOLUTE", x), N.m("ABSOLUTE", z)), N.m("MULTIPLY", N.m("ABSOLUTE", oval), 0.62))
    groove = N.ramp(d, 0.034, 0.014)
    N.tint(N.m("MULTIPLY", groove, 0.92), "#1E1A18")
    N.bump(N.m("SUBTRACT", 1.0, groove), 0.005)
    # rubbed pale and dirty where it rolls
    N.tint(N.m("MULTIPLY", N.ramp(N.noise(N.pos, 9, 6, 0.6), 0.56, 0.70), 0.45), "#7A5A3C")
    t = bmesh.new()
    n = 12
    for ax in range(3):
        for s in (-1, 1):
            g = []
            for j in range(n + 1):
                row = []
                for i in range(n + 1):
                    c = [0, 0, 0]
                    c[ax], c[(ax + 1) % 3], c[(ax + 2) % 3] = s, math.tan((i / n - 0.5) * PI / 2), math.tan((j / n - 0.5) * PI / 2)
                    row.append(t.verts.new(Vector(c).normalized() * R))
                g.append(row)
            for j in range(n):
                for i in range(n):
                    t.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    bmesh.ops.remove_doubles(t, verts=t.verts, dist=1e-5)
    a.add(t, "ball_orange", smooth=True)
    return a.finish(tex=tex_size(512), cam=(0.5, -1.2, 0.5))


def carvings():
    """Scratches of bored prisoners on the bench top (1.8 m along v, 0.34 m along u)."""
    nu, nv = 512, 2048
    X, Y = np.meshgrid((np.arange(nu) + 0.5) / nu * 0.34 - 0.17, (np.arange(nv) + 0.5) / nv * 1.8 - 0.9)
    D = np.full_like(X, 9.0)
    rr = random.Random(5)

    def line(a, b, w=0.0):
        a = (a[0] + rr.uniform(-.0015, .0015), a[1] + rr.uniform(-.0015, .0015))
        D[:] = np.minimum(D, seg_dist(X, Y, a, b) + w)

    for k in range(13):  # days
        x0, y0 = -0.115 + 0.048 * (k // 5 % 2), -0.62 + 0.013 * (k % 5) + 0.085 * (k // 5)
        if k % 5 == 4:
            line((x0 - 0.004, y0 - 0.062), (x0 + 0.04, y0 - 0.006))
        else:
            line((x0, y0), (x0 + 0.036, y0 + 0.002))
    heart = [(0.016 * math.sin(t) ** 3 * 1.7, (0.013 * math.cos(t) - 0.005 * math.cos(2 * t) - 0.002 * math.cos(3 * t) - 0.001 * math.cos(4 * t)) * 1.7) for t in np.linspace(0, 2 * PI, 26)]
    H = [(0.085 + y, -0.05 - x) for x, y in heart]
    for p, q in zip(H, H[1:]):
        line(p, q)
    line((0.04, -0.085), (0.13, -0.005))
    S = [(-0.09 + 0.026 * math.cos(t), 0.05 + 0.026 * math.sin(t)) for t in np.linspace(0, 2 * PI, 18)]  # sun over the sea
    for p, q in zip(S, S[1:]):
        line(p, q)
    for t in np.linspace(0, 2 * PI, 9)[:-1]:
        line((-0.09 + 0.034 * math.cos(t), 0.05 + 0.034 * math.sin(t)), (-0.09 + 0.048 * math.cos(t), 0.05 + 0.048 * math.sin(t)))
    for k in range(4):  # a noughts and crosses board
        o = 0.02 + 0.022 * k
        if 0 < k < 3:
            line((o, -0.30), (o, -0.234))
            line((0.02, -0.30 + 0.022 * k), (0.086, -0.30 + 0.022 * k))
    for cx, cy in ((0.031, -0.289), (0.053, -0.267), (0.075, -0.245)):
        line((cx - 0.006, cy - 0.006), (cx + 0.006, cy + 0.006))
        line((cx - 0.006, cy + 0.006), (cx + 0.006, cy - 0.006))
    line((-0.13, 0.62), (-0.05, 0.70))
    line((-0.05, 0.70), (-0.065, 0.675))
    line((-0.05, 0.70), (-0.076, 0.693))
    m = sm(0.0026 - D, -0.0012, 0.0012)
    return m.astype(np.float32)


def build_bench():
    a = Asset("SM_Dorm_YardBench", seed=41)
    style("bench_wood", like="wood_weathered", a="#97815F", b="#665239", wear=0.6)
    style("towel", like="cloth_canvas", a="#B9B6A8", b="#A09B8A", under="#D4D0C2", bump=0.3, dust=0.2, grime=0.5)
    style("bottle", like="plastic_white", a="#C9D3D6", b="#A9B7BC", rough=0.35)
    N = Nodes("bench_wood")
    c = N.decal(picture("carve", carvings()), N.m("DIVIDE", N.m("ADD", N.x, 0.17), 0.34), N.m("DIVIDE", N.m("ADD", N.y, 0.9), 1.8))
    c = N.m("MULTIPLY", c, N.ramp(N.z, 0.42, 0.425))
    N.tint(N.m("MULTIPLY", c, 0.75), "#2A1E14")
    N.bump(N.m("SUBTRACT", 1.0, c), 0.003)
    N.tint(N.m("MULTIPLY", N.ramp(N.noise(N.pos, 3.5, 6, 0.6, (1, 0.6, 1)), 0.5, 0.68), 0.35), "#B3A283")  # sat pale
    N = Nodes("towel")
    s = N.m("SINE", N.m("MULTIPLY", N.y, 190.0))
    band = N.ramp(N.m("ABSOLUTE", N.m("SUBTRACT", N.m("ABSOLUTE", N.m("SUBTRACT", N.y, 0.30)), 0.115)), 0.030, 0.028)
    N.tint(N.m("MULTIPLY", N.m("MULTIPLY", band, N.ramp(s, -0.2, 0.0)), 0.85), "#A14A3E")
    N.bump(N.noise(N.pos, 420, 3, 0.8), 0.0016)
    rnd = random.Random(7)
    top = 0.39 + 0.004
    for s in (-1, 1):  # two blocks on end under each side
        for k, x in enumerate((-0.098, 0.098)):
            cinder(a, (x + rnd.uniform(-0.006, 0.006), s * 0.62 + rnd.uniform(-0.012, 0.012), 0.195), (0, PI / 2, rnd.uniform(-0.05, 0.05)), seed=int(10 + s * 3 + k))
        a.box((0.33, 0.085, 0.008), (0.0, s * 0.62, top - 0.001), "wood_dark", (0, 0, rnd.uniform(-0.06, 0.06)), bevel=0.0015)  # shim
    top += 0.003
    for s, l in ((-1, 1.80), (1, 1.76)):
        a.box((0.155, l, 0.042), (s * 0.081, 0.012 * s, top + 0.021), "bench_wood", (0.0, 0.006 * s, 0.004 * s), bevel=0.006, segs=2, warp=0.0012, cuts=8)
        for y in (-0.62, 0.62):
            for x in (-0.035, 0.04):
                a.bolt((s * 0.081 + x, y + 0.01 * s + rnd.uniform(-0.01, 0.01), top + 0.0425), "steel_rusty", (0, 0, 1), 0.0075)
    zt = top + 0.043
    # a batten nailed across where one plank began to split
    a.box((0.28, 0.07, 0.022), (0.0, 0.05, top - 0.012), "wood_pale", (0, 0, 0.03), bevel=0.003)
    # towel hanging over the front edge (+x)
    edge, rad = 0.163, 0.014

    def tw(u, v):
        s, y = v * 0.60 - 0.22, 0.30 + (u - 0.5) * 0.34 + 0.02 * math.sin(3 * v)
        rip = 0.006 * math.sin(u * 17 + 2 * v) + 0.004 * math.sin(u * 31 + 5 * v)
        if s < 0:
            return Vector((edge + s, y, zt + 0.005 + max(0, rip) * 1.5 + 0.018 * math.exp(-((s + 0.14 + 0.1 * (u - 0.5)) / 0.018) ** 2)))
        if s < rad * PI / 2:
            q = s / rad
            return Vector((edge + (rad + 0.003) * math.sin(q), y, zt + 0.005 - rad + rad * math.cos(q) + max(0, rip) * (1 - s * 40)))
        h = s - rad * PI / 2
        return Vector((edge + rad + 0.004 + (0.012 + 1.2 * rip) * min(1, h * 9) + 0.012 * math.sin(u * 9) * min(1, h * 4), y + 0.10 * (u - 0.5) * -h * 2, zt - 0.010 - h * (1 - 0.06 * math.sin(u * 3.2))))

    cloth(a, tw, 26, 30, 0.006, "towel")
    # drinking bottle with a worn cap
    b = [(0, 0), (0.030, 0), (0.0345, 0.004), (0.0355, 0.02), (0.0355, 0.065), (0.033, 0.072), (0.033, 0.078), (0.0355, 0.085), (0.0355, 0.135), (0.033, 0.15), (0.024, 0.163), (0.021, 0.166), (0, 0.166)]
    M = (0.055, 0.73, zt - 0.001)
    a.lathe(b, M, "bottle", segs=20)
    a.lathe([(0.0358, 0.092), (0.0362, 0.094), (0.0362, 0.128), (0.0358, 0.130)], M, "paint_blue", segs=20)
    cz = M[2] + 0.163
    a.lathe([(0, 0), (0.0235, 0), (0.0235, 0.017), (0.021, 0.020), (0.010, 0.022), (0.009, 0.034), (0.011, 0.036), (0.010, 0.043), (0, 0.044)], (M[0], M[1], cz), "plastic_blue", segs=20)
    for k in range(20):
        q = 2 * PI * k / 20
        a.box((0.0016, 0.003, 0.014), (M[0] + 0.0238 * math.cos(q), M[1] + 0.0238 * math.sin(q), cz + 0.009), "plastic_blue", (0, 0, q), bevel=0)
    a.tube([(M[0] + 0.024, M[1], cz + 0.004), (M[0] + 0.05, M[1] + 0.01, cz - 0.02), (M[0] + 0.052, M[1] + 0.012, cz - 0.07), (M[0] + 0.037, M[1] + 0.004, cz - 0.10)], 0.002, "rope", 5, smooth_path=4)
    ob = a.finish(tex=tex_size(1024), cam=(1.2, -0.75, 0.75))
    shoot("SM_Dorm_YardBench_top", ((-0.15, -0.7, 0.4), (0.15, 0.7, 0.5)), (0.7, -0.2, 1.0))
    return ob


def build_flag():
    a = Asset("SM_Dorm_CornerFlag", seed=51)
    style("cane", like="wood_pale", a="#A88F58", b="#826A3A", wear=0.4)
    style("flag_yellow", like="cloth_canvas", a="#C99A2C", b="#A07820", under="#D9C48A", bump=0.35, wear=0.5, dust=0.0, edge=0.004)
    N = Nodes("flag_yellow")
    N.tint(N.m("MULTIPLY", N.ramp(N.noise(N.pos, 6, 7, 0.6), 0.48, 0.66), 0.55), "#C88A78")  # bleached by the sun
    N.bump(N.noise(N.pos, 260, 3, 0.8), 0.001)
    bend = lambda z: Vector((0.016 * math.sin(z * 2.2), 0.010 * math.sin(z * 1.4 + 0.4) - 0.004, z))
    joints = [0.21, 0.47, 0.71, 0.93, 1.13]
    zs = sorted([-0.10, 0.0, 0.1, 0.34, 0.60, 0.82, 1.03, 1.22, 1.30] + [q + d for q in joints for d in (-0.009, 0.0, 0.007)])
    rads = lambda z: 0.0135 - 0.003 * z + (0.0024 if any(abs(z - q) < 1e-6 for q in joints) else 0)
    t, rings, al = bmesh.new(), [], {}
    for z in zs:
        c = bend(z)
        ring = []
        for k in range(10):
            q = 2 * PI * k / 10
            v = t.verts.new(c + Vector((math.cos(q), math.sin(q), 0)) * rads(z) + Vector((0, 0, 0.006 * math.cos(q) * (z == 1.30))))
            al[v] = (z, math.cos(q) * 0.013, math.sin(q) * 0.013)
            ring.append(v)
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        for k in range(10):
            t.faces.new((A[k], A[(k + 1) % 10], B[(k + 1) % 10], B[k])).smooth = True
    t.faces.new(rings[0])
    t.faces.new(rings[-1])
    a.add(t, "cane", pc=lambda v: al[v])
    rnd = random.Random(8)
    L = [0.30 + 0.06 * math.sin(j * 1.9) - 0.08 * (j in (3, 8)) + rnd.uniform(-0.02, 0.02) for j in range(15)]
    nu, nv = 18, 14

    def fl(u, v):
        z = 1.265 - 0.25 * v
        l = L[min(int(v * nv + 0.5), nv)] * (1 - 0.25 * v)
        x = u * l
        w = min(1, u * 3)
        return bend(z) + Vector((0.012 + x * 0.95, w * (0.026 * math.sin(13 * x + 2.5 * v) + 0.007 * math.sin(31 * x + 4 * v)), -1.0 * x * x - 0.06 * x * math.sin(4 * v)))

    holes = {(9, 5), (10, 5), (10, 6), (9, 6), (5, 10), (14, 3), (17, 1), (17, 2), (16, 8), (17, 8), (15, 8), (17, 12), (16, 12)}
    cloth(a, fl, nu, nv, 0.0022, "flag_yellow", keep=lambda i, j: (i, j) not in holes)
    # the hem is wrapped round the stick; threads hang from the torn side
    t, rg = bmesh.new(), []
    for j in range(9):
        z = 1.268 - 0.256 * j / 8
        rg.append([t.verts.new(bend(z) + Vector((math.cos(2 * PI * k / 10), math.sin(2 * PI * k / 10), 0)) * (rads(0.95) + 0.0032 + 0.0012 * math.sin(3 * k + j * 2))) for k in range(10)])
    for A, B in zip(rg, rg[1:]):
        for k in range(10):
            t.faces.new((A[k], A[(k + 1) % 10], B[(k + 1) % 10], B[k])).smooth = True
    t.faces.new(rg[0])
    t.faces.new(rg[-1])
    a.add(t, "flag_yellow")
    for z in (1.245, 1.135, 1.035):
        coil(a, bend(z), (0.15, 0.1, 1), 0.0165, 3.2, 0.005, 0.0022, "rope", sides=4, per=10, seed=int(z * 100))
        p = bend(z) + Vector((0.004, -0.017, 0))
        strands(a, [[p, p + Vector((0.004, -0.012, -0.015)), p + Vector((0.008, -0.010, -0.055))]], 0.002, "rope", 4)
    fr = []
    for j in range(1, 14, 2):
        p = fl(1.0, j / nv)
        if not any((17, q) in holes for q in (j - 1, j)):
            fr.append([p, p + Vector((0.018, 0.004 * math.sin(j), -0.012)), p + Vector((0.028, 0.010 * math.sin(j), -0.045))])
    strands(a, fr, 0.0011, "flag_yellow", 3)
    # wedged into the ground with stones and trodden earth
    style("soil", like="ash", a="#8B7350", b="#5F4C33", under="#A08A66", dust=0.2)
    t, rings = bmesh.new(), []
    for i, (r, z) in enumerate(((0.125, -0.05), (0.095, 0.006), (0.065, 0.026), (0.035, 0.038), (0.012, 0.040))):
        rings.append([t.verts.new((r * (1 + 0.14 * math.sin(3 * k + 1) * (i < 3)) * math.cos(2 * PI * k / 16), r * (1 + 0.12 * math.cos(2 * k)) * math.sin(2 * PI * k / 16), z + rnd.uniform(-0.004, 0.004))) for k in range(16)])
    for A, B in zip(rings, rings[1:]):
        for k in range(16):
            t.faces.new((A[k], A[(k + 1) % 16], B[(k + 1) % 16], B[k])).smooth = True
    t.faces.new(rings[-1])
    t.faces.new(rings[0])
    a.add(t, "soil")
    for q, r, s in ((0.3, 0.056, 0.036), (2.2, 0.052, 0.030), (3.9, 0.060, 0.040), (5.2, 0.050, 0.024)):
        t = bmesh.new()
        bmesh.ops.create_icosphere(t, subdivisions=2, radius=s)
        for v in t.verts:
            v.co *= 1 + 0.16 * math.sin(v.co.x * 90 + q) * math.cos(v.co.y * 80 + q * 2)
            v.co = Vector((v.co.x * 1.25, v.co.y * 0.95, v.co.z * 0.75))
        a.add(t, "concrete", (r * math.cos(q), r * math.sin(q), 0.034), (0.2, 0.15, q), smooth=False)
    ob = a.finish(tex=tex_size(512), cam=(0.5, -1.3, 0.35))
    shoot("SM_Dorm_CornerFlag_near", ((0.0, -0.05, 1.0), (0.3, 0.05, 1.3)), (0.2, -1.2, 0.2))
    return ob


# ---------------------------------------------------------------------------------------------------------------------
# pictures of the fields from the exported files
# ---------------------------------------------------------------------------------------------------------------------
def load(name, loc=(0, 0, 0), yaw=0.0):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"))
    ob = next(o for o in bpy.data.objects if o not in old and o.type == "MESH")
    ob.matrix_world = Matrix.Translation(Vector(loc)) @ Matrix.Rotation(yaw, 4, "Z") @ ob.matrix_world
    return ob


class Mat:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name + "_look")
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.bs = next(x for x in self.nt.nodes if x.type == "BSDF_PRINCIPLED")

    n, m_, ramp_ = Nodes.n, Nodes.m, Nodes.ramp

    def tex(self, name, vec=None, srgb=False):
        im = bpy.data.images.load(os.path.join(TEX, name + ".png"), check_existing=True)
        im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
        return self.n("ShaderNodeTexImage", {0: vec} if vec else None, image=im).outputs[0]

    def mix(self, f, a, b, mode="MIX"):
        x = self.n("ShaderNodeMix", {0: f}, data_type="RGBA", blend_type=mode)
        c = [i for i in x.inputs if i.type == "RGBA"]
        for s, v in ((c[0], a), (c[1], b)):
            if hasattr(v, "is_output"):
                self.nt.links.new(v, s)
            else:
                s.default_value = v
        return next(o for o in x.outputs if o.type == "RGBA")

    def normal(self, col):
        s = self.n("ShaderNodeSeparateColor", {0: col})
        c = self.n("ShaderNodeCombineColor", {0: s.outputs[0], 1: Nodes.m(self, "SUBTRACT", 1.0, s.outputs[1]), 2: s.outputs[2]})
        self.nt.links.new(self.n("ShaderNodeNormalMap", {"Color": c.outputs[0]}).outputs[0], self.bs.inputs["Normal"])


def prop_mat(name):
    s = name[3:]
    M = Mat(name)
    orm = M.n("ShaderNodeSeparateColor", {0: M.tex("T_%s_ORM" % s)})
    M.nt.links.new(M.tex("T_%s_BC" % s, srgb=True), M.bs.inputs["Base Color"])
    M.nt.links.new(orm.outputs[1], M.bs.inputs["Roughness"])
    M.nt.links.new(orm.outputs[2], M.bs.inputs["Metallic"])
    M.normal(M.tex("T_%s_N" % s))
    return M.m


def ground_mat(name, mask, top, low, line):
    """The same mixing as planned in Unreal: tiling by world position, mask by UV. top / low: (set, metres)."""
    M = Mat(name)
    pos = M.n("ShaderNodeNewGeometry").outputs["Position"]
    at = lambda s: M.n("ShaderNodeVectorMath", {0: pos, 1: (1 / s, 1 / s, 0)}, operation="MULTIPLY").outputs[0]
    k = M.n("ShaderNodeSeparateColor", {0: M.tex(mask)}).outputs
    A, B = [{q: M.tex("T_Dorm_%s_%s" % (t, q), at(s), q == "BC") for q in ("BC", "N", "ORM")} for t, s in (top, low)]
    so, bo = M.n("ShaderNodeSeparateColor", {0: A["ORM"]}).outputs, M.n("ShaderNodeSeparateColor", {0: B["ORM"]}).outputs
    f = Nodes.ramp(M, Nodes.m(M, "ADD", k[1], Nodes.m(M, "MULTIPLY", Nodes.m(M, "SUBTRACT", 0.8, so[0]), 0.7)), 0.30, 0.62)
    col = M.mix(f, A["BC"], B["BC"])
    col = M.mix(Nodes.m(M, "MULTIPLY", k[0], 0.85), col, M.mix(0.35, lin(line), col, "MULTIPLY"))
    col = M.mix(Nodes.m(M, "MULTIPLY", k[2], 0.8), col, M.mix(1.0, col, (0.28, 0.25, 0.22, 1), "MULTIPLY"))
    M.nt.links.new(col, M.bs.inputs["Base Color"])
    M.nt.links.new(Nodes.m(M, "ADD", Nodes.m(M, "MULTIPLY", so[1], Nodes.m(M, "SUBTRACT", 1.0, f)), Nodes.m(M, "MULTIPLY", bo[1], f)), M.bs.inputs["Roughness"])
    M.normal(M.mix(f, A["N"], B["N"]))
    return M.m


def place(name, mat=None, loc=(0, 0, 0), yaw=0.0):
    ob = load(name, loc, yaw)
    ob.data.materials.clear()
    ob.data.materials.append(mat or prop_mat(name))
    return ob


def view(name, eye, target, lens=30):
    eye, target = Vector(eye), Vector(target)
    d = eye - target
    h = d.length * 13.5 / lens / math.sqrt(3)
    shoot(name, (target - Vector((h, h, h)), target + Vector((h, h, h))), d, (1280, 800), lens)


def ground_plane():
    """shoot() puts its own ground under the box it gets; make it once, just under the fields."""
    view("_warm", (5, 5, 5), (0, 0, 0))
    bpy.data.objects["KitGround"].location.z = -0.02


def look_pitch():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ground_plane()
    place("SM_Dorm_PitchGround", ground_mat("pitch", "T_Dorm_PitchMask", ("Turf", 1.5), ("Dirt", 2.0), "#E4E0D2"))
    gl = PITCH[1] / 2 - GOAL_LINE
    place("SM_Dorm_Goal", loc=(0, gl, 0.012))
    place("SM_Dorm_Goal", loc=(0, -gl, 0.012), yaw=PI)
    for x, y in ((6.25, gl), (-6.25, gl), (6.25, -gl), (-6.25, -gl)):
        place("SM_Dorm_CornerFlag", loc=(x, y, 0.01), yaw=0.4)
    place("SM_Dorm_Football", loc=(0.7, 7.3, 0.125))
    place("SM_Dorm_YardBench", loc=(7.1, 3.0, -0.02), yaw=PI)
    view("look_pitch_eye", (-3.4, 2.6, 1.7), (0.6, 9.2, 0.45))
    view("look_pitch_all", (-11, -13, 13), (0, 0.3, 0))
    view("look_pitch_near", (0.2, 5.9, 1.65), (0.7, 7.5, 0.0))


def look_court():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ground_plane()
    place("SM_Dorm_CourtGround", ground_mat("court", "T_Dorm_CourtMask", ("CourtPaint", 2.0), ("Asphalt", 2.0), "#E6E2D6"))
    place("SM_Dorm_Hoop", loc=(RING_X, 0, 0.03))
    place("SM_Dorm_Basketball", loc=(-3.3, -0.9, 0.15))
    place("SM_Dorm_YardBench", loc=(-2.0, 6.1, -0.02), yaw=-PI / 2)
    view("look_court_eye", (0.6, -3.4, 1.7), (-4.9, 0.3, 1.55))
    view("look_court_all", (8.5, -11, 9), (-0.4, 0, 0))
    view("look_court_corner", (3.6, -2.2, 1.7), (5.6, -4.7, 0.0))


def look_gym():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ground_plane()
    bpy.data.objects["KitGround"].location.z = -0.001
    M = ground_mat("gym", "T_Dorm_GymMask", ("Rubber", 1.0), ("Rubber", 1.0), "#D0A52E")
    place("SM_Dorm_GymMat", M)
    view("look_gym_eye", (-4.4, -1.2, 1.7), (-1.6, 1.6, 0.0))
    view("look_gym_all", (-6, -8, 7), (0, 0.2, 0))


JOBS = [("goal", build_goal), ("hoop", build_hoop), ("football", build_football), ("basketball", build_basketball), ("bench", build_bench), ("flag", build_flag),
        ("turf", tile_turf), ("dirt", tile_dirt), ("asphalt", tile_asphalt), ("courtpaint", tile_courtpaint), ("rubber", tile_rubber),
        ("masks", lambda: (make_pitch_mask(), make_court_mask(), make_gym_mask())),
        ("grounds", None), ("pitch", lambda: (make_pitch_mask(), grounds((make_pitch_ground,)))), ("fields", lambda: (make_pitch_mask(), make_court_mask(), grounds((make_pitch_ground, make_court_ground)))), ("look_pitch", look_pitch), ("look_court", look_court), ("look_gym", look_gym)]


def grounds(which=(make_pitch_ground, make_court_ground, make_gym_mat)):
    for fn in which:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        fn()


if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    unknown = [w for w in want if w not in dict(JOBS)]
    if unknown:
        raise SystemExit("unknown: %s" % unknown)
    for key, fn in JOBS:
        if not want or key in want:
            (fn or grounds)()
