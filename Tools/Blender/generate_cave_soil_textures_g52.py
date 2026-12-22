"""
G-52: the diggable earth of the mine, painted from heights with numpy only. Everything tiles.

  T_CaveSoil_BC   2048, 220 cm: RGB colour (a little of the shade in the hollows is in it), A height
  T_CaveSoil_N    2048: normals of the same
  T_CaveSoil_Cut  1024, 150 cm: marks of the pick: RG normal, B height (dark = deep in a mark)

  "<Blender>/5.3/python/bin/python.exe" Tools/Blender/generate_cave_soil_textures_g52.py [soil] [cut]
"""
import math
import os
import struct
import sys
import zlib

import numpy as np

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "DailyCave", "Textures")) + "/"
F = np.float32


def png(path, a):
    a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w, c = a.shape
    raw = np.zeros((h, w * c + 1), np.uint8)
    raw[:, 1:] = a.reshape(h, w * c)
    raw[1:, 0] = 2                                                                    # each line minus the one above: a third smaller
    raw[1:, 1:] -= a.reshape(h, w * c)[:-1]

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, {3: 2, 4: 6}[c], 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw.tobytes(), 9)) + chunk(b"IEND", b""))
    print("##", os.path.basename(path), a.shape, "mean", a.reshape(-1, c).mean(0).round(1))


class Tile:
    """A square of n pixels and cm centimetres that repeats"""

    def __init__(self, n, cm, seed):
        self.n, self.cm, self.k, self.r = n, cm, n / cm, np.random.default_rng(seed)
        f = np.fft.fftfreq(n, 1.0 / n)
        self.f = np.hypot(f[:, None], np.fft.rfftfreq(n, 1.0 / n)[None, :])
        g = np.arange(n, dtype=F) / self.k
        self.x, self.y = np.meshgrid(g, g)

    def noise(self, size, fall=1.6, fine=0.0):
        """Smooth noise, mean 0, spread 1; "size" cm is its largest lump, finer lumps are weaker by "fall", none under "fine" cm"""
        lo = self.cm / size
        a = np.where(self.f < lo * 0.5, 0, np.maximum(self.f, lo) ** -(fall + 1.0) * np.exp(-(lo * 0.45 / np.maximum(self.f, 1e-6)) ** 4))
        if fine:
            a = a * np.exp(-(self.f * fine / self.cm) ** 2)
        s = np.fft.rfft2(self.r.standard_normal((self.n, self.n)))
        v = np.fft.irfft2(s * a, s=(self.n, self.n))
        return ((v - v.mean()) / v.std()).astype(F)

    def blur(self, h, cm):
        return np.fft.irfft2(np.fft.rfft2(h) * np.exp(-2 * (math.pi * self.f * cm / self.cm) ** 2), s=(self.n, self.n)).astype(F)

    def cells(self, size, wx=0, wy=0):
        """Distance to the nearest and the second point (in cells), and the number of the cell"""
        m = max(3, round(self.cm / size))
        p, idn = self.r.random((m, m, 2)).astype(F), self.r.random((m, m)).astype(F)
        gx, gy = (self.x + wx) / self.cm * m, (self.y + wy) / self.cm * m
        i, j = np.floor(gx).astype(np.int32), np.floor(gy).astype(np.int32)
        a, b, c = np.full(gx.shape, 9, F), np.full(gx.shape, 9, F), np.zeros(gx.shape, F)
        for u in (-1, 0, 1):
            for v in (-1, 0, 1):
                q = p[(j + v) % m, (i + u) % m]
                d = np.hypot(i + u + q[..., 0] - gx, j + v + q[..., 1] - gy)
                near = d < a
                b = np.where(near, a, np.minimum(b, d))
                c = np.where(near, idn[(j + v) % m, (i + u) % m], c)
                a = np.where(near, d, a)
        return a, b, c

    def window(self, x, y, r):
        """Pixels round a point, wrapped, and their place seen from it in cm"""
        s = int(math.ceil(r * self.k)) + 1
        cx, cy = int(round(x * self.k)), int(round(y * self.k))
        i, j = np.arange(cx - s, cx + s + 1), np.arange(cy - s, cy + s + 1)
        px, py = np.meshgrid((i / self.k - x).astype(F), (j / self.k - y).astype(F))
        return np.ix_(j % self.n, i % self.n), px, py

    def normal(self, h, strength=1.0):
        gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * (self.k * 0.5 * strength)
        gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * (self.k * 0.5 * strength)
        z = 1.0 / np.sqrt(gx * gx + gy * gy + 1)
        return np.stack([-gx * z * 0.5 + 0.5, -gy * z * 0.5 + 0.5, z * 0.5 + 0.5], -1)


