"""
Dorm island (G-123): what hangs on the notice board, drawn from the game itself. No writing, only pictures and cell numbers.

  blender --background --factory-startup --python Tools/Blender/draw_noticeboard_sheets_g123.py -- <folder of island_plan_g123.py>

  plan   the real island from above: shore, height lines, roads, houses, and the four works at their places
  rota   cells 1..8 against wood, stone, corn and fish, ticked off by hand
  mug1/2 the two prisoners of the game, front and side
  hours  twelve parts of day and eight of night, as long as the game's
All go into SourceArt/Art/DormIsland/Textures/T_Dorm_NoticeBoard_Sheets_BC.png (2048 px); SHEETS says where.
"""
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SIZE = 2048
# x, y (from the top left), width, height in pixels
SHEETS = {"plan": (4, 4, 1300, 1040), "rota": (1312, 4, 728, 996), "mug1": (4, 1052, 900, 600), "mug2": (912, 1052, 900, 600), "hours": (4, 1660, 900, 270)}
ICONS = {"wood": "Wood", "stone": "Stone", "corn": "CornBasket", "fish": "Fish"}
FONT = os.path.join(ROOT, "Content", "UI", "Theme", "ConceptC", "Fonts", "BarlowCondensed-SemiBold.ttf")
INK, RED, BLUE = (0.13, 0.11, 0.10), (0.66, 0.13, 0.10), (0.14, 0.22, 0.50)


def load(p):
    """Rows from the top, straight sRGB numbers."""
    im = bpy.data.images.load(p)
    if not p.endswith(".exr"):
        im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    w, h = im.size
    x = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(x)
    return x.reshape(h, w, 4)[::-1].copy()


def save(a, p):
    im = bpy.data.images.new("out", a.shape[1], a.shape[0], alpha=False)
    im.colorspace_settings.name = "Non-Color"
    o = np.ones(a.shape[:2] + (4,), np.float32)
    o[..., :3] = np.clip(a[..., :3], 0, 1)
    im.pixels.foreach_set(o[::-1].ravel())
    im.filepath_raw, im.file_format = p, "PNG"
    im.save()


def sample(a, x, y):
    """Bilinear."""
    h, w = a.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    i, j = x.astype(int), y.astype(int)
    u, v = x - i, y - j
    if a.ndim == 3:
        u, v = u[..., None], v[..., None]
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def shrink(a, w, h):
    """Down to a small size without flicker: averages over what one pixel covers."""
    k = max(1, int(math.ceil(max(a.shape[1] / w, a.shape[0] / h))))
    yy, xx = np.mgrid[0:h * k, 0:w * k]
    b = sample(a, (xx + 0.5) * a.shape[1] / (w * k) - 0.5, (yy + 0.5) * a.shape[0] / (h * k) - 0.5)
    return b.reshape((h, k, w, k) + a.shape[2:]).mean((1, 3))


def blur(a, s):
    k = np.exp(-0.5 * (np.arange(-int(3 * s) - 1, int(3 * s) + 2) / s) ** 2)
    k /= k.sum()
    r = len(k) // 2
    for ax in (0, 1):
        p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge")
        a = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), ax, p) if a.shape[0] < 400 else sum(
            w * np.take(p, np.arange(i, i + a.shape[ax]), axis=ax) for i, w in enumerate(k))
    return a


def cloud(w, h, cell, seed, octaves=4):
    g, out, amp = np.random.default_rng(seed), np.zeros((h, w)), 1.0
    yy, xx = np.mgrid[0:h, 0:w]
    for o in range(octaves):
        c = max(2.0, cell / 2 ** o)
        n = g.random((int(h / c) + 3, int(w / c) + 3))
        x, y = xx / c, yy / c
        u, v = x % 1, y % 1
        u, v, i, j = u * u * (3 - 2 * u), v * v * (3 - 2 * v), x.astype(int), y.astype(int)
        out += amp * ((n[j, i] * (1 - u) + n[j, i + 1] * u) * (1 - v) + (n[j + 1, i] * (1 - u) + n[j + 1, i + 1] * u) * v)
        amp *= 0.5
    return out / (2 - 0.5 ** (octaves - 1))


