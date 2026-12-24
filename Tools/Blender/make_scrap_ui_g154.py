"""
G-154: the pictures of the mini-game UI, drawn by code: torn cardboard, masking tape, a dab of paint, a stamped metal key tag, tally marks,
and the guard's eye on a torn photo (G-155). Everything a prisoner could have made a sign from.

  blender -b --factory-startup --python Tools/Blender/make_scrap_ui_g154.py

Writes SourceArt/UI/Scrap/T_Scrap_*.png; Tools/UE5/import_scrap_ui_g154.py brings them into /Game/UI/Theme/Scrap.
"""
import os
import struct
import sys
import zlib

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "UI", "Scrap")
S = 3                                                                       # drawn this much larger, then averaged: smooth edges
rng = np.random.default_rng(154)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255.0


INK, CARD, CARD_IN, TAPE = rgb("#231912"), rgb("#C9A06B"), rgb("#EBD3A6"), rgb("#EADDB8")


def noise(h, w, cell_y, cell_x, octaves=1, gain=0.5):
    """Smooth noise 0..1, one bump about every cell pixels"""
    out, amp, total = np.zeros((h, w)), 1.0, 0.0
    for o in range(octaves):
        cy, cx = max(1.0, cell_y / 2 ** o), max(1.0, cell_x / 2 ** o)
        gy, gx = int(h / cy) + 3, int(w / cx) + 3
        g = rng.random((gy, gx))
        y, x = np.arange(h) / cy, np.arange(w) / cx
        iy, ix = y.astype(int), x.astype(int)
        fy, fx = y - iy, x - ix
        fy, fx = (fy * fy * (3 - 2 * fy))[:, None], (fx * fx * (3 - 2 * fx))[None, :]
        a, b = g[iy][:, ix], g[iy][:, ix + 1]
        c, d = g[iy + 1][:, ix], g[iy + 1][:, ix + 1]
        out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)
        total += amp
        amp *= gain
    return out / total


def line_noise(n, cell, octaves=3):
    return noise(1, n, 1, cell, octaves)[0]


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(img, r):
    r = max(1, int(r))
    k = np.exp(-0.5 * (np.arange(-2 * r, 2 * r + 1) / r) ** 2)
    k /= k.sum()
    pad = [(2 * r, 2 * r), (2 * r, 2 * r)]
    p = np.pad(img, pad, mode="edge")
    p = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 0, p)
    return np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 1, p)


def canvas(w, h):
    y, x = np.mgrid[0:h * S, 0:w * S] / S + 0.5 / S
    return x, y


def over(dst, col, a):
    """col (3,) or (h,w,3) with coverage a (h,w) over dst (h,w,4), straight alpha"""
    a = np.clip(a, 0, 1)[..., None]
    ca = dst[..., 3:4]
    na = a + ca * (1 - a)
    dst[..., :3] = np.where(na > 1e-6, (col * a + dst[..., :3] * ca * (1 - a)) / np.maximum(na, 1e-6), dst[..., :3])
    dst[..., 3:4] = na


def save(name, img, folder=OUT):
    h, w = img.shape[0] // S, img.shape[1] // S
    a = img[..., 3:4]
    small_a = a.reshape(h, S, w, S, 1).mean((1, 3))
    small = (img[..., :3] * a).reshape(h, S, w, S, 3).mean((1, 3)) / np.maximum(small_a, 1e-6)
    # the colour goes on under the clear part: no dark fringe when the picture is stretched
    known = small_a[..., 0] > 0.02
    fill = small[known].mean(0) if known.any() else np.zeros(3)
    small = np.where(known[..., None], small, fill)
    write_png(os.path.join(folder, name + ".png"), np.concatenate([small, small_a], 2))


