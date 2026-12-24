"""
G-126: the smoke of a cigarette: one picture with 16 puffs and the quad they are drawn on.

  T_SmokePuffs   2048 x 2048, 4 x 4 puffs, puff 0 at the top left, 3 at the top right, 15 at the bottom right.  R how thick, G B the way the light sees it
                 (a normal, 0.5 = none; G to the right, B down), A how long it lasts: low is eaten away first
                   0..7    clouds, every one of its own shape
                   8, 9    thick and round: what leaves the mouth, a cough
                   10, 11  a rolled strand, its long side upright: the pieces of a smoke ring
                   12..15  a thread, upright, from calm to folded; its ends fade over a quarter of its length, so pieces that overlap by a quarter join
  SM_SmokePuff   100 x 100 cm, middle at the origin, faces +X, up +Z

The clouds are not painted: a ball of uneven smoke is carried through a turbulent flow (every point is followed back to where it came from), then looked
through from the front, and lit from the right, left, top and bottom through itself. A thread is a line of smoke that a flow folds while it rises.

  python.exe -I Tools/Blender/build_smoke_g126.py [tex] [only=3,10] [sheet=<picture to look at>]            (Blender's python, a few minutes, three processes)
  blender.exe -b --factory-startup -P Tools/Blender/build_smoke_g126.py -- mesh

Files go to SourceArt/Art/VFX/Smoke; Tools/UE5/import_smoke_g126.py takes them in.
"""
import concurrent.futures
import os
import struct
import sys
import zlib

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "SourceArt", "Art", "VFX", "Smoke")
TAU = 2 * np.pi
CELL, DEEP, COARSE, VOL = 512, 104, 96, 96                      # a puff's pixels, its slices, the grid it is carried on, the noise volumes
F = np.float32


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def png(path, a):
    a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w, c = a.shape
    raw = b"".join(b"\0" + a[y].tobytes() for y in range(h))
    part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[c], 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 6)) + part(b"IEND", b""))


# -- noise and flow ----------------------------------------------------------------------------------------------------
def waves(rng, lo, hi, slope, n=VOL, dims=3):
    """a periodic field with waves of lo..hi periods across, middle 0, spread 1"""
    k = np.sqrt(sum(np.square(g) for g in np.meshgrid(*[np.fft.fftfreq(n) * n] * dims, indexing="ij")))
    band = np.where((k >= lo) & (k <= hi), np.maximum(k, 1) ** -slope, 0)
    f = np.fft.ifftn(np.fft.fftn(rng.normal(size=(n,) * dims)) * band).real
    return ((f - f.mean()) / f.std()).astype(F)


def curl(rng, lo, hi, slope):
    """a flow that neither piles up nor thins out"""
    p = [waves(rng, lo, hi, slope) for _ in range(3)]
    d = lambda f, a: (np.roll(f, -1, a) - np.roll(f, 1, a)) * 0.5
    v = np.stack([d(p[2], 1) - d(p[1], 2), d(p[0], 2) - d(p[2], 0), d(p[1], 0) - d(p[0], 1)], -1)
    return (v / np.sqrt((v ** 2).sum(-1).mean())).astype(F)


def look(vol, p, period):
    """the periodic volume at the points p (..., 3), one period = that many units"""
    n = vol.shape[0]
    q = p * (n / period)
    i = np.floor(q).astype(np.int32)
    f = (q - i).astype(F)
    i %= n
    j = (i + 1) % n
    flat = vol.reshape(n * n * n, -1)
    out = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
                k = ((j if a else i)[..., 0] * n + (j if b else i)[..., 1]) * n + (j if c else i)[..., 2]
                out = out + flat[k] * w[..., None]
    return out if vol.ndim == 4 else out[..., 0]


def finer(vol, n, axis):
    """a smooth volume on more points along one axis (cubic)"""
    m = vol.shape[axis]
    x = (np.arange(n) + 0.5) * m / n - 0.5
    i = np.floor(x).astype(int)
    f = (x - i).astype(F)
    w = (-0.5 * f + f ** 2 - 0.5 * f ** 3, 1 - 2.5 * f ** 2 + 1.5 * f ** 3, 0.5 * f + 2 * f ** 2 - 1.5 * f ** 3, -0.5 * f ** 2 + 0.5 * f ** 3)
    shape = [1] * vol.ndim
    shape[axis] = n
    return sum(np.take(vol, np.clip(i + k - 1, 0, m - 1), axis) * w[k].reshape(shape) for k in range(4))


