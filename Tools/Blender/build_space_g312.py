"""
G-312: what the rocket sees when it gets away: a small stylised moon it crashes into, the earth it leaves, and the streaks of the stars at speed.

  blender --background --factory-startup --python Tools/Blender/build_space_g312.py [-- <folder for pictures>]

-> SourceArt/Art/VFX/Space: SM_SpaceMoon, SM_SpaceEarth, SM_SpaceStreak (.fbx) and Textures/T_Space*.png. Then Tools/UE5/import_intro_art_g309.py.

All balls have a radius of 100 cm. The moon: level ground of 12 cm round the +Z pole lies exactly at z = 100, there the rocket comes down. The mesh is twice as dense there as elsewhere.
Its texture is one round chart with the middle at +Z, so there is no seam but one point at -Z; T_SpaceMoon_N holds the normal in the moon's own space (not tangent space).
Vertex colour, red: 1 = ground, 0 = loose stones (they keep the normal of the mesh).
"""
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Art", "VFX", "Space")
TEX = os.path.join(OUT, "Textures")
LOOK = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else None
R, FLAT, SIZE, SQUEEZE = 100.0, 12.0, 2048, 0.6
rng = np.random.default_rng(312)


# ---------------------------------------------------------------- numbers
def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(p, scale, seed, octaves=4, ridged=False):
    """Gradient noise in space, about -1..1. Every octave is turned another way: the planes of the net would show as rings, like in wood"""
    g = np.random.default_rng(seed)
    out, amp, total = np.zeros(p.shape[:-1], np.float32), 1.0, 0.0
    for _ in range(octaves):
        n = unit(g.normal(size=(32, 32, 32, 3))).astype(np.float32)
        turn = np.linalg.qr(g.normal(size=(3, 3)))[0]
        q = (p @ (turn * scale).astype(np.float32) + (g.random(3) * 32).astype(np.float32)).astype(np.float32)
        i = np.floor(q).astype(np.int32)
        f = q - i
        s = f * f * f * (f * (f * 6 - 15) + 10)
        v = 0.0
        for c in range(8):
            o = [(c >> k) & 1 for k in range(3)]
            w = 1.0
            for k in range(3):
                w = w * (s[..., k] if o[k] else 1 - s[..., k])
            e = n[(i[..., 0] + o[0]) & 31, (i[..., 1] + o[1]) & 31, (i[..., 2] + o[2]) & 31]
            v = v + w * (e[..., 0] * (f[..., 0] - o[0]) + e[..., 1] * (f[..., 1] - o[1]) + e[..., 2] * (f[..., 2] - o[2]))
        v = v * 1.5
        out += amp * ((1 - 2 * np.abs(v)) if ridged else v)
        total += amp
        amp *= 0.5
        scale *= 2.03
    return out / total * 1.6


def png(a, name):
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=a.shape[2] == 4)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    o = np.ones(a.shape[:2] + (4,), np.float32)
    o[..., :a.shape[2]] = np.clip(a, 0, 1)
    im.pixels.foreach_set(o[::-1].ravel())
    im.filepath_raw, im.file_format = os.path.join(TEX, name + ".png"), "PNG"
    im.save()
    print("SPACE", name, a.shape)
    return im


# ---------------------------------------------------------------- the moon
def chart(d):
    """Direction -> where it lies on the texture; more room near +Z"""
    t = np.arccos(np.clip(d[..., 2], -1, 1))
    rho, phi = (t + SQUEEZE * np.sin(t)) / math.pi, np.arctan2(d[..., 1], d[..., 0])
    return np.stack((0.5 + 0.5 * rho * np.cos(phi), 0.5 + 0.5 * rho * np.sin(phi)), -1)