def write_png(path, img):
    b = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
    raw = b"".join(b"\0" + row.tobytes() for row in b)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", b.shape[1], b.shape[0], 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def torn_rect(x, y, w, h, m, rough, cell):
    """Distance (pixels, inside positive) to a ragged rectangle that lies m from the picture's edge"""
    n = lambda length, phase: (line_noise(length * S, cell * S, 4) - 0.5) * 2 * rough
    top, bottom = n(w, 0), n(w, 1)
    left, right = n(h, 2), n(h, 3)
    d = np.minimum(y - m - top[None, :], h - m - y + bottom[None, :])
    return np.minimum(d, np.minimum(x - m - left[:, None], w - m - x + right[:, None]))


def cardboard(name, w, h, m, rough, cell, lip):
    x, y = canvas(w, h)
    img = np.zeros((h * S, w * S, 4))
    d = torn_rect(x, y, w, h, m, rough, cell)
    shadow = blur(np.roll((d > 0).astype(float), (3 * S, 1 * S), (0, 1)), 2.2 * S)
    over(img, np.zeros(3), shadow * 0.45)
    # the torn lip shows the pale inside; the brown face begins a ragged bit further in
    inner = d - lip * (0.35 + 1.1 * noise(h * S, w * S, 7 * S, 7 * S, 3))
    fibre = noise(h * S, w * S, 1.2 * S, 26 * S, 3)
    over(img, CARD_IN * (0.86 + 0.22 * fibre[..., None]), smooth(-0.4, 0.4, d))
    flute = 0.5 + 0.5 * np.cos(x * 2 * np.pi / 9.0)
    stain = noise(h * S, w * S, 60 * S, 90 * S, 3)
    speck = noise(h * S, w * S, 1.6 * S, 1.6 * S)
    tone = 0.90 + 0.10 * fibre + 0.030 * flute + 0.13 * (stain - 0.5) - 0.22 * smooth(0.90, 0.97, speck)
    face = CARD * tone[..., None]
    edge = smooth(0.0, 16.0, inner)
    face = face * (0.90 + 0.10 * edge[..., None])
    over(img, face, smooth(-0.35, 0.35, inner))
    save(name, img)


def tape(name, w, h):
    x, y = canvas(w, h)
    img = np.zeros((h * S, w * S, 4))
    saw = lambda: (np.abs(((y[:, :1] / 5.0 + rng.random()) % 1) - 0.5) * 7 + (noise(h * S, 1, 5 * S, 1, 2) - 0.5) * 5)
    d = np.minimum(np.minimum(x - 3 - saw(), w - 3 - x - saw()), np.minimum(y - 3, h - 4 - y))
    over(img, np.zeros(3), blur(np.roll((d > 0).astype(float), (2 * S, 0), (0, 1)), 1.4 * S) * 0.35)
    crepe = noise(h * S, w * S, 40 * S, 2.2 * S, 2)
    wave = noise(h * S, w * S, 30 * S, 40 * S, 2)
    over(img, TAPE * (0.86 + 0.13 * crepe + 0.10 * wave)[..., None], smooth(-0.3, 0.3, d) * 0.97)
    save(name, img)


def paint(name, w, h):
    """A dab of paint, white: the game gives it its colour"""
    x, y = canvas(w, h)
    img = np.zeros((h * S, w * S, 4))
    hair = noise(h * S, w * S, 1.1 * S, 90 * S, 3)
    ends = 5 + 20 * noise(h * S, 1, 2.2 * S, 1, 3)
    ends2 = 5 + 24 * noise(h * S, 1, 2.0 * S, 1, 3)
    d = np.minimum(np.minimum(x - ends, (w - x) - ends2), np.minimum(y - 3 - 2.5 * line_noise(w * S, 30 * S)[None, :], h - 3 - y - 2.5 * line_noise(w * S, 26 * S)[None, :]))
    dry = smooth(0.0, 30.0, np.minimum(x - ends, (w - x) - ends2))
    a = smooth(-0.4, 0.5, d) * (1 - (1 - dry) * smooth(0.45, 0.62, hair) * 0.9)
    over(img, np.ones(3) * (0.80 + 0.20 * hair)[..., None], a)
    save(name, img)