class Sheet:
    def __init__(self, w, h, paper, seed, folds=()):
        self.w, self.h, self.seed = w, h, seed
        self.yy, self.xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
        self.a = np.ones((h, w, 3)) * np.array(paper)
        self.grain = np.random.default_rng(seed).random((h, w))
        self.ink = 0.80 + 0.20 * np.clip(cloud(w, h, 26, seed + 9) * 2.6 - 0.45, 0, 1)   # the print is not equally black everywhere
        self.folds = folds

    def put(self, mask, col, k=1.0, multiply=False):
        m = (np.clip(mask, 0, 1) * k)[..., None]
        c = np.array(col)
        self.a = self.a * (1 - m) + (self.a * c if multiply else c) * m

    def box(self, x0, y0, x1, y1, col, k=1.0, multiply=False):
        m = np.clip(self.xx - x0 + 0.5, 0, 1) * np.clip(x1 - self.xx + 0.5, 0, 1) * np.clip(self.yy - y0 + 0.5, 0, 1) * np.clip(y1 - self.yy + 0.5, 0, 1)
        self.put(m * self.ink, col, k, multiply)

    def frame(self, x0, y0, x1, y1, t, col=INK, k=1.0):
        for q in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0, x0 + t, y1), (x1 - t, y0, x1, y1)):
            self.box(*q, col, k)

    def dist(self, pts):
        """Distance to a line through points; works on the part of the sheet it touches."""
        d = np.full((self.h, self.w), 1e9, np.float32)
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            t = np.clip(((self.xx - ax) * dx + (self.yy - ay) * dy) / max(dx * dx + dy * dy, 1e-6), 0, 1)
            d = np.minimum(d, np.hypot(self.xx - ax - t * dx, self.yy - ay - t * dy))
        return d

    def stroke(self, pts, r, col, k=0.85, dry=0.35):
        m = np.clip(r - self.dist(pts) + 0.5, 0, 1)
        self.put(m * (1 - dry * (self.grain > 0.55)), col, k)

    def ring(self, x, y, r, t, col=INK, k=1.0):
        self.put(np.clip(t / 2 - np.abs(np.hypot(self.xx - x, self.yy - y) - r) + 0.5, 0, 1) * self.ink, col, k)

    def disc(self, x, y, r, col, k=1.0):
        self.put(np.clip(r - np.hypot(self.xx - x, self.yy - y) + 0.5, 0, 1) * self.ink, col, k)

    def picture(self, im, x, y, w, h, k=1.0, multiply=False):
        p = shrink(im, int(w), int(h))
        x, y = int(x), int(y)
        s = self.a[y:y + p.shape[0], x:x + p.shape[1]]
        m = (p[..., 3:4] if p.shape[2] == 4 else 1.0) * k
        self.a[y:y + p.shape[0], x:x + p.shape[1]] = s * (1 - m) + (s * p[..., :3] if multiply else p[..., :3]) * m

    def text(self, s, x, y, size, col=INK, k=1.0):
        """Centred on x, y."""
        import blf
        import imbuf
        blf.unload(FONT)                                                      # a fresh scene forgets its fonts
        f = blf.load(FONT)
        blf.size(f, size)
        blf.color(f, 1, 1, 1, 1)
        tw, th = blf.dimensions(f, s)
        w, h = int(tw) + 12, int(th) + 12
        ib = imbuf.new((w, h))
        with blf.bind_imbuf(f, ib):
            blf.position(f, 6, 6, 0)
            blf.draw_buffer(f, s)
        t = os.path.join(bpy.app.tempdir, "t.png")
        imbuf.write(ib, filepath=t)
        m = load(t)
        m = m[..., 3] if m[..., 3].min() < 0.5 else m[..., 0]
        x0, y0 = int(x - w / 2), int(y - h / 2)
        big = np.zeros((self.h, self.w))
        big[y0:y0 + h, x0:x0 + w] = m
        self.put(big * self.ink, col, k)

    def done(self, edge=0.75):
        """Old paper: fibres, yellowed edges, folds, a few spots."""
        w, h = self.w, self.h
        a = self.a * (0.965 + 0.05 * self.grain[..., None]) * (0.94 + 0.10 * cloud(w, h, 180, self.seed + 1)[..., None])
        e = np.minimum(np.minimum(self.xx, w - self.xx), np.minimum(self.yy, h - self.yy)) + 26 * (cloud(w, h, 60, self.seed + 2) - 0.5)
        k = np.clip(1 - e / 42, 0, 1)[..., None] ** 1.5 * edge
        a = a * (1 - k) + a * np.array([0.80, 0.66, 0.46]) * k
        for ax, at in self.folds:
            d = (self.xx - at * w if ax == "x" else self.yy - at * h) + 1.5 * (cloud(w, h, 90, self.seed + 3) - 0.5)
            wear = 0.5 + 0.5 * (cloud(w, h, 24, self.seed + 5) > 0.5)
            a = a + (np.exp(-(d / 1.6) ** 2) * 0.16 * wear)[..., None]
            a = a * (1 - np.exp(-np.abs(d - 7) / 9) * (d > 0) * 0.10)[..., None]
        g = np.random.default_rng(self.seed + 4)
        for _ in range(7):
            x, y, r = g.uniform(0, w), g.uniform(0, h), g.uniform(3, 9)
            a = a * (1 - 0.22 * np.clip(r - np.hypot(self.xx - x, self.yy - y), 0, 1))[..., None]
        return np.clip(a, 0, 1)