def chart_back(uv):
    q = uv * 2 - 1
    rho = np.minimum(np.linalg.norm(q, axis=-1), 0.9985)
    ts = np.linspace(0, math.pi, 4096)
    t = np.interp(rho, (ts + SQUEEZE * np.sin(ts)) / math.pi, ts)
    phi = np.arctan2(q[..., 1], q[..., 0])
    return np.stack((np.sin(t) * np.cos(phi), np.sin(t) * np.sin(phi), np.cos(t)), -1).astype(np.float32)


def at(dist, turn):
    """A place so many cm from the +Z pole"""
    t = dist / R
    return np.array((math.sin(t) * math.cos(turn), math.sin(t) * math.sin(turn), math.cos(t)))


def craters():
    """direction, radius in cm, depth, height of the rim, how fresh (bright, with rays)"""
    out = []
    # the ones round the place of the crash: their rims stand up round it like a bowl
    for dist, turn, r, fresh in ((27.0, 0.35, 12.0, 0.2), (25.5, 1.55, 8.5, 0.9), (29.0, 2.75, 14.0, 0.0), (22.5, 3.95, 7.0, 0.5), (31.0, 5.05, 15.5, 0.1), (19.0, 5.95, 3.8, 0.7), (18.0, 2.05, 3.0, 0.3), (17.6, 4.55, 2.6, 0.2)):
        out.append((at(dist, turn), r, 0.21 * r, min(0.16 * r, 1.6), fresh))
    # the big ones
    for d, r, fresh in (((0.95, 0.25, -0.05), 33, 0.1), ((-0.55, 0.80, 0.30), 27, 0.0), ((-0.70, -0.68, 0.10), 36, 0.2), ((0.25, -0.95, 0.30), 21, 1.0), ((0.30, 0.55, -0.80), 38, 0.0), ((-0.2, -0.4, -0.9), 24, 0.8), ((-0.98, 0.10, 0.25), 17, 0.6), ((0.70, 0.62, 0.42), 16, 0.9)):
        out.append((unit(np.array(d, float)), r, 0.15 * r, 0.055 * r, fresh))
    have = [(c[0], c[1]) for c in out]
    for count, lo, hi, apart in ((60, 7, 13, 0.75), (240, 3.0, 6.5, 0.55), (900, 1.2, 2.8, 0.4), (2600, 0.45, 1.1, 0.0), (5200, 0.22, 0.42, 0.0)):
        made = 0
        for _ in range(count * 4):
            d, r = unit(rng.normal(size=3)), rng.uniform(lo, hi) if lo < 1 else lo * (hi / lo) ** (rng.random() ** 1.6)
            if made >= count:
                break
            pole = math.acos(min(1, d[2])) * R
            if pole - 1.35 * r < FLAT + 1 and (r > 0.6 or pole < 3):
                continue
            if apart:
                D, S = np.array([h[0] for h in have]), np.array([h[1] for h in have])
                dist = np.arccos(np.clip(D @ d, -1, 1)) * R
                if np.any(np.abs(dist - S * 0.5) < (S * 0.5 + r) * apart):
                    continue
                have.append((d, r))
            soft = 0.45 if r < 0.6 else rng.uniform(0.6, 1.0)
            out.append((d, r, rng.uniform(0.17, 0.23) * r * soft, rng.uniform(0.06, 0.09) * r * soft, max(0.0, rng.uniform(-1.2, 1.0))))
            made += 1
    return out