def key(name, w, h):
    """A stamped sheet metal tag, pale: the game paints it"""
    x, y = canvas(w, h)
    img = np.zeros((h * S, w * S, 4))

    def box(m, r):
        qx, qy = np.abs(x - w / 2) - (w / 2 - m - r), np.abs(y - (h / 2 - 1)) - (h / 2 - 1 - m - r)
        return r - np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) - np.minimum(np.maximum(qx, qy), 0)

    d = box(4, 9)
    over(img, np.zeros(3), blur(np.roll((d > 0).astype(float), 3 * S, 0), 1.6 * S) * 0.55)
    over(img, INK, smooth(-0.4, 0.4, d))
    face = d - 2.2
    bevel = smooth(0, 4.5, face)
    light = 0.90 + 0.16 * (1 - bevel) * np.where(y < h / 2, 1, -1.8)
    scratch = noise(h * S, w * S, 3 * S, 30 * S, 3)
    over(img, np.ones(3) * np.clip(light + 0.10 * (scratch - 0.5) + 0.10 * (0.5 - y / h), 0, 1)[..., None], smooth(-0.4, 0.4, face))
    wear = smooth(0.70, 0.76, noise(h * S, w * S, 5 * S, 6 * S, 3) + 0.22 * (1 - smooth(0, 4, face)))
    over(img, rgb("#6B4A35"), wear * smooth(-0.4, 0.4, face) * 0.85)
    save(name, img)


def stroke(img, col, pts, width, alpha=1.0, rough=0.35):
    """A scratched line through the points, thinner at its ends"""
    h, w = img.shape[:2]
    y, x = np.mgrid[0:h, 0:w] / S + 0.5 / S
    best = np.full((h, w), 1e9)
    for i in range(len(pts) - 1):
        a, b = np.array(pts[i]), np.array(pts[i + 1])
        ab = b - a
        t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / (ab @ ab), 0, 1)
        along = (i + t) / (len(pts) - 1)
        r = width * (0.55 + 0.45 * np.sin(np.pi * np.clip(along * 0.92 + 0.06, 0, 1)))
        best = np.minimum(best, np.hypot(x - a[0] - t * ab[0], y - a[1] - t * ab[1]) - r)
    best += (noise(h, w, 1.6 * S, 1.6 * S, 2) - 0.5) * 2 * rough
    over(img, col, smooth(0.45, -0.45, best) * alpha)


def tally(name, cell=48):
    """Five frames beside each other: one to five marks, white"""
    img = np.zeros((cell * S, 5 * cell * S, 4))
    for frame in range(5):
        x0 = frame * cell
        for i in range(min(frame + 1, 4)):
            r = np.random.default_rng(i + 7)
            x = x0 + 9 + i * 9.6
            j = r.uniform(-1.5, 1.5, 4)
            stroke(img, np.ones(3), [(x + j[0] + 1.5, 6 + j[1]), (x + j[2], cell / 2), (x + j[3] - 1, cell - 7 + j[1])], 2.1)
        if frame == 4:
            stroke(img, np.ones(3), [(x0 + 3.5, cell - 14), (x0 + cell / 2, cell / 2 + 1), (x0 + cell - 3.5, 12)], 2.3)
    save(name, img)


def groove(name, w, h):
    """The empty part of a meter: a box drawn with a pencil, a little darker inside"""
    x, y = canvas(w, h)
    img = np.zeros((h * S, w * S, 4))
    over(img, INK, 0.26 * smooth(0, 1, np.minimum(np.minimum(x - 4, w - 4 - x), np.minimum(y - 4, h - 4 - y))))
    j = lambda: rng.uniform(-0.8, 0.8)
    for a, b in (((2, 4), (w - 2, 4)), ((2, h - 4), (w - 2, h - 4)), ((4, 2), (4, h - 2)), ((w - 4, 2), (w - 4, h - 2))):
        mid = ((a[0] + b[0]) / 2 + j(), (a[1] + b[1]) / 2 + j())
        stroke(img, INK, [a, mid, b], 1.25, 0.92, 0.25)
    save(name, img)


# ---- G-155: the guard's eye: a torn photo with a hole; the eyeball, the iris and the lid move behind it