def plan(data):
    w, h = SHEETS["plan"][2:]
    s = Sheet(w, h, (0.90, 0.845, 0.70), 11, folds=(("x", 0.335), ("x", 0.667), ("y", 0.5)))
    z = 20000.0 - load(os.path.join(data, "height.exr"))[..., 0]
    col = load(os.path.join(data, "colour.png"))[..., :3]
    z = np.where(z < -2000, -400, z)
    # the picture the camera took: up = +X, right = +Y; this much of it
    M, X0, Y0, K = 52, 262.0, 318.0, 1592.0 / (w - 2 * 52)
    px = lambda gx, gy: (M + ((gy + 4000.0) / 48000.0 * 2048 + 1024 - X0) / K, M + (1024 - (gx - 1500.0) / 48000.0 * 2048 - Y0) / K)
    sx, sy = (s.xx - M) * K + X0, (s.yy - M) * K + Y0
    crater = np.hypot(sx - 1621, sy - 1165) < 62                              # what stands in there is nobody's business
    H = sample(blur(z, 2.2), sx, sy)
    C = sample(col, sx, sy)
    land = np.clip((H - 100) / 22 + 0.5, 0, 1)
    inside = (s.xx > M) & (s.xx < w - M) & (s.yy > M) & (s.yy < h - M)
    # sea: a wash, and lines that follow the shore
    s.put(inside * (1 - land), (0.66, 0.78, 0.78), 0.85, True)
    far = blur(land, 9.0)
    for lv, t, k in ((0.30, 0.030, 0.55), (0.10, 0.014, 0.40), (0.025, 0.005, 0.28)):
        s.put(inside * (land < 0.02) * np.clip(1.4 - np.abs(far - lv) / t, 0, 1), (0.20, 0.38, 0.44), k)
    # land: sand, grass, rock as flat printed colours
    r, g, b = C[..., 0], C[..., 1], C[..., 2]
    grass = blur(((g > r * 1.05) & (land > 0.5)).astype(float), 2.5)
    rock = blur(((np.abs(r - b) < 0.10) & (r < 0.62) & (land > 0.5) & (s.xx > M + (1160 - X0) / K)).astype(float), 5.0)
    s.put(land * inside, (0.97, 0.93, 0.80), 0.8, True)
    s.put(np.clip(grass * 1.6 - 0.3, 0, 1) * land * inside, (0.76, 0.84, 0.60), 0.85, True)
    s.put(np.clip(rock * 1.8 - 0.4, 0, 1) * land * inside, (0.80, 0.74, 0.68), 0.9, True)
    # light from the upper left on the slopes
    S = sample(blur(z, 7.0), sx, sy)
    gy, gx = np.gradient(S)
    s.a *= (1 - land * inside * np.clip((gx * 0.8 + gy) / 90, -0.10, 0.30))[..., None]
    # height lines
    gy, gx = np.gradient(S)
    slope = np.hypot(gx, gy) + 1e-3
    for step, t, k in ((300.0, 0.55, 0.45), (1500.0, 1.05, 0.70)):
        d = np.abs((S - 100) / step - np.round((S - 100) / step)) * step / slope
        s.put(inside * (land > 0.9) * (S > 420) * (slope > 1.2) * ~crater * np.clip(t - d + 0.5, 0, 1), (0.42, 0.25, 0.14), k)
    for q in range(28):                                                       # the crater's rim, hatched inwards
        g0 = q / 28 * 2 * math.pi
        cx, cy = M + (1621 - X0) / K, M + (1165 - Y0) / K
        s.stroke([(cx + 62 / K * math.cos(g0), cy + 62 / K * math.sin(g0)), (cx + (40 if q % 2 else 48) / K * math.cos(g0), cy + (40 if q % 2 else 48) / K * math.sin(g0))], 0.9, (0.42, 0.25, 0.14), 0.8, 0)
    # the shore
    gy, gx = np.gradient(sample(blur(z, 1.6), sx, sy))
    d = np.abs(H - 100) / (np.hypot(gx, gy) + 1e-3)
    s.put(inside * np.clip(1.5 - d + 0.5, 0, 1) * (H > -300), INK, 0.95)
    # roads, houses, bridge, pier
    road = lambda *p: [px(*q) for q in p]
    for pts in (road((3270, -14390), (1200, -12700), (-1455, -10436)), road((-1455, -10436), (-1753, -3405), (-1828, -176)), road((-1455, -10436), (-4060, -10310)), road((-1455, -10436), (-3319, -9119), (-5800, -8125), (-8412, -7131)), road((-1455, -10436), (1030, -8498))):
        s.stroke(pts, 3.4, (0.45, 0.33, 0.22), 0.9, 0)
        s.stroke(pts, 1.7, (0.95, 0.90, 0.76), 1.0, 0)
    a, b = px(8800, -14390), px(3890, -14390)
    s.stroke([a, b], 5.0, INK, 0.95, 0)
    s.stroke([a, b], 3.0, (0.90, 0.80, 0.62), 1.0, 0)
    for t in np.linspace(0, 1, 15):
        y = a[1] + (b[1] - a[1]) * t
        s.stroke([(a[0] - 4, y), (a[0] + 4, y)], 0.7, INK, 0.9, 0)
    a, b = px(15100, -14900), (px(15100, -14900)[0], M)
    s.stroke([a, b], 2.6, INK, 0.9, 0)
    x0, y0 = px(13550, -18560)
    x1, y1 = px(8805, -14090)
    s.frame(x0, y0, x1, y1, 2.4)                                              # the wall of the yard
    for gx, gy, wx, wy, t in ((12158, -17491, 1170, 1863, 0), (-412, -10063, 420, 560, 35), (2769, -14784, 480, 300, 12), (-4064, -9491, 440, 640, -25), (-2524, -3231, 720, 500, 0), (-710, -2610, 400, 540, 30), (-9033, -6585, 400, 560, -30), (-10150, -7007, 520, 420, 0)):
        c, sn = math.cos(math.radians(t)), math.sin(math.radians(t))
        cx, cy = px(gx, gy)
        hx, hy = wy / 48000 * 2048 / K / 2, wx / 48000 * 2048 / K / 2
        u, v = (s.xx - cx) * c + (s.yy - cy) * sn, -(s.xx - cx) * sn + (s.yy - cy) * c
        m = lambda e: np.clip(hx + e - np.abs(u), 0, 1) * np.clip(hy + e - np.abs(v), 0, 1)
        s.put(m(2.0), INK, 0.95)
        s.put(m(0.4), (0.70, 0.25, 0.17), 0.95)
    for xa, ya, xb, yb in ((10270, -18240, 9030, -16130), (10270, -15830, 8980, -14710)):    # pitch and court
        s.frame(*px(xa, ya), *px(xb, yb), 1.4, k=0.8)
    # the field's furrows
    x0, y0 = px(-3950, -13000)
    x1, y1 = px(-8800, -8500)
    m = inside * (land > 0.9) * (C[..., 0] > C[..., 1] * 1.12) * (s.xx > x0 - 20) * (s.xx < x1 + 4) * (s.yy > y0) * (s.yy < y1)
    s.put(blur(m.astype(float), 1.5) * np.clip(1.6 - np.abs((s.xx % 9) - 4.5), 0, 1), (0.42, 0.30, 0.16), 0.75)
    # grid, frame with ticks
    for i in range(1, 8):
        x = M + (w - 2 * M) * i / 8
        s.box(x - 0.6, M, x + 0.6, h - M, (0.25, 0.35, 0.42), 0.22)
    for i in range(1, 6):
        y = M + (h - 2 * M) * i / 6
        s.box(M, y - 0.6, w - M, y + 0.6, (0.25, 0.35, 0.42), 0.22)
    s.frame(M - 3, M - 3, w - M + 3, h - M + 3, 3.4)
    s.frame(M - 17, M - 17, w - M + 17, h - M + 17, 1.6)
    for i in range(64):
        x = M + (w - 2 * M) * i / 64
        for y in (M - 15.4, h - M + 3) if i % 2 else ():
            s.box(x, y, x + (w - 2 * M) / 64, y + 12.4, INK, 0.9)
    for i in range(48):
        y = M + (h - 2 * M) * i / 48
        for x in (M - 15.4, w - M + 3) if i % 2 else ():
            s.box(x, y, x + 12.4, y + (h - 2 * M) / 48, INK, 0.9)
    # the works
    for k, at, off in (("wood", (-2524, -3231), (56, 76)), ("stone", (-1650, -200), (78, -96)), ("corn", (-6400, -10700), (0, 0)), ("fish", (-10150, -7007), (104, -58))):
        x, y = px(*at)
        if off != (0, 0):
            s.stroke([(x, y), (x + off[0], y + off[1])], 1.2, INK, 0.9, 0)
            s.disc(x, y, 4.5, INK)
        x, y = x + off[0], y + off[1]
        s.disc(x, y, 46, (0.95, 0.91, 0.79))
        s.ring(x, y, 46, 3.2)
        s.ring(x, y, 40.5, 1.2, k=0.7)
        s.picture(load(os.path.join(ROOT, "SourceArt", "UI", "Theme", "IronBrass", "T_Icon_IB_%s.png" % ICONS[k])), x - 32, y - 32, 64, 64)
    # a compass
    cx, cy, R = w - 190, 215, 92
    s.ring(cx, cy, R, 2.0)
    s.ring(cx, cy, R - 8, 1.0, k=0.8)
    for i in range(16):
        g0 = i * math.pi / 8
        L = (R + 26 if i == 0 else R + 8) if i % 4 == 0 else (R * 0.62 if i % 2 == 0 else R * 0.34)
        d, n = (math.sin(g0), -math.cos(g0)), (math.cos(g0), math.sin(g0))
        u, v = (s.xx - cx) * d[0] + (s.yy - cy) * d[1], (s.xx - cx) * n[0] + (s.yy - cy) * n[1]
        W = L * 0.17 * np.clip(1 - u / L, 0, 1)
        m = (u > 0) * (u < L) * np.clip(W - np.abs(v) + 0.5, 0, 1)
        s.put(m, INK, 0.95)
        s.put((u > 3) * (u < L - 6) * np.clip(W - 1.6 - np.abs(v) + 0.5, 0, 1) * (v < 0), RED if i == 0 else (0.90, 0.845, 0.70), 1.0)
    # scale bar
    x, y = w - 345, h - 118
    for i in range(5):
        s.box(x + i * 48, y, x + i * 48 + 48, y + 13, INK if i % 2 == 0 else (0.95, 0.91, 0.79))
    s.frame(x - 1, y - 1, x + 241, y + 14, 1.6)
    # someone went round the dorm with a red pencil
    x, y = px(11750, -16350)
    s.stroke([(x + (118 + 5 * math.sin(3 * t)) * math.cos(t - 1.9), y + (112 + 6 * math.cos(2 * t) - 5 * t) * math.sin(t - 1.9)) for t in np.linspace(0, 6.9, 60)], 2.6, RED, 0.80)
    return s.done()