def stamp(P, c, wob):
    """One crater on the places P: height, dark floor, bright rim and rays"""
    d0, r, deep, rim, fresh = c
    d = np.sqrt(np.maximum(2 - 2 * (P @ d0.astype(np.float32)), 0)) * R
    x = d / (r * (1 + 0.10 * wob))
    floor = min(0.62, 0.30 + 0.012 * r)                                          # the big ones have a wide level floor
    bowl = -deep * (1 - step(floor, 1.0, x)) + 0.0
    ring = rim * np.where(x < 1, np.exp(-((x - 1) / (0.22 if rim > 0.1 * r else 0.13)) ** 2), np.exp(-(np.maximum(x - 1, 0) / 0.33) ** 1.4))
    h = bowl + ring
    if r > 14:                                                                    # hill in the middle, and a step in the wall
        h = h + deep * 0.42 * np.exp(-(x / 0.15) ** 2) + deep * 0.10 * np.exp(-((x - 0.80) / 0.05) ** 2)
    dark = (1 - step(floor, 0.95, x)) * (0.55 if r > 1 else 0.3)
    light = np.exp(-((x - 0.98) / 0.21) ** 2) * (0.10 + 0.75 * fresh)
    if fresh > 0.55 and r > 2:
        ax = unit(np.cross(d0, (0.31, 0.77, 0.55)))
        ay = np.cross(d0, ax)
        a = np.arctan2(P @ ay.astype(np.float32), P @ ax.astype(np.float32))
        s = r * 7.3
        rays = np.maximum(0, np.sin(a * 5 + s) * 0.6 + np.sin(a * 11 + 2.1 * s) * 0.5 + np.sin(a * 17 + 3.7 * s) * 0.35) * np.exp(-np.maximum(x - 1, 0) / 1.1) * (x > 0.9)
        light = light + rays * 0.55 * fresh
    return h, dark, light


def ground(P, C, least=0.0, windows=None):
    """Height in cm over the ball, and the colour's two masks"""
    sh = P.shape[:-1]
    h = noise(P, 1.7, 1, 4) * 1.5 + noise(P, 7, 2, 4) * 0.45
    sea = step(0.05, 0.42, noise(P, 1.25, 3, 4) + 0.10)
    h = h * (1 - 0.65 * sea) - 1.3 * sea                                          # dark plains lie lower and are smoother
    pole = np.arccos(np.clip(P[..., 2], -1, 1)) * R
    level = 1 - step(FLAT, FLAT + 9, pole)
    h *= 1 - level
    dark, light = np.zeros(sh, np.float32), np.zeros(sh, np.float32)
    wob = noise(P, 9, 5, 3)
    for c in C:
        if c[1] < least:
            continue
        w = slice(None)
        if windows is not None:
            reach = c[1] * (4.2 if c[4] > 0.55 and c[1] > 2 else 2.4) / R
            ax = unit(np.cross(c[0], (0.31, 0.77, 0.55)))
            ay = np.cross(c[0], ax)
            a = np.linspace(0, 2 * math.pi, 40)[:, None]
            ring = np.concatenate([math.cos(reach * k) * c[0] + math.sin(reach * k) * (np.cos(a) * ax + np.sin(a) * ay) for k in (1, 0.5)])
            if math.acos(max(-1, min(1, c[0][2]))) + reach < math.pi - 0.02:
                q = chart(ring) * windows
                x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 2, 0)
                x1, y1 = np.ceil(q.max(0)).astype(int) + 3
                w = (slice(y0, y1), slice(x0, x1))
        dh, dd, dl = stamp(P[w], c, wob[w])
        old = h[w]
        if c[1] > 6:                                                              # a big one wipes out what was there before
            near = np.sqrt(np.maximum(2 - 2 * (P[w] @ c[0].astype(np.float32)), 0)) * R / c[1]
            keep = step(0.55, 1.15, near)
            dark[w] *= 0.35 + 0.65 * keep
            light[w] *= 0.3 + 0.7 * keep
            old = old * (0.4 + 0.6 * keep)
        h[w] = old + dh
        dark[w] = np.maximum(dark[w], dd)
        light[w] = np.maximum(light[w], dl)
    h *= 1 - 0.93 * level * (1 - step(FLAT, FLAT + 5, pole))
    fine = noise(P, 46, 7, 4) * 0.085 + noise(P, 130, 8, 2) * 0.034
    return h, sea, dark, light, fine