def step(v, a, b):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mixc(c, d, k):
    return c + (np.asarray(d, F) - c) * k[..., None]


def soil():
    t = Tile(2048, 220.0, 52)
    r = t.r
    wx, wy = t.noise(14, 1.4) * 1.5, t.noise(14, 1.4) * 1.5
    big, mid, grain, patch = t.noise(75, 1.8, 6), t.noise(16, 1.3), t.noise(1.6, 0.5), t.noise(38, 1.6, 2)
    crumbly = step(patch, -0.35, 0.75)
    h = big * 0.75 + mid * 0.42
    for size, amp in ((8.5, 1.05), (3.6, 0.55), (1.6, 0.24)):                          # clods, crumbs, grit
        a, b, c = t.cells(size, wx, wy)
        dome = np.sqrt(np.clip((b - a) * 1.9, 0, 1)) * (0.35 + 0.65 * c)
        h += dome * amp * (0.30 + 0.70 * crumbly if size > 2 else 0.8)
    h += grain * 0.055
    # colour of the earth: dry and light on what stands out, dark and red below
    tone, red = t.noise(55, 1.5, 1), t.noise(26, 1.3)
    col = np.empty((t.n, t.n, 3), F)
    col[:] = (0.485, 0.312, 0.185)
    col = mixc(col, (0.405, 0.248, 0.145), step(tone + mid * 0.35, 0.0, 1.5) * 0.6)
    col = mixc(col, (0.560, 0.380, 0.230), step(-tone + mid * 0.45, 0.2, 1.8) * 0.5)
    col = mixc(col, (0.500, 0.268, 0.135), step(red, 0.5, 1.7) * 0.6)
    col *= (1 + 0.045 * grain + 0.05 * t.noise(5, 1.0))[..., None]
    grey = col @ np.array((0.35, 0.45, 0.2), F)                                       # wet clay: the lamps down there are orange, strong colours would burn
    col += (grey[..., None] * np.array((1.11, 0.96, 0.80), F) - col) * 0.80
    col *= 0.88
    ground = t.blur(h, 2.5)

    # roots: they wander, thin out, fork, and dive into the earth and out again
    def root(x, y, a, rad, length, fork):
        s, n = 0.55, int(length / 0.55)
        a0, bend, phase = a, 0.0, r.random() * 9
        dive = r.uniform(0.045, 0.09)
        shade = r.uniform(0.75, 1.2)
        for i in range(n):
            u = i / n
            rr = rad * (1 - 0.72 * u) * (1 + 0.10 * math.sin(i * 0.9 + phase) + 0.05 * r.normal())
            bend = bend * 0.88 + r.normal(0, 0.045) + (a0 - a) * 0.012                  # it wanders, but keeps its way
            a += bend
            x, y = (x + math.cos(a) * s) % t.cm, (y + math.sin(a) * s) % t.cm
            up = 0.55 + 1.05 * math.sin(i * dive + phase)                               # how far its middle stands out, in radii
            w, px, py = t.window(x, y, rr * 1.9)
            along, off = px * math.cos(a) + py * math.sin(a), -px * math.sin(a) + py * math.cos(a)
            d = np.hypot(np.maximum(np.abs(along) - s * 0.55, 0), off) / rr
            z = ground[w] + rr * (np.sqrt(np.clip(1 - d * d, 0, 1)) + up - 0.75) - np.where(d < 1, 0, 9)
            gap = np.exp(-((d - 1.18) / 0.22) ** 2) * step(np.float32(up), -0.3, 0.4) * rr * 0.55
            here = z > h[w]
            bark = (0.88 + 0.16 * np.sin(off / rr * 7 + 3 * math.sin(i * 0.07 + phase)) * step(np.abs(off / rr), 0.9, 0.2)) * shade
            c = np.stack([np.full(px.shape, v, F) for v in (0.500, 0.400, 0.290)], -1) * bark[..., None]
            c = c * (1 - 0.45 * np.clip(d, 0, 1)[..., None] ** 3)
            h[w] = np.where(here, z + 0.05 * rr * np.sin(off / rr * 7), h[w] - np.minimum(gap, 0.25) * 0.35)
            col[w] = np.where(here[..., None], c, col[w])
            if fork and 0.12 < u < 0.8 and r.random() < 0.028:
                todo.append((x, y, a + r.choice((-1, 1)) * r.uniform(0.5, 1.1), rr * r.uniform(0.45, 0.7), length * r.uniform(0.25, 0.5), fork - 1))
    todo = [(r.random() * t.cm, r.random() * t.cm, r.uniform(-0.8, 0.8) + (math.pi if r.random() < 0.5 else 0) + (0.9 if r.random() < 0.4 else 0), r.uniform(0.55, 1.15), r.uniform(70, 150), 2) for _ in range(8)]
    todo += [(r.random() * t.cm, r.random() * t.cm, r.uniform(0, 6.28), r.uniform(0.16, 0.30), r.uniform(18, 45), 1) for _ in range(46)]
    while todo:
        root(*todo.pop())

    # stones: rounded polygons with a few flat faces, sunk into the earth with a dark gap round them
    tones = np.array([(0.42, 0.40, 0.385), (0.52, 0.485, 0.44), (0.335, 0.32, 0.32), (0.575, 0.50, 0.405), (0.46, 0.355, 0.285), (0.62, 0.585, 0.53)], F)
    speck, vein = t.noise(0.9, 0.4), t.noise(6, 1.0)
    taken = []
    sizes = [r.uniform(3.3, 5.6) for _ in range(8)] + [r.uniform(1.5, 3.2) for _ in range(62)] + [r.uniform(0.6, 1.4) for _ in range(420)] + [r.uniform(0.28, 0.6) for _ in range(2200)]
    for q in sizes:
        for _ in range(30):
            x, y = r.random() * t.cm, r.random() * t.cm
            ix, iy = int(x * t.k) % t.n, int(y * t.k) % t.n
            if q < 1.4 and crumbly[iy, ix] < r.random() * 0.8:
                continue
            if q < 0.6 or all(math.hypot((x - u + t.cm / 2) % t.cm - t.cm / 2, (y - v + t.cm / 2) % t.cm - t.cm / 2) > (q + w) * 1.15 for u, v, w in taken):
                break
        if q >= 0.6:
            taken.append((x, y, q))
        w, px, py = t.window(x, y, q * 1.6)
        a, flat = r.random() * 6.28, r.uniform(0.62, 1.0)
        u, v = (px * math.cos(a) + py * math.sin(a)) / q, (-px * math.sin(a) + py * math.cos(a)) / (q * flat)
        d = np.zeros(px.shape, F)
        m = r.integers(5, 9)
        for i in range(m):
            b = (i + r.uniform(-0.3, 0.3)) / m * 6.283
            d += np.maximum(0, (u * math.cos(b) + v * math.sin(b)) / r.uniform(0.80, 1.0)) ** 7
        d = d ** (1 / 7)
        top = np.sqrt(np.clip(1 - d ** 2.6, 0, 1))
        for _ in range(3 if q > 1 else 0):                                              # flat faces
            b, k = r.random() * 6.28, r.uniform(0.35, 0.8)
            top = np.minimum(top, r.uniform(0.75, 1.0) - k * (u * math.cos(b) + v * math.sin(b)))
        level = float(ground[w].mean()) + (0.25 if q < 0.6 else 0.0)
        z = level + q * (top * r.uniform(0.55, 0.75) - r.uniform(0.12, 0.30)) + (vein[w] * 0.03 * q + speck[w] * 0.012)
        z = np.where(d < 1, z, -99)
        gap = np.exp(-((d - 1.05) / 0.13) ** 2) * min(0.30 * q, 0.45) * np.clip(0.55 + 0.45 * vein[w], 0.1, 1)
        here = z > h[w] - (0.1 if q > 0.6 else 0)
        c = tones[r.integers(len(tones))] * r.uniform(0.66, 0.98) * (1 + 0.07 * speck[w] + 0.09 * vein[w])[..., None]
        c = mixc(c, (0.355, 0.285, 0.220), np.clip(step(d, 0.50, 1.05) * 0.75 + step(vein[w], 0.4, 1.8) * 0.5, 0, 0.8))  # earth sticks to it
        h[w] = np.where(here, z, h[w] - gap * (d >= 0.98))
        col[w] = np.where(here[..., None], c, col[w])

    hollow = np.clip(1 + 0.65 * (h - t.blur(h, 0.9)), 0.45, 1.16) * np.clip(1 + 0.22 * (h - t.blur(h, 4.0)), 0.6, 1.12)
    col *= hollow[..., None]
    lo, hi = np.percentile(h, 0.7), np.percentile(h, 99.5)
    print("## heights %.2f %.2f cm" % (lo, hi))
    png(OUT + "T_CaveSoil_BC.png", np.dstack([col, (h - lo) / (hi - lo)]))
    png(OUT + "T_CaveSoil_N.png", t.normal(h, 0.62))