def rota():
    w, h = SHEETS["rota"][2:]
    s = Sheet(w, h, (0.93, 0.905, 0.83), 23, folds=(("y", 0.52),))
    x0, x1, y0, y1, c0 = 48, w - 48, 214, h - 58, 118
    cw, rh = (x1 - x0 - c0) / 4, (y1 - y0) / 8
    s.box(x0, 72, x1, y0, (0.20, 0.33, 0.27))
    for i, k in enumerate(ICONS):
        x = x0 + c0 + cw * (i + 0.5)
        s.disc(x, 143, 57, (0.93, 0.905, 0.83))
        s.picture(load(os.path.join(ROOT, "SourceArt", "UI", "Theme", "IronBrass", "T_Icon_IB_%s.png" % ICONS[k])), x - 46, 97, 92, 92)
    for r in range(8):
        y = y0 + rh * r
        if r % 2:
            s.box(x0, y, x1, y + rh, (0.84, 0.88, 0.80), 0.9, True)
        s.text("%d" % (r + 1), x0 + c0 / 2, y + rh / 2, 66)
    for r in range(9):
        s.box(x0, y0 + rh * r - 1, x1, y0 + rh * r + 1, INK, 0.85)
    for i in range(5):
        x = x0 + c0 + cw * i
        s.box(x - 1, 72, x + 1, y1, INK, 0.85)
    s.frame(x0 - 2, 70, x1 + 2, y1 + 2, 4)
    g = np.random.default_rng(5)
    for r in range(8):
        for i in range(4):
            x, y = x0 + c0 + cw * (i + 0.5) + g.uniform(-9, 9), y0 + rh * (r + 0.5) + g.uniform(-6, 6)
            q = lambda *p: [(x + a + g.uniform(-3, 3), y + b + g.uniform(-3, 3)) for a, b in p]
            if r < 5 or (r == 5 and i < 2):
                if (r * 3 + i * 5) % 11 == 4:
                    s.stroke(q((-20, -20), (0, 1), (21, 20)), 3.0, RED)
                    s.stroke(q((19, -21), (0, 0), (-20, 21)), 3.0, RED)
                else:
                    s.stroke(q((-22, 0), (-7, 18), (8, -8), (28, -27)), 3.0, BLUE)
    return s.done()


