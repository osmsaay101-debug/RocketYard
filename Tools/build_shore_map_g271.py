"""G-271: the two textures that the sea and the sand share, from the pictures of Tools/UE5/capture_shore_g271.py.

  T_ShoreMap (1024, half floats), a square of the world: X -15500, Y -22500, 39936 cm wide, u along X, v along Y
     R  cm to the water line, + out at sea, - on land (12 m each way is exact, farther away it only grows)
     G  how high the ground is over the sea, cm (- is under water)
     B  1 at a flat beach, 0 below cliffs
     A  cm to the nearest thing that stands in the water, rocks too
  T_ShoreFoam (512, tiles): R the net that foam leaves behind, G small bubbles, B soft noise

  blender --background --factory-startup --python Tools/build_shore_map_g271.py -- <folder with shore_ground.exr and shore_rocks.exr>
"""
import os
import sys

import bpy
import numpy as np

SRC = sys.argv[sys.argv.index("--") + 1]
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "SourceArt", "Art", "MainIsland", "Shore")
os.makedirs(OUT, exist_ok=True)
SIZE, TOP, SEA, N = 39936.0, 20000.0, 65.0, 2048
CM = SIZE / N


def load(name):
    im = bpy.data.images.load(os.path.join(SRC, name))
    w, h = im.size
    a = np.empty(w * h * im.channels, np.float32)
    im.pixels.foreach_get(a)
    z = TOP - a.reshape(h, w, -1)[::-1, :, 0]            # rows from the top: X falls, columns: Y grows
    z = np.maximum(z, SEA - 1500.0)[::-1].T              # row: Y, column: X
    return z.reshape(N, 2, N, 2).mean((1, 3)) - SEA


def blur(a, r):
    k = np.exp(-0.5 * (np.arange(-3 * r, 3 * r + 1) / r) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        p = np.pad(a, [(3 * r, 3 * r) if i == ax else (0, 0) for i in (0, 1)], mode="edge")
        a = sum(w * np.take(p, np.arange(N) + i, ax) for i, w in enumerate(k))
    return a


def distance(z):
    """to the line z = 0, and which cell that point of the line lies in; jump flooding"""
    seed = np.full((N, N, 2), -1e6, np.float32)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    for dy, dx in ((0, 1), (1, 0)):
        a, b = z[: N - dy, : N - dx], z[dy:, dx:]
        cut = (a > 0) != (b > 0)
        t = np.where(cut, a / np.where(cut, a - b, 1.0), 0.0)
        y, x = np.nonzero(cut)
        seed[y, x] = np.stack([y + t[y, x] * dy, x + t[y, x] * dx], 1)
    best = np.hypot(seed[..., 0] - yy, seed[..., 1] - xx)
    for step in [1024 >> i for i in range(11)] + [2, 1]:
        for sy in (-step, 0, step):
            for sx in (-step, 0, step):
                if sy or sx:
                    q = np.full_like(seed, -1e6)
                    q[max(0, -sy): N - max(0, sy), max(0, -sx): N - max(0, sx)] = seed[max(0, sy): N - max(0, -sy), max(0, sx): N - max(0, -sx)]
                    d = np.hypot(q[..., 0] - yy, q[..., 1] - xx)
                    m = d < best
                    best[m] = d[m]
                    seed[m] = q[m]
    return np.where(z > 0, -best, best) * CM, np.clip(seed, 0, N - 1).astype(int)


def half(a):
    return a.reshape(N // 2, 2, N // 2, 2).mean((1, 3))


def save(name, a, fmt):
    n = a.shape[0]
    im = bpy.data.images.new(name, n, n, alpha=True, float_buffer=fmt == "OPEN_EXR")
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(a[::-1].astype(np.float32).ravel())
    sc = bpy.context.scene
    s = sc.render.image_settings
    s.file_format, s.color_mode = fmt, "RGBA"
    s.color_depth = "16" if fmt == "OPEN_EXR" else "8"
    sc.view_settings.view_transform = "Raw"
    if fmt == "OPEN_EXR":
        s.exr_codec = "ZIP"
    im.filepath_raw = os.path.join(OUT, name + (".exr" if fmt == "OPEN_EXR" else ".png"))
    im.file_format = fmt
    if fmt == "OPEN_EXR":
        im.save_render(im.filepath_raw)
    else:
        im.save()


def shore_map():
    ground, rocks = load("shore_ground.exr"), np.maximum(load("shore_ground.exr"), load("shore_rocks.exr"))
    calm = blur(ground.clip(-300, 300), 2)
    dist, at = distance(calm)
    near, _ = distance(rocks)
    gy, gx = np.gradient(blur(ground.clip(-300, 300), 6), CM)
    steep = np.hypot(gx, gy)[at[..., 0], at[..., 1]]
    flat = 1.0 - np.clip((steep - 0.42) / 0.2, 0, 1)
    save("T_ShoreMap", np.stack([half(a) for a in (blur(dist, 2), calm, blur(flat, 6), near)], -1), "OPEN_EXR")
    edge = np.abs(dist) < CM
    print("VV beach %.0f m, cliff %.0f m of shore; mean slope of the beach %.2f" % ((flat[edge] > 0.5).sum() * CM / 200, (flat[edge] <= 0.5).sum() * CM / 200,
                                                                     steep[edge & (flat > 0.5)].mean()))


def cells(n, count, rng, warp):
    """distance to the nearest and the second nearest of count points, on a tile"""
    g = (np.arange(n) + 0.5) / n
    x, y = np.meshgrid(g, g)
    x, y = x + warp[0], y + warp[1]
    d = []
    for px, py in rng.random((count, 2)):
        dx, dy = (x - px + 0.5) % 1 - 0.5, (y - py + 0.5) % 1 - 0.5
        d.append(np.hypot(dx, dy))
    d = np.sort(np.array(d), 0)[:2] * np.sqrt(count)
    return d[0], d[1]


def noise(n, cycles, rng):
    f = np.fft.fft2(rng.standard_normal((n, n)))
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n))
    a = np.real(np.fft.ifft2(f * np.exp(-0.5 * (k / cycles) ** 2) * (k > 0)))
    return a / a.std()


def foam():
    n, rng = 512, np.random.default_rng(271)
    warp = [noise(n, 5, rng) * 0.022 + noise(n, 14, rng) * 0.006 for _ in range(2)]
    step = lambda a, b, v: np.clip((v - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((v - a) / (b - a), 0, 1))
    a, b = cells(n, 46, rng, warp)
    wide = np.clip(0.13 + 0.05 * noise(n, 6, rng), 0.05, 0.2)                                   # threads thicker here, thinner there
    net = 1 - step(0.25, 1.0, (b - a) / wide)
    a, b = cells(n, 260, rng, [w * 0.5 for w in warp])
    small = 1 - step(0.2, 1.0, (b - a) / 0.26)
    soft = 0.5 + 0.17 * noise(n, 4, rng) + 0.07 * noise(n, 12, rng)
    save("T_ShoreFoam", np.stack([np.clip(net * 0.85 + net * small * 0.3, 0, 1), small, np.clip(soft, 0, 1), np.ones((n, n))], -1), "PNG")


shore_map()
foam()
