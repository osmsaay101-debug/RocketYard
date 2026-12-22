"""
G-47: the repeating surfaces of the cellblock and the yard (numpy only, nothing is baked from a mesh).

  T_DormB_Plaster   2.5 m  cream wall paint: hairline cracks, small chips, drips        BC  N  ORH
  T_DormB_Dado      2.5 m  lower wall, thick oil paint; the paint is pale, its colour comes from the vertex colour (BC alpha = paint)
  T_DormB_Ext       3.0 m  outside render: sand grain, streaks, spalls                   BC  N  ORH
  T_DormB_Floor     2.4 m  6 x 6 terrazzo tiles, joints, broken corners, stains          BC  N  ORH
  T_DormB_Slab      3.0 m  broom-finished yard concrete                                  BC  N  ORH
  T_DormB_Brick     1.5 m  bricks behind the plaster                                     BC  N  ORH
  T_DormB_Steel     1.0 m  painted steel, chips to primer and rust (BC alpha = paint)    BC  N  ORM
  T_DormB_Sheet     2.0 m  painted roof sheet, rust runs down (BC alpha = paint)         BC  N  ORM
  T_DormB_Macro     large slow tones (R cloud, G runs, B blotch)

Third picture: R occlusion, G roughness, B height (walls, floors) or metal (steel, sheet). Every picture repeats without a seam:
noise is made in the frequency domain, everything else wraps round.

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_surfaces_g47.py -- [names...]
"""
import os
import struct
import sys
import time
import zlib

import numpy as np

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "DormIsland", "Textures"))
F = np.float32


def rng(seed):
    return np.random.default_rng(seed)


# ---------------------------------------------------------------- tools
def band(n, lo, hi, seed, beta=1.0, ax=1.0, ay=1.0):
    """Repeating noise with lo..hi waves over the tile, spread evenly over 0..1. ax, ay > 1 stretch it along x / y."""
    fy, fx = np.fft.fftfreq(n, 1.0 / n)[:, None] * ay, np.fft.rfftfreq(n, 1.0 / n)[None, :] * ax
    f = np.sqrt(fx * fx + fy * fy)
    amp = np.where(f > 0, 1.0 / np.maximum(f, 0.5) ** beta, 0.0) * np.exp(-(f / hi) ** 4) * (1.0 - np.exp(-(f / lo) ** 4))
    r = rng(seed)
    s = amp * (r.standard_normal(amp.shape) + 1j * r.standard_normal(amp.shape))
    a = np.fft.irfft2(s, (n, n))
    a = a / a.std()
    return (0.5 * (1.0 + np.tanh(a * 0.85))).astype(F)          # close to even over 0..1


def blur(a, px, pxy=None):
    n = a.shape[0]
    fy, fx = np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(n)[None, :]
    k = np.exp(-2.0 * np.pi ** 2 * ((fx * px) ** 2 + (fy * (px if pxy is None else pxy)) ** 2))
    return np.fft.irfft2(np.fft.rfft2(a) * k, a.shape).astype(F)


def step(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return (t * t * (3 - 2 * t)).astype(F)


def warp(a, dx, dy):
    n = a.shape[0]
    y, x = np.mgrid[0:n, 0:n].astype(F)
    x, y = x + dx, y + dy
    x0, y0 = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    fx, fy = x - x0, y - y0
    g = lambda i, j: a[j % n, i % n]
    return ((g(x0, y0) * (1 - fx) + g(x0 + 1, y0) * fx) * (1 - fy) + (g(x0, y0 + 1) * (1 - fx) + g(x0 + 1, y0 + 1) * fx) * fy).astype(F)


def cells(n, k, seed, dx=0, dy=0, jitter=0.95):
    """Distance to the nearest and second nearest of k x k scattered points (in cells), and the number of the nearest."""
    r = rng(seed)
    px, py = 0.5 + (r.random((k, k)) - 0.5) * jitter, 0.5 + (r.random((k, k)) - 0.5) * jitter
    y, x = np.mgrid[0:n, 0:n].astype(F)
    x, y = (x + dx) * k / n, (y + dy) * k / n
    cx, cy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    f1 = np.full((n, n), 9.0, F)
    f2 = f1.copy()
    idn = np.zeros((n, n), np.int32)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            qx, qy = (cx + i) % k, (cy + j) % k
            d = np.sqrt((cx + i + px[qy, qx] - x) ** 2 + (cy + j + py[qy, qx] - y) ** 2).astype(F)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d))
            idn = np.where(near, qy * k + qx, idn)
            f1 = np.where(near, d, f1)
    return f1, f2, idn