def hours():
    w, h = SHEETS["hours"][2:]
    s = Sheet(w, h, (0.92, 0.88, 0.76), 37)
    x0, x1, y0, y1 = 150, w - 150, 88, 182
    c = (x1 - x0) / 20
    for i in range(20):
        day = i < 12
        k = 1 - abs((i + 0.5) / 12 - 0.5) if day else 0
        s.box(x0 + c * i, y0, x0 + c * (i + 1), y1, (0.93, 0.62 + 0.18 * k, 0.24) if day else (0.17, 0.23, 0.40))
    for i in range(21):
        t = 26 if i in (0, 12, 20) else 10
        s.box(x0 + c * i - 1.3, y0 - t, x0 + c * i + 1.3, y1 + t, INK, 0.9)
    s.frame(x0 - 2, y0 - 2, x1 + 2, y1 + 2, 4)
    cx, cy = 80, (y0 + y1) / 2                                                # sun
    for i in range(12):
        g = i * math.pi / 6
        s.stroke([(cx + 34 * math.cos(g), cy + 34 * math.sin(g)), (cx + (52 if i % 2 else 45) * math.cos(g), cy + (52 if i % 2 else 45) * math.sin(g))], 3.4, (0.80, 0.42, 0.10), 1.0, 0)
    s.disc(cx, cy, 27, INK)
    s.disc(cx, cy, 24, (0.93, 0.70, 0.22))
    cx = w - 78                                                               # moon
    m = lambda e: np.clip(36 + e - np.hypot(s.xx - cx, s.yy - cy), 0, 1) * np.clip(np.hypot(s.xx - cx - 17, s.yy - cy + 9) - 29 + e, 0, 1)
    s.put(m(3.0), INK, 1.0)
    s.put(m(0.0), (0.72, 0.78, 0.90), 1.0)
    for x, y in ((-34, -40), (30, 40), (36, -2)):
        s.disc(cx + x * 0.9, cy + y, 3.4, INK)
    return s.done()