def moon_pictures(C):
    j = (np.arange(SIZE) + 0.5) / SIZE
    uv = np.stack(np.meshgrid(j, j), -1)                                          # row 0 = v 0
    P = chart_back(uv)
    h, sea, dark, light, fine = ground(P, C, windows=SIZE)
    X = P * (R + h + fine)[..., None]
    du, dv = np.gradient(X, axis=1), np.gradient(X, axis=0)
    n = unit(np.cross(du, dv))
    n = np.where((n * P).sum(-1, keepdims=True) < 0.05, P, n)
    # hollows are dark, edges are bright: height against its own blur
    def blur(a, k):
        for ax in (0, 1):
            c = np.cumsum(np.pad(a, [(k + 1, k) if i == ax else (0, 0) for i in (0, 1)], mode="edge"), axis=ax, dtype=np.float64)
            a = (np.take(c, range(2 * k + 1, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - 2 * k - 1), ax)) / (2 * k + 1)
        return a.astype(np.float32)
    small, wide = (h + fine) - blur(blur(h + fine, 4), 4), h - blur(blur(h, 24), 24)
    edge = np.clip(small * 2.6, -1, 1) * 0.6 + np.clip(wide * 0.55, -1, 1) * 0.4
    patch = noise(P, 3.1, 11, 5)
    speck = noise(P, 60, 12, 3)
    high, low_, deep_ = np.array((0.70, 0.68, 0.655)), np.array((0.42, 0.43, 0.475)), np.array((0.30, 0.31, 0.36))
    warm, pale = np.array((0.66, 0.60, 0.53)), np.array((0.93, 0.915, 0.88))
    k = lambda a: np.clip(a, 0, 1)[..., None]
    c = high * (1 - k(sea * 0.85)) + low_ * k(sea * 0.85)
    c = c * (1 - k(patch * 0.55)) + warm * k(patch * 0.55)
    c = c * (1 - k(dark * 0.75)) + deep_ * k(dark * 0.75)
    c = c * (1 - k(light * 0.62)) + pale * k(light * 0.62)
    c = c * (1 + 0.22 * edge + 0.07 * speck + 0.06 * noise(P, 14, 13, 4))[..., None]
    return png(c, "T_SpaceMoon_BC"), png(n * 0.5 + 0.5 + rng.uniform(-1.1, 1.1, n.shape) / 255, "T_SpaceMoon_N")     # the grain hides the steps of 8 bits


def grain():
    """The fine ground from near by, without an end: small pits, pebbles and dust. Red, green: slope, alpha: light and dark"""
    n, g = 512, np.random.default_rng(9)
    j = np.arange(n) / n
    xx, yy = np.meshgrid(j, j)
    h = np.zeros((n, n))
    for cells, amp in ((8, 1.0), (16, 0.7), (32, 0.55), (64, 0.42), (128, 0.30)):
        v = g.random((cells, cells))
        x, y = xx * cells, yy * cells
        i, k = x.astype(int), y.astype(int)
        u, w = x - i, y - k
        u, w = u * u * (3 - 2 * u), w * w * (3 - 2 * w)
        q = lambda a, b: v[(k + b) % cells, (i + a) % cells]
        h += amp * ((q(0, 0) * (1 - u) + q(1, 0) * u) * (1 - w) + (q(0, 1) * (1 - u) + q(1, 1) * u) * w - 0.5)
    h *= 0.010
    tone = h * 22
    for count, lo, hi, pit in ((46, 0.018, 0.050, True), (330, 0.004, 0.015, False), (160, 0.007, 0.018, True)):
        for _ in range(count):
            x, y, r = g.random(), g.random(), lo * (hi / lo) ** (g.random() ** 2)
            dx, dy = (xx - x + 0.5) % 1 - 0.5, (yy - y + 0.5) % 1 - 0.5
            a = g.uniform(0, 3.2)
            d = np.hypot((dx * math.cos(a) + dy * math.sin(a)) * g.uniform(1, 1.35), dy * math.cos(a) - dx * math.sin(a)) / r
            if pit:
                dh = -0.30 * r * (1 - step(0.2, 1.0, d)) + 0.10 * r * np.exp(-((d - 1.05) / 0.22) ** 2)
                tone += -0.10 * (1 - step(0.3, 1.0, d)) + 0.08 * np.exp(-((d - 1.05) / 0.25) ** 2)
            else:
                dh = 0.55 * r * (1 - step(0.45, 1.0, d))
                tone += g.uniform(-0.12, 0.22) * (1 - step(0.7, 1.0, d))
            h += dh
    k = n * 0.9
    sx, sy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k / 2, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k / 2
    v = unit(np.stack((-sx, -sy, np.ones_like(h)), -1))
    return png(np.concatenate((v * 0.5 + 0.5, np.clip(0.5 + tone * 0.9, 0, 1)[..., None]), -1), "T_SpaceGrain")