def cracks(n, count, seed, length, wide=1.3, fork=0.3):
    """Thin wandering lines, 0..1 (1 = the crack). Drawn as short straight pieces, wrapped over the edge."""
    r = rng(seed)
    out = np.zeros((n, n), F)
    todo = [(r.random() * n, r.random() * n, r.random() * 6.283, int(length * (0.5 + r.random())), wide) for _ in range(count)]
    while todo:
        x, y, a, steps, w = todo.pop()
        turn = 0.0
        for s in range(steps):
            turn = turn * 0.6 + r.normal(0, 0.28)
            a2 = a + turn + (r.normal(0, 0.55) if r.random() < 0.25 else 0)
            L = 6 + r.random() * 12
            x2, y2 = x + np.cos(a2) * L, y + np.sin(a2) * L
            ww = w * (1.0 - 0.8 * s / max(steps, 1)) * (0.7 + 0.6 * r.random())
            x0, x1, y0, y1 = int(min(x, x2) - 5), int(max(x, x2) + 6), int(min(y, y2) - 5), int(max(y, y2) + 6)
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(F)
            t = np.clip(((xx - x) * (x2 - x) + (yy - y) * (y2 - y)) / (L * L), 0, 1)
            d = np.hypot(xx - x - t * (x2 - x), yy - y - t * (y2 - y))
            v = np.clip(ww + 0.5 - d, 0, 1) * min(1.0, ww + 0.25)
            iy, ix = np.arange(y0, y1) % n, np.arange(x0, x1) % n
            out[np.ix_(iy, ix)] = np.maximum(out[np.ix_(iy, ix)], v)
            if r.random() < fork / 8 and s > 2 and steps - s > 4:
                todo.append((x2, y2, a2 + (1 if r.random() < 0.5 else -1) * (0.6 + 0.6 * r.random()), int((steps - s) * 0.6), ww * 0.75))
            x, y = x2, y2
    return out


def scratches(n, count, seed, length, wide=0.7, slope=None):
    r = rng(seed)
    out = np.zeros((n, n), F)
    for _ in range(count):
        x, y = r.random(2) * n
        a = r.random() * 6.283 if slope is None else slope + r.normal(0, 0.25)
        L = length * (0.3 + r.random())
        k = int(L)
        t = np.linspace(0, 1, k * 2)
        bend = r.normal(0, 0.06) * L
        xs, ys = x + np.cos(a) * L * t - np.sin(a) * bend * t * (1 - t) * 4, y + np.sin(a) * L * t + np.cos(a) * bend * t * (1 - t) * 4
        w = np.sin(np.pi * np.clip(t, 0.02, 0.98)) * (0.4 + 0.6 * r.random())
        for ox, oy in ((0, 0), (1, 0), (0, 1)) if wide > 1 else ((0, 0),):
            iy, ix = np.floor(ys + oy).astype(int) % n, np.floor(xs + ox).astype(int) % n
            np.maximum.at(out, (iy, ix), w.astype(F))
    return blur(out, 0.55 * max(wide, 0.6)) * 2.0


def runs(n, count, seed, length, wide):
    """Drips that start somewhere and run down (down = bigger row)."""
    r = rng(seed)
    out = np.zeros((n, n), F)
    for _ in range(count):
        x, y, L, w = r.random() * n, r.random() * n, length * (0.3 + r.random() ** 2 * 1.4), wide * (0.4 + r.random())
        L = int(min(L, n - 2))
        t = np.arange(L) / L
        cx = x + np.cumsum(r.normal(0, 0.12, L))
        a = (0.4 + 0.6 * r.random()) * np.minimum(1, t * 12) * (1 - t) ** 0.8
        ww = np.maximum(w * (1 - 0.6 * t), 0.7)
        off = np.arange(-int(w * 2 + 3), int(w * 2 + 4))
        cols = np.floor(cx)[:, None].astype(int) + off[None, :]
        d = np.abs(cols - cx[:, None])
        v = (a[:, None] * np.exp(-(d / ww[:, None]) ** 2)).astype(F)
        np.maximum.at(out, ((int(y) + np.arange(L))[:, None] % n, cols % n), v)
    return out


def mix(a, b, t):
    return a + (b - a) * (t[..., None] if a.ndim == 3 or np.ndim(b) == 3 or np.ndim(b) == 1 else t)


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], F)


def flat(n, c):
    return np.broadcast_to(c, (n, n, 3)).astype(F).copy()