def mug(name, tex, number, seed):
    """The prisoner before the measuring wall, front and side."""
    w, h = 432, 560
    bpy.ops.wm.read_factory_settings(use_empty=True)
    d = os.path.join(ROOT, "SourceArt", "Art", "Characters", "G50")
    bpy.ops.import_scene.fbx(filepath=os.path.join(d, name + ".fbx"))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    for side, sg in (("Left", 1), ("Right", -1)):                             # arms down
        b = arm.pose.bones.get("mixamorig:%sArm" % side)
        if b:
            b.rotation_mode = "XYZ"
            m = arm.matrix_world @ b.matrix
            from mathutils import Matrix
            p = m.to_translation()
            b.matrix = arm.matrix_world.inverted() @ (Matrix.Translation(p) @ Matrix.Rotation(math.radians(68) * sg, 4, "Y") @ Matrix.Translation(-p) @ m)
    bpy.context.view_layer.update()
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    nt = m.node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    for k in ("BC", "ORM", "N"):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(d, "Textures", "T_%s_%s.png" % (tex, k)))
        if k == "BC":
            nt.links.new(t.outputs[0], bs.inputs["Base Color"])
            continue
        t.image.colorspace_settings.name = "Non-Color"
        c = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t.outputs[0], c.inputs[0])
        if k == "ORM":
            nt.links.new(c.outputs[1], bs.inputs["Roughness"])
        else:                                                                 # the DirectX green is turned back
            inv, cb, nm = nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeNormalMap")
            inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
            for a, b in ((c.outputs[0], cb.inputs[0]), (c.outputs[1], inv.inputs[1]), (inv.outputs[0], cb.inputs[1]), (c.outputs[2], cb.inputs[2]), (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
                nt.links.new(a, b)
    ob.data.materials.clear()
    ob.data.materials.append(m)
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    co = [ob.matrix_world @ v.co for v in ob.evaluated_get(dg).data.vertices]
    top = max(c.z for c in co)
    head = [c for c in co if c.z > top - 0.42]
    # which way the face looks: the toes
    f = arm.matrix_world @ arm.pose.bones["mixamorig:LeftToe_End"].head - arm.matrix_world @ arm.pose.bones["mixamorig:LeftFoot"].head
    yaw = math.atan2(f.y, f.x)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next((x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.9, 0.95, 1.0, 1), 0.45
    cd = bpy.data.cameras.new("c")
    cd.type, cd.ortho_scale = "ORTHO", 0.74
    cam = bpy.data.objects.new("c", cd)
    li = bpy.data.lights.new("l", "AREA")
    li.energy, li.size = 60, 0.7
    lo = bpy.data.objects.new("l", li)
    for o in (cam, lo):
        sc.collection.objects.link(o)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dorm_detail_kit
    dorm_detail_kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 64, True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.film_transparent = w, h, True
    sc.view_settings.view_transform = "Standard"
    from mathutils import Vector
    shots = []
    for k, turn in enumerate((0.0, -math.pi / 2)):
        d0 = Vector((math.cos(yaw + turn), math.sin(yaw + turn), 0))
        sd = Vector((-d0.y, d0.x, 0))                                         # the head in the middle, with air round it
        lo_, hi_ = min(c.dot(sd) for c in head), max(c.dot(sd) for c in head)
        cd.ortho_scale = max(0.76, (hi_ - lo_ + 0.07) * h / w)
        at = sd * (lo_ + hi_) / 2 + Vector((0, 0, top + 0.06 - cd.ortho_scale / 2))
        cam.location = at + d0 * 3
        cam.rotation_euler = (-d0).to_track_quat("-Z", "Y").to_euler()
        lo.location = at + d0 * 1.8 + Vector((-d0.y, d0.x, 0)) * -0.7 + Vector((0, 0, 0.8))
        lo.rotation_euler = (at - lo.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(bpy.app.tempdir, "mug%d.png" % k)
        bpy.ops.render.render(write_still=True)
        shots.append(load(sc.render.filepath))
    W, HH = SHEETS["mug1"][2:]
    s = Sheet(W, HH, (0.93, 0.92, 0.88), seed)
    for k, im in enumerate(shots):
        x0, y0, pw, ph = 26 + k * 428, 26, 420, 548
        p = Sheet(pw, ph, (0.62, 0.63, 0.60), seed + 20 + k)
        p.a *= (1.08 - 0.30 * (np.hypot((p.xx - pw / 2) / pw, (p.yy - ph * 0.4) / ph)))[..., None]
        for i in range(12):                                                   # the measuring wall
            y = 30 + i * 46
            p.box(0, y - (1.6 if i % 2 == 0 else 0.8), pw, y + (1.6 if i % 2 == 0 else 0.8), (0.20, 0.21, 0.21), 0.75 if i % 2 == 0 else 0.45)
        im = im.copy()
        im[..., :3] = np.where(im[..., 3:4] > 0.003, im[..., :3], 0)
        sh = np.roll(np.roll(shrink(im, pw, ph)[..., 3], 12, 1), 8, 0)
        p.put(blur(sh, 7.0), (0.2, 0.2, 0.2), 0.35)
        p.picture(im, 0, 0, pw, ph)
        if k == 0:                                                            # the slate with the cell number
            p.box(pw / 2 - 92, ph - 104, pw / 2 + 92, ph - 14, (0.10, 0.11, 0.11))
            p.frame(pw / 2 - 92, ph - 104, pw / 2 + 92, ph - 14, 5, (0.55, 0.42, 0.26))
            p.text(number, pw / 2, ph - 59, 78, (0.93, 0.92, 0.86))
        lum = p.a @ np.array([0.3, 0.59, 0.11])
        pic = (p.a * 0.80 + lum[..., None] * 0.20) * np.array([1.0, 0.97, 0.89])   # an old print
        s.a[y0:y0 + ph, x0:x0 + pw] = 0.05 + 0.93 * pic
        s.frame(x0 - 1, y0 - 1, x0 + pw + 1, y0 + ph + 1, 1.5, k=0.6)
    return s.done(0.35)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    out = np.ones((SIZE, SIZE, 3)) * np.array([0.86, 0.80, 0.66])
    for k, fn in (("mug1", lambda: mug("SK_Zargana", "Zargana", "01", 51)), ("mug2", lambda: mug("SK_Prisoner_G50_1", "Prisoner_G50_1", "02", 63)), ("plan", lambda: plan(argv[0])), ("rota", rota), ("hours", hours)):
        x, y, w, h = SHEETS[k]
        a = fn()
        out[y:y + h, x:x + w] = a
        for j in range(1, 4):                                                 # the edge runs on, so nothing bleeds in from the side
            out[max(0, y - j), x:x + w], out[min(SIZE - 1, y + h + j - 1), x:x + w] = a[0], a[-1]
            out[y:y + h, max(0, x - j)], out[y:y + h, min(SIZE - 1, x + w + j - 1)] = a[:, 0], a[:, -1]
        print("[SHEET]", k, a.shape)
    save(out, os.path.join(ROOT, "SourceArt", "Art", "DormIsland", "Textures", "T_Dorm_NoticeBoard_Sheets_BC.png"))


if __name__ == "__main__":
    main()