def cube_ball(n):
    """A ball of squares whose middle of one side is +Z"""
    verts, faces, seen = [], [], {}
    t = np.tan(np.linspace(-math.pi / 4, math.pi / 4, n + 1))
    for s, (a, b, c) in enumerate((((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((0, 1, 0), (1, 0, 0), (0, 0, -1)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)), ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((1, 0, 0), (0, 0, 1), (0, -1, 0)))):
        a, b, c = map(np.array, (a, b, c))
        ids = np.empty((n + 1, n + 1), int)
        for i in range(n + 1):
            for j in range(n + 1):
                p = unit(a * t[i] + b * t[j] + c)
                key = tuple(np.round(p, 5) + 0.0)
                if key not in seen:
                    seen[key] = len(verts)
                    verts.append(p)
                ids[i, j] = seen[key]
        for i in range(n):
            for j in range(n):
                faces.append((ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]))
    return np.array(verts), np.array(faces)


def mesh(name, verts, faces, uv, col=None, mat=None):
    m = bpy.data.meshes.new(name)
    m.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    m.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    if col is not None:
        m.color_attributes.new("Col", "BYTE_COLOR", "CORNER").data.foreach_set("color", np.asarray(col, np.float32).ravel())
    m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
    m.materials.append(mat or bpy.data.materials.new(name))
    m.update()
    o = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(o)
    return o


def moon(C):
    V, F = cube_ball(86)
    z = V[:, 2]                                                                   # squeeze the net towards +Z
    t = 2 * np.arctan(np.tan(np.arccos(np.clip(z, -1, 1)) / 2) / 2.3)
    t[z < -0.99999] = math.pi
    flat = unit(np.where(np.abs(V[:, :2]).sum(1, keepdims=True) < 1e-9, (1, 0), V[:, :2]))
    V = np.concatenate((flat * np.sin(t)[:, None], np.cos(t)[:, None]), 1)
    if np.cross(V[F[0, 1]] - V[F[0, 0]], V[F[0, 2]] - V[F[0, 0]]) @ V[F[0, 0]] < 0:
        F = F[:, ::-1]
    h = ground(V.astype(np.float32), C, least=1.15)[0]
    X = V * (R + h)[:, None]
    uv = chart(V[F])
    for i, f in enumerate(F):                                                     # the one point at -Z lies on the whole rim of the chart
        far = V[f][:, 2] < -0.99999
        if far.any():
            m = V[f][~far].mean(0)
            q = m[:2] / np.linalg.norm(m[:2])
            uv[i, far] = 0.5 + 0.5 * q
    verts, faces, uvs, cols = list(X), [tuple(f) for f in F], [uv.reshape(-1, 2)], [np.tile((1.0, 1, 1, 1), (len(F) * 4, 1))]
    # loose stones, most of them thrown out round the place of the crash
    import bmesh
    b = bmesh.new()
    bmesh.ops.create_icosphere(b, subdivisions=2, radius=1)
    b.verts.ensure_lookup_table()
    iv, itri = np.array([v.co[:] for v in b.verts]), [tuple(v.index for v in f.verts) for f in b.faces]
    b.free()
    g = np.random.default_rng(77)
    for k in range(95):
        dist = 7.5 + 26 * g.random() ** 1.2
        d, size = at(dist, g.random() * 2 * math.pi), (0.16 + 0.85 * g.random() ** 3.2) * (0.55 if dist < FLAT else 1)
        q = iv * g.uniform(0.65, 1.15, 3)
        for _ in range(7):                                                       # broken faces
            cut = unit(g.normal(size=3))
            q = q - np.maximum(q @ cut - g.uniform(0.55, 0.8), 0)[:, None] * cut
        ax = unit(np.cross(d, unit(g.normal(size=3))))
        M = np.stack((ax, np.cross(d, ax), d), 0)
        base = R + ground(d[None].astype(np.float32), C, least=1.15)[0][0]
        n0 = len(verts)
        verts += list((q * size * (1, 1, 0.8)) @ M + d * (base + size * 0.28))
        faces += [tuple(n0 + i for i in t_) for t_ in itri]
        spot = chart(d[None])[0]
        uvs.append(np.concatenate([spot + q[list(t_)][:, :2] * 0.012 for t_ in itri]))
        cols.append(np.tile((0.0, 1, 1, 1), (len(itri) * 3, 1)))
    o = mesh("SM_SpaceMoon", verts, faces, np.concatenate(uvs), np.concatenate(cols))
    o.data.polygons.foreach_set("use_smooth", [i < len(F) for i in range(len(faces))])     # stones have sharp faces
    o.data.validate()
    return o