EYE_W, EYE_H, EYE_X, EYE_Y, EYE_A, EYE_B = 176, 112, 92.0, 66.0, 50.0, 25.0


def almond(x, y, grow=0.0):
    """Inside positive, about pixels"""
    u = (x - EYE_X) / (EYE_A + grow)
    up = (EYE_B + grow) * np.sqrt(np.clip(1 - np.abs(u) ** 2.1, 0, 1))
    low = (EYE_B * 0.78 + grow) * np.sqrt(np.clip(1 - np.abs(u) ** 2.4, 0, 1))
    beside = -np.hypot(np.maximum(np.abs(x - EYE_X) - EYE_A - grow, 0), y - EYE_Y)
    return np.where(np.abs(u) < 1, np.minimum(y - (EYE_Y - up), (EYE_Y + low) - y), beside)


def eye():
    w, h = EYE_W, EYE_H
    x, y = canvas(w, h)
    skin, navy = rgb("#C98F68"), rgb("#26365C")
    img = np.zeros((h * S, w * S, 4))
    d = torn_rect(x, y, w, h, 7, 3.0, 13)
    hole = almond(x, y)
    over(img, np.zeros(3), blur(np.roll((d > 0).astype(float), 3 * S, 0), 2 * S) * 0.5)
    over(img, rgb("#F1EBDD") * (0.9 + 0.1 * noise(h * S, w * S, 3 * S, 3 * S)[..., None]), smooth(-0.4, 0.4, d))
    photo = d - 3.2 * (0.5 + noise(h * S, w * S, 6 * S, 6 * S, 2))
    shade = 1.0 - 0.26 * smooth(20, 0, np.abs(y - 36)) - 0.30 * smooth(24, 0, np.hypot((x - 24) * 0.8, y - 62)) + 0.10 * smooth(90, 112, y)
    face = np.clip(skin * (shade + 0.05 * (noise(h * S, w * S, 2 * S, 2 * S) - 0.5))[..., None], 0, 1)
    face = np.where((np.abs(hole + 7.5) < 0.9)[..., None] & (y > EYE_Y)[..., None], face * 0.80, face)        # a bag under it
    over(img, face, smooth(-0.4, 0.4, photo))
    visor = 27 + 6.5 * np.cos((x - 92) / 58) - 6
    keep = smooth(-0.4, 0.4, photo)
    over(img, navy * (0.95 + 0.18 * (y / 30.0)[..., None]), smooth(0.5, -0.5, y - visor) * keep)
    over(img, INK, smooth(1.9, 0.9, np.abs(y - visor)) * keep)
    over(img, rgb("#E2B82E"), smooth(1.6, 0.8, np.abs(y - visor + 7)) * keep)                                  # the braid on the cap
    brow = [(45, 47), (62, 39.5), (92, 37), (122, 41), (140, 49)]
    over_img = np.zeros_like(img)
    stroke(over_img, rgb("#3A2519"), brow, 5.4, 1.0, 1.3)
    over(img, over_img[..., :3], over_img[..., 3] * keep)
    over(img, INK, smooth(3.6, 2.6, np.abs(hole + 1.4)) * keep)                                               # the drawn rim of the eye
    img[..., 3] *= 1 - smooth(-0.6, 0.6, hole - 0.4)
    # half-tone dots of the print
    dots = 0.5 + 0.5 * np.cos((x + y) * 2 * np.pi / 4.2) * np.cos((x - y) * 2 * np.pi / 4.2)
    img[..., :3] *= (1 - 0.09 * dots * keep)[..., None]
    save("T_Scrap_EyePhoto", img)

    ball = np.zeros_like(img)
    white = np.ones(3) * np.array([0.97, 0.95, 0.90]) * (1 - 0.30 * smooth(EYE_Y - 6, EYE_Y - 26, y))[..., None]
    over(ball, white, smooth(-0.5, 0.5, almond(x, y, 3)))
    save("T_Scrap_EyeBall", ball)
    veins = np.zeros_like(img)
    for i in range(9):
        a = rng.uniform(-0.5, 0.5) + (np.pi if i % 2 else 0)
        p = np.array([EYE_X + np.cos(a) * 47, EYE_Y + np.sin(a) * 20])
        pts = [tuple(p)]
        for _ in range(3):
            p = p + (np.array([EYE_X, EYE_Y]) - p) * 0.24 + rng.uniform(-3, 3, 2)
            pts.append(tuple(p))
        stroke(veins, rgb("#C83228"), pts, 1.0, 0.9, 0.2)
    veins[..., 3] *= smooth(-0.5, 0.5, almond(x, y, 2))
    save("T_Scrap_EyeVeins", veins)

    n = 48
    x, y = canvas(n, n)
    iris = np.zeros((n * S, n * S, 4))
    r, a = np.hypot(x - n / 2, y - n / 2), np.arctan2(y - n / 2, x - n / 2)
    over(iris, INK, smooth(0.5, -0.5, r - 19))
    ray = 0.75 + 0.35 * (np.sin(a * 23) * 0.5 + 0.5) * smooth(6, 16, r)
    over(iris, rgb("#3E9B95") * ray[..., None], smooth(0.5, -0.5, r - 16.6))
    over(iris, rgb("#0E0B0A"), smooth(0.5, -0.5, r - 7.6))
    over(iris, np.ones(3), smooth(0.5, -0.5, np.hypot(x - n / 2 + 6, y - n / 2 + 7) - 3.4))
    save("T_Scrap_Iris", iris)

    # the lid: as wide as the photo, its lower rim curved; it slides down behind the hole
    x, y = canvas(w, 56)
    lid = np.zeros((56 * S, w * S, 4))
    rim = 50 - 9.0 * np.clip(np.abs((x - EYE_X) / EYE_A), 0, 1.2) ** 2
    inside = smooth(56, 54, np.abs(x - EYE_X))
    over(lid, skin * (0.92 - 0.20 * smooth(rim - 26, rim, y))[..., None], smooth(0.5, -0.5, y - rim) * inside)
    over(lid, INK, smooth(2.4, 1.3, np.abs(y - rim + 1.2)) * inside)
    save("T_Scrap_EyeLid", lid)