def cut():
    """Marks of a pick that comes down from above: a narrow start, a deep broad end with a lip, fine lines along it"""
    t = Tile(1024, 150.0, 7)
    r = t.r
    h, fine = t.noise(30, 1.8, 3) * 0.35, t.noise(4, 1.2) * 0.10
    marks = [(r.random() * t.cm, r.random() * t.cm) for _ in range(330)]
    for x, y in marks:
        length, wide, deep = r.uniform(11, 23), r.uniform(2.0, 3.9), r.uniform(0.8, 1.7)
        a = math.pi / 2 + (r.choice((-0.42, 0.10, 0.50), p=(0.40, 0.2, 0.40)) + r.normal(0, 0.16))   # down in the picture
        w, px, py = t.window(x, y, length * 0.75)
        s = (px * math.cos(a) + py * math.sin(a)) / length + 0.5                        # 0 where it starts, 1 at its end
        o = (-px * math.sin(a) + py * math.cos(a)) + 1.3 * np.sin(s * 2.2 + r.random() * 6)
        half = wide * (0.35 + 0.65 * np.clip(s * 1.6, 0, 1))
        q = np.abs(o) / half
        prof = np.clip(s * 1.25, 0, 1) ** 1.3 * step(s, 1.0, 0.93) * (s > 0)
        lines = 0.07 * np.sin(o * r.uniform(5, 8) + r.random() * 6) + 0.05 * np.sin(o * r.uniform(11, 15))
        level = float(h[w][px.shape[0] // 2, px.shape[1] // 2]) * 0.6
        floor = level - deep * prof * np.clip(1 - q ** 2.4, 0, 1) + lines * prof
        inside = (q < 1) & (s > 0) & (s < 1)
        h[w] = np.where(inside, np.minimum(h[w], floor), h[w])
        lip = np.exp(-((s - 1.03) / 0.035) ** 2) * (q < 1.1) + 0.45 * np.exp(-((q - 1.1) / 0.13) ** 2) * prof * (s < 1)
        h[w] = np.maximum(h[w], h[w] + lip * deep * 0.40)
        h[w] = np.minimum(h[w], 1.5)
    h = t.blur(h, 0.10) + fine
    n = t.normal(h, 0.85)
    lo, hi = np.percentile(h, 1), np.percentile(h, 99)
    n[..., 2] = np.clip((h - lo) / (hi - lo), 0, 1)
    print("## marks %.2f %.2f cm" % (lo, hi))
    png(OUT + "T_CaveSoil_Cut.png", n)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if "cut" in sys.argv or len(sys.argv) < 2:
        cut()
    if "soil" in sys.argv or len(sys.argv) < 2:
        soil()