# ---------------------------------------------------------------- the earth
def earth_pictures():
    w, h = 2048, 1024
    lon, lat = np.meshgrid((np.arange(w) + 0.5) / w * 2 * math.pi, ((np.arange(h) + 0.5) / h - 0.5) * math.pi)
    P = np.stack((np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)), -1).astype(np.float32)
    k = lambda a: np.clip(a, 0, 1)[..., None]
    # islands: a few places, their shore broken up by noise
    f = np.full(lat.shape, -1.0, np.float32)
    for lo, la, r in ((20, 12, 20), (48, 28, 12), (78, -18, 24), (120, 22, 28), (140, -8, 13), (175, 40, 16), (200, -30, 24), (232, 8, 26), (255, 32, 13), (285, -12, 17), (310, 30, 26), (335, -35, 19), (352, -8, 9), (160, -52, 12), (60, 55, 14)):
        d = np.array((math.cos(math.radians(la)) * math.cos(math.radians(lo)), math.cos(math.radians(la)) * math.sin(math.radians(lo)), math.sin(math.radians(la))), np.float32)
        f = np.maximum(f, 1 - np.arccos(np.clip(P @ d, -1, 1)) / math.radians(r))
    f = f + noise(P, 4.2, 21, 5) * 0.42 - 0.22
    land = step(0.0, 0.03, f)
    shallow = step(-0.42, 0.0, f)
    deep, mid, reef = np.array((0.035, 0.17, 0.42)), np.array((0.05, 0.33, 0.62)), np.array((0.20, 0.72, 0.76))
    sea = deep + (mid - deep) * k(0.5 + noise(P, 2.0, 22, 4) * 0.6)
    sea = sea * (1 - k(shallow ** 2.2)) + reef * k(shallow ** 2.2)
    sand, grass, wood, hill = np.array((0.90, 0.80, 0.53)), np.array((0.42, 0.67, 0.25)), np.array((0.15, 0.42, 0.19)), np.array((0.58, 0.49, 0.33))
    g = grass + (wood - grass) * k(step(-0.25, 0.35, noise(P, 6, 23, 5)))
    top = step(0.42, 0.62, f + noise(P, 9, 24, 4, True) * 0.12)
    g = g + (hill - g) * k(top)
    g = sand + (g - sand) * k(step(0.05, 0.10, f))
    g = g * (1 + 0.14 * noise(P, 18, 25, 4))[..., None]
    c = sea * (1 - k(land)) + g * k(land)
    ice = step(0.0, 0.10, np.abs(lat) - 1.24 + noise(P, 5, 26, 4) * 0.10)
    c = c * (1 - k(ice)) + np.array((0.93, 0.96, 1.0)) * k(ice)
    # clouds: bands bent by the wind, and a few whirls
    Q = P.copy()
    whirl = np.zeros(lat.shape, np.float32)
    for lo, la, r, turn in ((95, 8, 24, 5.5), (215, -18, 27, -6.0), (300, 6, 20, 5.0), (20, -30, 24, -5.5), (165, 28, 21, 5.5)):
        d = np.array((math.cos(math.radians(la)) * math.cos(math.radians(lo)), math.cos(math.radians(la)) * math.sin(math.radians(lo)), math.sin(math.radians(la))), np.float32)
        x = np.arccos(np.clip(P @ d, -1, 1)) / math.radians(r)
        a = turn * np.exp(-(x * 1.7) ** 1.3)
        e1 = unit(np.cross(d, (0, 0, 1.0)))
        e2 = np.cross(d, e1)
        ph = np.arctan2(P @ e2.astype(np.float32), P @ e1.astype(np.float32))
        arm = 0.5 + 0.5 * np.cos(2 * ph + turn * 1.9 * np.log(x + 0.12))
        whirl = np.maximum(whirl, step(0.35, 0.9, arm + noise(P, 12, 31, 3) * 0.25) * step(1.0, 0.35, x) * step(0.05, 0.12, x))
        ca, sa = np.cos(a)[..., None], np.sin(a)[..., None]                       # turn round the axis d
        Q = Q * ca + np.cross(np.broadcast_to(d, Q.shape), Q) * sa + d * (Q @ d)[..., None] * (1 - ca)
    bend = np.stack([noise(Q, 1.9, 40 + i, 3) for i in range(3)], -1)
    S = Q * (1, 1, 2.6) + bend * 0.55
    cl = noise(S, 2.6, 50, 6)
    cl = step(0.10, 0.52, cl + 0.16 * noise(S, 11, 51, 4))
    cl = np.maximum(cl, whirl * 0.95)
    cl = np.clip(cl * (0.82 + 0.25 * noise(S, 9, 52, 4)), 0, 1)
    return png(np.concatenate((c, cl[..., None]), -1), "T_SpaceEarth_BC")


