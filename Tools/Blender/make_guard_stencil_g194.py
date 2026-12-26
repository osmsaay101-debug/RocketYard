"""
G-194: what the guards see and hear of the player (UWBP_GuardEye), as paint sprayed through a stencil like the marks on a prison crate:
an eye, a broken ring about it, an ear with one to three waves, and the four words.

  blender -b --factory-startup --python Tools/Blender/make_guard_stencil_g194.py

Writes SourceArt/UI/Scrap/T_Scrap_Guard*.png; Tools/UE5/import_scrap_ui_g154.py only=Guard brings them in. All white: the game gives them
their colour. Numbers are in the size they are drawn at in the game; the pictures are written twice as large.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_scrap_ui_g154 as G                                              # its brushes

OUT_SCALE, FINE = 2, 3
G.S = OUT_SCALE * FINE
S = G.S
FONT = os.path.join(HERE, "..", "..", "Content", "UI", "Theme", "ConceptC", "Fonts", "RussoOne-Regular.ttf")
EYE_N, EYE_COLS, EYE_W, EYE_H = 13, 5, 104, 60                              # shut .. half open (frame 6) .. wide open
RING_W, RING_H, EAR_W, EAR_H = 128, 92, 76, 64
WORDS, WORD_W, WORD_H = ("SAKLISIN", "DUYUYOR", "YAKINDA", "GÖRÜYOR"), 148, 34


def save(name, img):
    G.S = FINE
    G.save(name, img)
    G.S = S


def spray(d, seed):
    """Paint where d (pixels, inside positive) is above 0: ragged a little, worn, a mist about it, and a dark shade so it reads on anything"""
    G.rng = np.random.default_rng(seed)
    h, w = d.shape
    d = d + (G.noise(h, w, 1.3 * S, 1.3 * S, 2) - 0.5) * 0.9
    m = G.smooth(-0.35, 0.35, d)
    img = np.zeros((h, w, 4))
    G.over(img, G.INK * 0.6, np.clip(G.blur(G.smooth(-2.6, -1.2, d), 1.1 * S), 0, 1) * 0.62)
    grit = G.noise(h, w, 0.8 * S, 0.8 * S)
    mist = np.clip(G.blur(m, 1.6 * S) * 1.1, 0, 1) * (grit > 0.62)
    G.over(img, np.ones(3), mist * 0.35 * (1 - m))
    patch, fine = G.noise(h, w, 9 * S, 9 * S, 2), G.noise(h, w, 1.1 * S, 1.5 * S, 2)
    worn = G.smooth(0.63, 0.73, fine * 0.62 + patch * 0.42) * 0.80
    tone = 0.88 + 0.12 * G.noise(h, w, 5 * S, 5 * S, 3)
    G.over(img, np.ones(3) * tone[..., None], m * (1 - worn))
    return img


def eye_frame(o):
    x, y = G.canvas(EYE_W, EYE_H)
    x, y = x - EYE_W / 2, y - 31.0
    u = np.clip(x / 44.0, -1, 1)
    bow = np.clip(1 - np.abs(u) ** 2.2, 0, 1)
    slope = 1.0 / np.sqrt(1 + (np.abs(u) * 1.1) ** 2)                       # the band stays as thick at its ends
    up, low = (9.5 - 33.5 * o) * bow, (10.0 + 8.0 * o) * bow
    ends = 44.0 - np.abs(x)
    band = lambda at, thick: np.minimum(thick / 2 - np.abs(y - at) * slope, ends)
    d = np.maximum(band(up, 6.4), band(low, 4.6 + 1.8 * (1 - o)))
    long_ = 9.5 * np.clip(1 - 2.6 * o, 0, 1)                                # lashes, while it sleeps
    if long_ > 0.5:
        for k in (-0.72, -0.37, 0.0, 0.37, 0.72):
            ax, ay = k * 44, (10.0 + 8.0 * o) * (1 - abs(k) ** 2.2) + 1
            vx, vy = k * 0.62, 1.0
            n = np.hypot(vx, vy)
            t = np.clip(((x - ax) * vx + (y - ay) * vy) / n, 0, long_ + 2)
            d = np.maximum(d, 2.2 - np.hypot(x - ax - t * vx / n, y - ay - t * vy / n))
    # the iris: a ring and a pupil, cut off by the lids with the stencil's gap
    ix, iy = x, y - (1.5 - 4.5 * o)
    r, a = np.hypot(ix, iy), np.arctan2(iy, ix)
    iris = np.maximum(3.2 - np.abs(r - 13.2), 6.0 - r)
    iris = np.minimum(iris, np.minimum(y - up - 5.6, low - y - 4.8))
    iris = np.minimum(iris, np.where(r > 8, np.abs(np.sin(a - 0.8)) * r - 1.3, 99))
    d = np.maximum(d, iris) if o > 0.12 else d
    for at, lean in ((-27.0, 0.25), (27.0, -0.25)):                         # the stencil's bridges
        d = np.where(r > 17.5, np.minimum(d, np.abs(x - at - lean * y) - 1.35), d)
    return d


def ring():
    """An oval that keeps close to the eye, so the word can stand right under it"""
    x, y = G.canvas(RING_W, RING_H)
    x, y, rx, ry = x - RING_W / 2, y - RING_H / 2, 57.5, 39.0
    k = np.hypot(x / rx, y / ry)
    off = (k - 1) * k / np.maximum(np.hypot(x / rx ** 2, y / ry ** 2), 1e-6)     # about the distance to it
    t = np.linspace(0, 2 * np.pi, 2001)
    run = np.concatenate([[0], np.cumsum(np.hypot(np.diff(rx * np.cos(t)), np.diff(ry * np.sin(t))))])
    along = np.interp(np.mod(np.arctan2(y / ry, x / rx), 2 * np.pi), t, run)
    dash = run[-1] / 14
    gap = np.abs((along / dash) % 1 - 0.5) * dash                           # from the middle of a dash
    return np.minimum(2.5 - np.abs(off), dash * 0.36 - gap)


def ear(waves):
    x, y = G.canvas(EAR_W, EAR_H)

    def line(pts, width):
        best = np.full(x.shape, -99.0)
        for a, b in zip(pts[:-1], pts[1:]):
            a, b = np.array(a, float), np.array(b, float)
            ab = b - a
            t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / (ab @ ab), 0, 1)
            best = np.maximum(best, width - np.hypot(x - a[0] - t * ab[0], y - a[1] - t * ab[1]))
        return best

    def curve(pts):                                                         # Catmull-Rom through the points
        p = [np.array(q, float) for q in [pts[0]] + list(pts) + [pts[-1]]]
        out = []
        for i in range(1, len(p) - 2):
            for t in np.linspace(0, 1, 7)[:-1]:
                out.append(tuple(0.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t ** 2
                                        + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3)))
        return out + [pts[-1]]

    d = line(curve([(12, 27), (12, 16), (21, 8), (32, 12), (35, 23), (30, 33), (26, 41), (24, 50), (17, 54), (11, 49)]), 3.2)
    d = np.maximum(d, line(curve([(19, 27), (20, 19), (26, 18), (27, 25), (22, 32), (19, 37)]), 2.4))
    d = np.minimum(d, np.abs(y - 0.35 * x - 25.0) - 1.3)                    # a bridge
    r, a = np.hypot(x - 32, y - 28), np.arctan2(y - 28, x - 32)
    for i in range(waves):
        arc = np.minimum(2.5 - np.abs(r - (15 + 9.5 * i)), (0.80 - np.abs(a)) * r)
        d = np.maximum(d, arc)
    return d


def word(text):
    """The word in Russo One, each letter with the stencil's bridge through it"""
    d = np.full((WORD_H * S, WORD_W * S), 0.0)
    font = bpy.data.fonts.load(FONT)
    letters, at = [], 0.0
    for ch in text:
        cu = bpy.data.curves.new("t", "FONT")
        cu.font, cu.body, cu.resolution_u = font, ch, 8
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        me.calc_loop_triangles()
        v = np.array([p.co[:2] for p in me.vertices])
        tri = np.array([t.vertices for t in me.loop_triangles])
        left, right = v[:, 0].min(), v[:, 0].max()
        letters.append((v - (left, 0), tri, at, right - left, ch))
        at += right - left + 0.10
        bpy.data.objects.remove(ob)
    size = min(24.0, (WORD_W - 10) / (at - 0.10))
    start, base = (WORD_W - (at - 0.10) * size) / 2, 28.0
    inside = np.zeros(d.shape, bool)
    for v, tri, x0, wide, ch in letters:
        px = np.stack([start + (v[:, 0] + x0) * size, base - v[:, 1] * size], 1) * S
        mine = np.zeros(d.shape, bool)
        for a, b, c in px[tri]:
            lo, hi = np.floor(np.minimum(np.minimum(a, b), c)).astype(int), np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1
            lo = np.maximum(lo, 0)
            gy, gx = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]] + 0.5
            e = lambda p, q: (q[0] - p[0]) * (gy - p[1]) - (q[1] - p[1]) * (gx - p[0])
            e1, e2, e3 = e(a, b), e(b, c), e(c, a)
            hit = ((e1 >= 0) & (e2 >= 0) & (e3 >= 0)) | ((e1 <= 0) & (e2 <= 0) & (e3 <= 0))
            mine[lo[1]:hi[1], lo[0]:hi[0]] |= hit[:d.shape[0] - lo[1], :d.shape[1] - lo[0]]
        if ch in "ADOÖRGUÜ":
            cut = (start + (x0 + wide * (0.62 if ch == "R" else 0.5)) * size) * S
            mine[:, int(cut - 0.8 * S):int(cut + 0.8 * S)] = False
        inside |= mine
    near, far = G.blur(inside.astype(float), 0.5 * S), G.blur(inside.astype(float), 1.6 * S)
    return np.where(inside, (near - 0.5) * 3.2, np.minimum((near - 0.5) * 3.2, far * 8 - 3.4))    # about pixels, as the shapes above


def sheet(cells, cols):
    h, w = cells[0].shape[:2]
    rows = (len(cells) + cols - 1) // cols
    out = np.zeros((rows * h, cols * w, 4))
    for i, c in enumerate(cells):
        out[(i // cols) * h:(i // cols + 1) * h, (i % cols) * w:(i % cols + 1) * w] = c
    return out


save("T_Scrap_GuardEye", sheet([spray(eye_frame(i / (EYE_N - 1)), 194) for i in range(EYE_N)], EYE_COLS))    # one seed: the wear stands still
save("T_Scrap_GuardRing", spray(ring(), 21))
save("T_Scrap_GuardEar", sheet([spray(ear(i + 1), 31) for i in range(3)], 3))
save("T_Scrap_GuardWords", sheet([spray(word(t), 41 + i) for i, t in enumerate(WORDS)], 1))
print("VV guard stencils written")