def normal(h, metres):
    """h in metres -> tangent normal for Unreal (green points down the picture)."""
    px = metres / h.shape[0]
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)
    k = 1.0 / np.sqrt(dx * dx + dy * dy + 1.0)
    return np.stack([-dx * k, -dy * k, k], -1) * 0.5 + 0.5


def hollow(h, metres, size=0.012, depth=0.0016):
    """Occlusion: how far a point lies under its surroundings."""
    px = metres / h.shape[0]
    a = np.clip((blur(h, size / px) - h) / depth, 0, 1) * 0.6 + np.clip((blur(h, size * 3 / px) - h) / (depth * 2), 0, 1) * 0.4
    return np.clip(1.0 - a * 0.75, 0, 1)


def png(name, a):
    a = (np.clip(a, 0, 1) * 255.0 + 0.5).astype(np.uint8)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, 2)
    h, w, c = a.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, -1)], 1)
    body = raw[:, 1:].astype(np.int16)                          # "up" filter: smaller files
    up = np.concatenate([np.zeros((1, body.shape[1]), np.int16), body[:-1]], 0)
    raw[:, 1:] = ((body - up) & 255).astype(np.uint8)
    raw[:, 0] = 2
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(os.path.join(OUT, name + ".png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if c == 4 else 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw.tobytes(), 6)) + chunk(b"IEND", b""))


def half(a):
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) * 0.25


def save(name, col, h, rough, metres, metal=None, alpha=None, ao=None, small=True):
    """The third picture is stored at half size: roughness and occlusion need less than the colour and the normal."""
    ao = hollow(h, metres) if ao is None else ao
    third = metal if metal is not None else np.clip((h - np.percentile(h, 0.5)) / (np.percentile(h, 99.5) - np.percentile(h, 0.5)), 0, 1)
    png("T_DormB_%s_BC" % name, col if alpha is None else np.concatenate([col, alpha[..., None]], -1))
    png("T_DormB_%s_N" % name, normal(h, metres))
    orm = np.stack([ao, np.broadcast_to(rough, ao.shape), third], -1)
    png("T_DormB_%s_ORM" % name, half(orm) if small else orm)


def patchy(n, seed, scale, share, edge=0.03):
    """Ragged islands that cover about `share` of the tile, with about `scale` of them along a side."""
    a = band(n, scale * 0.4, scale * 1.3, seed, 0.8) * 0.76 + band(n, scale * 2, scale * 8, seed + 1, 1.3) * 0.19 + band(n, scale * 10, n / 5, seed + 2, 1.0) * 0.05
    t = np.quantile(a, 1.0 - share)
    return step(a, t - edge * 0.5, t + edge * 0.5), a - t


# ---------------------------------------------------------------- walls
def plaster():
    n, m = 2048, 2.5
    fine, mid, slow = band(n, 200, 900, 1, 0.4), band(n, 30, 200, 2, 0.9), band(n, 3, 14, 3, 0.8)
    trowel = band(n, 6, 60, 4, 0.8, ax=0.35, ay=1.2)
    col = flat(n, rgb("#CBC3AD"))
    col *= (1 + (slow[..., None] - 0.5) * np.array([0.07, 0.08, 0.11], F)) * (1 + (mid[..., None] - 0.5) * 0.07) * (1 + (fine[..., None] - 0.5) * 0.05)
    h = fine * 0.00022 + mid * 0.0007 + trowel * 0.0014
    # grime that settled on the rough places, and thin runs of water
    dirt = step(band(n, 5, 40, 5, 0.9), 0.60, 0.98) * 0.5 + step(mid, 0.6, 1.0) * 0.18
    drip = runs(n, 70, 6, 420, 5) * step(band(n, 2, 5, 7), 0.45, 0.8)
    col = mix(col, rgb("#8E7F60"), np.clip(dirt * 0.42 + drip * 0.38, 0, 0.7))
    # small chips: paint gone (pale lime), some deeper (grey-brown mortar)
    near = step(band(n, 3, 8, 8), 0.45, 0.85)
    chip, sd = patchy(n, 10, 22, 0.075, 0.012)
    chip *= step(near, 0.60, 0.75)
    deep = step(sd, 0.055, 0.07) * chip
    col = mix(col, rgb("#DDD6C4") * (0.92 + 0.12 * fine[..., None]), chip * 0.92)
    col = mix(col, rgb("#94836A") * (0.8 + 0.35 * band(n, 250, 1000, 12, 0.2)[..., None]), deep * 0.95)
    rim = np.clip(blur(chip, 2.2) - chip, 0, 1) * 2
    col *= 1 + rim[..., None] * 0.20
    h += -chip * 0.0009 - deep * 0.0022 - deep * band(n, 60, 500, 13, 0.6) * 0.0018 + rim * 0.0006
    # hairline cracks: single wanderers and nets of fine crazing here and there
    ck = cracks(n, 15, 14, 34, 1.05, 0.5)
    wx, wy = (band(n, 10, 80, 15) - 0.5) * 46, (band(n, 10, 80, 16) - 0.5) * 46
    f1, f2, _ = cells(n, 26, 17, wx, wy)
    net = step(-(f2 - f1), -0.035, -0.006) * step(band(n, 3, 7, 18), 0.70, 0.90)
    line = np.maximum(ck, net * 0.55)
    col *= 1 - line[..., None] * np.array([0.52, 0.56, 0.60], F)
    h -= line * 0.0013
    pin = step(band(n, 160, 420, 19, 0.0), 0.975, 0.995)
    col *= 1 - pin[..., None] * 0.18
    h -= pin * 0.0008
    rub = scratches(n, 90, 20, 90, 0.7)
    col *= 1 - np.clip(rub, 0, 1)[..., None] * 0.16
    rough = 0.80 + chip * 0.12 + dirt * 0.06 - drip * 0.05 + (fine - 0.5) * 0.06
    save("Plaster", col, h, rough, m)


def dado():
    n, m = 2048, 2.5
    fine, mid, slow = band(n, 200, 900, 101, 0.4), band(n, 30, 200, 102, 0.9), band(n, 3, 14, 103, 0.8)
    brush = band(n, 60, 700, 104, 0.6, ax=0.12, ay=1.0)
    col = flat(n, np.array([0.80, 0.80, 0.80], F)) * (0.95 + 0.10 * slow[..., None]) * (0.97 + 0.06 * mid[..., None]) * (0.97 + 0.06 * brush[..., None])
    h = brush * 0.00025 + mid * 0.0006 + fine * 0.0001
    dirt = step(band(n, 4, 40, 105, 0.9), 0.55, 0.98)
    drip = runs(n, 60, 106, 520, 6)
    # paint: old coat below (pale green shows as a second tone), then lime, then mortar
    chip, sd = patchy(n, 110, 17, 0.10, 0.010)
    keep = step(band(n, 3, 7, 111), 0.35, 0.70)
    chip *= step(keep, 0.55, 0.75)
    spots, _ = patchy(n, 120, 70, 0.014, 0.012)
    chip = np.maximum(chip, spots)
    sd = np.where(chip > 0, np.maximum(sd, 0.0), sd)
    deep = step(sd, 0.050, 0.062) * chip
    col = mix(col, rgb("#6E6350"), np.clip(dirt * 0.25 + drip * 0.42, 0, 0.7))
    rub = scratches(n, 220, 130, 130, 0.7, 0.0) + scratches(n, 90, 131, 60, 0.7)
    rub = np.clip(rub, 0, 1)
    col = mix(col, rgb("#C9C2AE"), rub * 0.55)
    col = mix(col, rgb("#CDC5AF") * (0.88 + 0.16 * mid[..., None]) * (0.95 + 0.1 * fine[..., None]), chip * 0.96)
    col = mix(col, rgb("#8C7B62") * (0.78 + 0.35 * band(n, 250, 1000, 132, 0.2)[..., None]), deep * 0.95)
    rim = np.clip(blur(chip, 2.0) - chip, 0, 1) * 2
    col *= (1 + rim[..., None] * 0.22) * (1 - np.clip(blur(1 - chip, 1.6) * chip, 0, 1)[..., None] * 0.35)
    h += -chip * 0.0012 - deep * 0.0024 - deep * band(n, 60, 500, 133, 0.6) * 0.0018 + rim * 0.0008
    ck = cracks(n, 9, 134, 26, 1.0, 0.4)
    col *= 1 - ck[..., None] * 0.6
    h -= ck * 0.0012
    paint = np.clip(1 - np.maximum(chip, rub * 0.6), 0, 1)
    rough = np.clip(0.42 + 0.12 * (slow - 0.5) + 0.10 * mid + dirt * 0.16 + (1 - paint) * 0.42, 0, 1)
    save("Dado", col, h, rough, m, alpha=paint)


def ext():
    n, m = 2048, 3.0
    fine, mid, slow = band(n, 260, 1000, 201, 0.0), band(n, 40, 260, 202, 0.7), band(n, 3, 12, 203, 0.7)
    grain = band(n, 180, 520, 204, 0.0)
    float_ = band(n, 8, 60, 205, 0.7)
    col = flat(n, rgb("#ABA699")) * (1 + (slow[..., None] - 0.5) * np.array([0.10, 0.11, 0.13], F)) * (0.94 + 0.12 * mid[..., None]) * (0.90 + 0.20 * grain[..., None]) * (0.95 + 0.1 * fine[..., None])
    h = grain * 0.0011 + mid * 0.0016 + float_ * 0.0028
    # old whitewash still sits in places
    wash, _ = patchy(n, 210, 9, 0.30, 0.20)
    wash *= step(mid, 0.25, 0.75)
    col = mix(col, rgb("#D2C8B4"), wash * 0.40)
    # rain
    wet = blur(band(n, 20, 300, 214, 0.5, ax=1.0, ay=0.02), 0.8, 30)
    wet = step(wet, 0.52, 0.80) * step(band(n, 2, 8, 215, 0.6), 0.35, 0.85)
    drip = runs(n, 90, 216, 600, 5)
    col = mix(col, rgb("#6A6150"), np.clip(wet * 0.34 + drip * 0.30, 0, 0.6))
    # spalls down to the grey scratch coat
    chip, sd = patchy(n, 220, 16, 0.055, 0.012)
    chip *= step(band(n, 2, 6, 221), 0.60, 0.75)
    deep = step(sd, 0.03, 0.05) * chip
    comb = 0.5 + 0.5 * np.sin(np.arange(n) / n * 2 * np.pi * 150)[:, None] * np.ones((1, n), F)
    col = mix(col, rgb("#8D8473") * (0.80 + 0.3 * fine[..., None]), chip * 0.92)
    col = mix(col, rgb("#77695A") * (0.80 + 0.35 * grain[..., None]), deep * 0.8)
    h += -chip * 0.0030 - deep * (0.0018 + 0.0012 * comb.astype(F))
    rim = np.clip(blur(chip, 2.4) - chip, 0, 1) * 2
    col *= (1 + rim[..., None] * 0.14) * (1 - np.clip(blur(1 - chip, 2.0) * chip, 0, 1)[..., None] * 0.55)
    ck = cracks(n, 13, 230, 40, 1.15, 0.6)
    wx, wy = (band(n, 8, 60, 231) - 0.5) * 60, (band(n, 8, 60, 232) - 0.5) * 60
    f1, f2, _ = cells(n, 22, 233, wx, wy)
    net = step(-(f2 - f1), -0.030, -0.005) * step(band(n, 3, 7, 234), 0.72, 0.92)
    line = np.maximum(ck, net * 0.6)
    col *= 1 - line[..., None] * 0.62
    h -= line * 0.0018
    save("Ext", col, h, 0.90 + (fine - 0.5) * 0.08 - wet * 0.05, m)


def brick():
    n, m = 1024, 1.5
    nx, ny = 7, 20
    y, x = np.mgrid[0:n, 0:n].astype(F)
    x = x + (band(n, 20, 120, 301) - 0.5) * 5
    y = y + (band(n, 20, 120, 302) - 0.5) * 5
    v = y / n * ny
    row = np.floor(v).astype(int)
    u = x / n * nx + (row % 2) * 0.5
    colm = np.floor(u).astype(int)
    idn = (row % ny) * 31 + (colm % nx)
    r = rng(303)
    look = r.random((ny * 31 + nx + 1, 4)).astype(F)[idn]
    du, dv = np.minimum(u - colm, 1 - (u - colm)) * (m / nx), np.minimum(v - row, 1 - (v - row)) * (m / ny)
    d = np.minimum(du, dv)                                       # metres to the edge of the brick
    face = step(d + (band(n, 30, 200, 304, 0.6) - 0.5) * 0.006, 0.0050, 0.0085)
    fine, mid = band(n, 150, 500, 305, 0.2), band(n, 20, 150, 306, 0.8)
    tone = rgb("#8F604D") * (1 - look[..., :1]) + rgb("#A98069") * look[..., :1]
    tone = np.where(look[..., 1:2] > 0.86, rgb("#6B4436"), tone) * (0.86 + 0.28 * look[..., 2:3])
    col = tone * (0.78 + 0.3 * mid[..., None]) * (0.88 + 0.24 * fine[..., None])
    col = mix(col, rgb("#C3B49A"), step(band(n, 6, 60, 307, 0.9), 0.55, 0.95) * 0.45)            # mortar smeared on the bricks
    mort = rgb("#A09581") * (0.75 + 0.35 * fine[..., None]) * (0.85 + 0.3 * mid[..., None])
    col = mix(mort.astype(F), col, face)
    broken = step(band(n, 10, 60, 308, 0.8), 0.80, 0.86) * face
    col = mix(col, rgb("#99654E") * (0.7 + 0.4 * fine[..., None]), broken * 0.7)
    h = face * 0.0060 + face * (look[..., 3] - 0.5) * 0.004 - broken * 0.003 + mid * 0.0014 + fine * 0.0008
    save("Brick", col, h, 0.93, m, small=True)


# ---------------------------------------------------------------- floors
def floor():
    n, m, k = 2048, 2.4, 6
    y, x = np.mgrid[0:n, 0:n].astype(F)
    u, v = x / n * k, y / n * k
    ci, cj = np.floor(u).astype(int), np.floor(v).astype(int)
    r = rng(401)
    look = r.random((k, k, 4)).astype(F)[cj, ci]
    d = np.minimum(np.minimum(u - ci, 1 - u + ci), np.minimum(v - cj, 1 - v + cj)) * (m / k)
    fine, mid, slow = band(n, 250, 1000, 402, 0.2), band(n, 25, 200, 403, 0.8), band(n, 3, 12, 404, 0.7)
    base = rgb("#A59C89") * (0.90 + 0.18 * look[..., :1])
    base = np.where(look[..., 1:2] > 0.90, base * np.array([0.80, 0.80, 0.80], F), base)
    col = base * (0.95 + 0.10 * fine[..., None])
    # marble chips, two sizes, another scatter in every tile
    shx, shy = (look[..., 2] * n).astype(np.int32), (look[..., 3] * n).astype(np.int32)
    for size, seed, hole in ((150, 405, 0.36), (300, 406, 0.34)):
        wx, wy = (band(n, 100, 400, seed + 20) - 0.5) * 9, (band(n, 100, 400, seed + 21) - 0.5) * 9
        f1, f2, idn = cells(n, size, seed, wx, wy)
        jj, ii = np.mgrid[0:n, 0:n]
        jj, ii = (jj + shy) % n, (ii + shx) % n
        f1, idn = f1[jj, ii], idn[jj, ii]
        q = rng(seed + 1).random((size * size, 3)).astype(F)
        stone = step(-f1, -hole * (0.6 + 0.7 * q[idn, 0]), -hole * (0.6 + 0.7 * q[idn, 0]) + 0.10) * (q[idn, 1] > 0.30)
        pal = np.stack([rgb(c) for c in ("#D8D0BE", "#C4B9A2", "#7E776B", "#5F5850", "#A67C62", "#B8B2A4")])[(q[idn, 2] * 6).astype(int) % 6]
        col = mix(col, pal, stone * 0.80)
    # walked dull, dirt rubbed in
    walk = step(slow * 0.6 + mid * 0.4, 0.35, 0.80)
    col *= 1 - 0.20 * walk[..., None]
    stain = step(band(n, 3, 40, 408, 1.0), 0.66, 0.86)
    ring = np.clip(blur(stain, 14) - stain, 0, 1) * 1.0
    col = mix(col, rgb("#4E4537"), np.clip(stain * 0.26 + ring * 0.22, 0, 0.5))
    # broken corners and edges, joints, cracks through single tiles
    crn, _ = patchy(n, 410, 22, 0.16, 0.02)
    brk = crn * step(-d, -0.040, -0.010) * step(band(n, 3, 9, 411), 0.45, 0.60)
    ck = cracks(n, 7, 412, 32, 1.3, 0.35)
    joint = 1 - step(d + (mid - 0.5) * 0.002, 0.0014, 0.0034)
    under = rgb("#5E564A") * (0.65 + 0.5 * fine[..., None])
    col = mix(col, under, np.clip(brk * 0.92, 0, 1))
    col = mix(col, rgb("#3A342A") * (0.8 + 0.4 * mid[..., None]), np.clip(joint * 0.92 + ck * 0.75, 0, 1))
    lip = step(-d, -0.05, -0.004) * (1 - joint)
    col *= 1 - lip[..., None] * 0.16
    pit = step(band(n, 200, 500, 413, 0.0), 0.965, 0.99)
    col *= 1 - pit[..., None] * 0.4
    tilt = (look[..., 2] - 0.5) * (u - ci - 0.5) * 0.0022 + (look[..., 3] - 0.5) * (v - cj - 0.5) * 0.0022
    h = tilt + look[..., 0] * 0.0008 + mid * 0.0004 + fine * 0.00008 - joint * 0.0024 - brk * (0.003 + 0.002 * mid) - ck * 0.0014 - pit * 0.0007
    rub = np.clip(scratches(n, 260, 414, 150, 0.7), 0, 1)
    col = mix(col, rgb("#C6BEAE"), rub * 0.18)
    rough = np.clip(0.46 + 0.20 * walk + 0.10 * (mid - 0.5) + stain * 0.10 + np.maximum(np.maximum(joint, brk), ck) * 0.4 + rub * 0.12, 0, 1)
    save("Floor", col, h, rough, m)


def slab():
    n, m = 2048, 3.0
    fine, mid, slow = band(n, 260, 1000, 501, 0.1), band(n, 30, 250, 502, 0.8), band(n, 3, 12, 503, 0.7)
    broom = band(n, 90, 900, 504, 0.3, ax=1.0, ay=0.03)
    broom = blur(broom, 0.4, 5)
    col = flat(n, rgb("#99917F")) * (0.93 + 0.14 * slow[..., None]) * (0.92 + 0.16 * mid[..., None]) * (0.92 + 0.16 * fine[..., None]) * (0.95 + 0.10 * broom[..., None])
    h = broom * 0.0009 + mid * 0.0011 + fine * 0.0004
    # worn places where the stones show
    worn, _ = patchy(n, 510, 8, 0.26, 0.16)
    f1, f2, idn = cells(n, 170, 511, (band(n, 80, 400, 512) - 0.5) * 10, (band(n, 80, 400, 513) - 0.5) * 10)
    q = rng(514).random((170 * 170, 3)).astype(F)[idn]
    stone = step(-f1, -0.46 * (0.6 + 0.6 * q[..., 0]), -0.30 * (0.6 + 0.6 * q[..., 0])) * (q[..., 1] > 0.35) * worn
    pal = np.stack([rgb(c) for c in ("#B7AE9C", "#6E675C", "#8A7B68", "#A3988A")])[(q[..., 2] * 4).astype(int) % 4]
    col = mix(col * (1 - 0.13 * worn[..., None]), pal, stone * 0.62)
    h += -worn * 0.0012 + stone * 0.0011
    stain = step(band(n, 3, 30, 516, 1.0), 0.68, 0.90)
    ring = np.clip(blur(stain, 12) - stain, 0, 1)
    col = mix(col, rgb("#4A443A"), np.clip(stain * 0.30 + ring * 0.14, 0, 0.5))
    pit = step(band(n, 140, 420, 517, 0.0), 0.968, 0.990)
    col *= 1 - pit[..., None] * 0.48
    h -= pit * 0.0016
    ck = cracks(n, 11, 518, 44, 1.4, 0.6)
    side = np.clip(blur(ck, 5) * 2.2, 0, 1)
    col *= (1 - 0.18 * side[..., None]) * (1 - ck[..., None] * 0.72)
    h -= ck * 0.0026
    spall, _ = patchy(n, 520, 24, 0.022, 0.012)
    col = mix(col, rgb("#6F675A") * (0.7 + 0.5 * fine[..., None]), spall * 0.85)
    h -= spall * (0.0028 + 0.002 * mid)
    save("Slab", col, h, np.clip(0.88 - stain * 0.12 + (fine - 0.5) * 0.08 + ck * 0.1, 0, 1), m)


# ---------------------------------------------------------------- metals
def rusty(n, a):
    """Rust colours by a 0..1 picture: orange dust to dark scale."""
    c = np.stack([rgb(x) for x in ("#33231C", "#4E3025", "#6C412B", "#865233", "#966640")])
    t = np.clip(a, 0, 0.999) * 4
    i = t.astype(int)
    return (c[i] + (c[i + 1] - c[i]) * (t - i)[..., None]).astype(F)


def steel():
    n, m = 1024, 1.0
    fine, mid, slow = band(n, 120, 500, 601, 0.2), band(n, 20, 120, 602, 0.8), band(n, 3, 12, 603, 0.7)
    paint = flat(n, np.array([0.82, 0.82, 0.82], F)) * (0.92 + 0.14 * slow[..., None]) * (0.95 + 0.10 * mid[..., None]) * (0.97 + 0.06 * fine[..., None])
    chip, sd = patchy(n, 610, 11, 0.20, 0.014)
    some = step(band(n, 2, 5, 611, 0.5), 0.66, 0.76)
    chip *= some
    spots, _ = patchy(n, 620, 48, 0.020, 0.014)
    bare = np.maximum(chip, spots)
    core = step(sd, 0.02, 0.07) * chip
    rust = rusty(n, band(n, 10, 300, 621, 0.7) * 0.7 + fine * 0.3)
    prime = rgb("#8A4B38") * (0.9 + 0.2 * mid[..., None])
    halo = np.clip(blur(bare, 7) * 1.7 - bare, 0, 1)
    col = mix(paint, rgb("#8A5A36"), np.clip(halo * 0.75, 0, 0.7))
    col = mix(col, prime, bare)
    col = mix(col, rust, np.clip(core + step(fine * 0.5 + mid * 0.5, 0.40, 0.62) * bare, 0, 1))
    rub = np.clip(scratches(n, 130, 622, 70, 0.7), 0, 1) * (1 - bare)
    col = mix(col, rgb("#8E8B86"), rub * 0.7)
    dirt = step(band(n, 4, 40, 623, 0.9), 0.55, 1.0)
    col = mix(col, rgb("#3C3227"), dirt * 0.28)
    alpha = np.clip(1 - np.maximum(bare, rub * 0.8), 0, 1) * (1 - np.clip(halo * 0.6, 0, 0.6))
    h = (1 - bare) * 0.00045 + mid * 0.00025 + bare * band(n, 60, 500, 624, 0.4) * 0.0007 - rub * 0.0002
    rough = np.clip(0.44 + 0.14 * mid + dirt * 0.18 + bare * 0.42 - rub * 0.06, 0, 1)
    save("Steel", col, h, rough, m, metal=np.clip(rub * 0.8, 0, 1), alpha=alpha, small=True)


def sheet():
    n, m = 1024, 2.0
    fine, mid, slow = band(n, 120, 500, 701, 0.2), band(n, 20, 120, 702, 0.8), band(n, 3, 10, 703, 0.7)
    fade = blur(band(n, 10, 200, 704, 0.6, ax=1.0, ay=0.08), 0.6, 12)
    paint = flat(n, np.array([0.80, 0.80, 0.80], F)) * (0.86 + 0.24 * slow[..., None]) * (0.92 + 0.14 * fade[..., None]) * (0.96 + 0.08 * fine[..., None])
    chip, sd = patchy(n, 710, 8, 0.10, 0.02)
    chip *= step(band(n, 2, 5, 711, 0.5), 0.55, 0.70)
    spots, _ = patchy(n, 720, 55, 0.015, 0.014)
    bare = np.maximum(chip, spots)
    drip = runs(n, 90, 721, 330, 3.5)
    under = np.clip(blur(np.roll(bare, 26, 0), 2.0, 26) * 1.7, 0, 1) * (1 - bare)               # rust washed down from the bare places
    rust = rusty(n, band(n, 8, 300, 722, 0.7) * 0.75 + fine * 0.25)
    zinc = rgb("#8D908E") * (0.85 + 0.25 * mid[..., None])
    col = mix(paint, rgb("#8C5B37"), np.clip(under * 0.75 + drip * 0.45, 0, 0.85))
    col = mix(col, mix(zinc.astype(F), rust, step(sd, 0.004, 0.05)), bare)
    dirt = step(band(n, 4, 40, 723, 0.9), 0.5, 1.0)
    col = mix(col, rgb("#40372C"), dirt * 0.26)
    alpha = np.clip(1 - bare, 0, 1) * (1 - np.clip(under * 0.75 + drip * 0.45, 0, 0.85))
    h = (1 - bare) * 0.0004 + mid * 0.0010 + bare * band(n, 60, 500, 724, 0.4) * 0.0008
    save("Sheet", col, h, np.clip(0.52 + 0.12 * mid + dirt * 0.15 + bare * 0.32 + under * 0.2, 0, 1), m, metal=np.zeros((n, n), F), alpha=alpha, small=True)


def macro():
    n = 512
    streak = blur(band(n, 6, 120, 802, 0.6, ax=1.0, ay=0.03), 0.6, 18)
    streak = np.clip((streak - streak.min()) / (streak.max() - streak.min()), 0, 1)
    blotch = band(n, 6, 160, 803, 1.0)
    png("T_DormB_Macro", np.stack([band(n, 2, 9, 801, 0.7), streak, blotch], -1))


ALL = dict(plaster=plaster, dado=dado, ext=ext, brick=brick, floor=floor, slab=slab, steel=steel, sheet=sheet, macro=macro)
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for k in want or ALL:
        t = time.time()
        ALL[k]()
        print("[G47] %s %.1f s" % (k, time.time() - t), flush=True)