def earth():
    nx, ny = 112, 64
    V, F, uv = [(0, 0, -R)], [], []
    for j in range(1, ny):
        a = (j / ny - 0.5) * math.pi
        V += [(R * math.cos(a) * math.cos(b), R * math.cos(a) * math.sin(b), R * math.sin(a)) for b in (i * 2 * math.pi / nx for i in range(nx))]
    V.append((0, 0, R))
    idx = lambda i, j: 0 if j == 0 else len(V) - 1 if j == ny else 1 + (j - 1) * nx + i % nx
    for j in range(ny):
        for i in range(nx):
            c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if j == 0:
                c = [c[0], c[2], c[3]]
            elif j == ny - 1:
                c = [c[0], c[1], c[2]]
            F.append([idx(*q) for q in c])
            uv += [((i + 0.5) / nx if q[1] in (0, ny) else q[0] / nx, q[1] / ny) for q in c]
    return mesh("SM_SpaceEarth", V, F, uv)


def streak():
    V, F, uv = [], [], []
    for a, b in ((0, 0.5), (0.5, 0)):
        n = len(V)
        V += [(-50, -a, -b), (50, -a, -b), (50, a, b), (-50, a, b)]
        F.append((n, n + 1, n + 2, n + 3))
        uv += [(0, 0), (1, 0), (1, 1), (0, 1)]
    return mesh("SM_SpaceStreak", V, F, uv)