def blur(a, r):
    if r <= 0:
        return a
    for axis in (0, 1):
        n = a.shape[axis]
        k = np.exp(-0.5 * (np.fft.rfftfreq(2 * n) * TAU * r) ** 2)
        b = np.fft.irfft(np.fft.rfft(a, 2 * n, axis=axis) * k.reshape([-1 if i == axis else 1 for i in range(a.ndim)]), 2 * n, axis=axis)
        a = np.take(b, np.arange(n), axis)
    return a.astype(F)


# -- a cloud -----------------------------------------------------------------------------------------------------------
#        seed, how far the flow carries it, thickness, how uneven (0 smooth .. 1 torn), size, squash (x, up, depth), roll about the long side
KINDS = {
    0: dict(seed=101, carry=1.00, thick=2.0, torn=0.80, size=0.74, squash=(1.00, 0.92, 0.9)),
    1: dict(seed=122, carry=1.30, thick=1.8, torn=0.90, size=0.72, squash=(1.08, 0.84, 0.9)),
    2: dict(seed=103, carry=1.15, thick=1.9, torn=0.90, size=0.72, squash=(0.92, 1.03, 0.9)),
    3: dict(seed=104, carry=1.50, thick=1.7, torn=1.05, size=0.70, squash=(1.02, 0.92, 0.9)),
    4: dict(seed=105, carry=1.10, thick=1.9, torn=0.85, size=0.73, squash=(1.03, 0.88, 0.9)),
    5: dict(seed=126, carry=1.30, thick=1.7, torn=0.95, size=0.72, squash=(0.88, 1.05, 0.9)),
    6: dict(seed=107, carry=1.25, thick=1.8, torn=0.95, size=0.72, squash=(1.06, 0.88, 0.9)),
    7: dict(seed=108, carry=1.30, thick=1.7, torn=1.00, size=0.70, squash=(1.00, 0.98, 0.9)),
    8: dict(seed=109, carry=0.85, thick=3.4, torn=0.55, size=0.74, squash=(1.00, 1.00, 1.0)),
    9: dict(seed=110, carry=1.00, thick=3.1, torn=0.62, size=0.72, squash=(1.03, 0.95, 1.0)),
    10: dict(seed=111, carry=0.70, thick=2.8, torn=0.75, size=0.52, squash=(1.0, 1.0, 1.0), rope=5.0),
    11: dict(seed=112, carry=0.85, thick=2.5, torn=0.85, size=0.50, squash=(1.0, 1.0, 1.0), rope=7.0),
}