def ear(name, cell=48):
    """Four frames: the ear alone, then one to three waves of sound beside it"""
    img = np.zeros((cell * S, 4 * cell * S, 4))
    for f in range(4):
        o = f * cell
        shell = [(o + 17, 31), (o + 20, 40), (o + 13.5, 43.5), (o + 9, 37), (o + 7, 24), (o + 8, 12), (o + 16, 5.5), (o + 24, 10), (o + 25, 19), (o + 19, 27), (o + 17, 32)]
        stroke(img, INK, shell, 4.6, 1.0, 0.2)
        stroke(img, rgb("#EADDB8"), shell, 2.5, 1.0, 0.2)
        stroke(img, rgb("#EADDB8"), [(o + 13, 17), (o + 17, 13), (o + 19.5, 18), (o + 15, 24)], 1.6, 1.0, 0.2)
        for i in range(f):
            r = 7 + 6 * i
            pts = [(o + 23 + r * np.cos(t), 21 + (r + 4) * np.sin(t)) for t in np.linspace(-0.75, 0.75, 7)]
            stroke(img, INK, pts, 2.7, 1.0, 0.2)
            stroke(img, rgb("#E2B82E") if i < 2 else rgb("#E0442F"), pts, 1.6, 1.0, 0.2)
    save(name, img)


cardboard("T_Scrap_Card", 512, 256, 8, 3.4, 15, 5.0)
cardboard("T_Scrap_Strip", 512, 72, 7, 2.6, 13, 3.6)
tape("T_Scrap_Tape", 256, 48)
paint("T_Scrap_Paint", 256, 40)
key("T_Scrap_Key", 96, 56)
tally("T_Scrap_Tally")
groove("T_Scrap_Groove", 256, 28)
eye()
ear("T_Scrap_Ear")
print("VV scrap pictures written")