def save(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, o.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False, colors_type="LINEAR", add_leaf_bones=False)
    print("SPACE", o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), "triangles", [round(x, 1) for x in o.dimensions])


# ---------------------------------------------------------------- pictures to look at
def look(m, e, bc, nor, ec):
    s = bpy.context.scene
    ids = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    s.render.engine = next(x for x in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if x in ids)
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.004, 0.005, 0.009, 1)
    for o, im, objn in ((m, bc, nor), (e, ec, None)):
        im.colorspace_settings.name = "sRGB"
        t = o.data.materials[0]
        t.use_nodes = True
        T, L = t.node_tree.nodes, t.node_tree.links
        p = next(n for n in T if n.type == "BSDF_PRINCIPLED")
        p.inputs["Roughness"].default_value = 0.95 if objn else 0.5
        i = T.new("ShaderNodeTexImage")
        i.image = im
        if objn:
            L.new(i.outputs[0], p.inputs["Base Color"])
            j, nm = T.new("ShaderNodeTexImage"), T.new("ShaderNodeNormalMap")
            j.image, nm.space = objn, "OBJECT"
            L.new(j.outputs[0], nm.inputs["Color"])
            g, a, x = T.new("ShaderNodeNewGeometry"), T.new("ShaderNodeVertexColor"), T.new("ShaderNodeMix")
            x.data_type = "VECTOR"
            a.layer_name = "Col"
            vec = [q for q in x.inputs if q.type == "VECTOR"]
            L.new(a.outputs[0], x.inputs[0])
            L.new(g.outputs["Normal"], vec[0])
            L.new(nm.outputs[0], vec[1])
            L.new(next(q for q in x.outputs if q.type == "VECTOR"), p.inputs["Normal"])
        else:
            x = T.new("ShaderNodeMix")
            x.data_type = "RGBA"
            col = [q for q in x.inputs if q.type == "RGBA"]
            L.new(i.outputs[1], x.inputs[0])
            L.new(i.outputs[0], col[0])
            col[1].default_value = (0.95, 0.97, 1, 1)
            L.new(next(q for q in x.outputs if q.type == "RGBA"), p.inputs["Base Color"])
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 4
    s.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.clip_start = 0.1
    s.render.resolution_x, s.render.resolution_y = 1100, 800
    from mathutils import Vector
    e.location = (0, 1000, 0)
    for name, pos, to, light, lens in (("moon_far", (190, -150, 210), (0, 0, 0), (-0.8, 0.1, -0.7), 35), ("moon_side", (-260, 160, -30), (0, 0, 0), (0.7, 0.3, -0.6), 35), ("moon_down", (0, -30, 215), (0, 0, 60), (-0.8, 0.3, -0.5), 35),
                                       ("moon_near", (17, -13, 108), (-1, 1, 100), (-0.8, -0.35, -0.42), 24), ("moon_ground", (9, 7, 102), (-14, -8, 100.5), (0.3, 0.8, -0.35), 24),
                                       ("earth", (240, 900, 120), (0, 1000, 0), (-0.8, 0.2, -0.4), 35), ("earth_b", (-240, 1100, 20), (0, 1000, 0), (0.8, 0.2, -0.4), 35)):
        cam.location, cam.data.lens = pos, lens
        cam.rotation_euler = (Vector(to) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = Vector(light).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(LOOK, "sp_" + name + ".png")
        bpy.ops.render.render(write_still=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.scale_length = 0.01                               # everything here is in cm
os.makedirs(TEX, exist_ok=True)
all_ = craters()
print("SPACE", len(all_), "craters")
moon_, (bc_, n_) = moon(all_), moon_pictures(all_)
grain()
earth_, ec_ = earth(), earth_pictures()
for o_ in (moon_, earth_, streak()):
    save(o_)
if LOOK:
    look(moon_, earth_, bc_, n_, ec_)