def cloud(index):
    q = KINDS[index]
    rng = np.random.default_rng(q["seed"])
    rope = q.get("rope", 0.0)
    big, mid, small = curl(rng, 2, 4, 1.2), curl(rng, 5, 10, 1.0), curl(rng, 11, 22, 1.0)       # over four units: eddies of 1.5, 0.6 and 0.25
    line = (np.arange(COARSE) + 0.5) / COARSE * 2 - 1
    x, y, z = np.meshgrid(line, line, line, indexing="ij")
    start = np.stack([x, y, z], -1).astype(F)                   # x right, y down, z away
    p, steps = start.copy(), 16
    for s in range(steps):                                      # back in time to where every point came from; the small eddies come last, so they are undone first
        late = 1 - s / steps
        v = look(big, p, 4.0) * 0.20 + look(mid, p, 4.0) * 0.27 * (0.5 + 0.8 * late) + look(small, p, 4.0) * 0.20 * (0.3 + late)
        p = p - v * (q["carry"] / steps)
        if rope:                                                # rolls round its long side, faster in the middle
            r2 = p[..., 0] ** 2 + p[..., 2] ** 2
            a = rope / steps / (1 + 9 * r2)
            c, s_ = np.cos(a), np.sin(a)
            p = np.stack([c * p[..., 0] - s_ * p[..., 2], p[..., 1], s_ * p[..., 0] + c * p[..., 2]], -1)
    moved = (p - start).astype(F)
    del p, start, big, mid, small
    lumps, fine, hair = waves(rng, 3, 7, 1.0), waves(rng, 8, 20, 1.2), waves(rng, 21, 46, 0.8)
    px = ((np.arange(CELL) + 0.5) / CELL * 2 - 1).astype(F)
    X, Y = np.meshgrid(px, px, indexing="ij")
    deep = np.zeros((CELL // 4, CELL // 4, DEEP), F)
    tau, sq = np.zeros((CELL, CELL), F), np.array(q["squash"], F)
    streak = np.zeros((CELL, CELL), F)
    for k in range(DEEP):
        zk = (k + 0.5) / DEEP
        m = zk * COARSE - 0.5
        i = int(np.clip(np.floor(m), 0, COARSE - 2))
        w = F(np.clip(m - i, 0, 1))
        o = finer(finer(moved[:, :, i] * (1 - w) + moved[:, :, i + 1] * w, CELL, 0), CELL, 1).astype(F)
        o = o + np.stack([X, Y, np.full_like(X, zk * 2 - 1)], -1)
        if rope:
            r = np.sqrt(o[..., 0] ** 2 + o[..., 2] ** 2) / q["size"]
            body = step(1.0 - r, 0.0, 0.75) * step(1 - np.abs(o[..., 1]), 0.02, 0.55)
        else:
            r = np.sqrt(((o / sq) ** 2).sum(-1)) / q["size"]
            body = step(1.0 - r, 0.0, 0.85)
        body = np.where(body > 0, body, 0)
        n = look(lumps, o * np.array([1, 1.0 if not rope else 0.55, 1], F), 4.0) * 0.55 + look(fine, o, 4.0) * 0.45 + look(hair, o, 4.0) * 0.22
        d = np.clip(body * (1 + 0.45 * n) - q["torn"] * (0.16 + 0.30 * (1 - body)) * np.clip(1.0 - n, 0, None), 0, None) ** 1.35
        tau += d
        streak += d * n
        deep[:, :, k] = d.reshape(CELL // 4, 4, CELL // 4, 4).mean((1, 3))
    # to the middle of its picture, and nothing at the rim: a cloud ends round, a strand runs out at its two ends
    for axis in (0, 1):
        m = tau.sum(1 - axis)
        by = -int(round(((m * np.arange(CELL)).sum() / m.sum() - (CELL - 1) / 2) / 4)) * (0 if rope and axis else 1)
        tau, streak, deep = np.roll(tau, by * 4, axis), np.roll(streak, by * 4, axis), np.roll(deep, by, axis)
    edge = step(1 - np.abs(X), 0.02, 0.35) * step(1 - np.abs(Y), 0.02, 0.60) if rope else step(1 - np.sqrt(X ** 2 + Y ** 2), 0.015, 0.34)
    tau, streak, deep = tau * edge, streak * edge, deep * edge.reshape(CELL // 4, 4, CELL // 4, 4).mean((1, 3))[..., None]
    unit = q["thick"] / np.quantile(tau[tau > tau.max() * 0.05], 0.97)
    tau, deep = tau * unit, deep * unit                         # deep: how thick every slice is
    # lit through itself; what lies behind is seen through what lies before it
    seen = deep * np.exp(-(np.cumsum(deep, 2) - deep * 0.5))
    weight = seen.sum(2) + 1e-4
    per = DEEP / (CELL // 4) * 0.62                              # one step sideways is as long as this many slices; softened: light scatters
    light = []
    for axis, sign in ((0, 1), (0, -1), (1, 1), (1, -1)):
        c = np.cumsum(np.flip(deep, axis) if sign > 0 else deep, axis)
        c = np.flip(c, axis) if sign > 0 else c
        light.append((seen * np.exp(-c * per)).sum(2) / weight)
    gx, gy = light[0] - light[1], light[2] - light[3]           # + = lit from the right, + = lit from below
    up = lambda a: finer(finer(blur(a, 0.8), CELL, 0), CELL, 1)
    return tau, np.stack([up(gx), up(gy)], -1), streak * unit / (tau + 0.02)


# -- a thread ----------------------------------------------------------------------------------------------------------
THREADS = {12: (201, 0.75, 0.050, 0.10), 13: (208, 1.35, 0.060, 0.16), 14: (203, 2.30, 0.075, 0.22), 15: (212, 3.40, 0.090, 0.26)}      # seed, how far it is folded, half its width, how it sways


def thread(index):
    """A short line of smoke, seen from above, is folded by a flat flow while it climbs: every height is a moment. Seen from the side its folds are bright lines."""
    seed, carry, half, sway = THREADS[index]
    rng = np.random.default_rng(seed)
    flows = []
    for lo, hi, g in ((1, 2, 1.0), (3, 6, 0.55), (7, 12, 0.22)):
        a, b = waves(rng, lo, hi, 1.0, 128, 2), waves(rng, lo, hi, 1.0, 128, 2)
        flows.append((a, b, g, lo))
    rows, count = CELL * 3, 24000
    s = np.linspace(-1, 1, count)
    along = rng.uniform(-0.5, 0.5)
    pts = np.stack([half * s * np.cos(along), half * s * np.sin(along)], -1)
    pts += (np.sqrt(np.maximum(1 - s * s, 0)) * half * 0.45 * np.where(np.arange(count) % 2, 1, -1))[:, None] * np.array([-np.sin(along), np.cos(along)])      # a flat hose, not a sheet
    image = np.zeros((CELL, CELL))
    depth = np.zeros((CELL, CELL))

    def flow(p, t):
        v = np.zeros_like(p)
        for a, b, g, lo in flows:
            ph = TAU * t * (0.35 + 0.1 * lo)
            f = a * np.cos(ph) + b * np.sin(ph)
            e = 1.6
            def at(q):
                u = q / 2.0 * 128
                i = np.floor(u).astype(int)
                w = u - i
                i %= 128
                j = (i + 1) % 128
                return (f[i[:, 0], i[:, 1]] * (1 - w[:, 0]) + f[j[:, 0], i[:, 1]] * w[:, 0]) * (1 - w[:, 1]) + (f[i[:, 0], j[:, 1]] * (1 - w[:, 0]) + f[j[:, 0], j[:, 1]] * w[:, 0]) * w[:, 1]
            h = 1 / 64
            v[:, 0] += g / lo * (at(p + [0, h]) - at(p - [0, h])) / (2 * h) * 0.1 * e
            v[:, 1] -= g / lo * (at(p + [h, 0]) - at(p - [h, 0])) / (2 * h) * 0.1 * e
        return v
    a1, a2, a3 = rng.uniform(0, TAU, 3)
    drift = lambda t: sway * (0.6 * np.sin(TAU * 0.55 * t + a1) + 0.4 * np.sin(TAU * 1.15 * t + a2) * t)
    middle = np.mean([drift(t) for t in np.linspace(0, 1, 60)])
    for r in range(rows):
        t = r / rows
        pts += flow(pts, t) * carry * (0.25 + 1.0 * t) / rows
        x = (pts[:, 0] - pts[:, 0].mean() + drift(t) - middle) * 0.5 + 0.5
        c = x * CELL - 0.5
        i = np.floor(c).astype(int)
        w = c - i
        ok = (i >= 0) & (i < CELL - 1)
        row = CELL - 1 - r * CELL // rows                       # it climbs: the start is at the bottom
        z = pts[:, 1] - pts[:, 1].mean()
        for k, g in ((i, 1 - w), (i + 1, w)):
            image[:, row] += np.bincount(k[ok], g[ok], CELL)
            depth[:, row] += np.bincount(k[ok], (g * z)[ok], CELL)
    soft = lambda a: 0.55 * blur(a, 1.1) + 0.30 * blur(a, 3.2) + 0.15 * blur(a, 9.0)
    tau = soft(image)
    tau = tau / np.quantile(tau[tau > tau.max() * 0.03], 0.985) * 1.5
    ends = 0.5 - 0.5 * np.cos(np.pi * np.clip(np.minimum(np.arange(CELL) + 0.5, CELL - 0.5 - np.arange(CELL)) / (CELL / 4), 0, 1))
    px = np.abs((np.arange(CELL) + 0.5) / CELL * 2 - 1)
    t2 = blur(tau, 7.0)
    slope = np.stack([-np.gradient(t2, axis=0), -np.gradient(t2, axis=1)], -1) * 14
    alpha = (1 - np.exp(-tau)) * ends[None, :] * step(1 - px, 0.0, 0.12)[:, None]
    return -np.log(np.maximum(1 - alpha, 1e-4)).astype(F), slope.astype(F), np.zeros((CELL, CELL), F)


# -- the picture -------------------------------------------------------------------------------------------------------
def cell(index):
    """-> CELL x CELL x 4, rows first"""
    tau, n, streak = thread(index) if index in THREADS else cloud(index)
    a = 1 - np.exp(-tau)
    a = np.clip((a - 0.006) / 0.994, 0, 1)
    if index not in THREADS:
        n = n / max(np.quantile(np.abs(n[a > 0.15]), 0.97), 1e-3) * 0.85
    n = n / np.maximum(1, np.sqrt((n ** 2).sum(-1, keepdims=True)) / 0.92)
    n = n * step(a, 0.0, 0.05)[..., None]
    # what lasts: the thick middle, torn by the smoke's own streaks and not by a noise that lies over it
    wide = blur(a, 34 if index not in THREADS else 12)
    detail = a - blur(a, 12 if index not in THREADS else 5)
    last = 0.75 * wide / max(wide.max(), 1e-3) + 0.70 * detail + 0.20 * a + 0.16 * blur(streak, 1.5)
    inside = a > 0.02
    lo, hi = np.quantile(last[inside], (0.02, 0.985))
    last = np.clip((last - lo) / (hi - lo), 0, 1)
    out = np.stack([a, 0.5 + 0.5 * n[..., 0], 0.5 + 0.5 * n[..., 1], last], -1)
    return index, np.swapaxes(out, 0, 1).astype(F)


def sheet(path, atlas):
    """to look at: every puff over a dark ground, lit from the upper right, young and at three ages"""
    a, n, last = atlas[..., 0], atlas[..., 1:3] * 2 - 1, atlas[..., 3]
    nz = np.sqrt(np.clip(1 - (n ** 2).sum(-1), 0.05, 1))
    L = np.array([0.62, -0.62, 0.48])
    lit = 0.35 + 0.75 * np.clip((n[..., 0] * L[0] + n[..., 1] * L[1] + nz * L[2]) * 0.6 + 0.4, 0, 1)
    half = lambda im: im.reshape(im.shape[0] // 2, 2, im.shape[1] // 2, 2, -1).mean((1, 3))
    back = np.array([0.10, 0.13, 0.17])
    out = []
    for age in (0.0, 0.45, 0.75):
        t = age * 1.6 - 0.30
        o = (a * step(last, t - 0.30, t + 0.30) * (1 - 0.3 * age))[..., None]
        out.append(half(np.clip(back * (1 - o) + o * lit[..., None] * np.array([0.92, 0.95, 1.0]), 0, 1)))
    out.append(half(np.concatenate([atlas[..., 1:3], atlas[..., 3:]], -1)))
    png(path, np.concatenate([np.concatenate(out[:2], 1), np.concatenate(out[2:], 1)], 0))


def textures(opt):
    os.makedirs(OUT, exist_ok=True)
    raw = os.path.join(opt.get("work", os.environ.get("TEMP", ".")), "smoke_g126_atlas.npy")     # only= lays one puff anew into the last picture
    only = [int(i) for i in opt["only"].split(",")] if "only" in opt else list(range(16))
    atlas = np.load(raw) if "only" in opt and os.path.exists(raw) else np.zeros((4 * CELL, 4 * CELL, 4), F) + np.array([0, 0.5, 0.5, 0], F)
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        for i, c in pool.map(cell, only):
            y, x = i // 4 * CELL, i % 4 * CELL
            atlas[y:y + CELL, x:x + CELL] = c
            rim = np.concatenate([c[0, :, 0], c[-1, :, 0], c[:, 0, 0], c[:, -1, 0]]).max()
            print("[SMOKE] puff %2d  thickest %.2f, covers %4.1f%%, mean %.3f, at its rim %.4f" % (i, c[..., 0].max(), (c[..., 0] > 0.05).mean() * 100, c[..., 0].mean(), rim), flush=True)
    np.save(raw, atlas)
    dither = np.random.default_rng(5).random(atlas.shape) - np.random.default_rng(6).random(atlas.shape)
    png(os.path.join(OUT, "T_SmokePuffs.png"), np.where(atlas[..., :1] > 0, atlas + dither * 0.5 / 255, atlas))
    if "sheet" in opt:
        sheet(opt["sheet"], atlas)


def mesh():
    import bpy
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    u = bpy.context.scene.unit_settings
    u.system, u.scale_length = "METRIC", 1.0
    m = bpy.data.meshes.new("SM_SmokePuff")
    # metres here, centimetres in the engine, which turns Y round: there the right side of its picture is -Y, as somebody who looks at it from +X sees it
    m.from_pydata([(0, -0.5, -0.5), (0, 0.5, -0.5), (0, 0.5, 0.5), (0, -0.5, 0.5)], [], [(0, 1, 2, 3)])
    uv = m.uv_layers.new(name="UVMap")
    for k, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[k].uv = q
    o = bpy.data.objects.new("SM_SmokePuff", m)
    bpy.context.scene.collection.objects.link(o)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    o.data.materials.append(bpy.data.materials.new("M_SmokePuff"))
    print("[SMOKE] quad looks along", tuple(round(c, 3) for c in m.polygons[0].normal))
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_SmokePuff.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                             add_leaf_bones=False, bake_anim=False)


if __name__ == "__main__":
    words = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if "mesh" in words:
        mesh()
    else:
        textures(dict(w.split("=", 1) for w in words if "=" in w))
