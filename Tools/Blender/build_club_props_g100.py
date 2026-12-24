"""
G-100: what is handed about on the club ship: a banknote and four soft drinks. Nothing has alcohol in it.

  blender -b --factory-startup -P Tools/Blender/build_club_props_g100.py -- [pictures by name | none]
  -> SourceArt/Art/Ships/G100/SM_Club_*.fbx, Textures/T_Club_Drinks_{BC,N,ORM}.png and T_Club_Bill_{BC,N,ORM}.png, pictures in Saved/G100/props

Real size, z up, the origin in the middle of the bottom (note: its middle). +x is the front, -x faces the one who holds it: labels are on both sides.
The mug's handle and the lemon slice are at +y (the game's -y): the left side of who holds it, away from the right hand's palm.
`_Liquid` meshes have their origin at the liquid's bottom and stand 1 cm over the glass's bottom; the glass is straight inside, so they can be scaled in z.
One atlas for the four drinks (painted here with numpy, no baking), a small one for the note. Slots: ClubBaked (atlas), ClubGlass (translucent), ClubBill.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector as V

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "SourceArt", "Art", "Ships", "G100")
TEX = os.path.join(OUT, "Textures")
SHOTS = os.path.join(ROOT, "Saved", "G100", "props")
PI, SS, PAD = math.pi, 2, 4                                             # SS: painted twice as fine; PAD: pixels round each field against bleeding
BAKED, GLASS, BILL = "ClubBaked", "ClubGlass", "ClubBill"


# ==================================================================== painting
def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(x, y, step, seed=0, wrap=0):
    """Soft value noise 0..1; wrap: period in x."""
    n = max(1, round(wrap / step)) if wrap else 4096
    x, y = x / (wrap / n if wrap else step), y / step
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    T = np.random.default_rng(seed).random(65536)
    h = lambda a, b: T[((a % n) * 7919 + (b % 4096) * 104729) % 65536]
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def cells(x, y, step, seed=0, wrap=0, jitter=0.75):
    """Distances to the nearest and the second nearest of scattered points, in steps, and a random number of the nearest one."""
    n = max(1, round(wrap / step)) if wrap else 4096
    x, y = x / (wrap / n if wrap else step), y / step
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    T = np.random.default_rng(seed).random((3, 65536))
    d1, d2, who = np.full(x.shape, 9.0), np.full(x.shape, 9.0), np.zeros(x.shape)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            k = (((i + a) % n) * 7919 + ((j + b) % 4096) * 104729) % 65536
            d = np.hypot(i + a + 0.5 + jitter * (T[0][k] - 0.5) - x, j + b + 0.5 + jitter * (T[1][k] - 0.5) - y)
            new = d < d1
            d2 = np.where(new, d1, np.minimum(d2, d))
            who = np.where(new, T[2][k], who)
            d1 = np.where(new, d, d1)
    return d1, d2, who


def hexa(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


class Region:
    """A field of an atlas, painted in centimetres: x to the right, y up; 0 at the left/bottom edge, or in the middle with centre."""

    def __init__(self, atlas, px, size, centre=False):
        self.a, self.px, self.size, self.centre = atlas, px, size, centre
        x, y, w, h = [q * SS for q in px]
        self.sl = (slice(y, y + h), slice(x, x + w))
        p = PAD * SS
        U, W = (np.arange(w) + 0.5 - p) / (w - 2 * p), 1 - (np.arange(h) + 0.5 - p) / (h - 2 * p)
        self.x, self.y = np.meshgrid((U - (0.5 if centre else 0)) * size[0], (W - (0.5 if centre else 0)) * size[1])
        self.c = np.ones((h, w, 3)) * 0.5
        self.h, self.rough, self.metal, self.ao = np.zeros((h, w)), np.full((h, w), 0.5), np.zeros((h, w)), np.ones((h, w))

    def uv(self, x, y):
        if self.centre:
            x, y = x + self.size[0] / 2, y + self.size[1] / 2
        X, Y, w, h = self.px
        return ((X + PAD + x / self.size[0] * (w - 2 * PAD)) / self.a.n, 1 - (Y + PAD + (1 - y / self.size[1]) * (h - 2 * PAD)) / self.a.n)

    def fill(self, colour, mask=1.0, rough=None, metal=None, h=None):
        m = np.broadcast_to(np.asarray(mask, float), self.h.shape)
        c = np.asarray(hexa(colour), float)
        self.c = self.c * (1 - m[..., None]) + c * m[..., None]
        for n, v in (("rough", rough), ("metal", metal), ("h", h)):
            if v is not None:
                setattr(self, n, getattr(self, n) * (1 - m) + v * m)

    def times(self, k):
        self.c = self.c * np.asarray(k)[..., None]

    def edge(self, d, soft=None):
        """1 where d < 0, one pixel soft."""
        return np.clip(0.5 - d / (soft or self.size[0] / self.x.shape[1] * 1.2), 0, 1)

    def text(self, body, height, cx, cy, bold=0.0, space=1.08):
        """Mask of letters, `height` of the capitals in cm, middle at (cx, cy)."""
        T, lo, hi = letters(body, bold, space)
        k = height / letters("H", bold, space)[2][1]
        m = np.zeros(self.h.shape, bool)
        ox, oy = cx - (lo[0] + hi[0]) / 2 * k, cy - height / 2
        X, Y = self.x[0], self.y[:, 0]
        for t in T:
            p = t * k + (ox, oy)
            i = np.where((X >= p[:, 0].min()) & (X <= p[:, 0].max()))[0]
            j = np.where((Y >= p[:, 1].min()) & (Y <= p[:, 1].max()))[0]
            if not len(i) or not len(j):
                continue
            s = (slice(j[0], j[-1] + 1), slice(i[0], i[-1] + 1))
            x, y = self.x[s], self.y[s]
            e = [(p[(q + 1) % 3][0] - p[q][0]) * (y - p[q][1]) - (p[(q + 1) % 3][1] - p[q][1]) * (x - p[q][0]) for q in range(3)]
            m[s] |= ((e[0] >= 0) & (e[1] >= 0) & (e[2] >= 0)) | ((e[0] <= 0) & (e[1] <= 0) & (e[2] <= 0))
        return m.astype(float)

    def done(self):
        a, s = self.a, self.sl
        a.bc[s], a.orm[s] = np.clip(self.c, 0, 1), np.clip(np.stack([self.ao, self.rough, self.metal], -1), 0, 1)
        gy, gx = np.gradient(self.h, self.size[0] / (self.x.shape[1] - 2 * PAD * SS))
        n = np.stack([-gx, -gy, np.ones_like(gx)], -1)                  # gy runs down the picture, and so does the game's green
        a.nm[s] = n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


_LETTERS = {}


def letters(body, bold, space):
    """Triangles of a word in Blender's own font, lower and upper corner."""
    key = (body, bold, space)
    if body[0] == "1":                                                  # the font's own is a bare stroke
        k = letters("H", bold, space)[2][1]
        q = [np.array(c) * k for c in (((0.20, 0), (0.44, 0), (0.44, 1)), ((0.20, 0), (0.44, 1), (0.20, 1)), ((0, 0), (0.64, 0), (0.64, 0.17)), ((0, 0), (0.64, 0.17), (0, 0.17)),
                                       ((0.20, 1), (0, 0.84), (0, 0.63)), ((0.20, 1), (0, 0.63), (0.20, 0.77)))]
        w = 0.64 * k
        if body[1:]:
            T, lo, hi = letters(body[1:], bold, space)
            q += [t + (w + 0.10 * k - lo[0], 0) for t in T]
            w += 0.10 * k + hi[0] - lo[0]
        return q, np.array((0, 0)), np.array((w, k))
    if key not in _LETTERS:
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.offset, cu.space_character, cu.resolution_u = body, bold, space, 6
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.calc_loop_triangles()
        P = np.array([v.co[:2] for v in me.vertices])
        _LETTERS[key] = ([P[list(t.vertices)] for t in me.loop_triangles], P.min(0), P.max(0))
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    return _LETTERS[key]


class Atlas:
    def __init__(self, name, n):
        self.name, self.n, self.r = name, n, {}
        q = n * SS
        self.bc, self.orm, self.nm = np.full((q, q, 3), 0.4), np.tile(np.array([1.0, 0.5, 0.0]), (q, q, 1)), np.tile(np.array([0.5, 0.5, 1.0]), (q, q, 1))

    def region(self, name, px, size, **kw):
        self.r[name] = Region(self, px, size, **kw)
        return self.r[name]

    def save(self, smaller={}):
        for r in self.r.values():
            r.done()
        for k, a in (("BC", self.bc), ("N", self.nm), ("ORM", self.orm)):
            f = SS * smaller.get(k, 1)
            m = self.n * SS // f
            a = a.reshape(m, f, m, f, 3).mean((1, 3))
            if k == "N":
                v = a * 2 - 1
                a = v / np.linalg.norm(v, axis=-1, keepdims=True) * 0.5 + 0.5
            im = bpy.data.images.new("%s_%s" % (self.name, k), m, m, alpha=False, float_buffer=False)
            im.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
            im.pixels.foreach_set(np.concatenate([a, np.ones((m, m, 1))], -1)[::-1].astype(np.float32).ravel())
            im.filepath_raw, im.file_format = os.path.join(TEX, "%s_%s.png" % (self.name, k)), "PNG"
            im.save()
            print("[PROP] picture %s_%s %d" % (self.name, k, m))


# ==================================================================== meshes
class Mesh:
    """Centimetres here, metres in the file."""

    def __init__(self, name):
        self.name, self.v, self.f, self.uv, self.s = name, [], [], [], []

    def face(self, idx, uvs, slot):
        keep = [i for i in range(len(idx)) if idx[i] != idx[i - 1]]
        if len(keep) > 2:
            self.f.append([idx[i] for i in keep])
            self.uv.append([uvs[i] for i in keep])
            self.s.append(slot)

    def turned(self, prof, seg, reg, slot=BAKED, mod=None, planar=False, start=-PI / 2):
        """Turned body, prof = [(r, z)...] from the bottom's middle outwards and up. mod(j, a) -> (r, z) moves single points.
        planar: the picture lies on it like a cloth, the last point of prof is its middle."""
        ang = [start + 2 * PI * i / seg for i in range(seg + 1)]
        at = [[mod(j, ang[i % seg]) if mod and p[0] > 1e-6 else p for i in range(seg + 1)] for j, p in enumerate(prof)]
        way = [[0.0] * (seg + 1)]
        for a, b in zip(at, at[1:]):
            way.append([w + math.hypot(q[0] - p[0], q[1] - p[1]) for w, p, q in zip(way[-1], a, b)])
        rows = []
        for j, (r, z) in enumerate(prof):
            b = len(self.v)
            if r < 1e-6:
                self.v.append((0, 0, z))
                rows.append([b] * (seg + 1))
            else:
                self.v += [(at[j][i][0] * math.cos(ang[i]), at[j][i][0] * math.sin(ang[i]), at[j][i][1]) for i in range(seg)]
                rows.append([b + i % seg for i in range(seg + 1)])

        def uv(j, i, mid):
            if reg is None:
                return (i / seg, j / (len(prof) - 1))
            if planar:
                d = way[-1][i] - way[j][i]
                return reg.uv(d * math.cos(ang[i]), d * math.sin(ang[i]))
            return reg.uv(reg.size[0] * (mid if prof[j][0] < 1e-6 else i) / seg, way[j][i])
        for j in range(len(prof) - 1):
            for i in range(seg):
                q = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                self.face([rows[a][b] for a, b in q], [uv(a, b, i + 0.5) for a, b in q], slot)

    def grid(self, P, uv, slot=BAKED, closed=False, flip=False):
        """P[j][i] points, uv(j, i)."""
        b, n = len(self.v), len(P[0])
        for row in P:
            self.v += [tuple(p) for p in row]
        for j in range(len(P) - 1):
            for i in range(n if closed else n - 1):
                q = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                if flip:
                    q.reverse()
                self.face([b + a * n + c % n for a, c in q], [uv(a, c) for a, c in q], slot)

    def tube(self, pts, reg, seg, shape, slot=BAKED, caps=True, side=None):
        """Tube along pts; shape(j, i) -> (across, up). The picture runs along it."""
        pts = [V(p) for p in pts]
        d = [(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(len(pts))]
        s, way, P = V(side) if side else d[0].orthogonal(), [0.0], []
        for a, b in zip(pts, pts[1:]):
            way.append(way[-1] + (b - a).length)
        for j, p in enumerate(pts):
            s = (s - d[j] * s.dot(d[j])).normalized()
            t = d[j].cross(s)
            P.append([p + s * x + t * y for x, y in (shape(j, i) for i in range(seg))])
        W, H = reg.size
        self.grid(P, lambda j, i: reg.uv(way[j] / way[-1] * W, H * i / seg), slot, closed=True)
        for j in (0, len(pts) - 1) if caps else ():
            k = len(self.v)
            self.v += [tuple(q) for q in P[j]]
            u = reg.uv(W * (0.985 if j else 0.015), H / 2)
            order = list(range(seg)) if j else list(range(seg))[::-1]
            self.face([k + i for i in order], [(u[0] + 0.002 * math.cos(2 * PI * i / seg), u[1] + 0.002 * math.sin(2 * PI * i / seg)) for i in order], slot)

    def object(self, sharp=48):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([tuple(c / 100 for c in p) for p in self.v], [], self.f)
        names = [n for n in (BAKED, BILL, GLASS) if n in self.s]
        for n in names:
            me.materials.append(material(n))
        lay, k = me.uv_layers.new(name="UVMap"), 0
        for p, uv, s in zip(me.polygons, self.uv, self.s):
            p.material_index, p.use_smooth = names.index(s), True
            for q in uv:
                lay.data[k].uv = q
                k += 1
        me.set_sharp_from_angle(angle=math.radians(sharp))
        bad = me.validate(verbose=False)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        box = [[round(f(p[i] for p in self.v), 1) for i in range(3)] for f in (min, max)]
        print("[PROP] %s %d tris, slots %s, box %s %s cm%s" % (self.name, sum(len(f) - 2 for f in self.f), names, *box, " REPAIRED" if bad else ""))
        return ob


# ==================================================================== the pictures
def paint_drinks():
    A = Atlas("T_Club_Drinks", 1024)
    # ---- soda: green glass, paper label all round with its word on two sides
    W = 2 * PI * 3.0
    r = A.region("soda", (0, 0, 512, 512), (W, 20.2))
    x, y = r.x, r.y
    r.fill("#0F6A35", rough=0.08)
    r.fill("#2FA35A", smooth(12.4, 13.0, y))                            # over the soda the glass is empty: lighter
    r.fill("#083F20", smooth(1.2, 0.0, y) * 0.7)
    r.times(1 + 0.16 * (noise(x, y, 2.6, 3, W) - 0.5) + 0.10 * np.cos(4 * PI * x / W))
    d, _, who = cells(x, y, 0.62, 5, W)                                 # bubbles in it
    m = np.clip((0.10 + 0.12 * who - d) * 14, 0, 1) * (who > 0.45) * (y < 12.6) * (y > 8.0)
    r.fill("#8FE0A8", m * 0.75)
    r.h += 0.012 * m
    r.fill("#D9FFE6", np.exp(-((y - 12.72) / 0.09) ** 2) * 0.55)        # surface of the soda
    lab = r.edge(np.abs(y - 5.1) - 2.75)
    r.fill("#F4EFDC", lab, rough=0.62, h=0.02)
    r.times(1 - lab * 0.05 * noise(x, y, 0.25, 8, W))
    for q in (2.62, 7.58):
        r.fill("#15803F", r.edge(np.abs(y - q) - 0.17))
        r.fill("#E8B73A", r.edge(np.abs(y - (q + (0.33 if q < 5 else -0.33))) - 0.05))
    wave = 3.75 + 0.22 * np.sin(x / W * 2 * PI * 8)
    r.fill("#8FD3E8", r.edge(y - wave) * r.edge(3.02 - y))
    r.fill("#4FB3D6", r.edge(y - (wave - 0.30 + 0.06 * np.sin(x / W * 2 * PI * 8 + 2))) * r.edge(3.02 - y))
    for cx in (W * 0.25, W * 0.75):
        r.fill("#0C5A2C", r.text("SODA", 1.42, cx, 5.45, 0.04))
        for bx, by, br in ((-3.1, 4.6, 0.20), (-2.85, 5.5, 0.30), (-3.2, 6.35, 0.16), (2.95, 4.8, 0.30), (3.2, 5.7, 0.18), (2.9, 6.5, 0.23)):
            r.fill("#4FB3D6", r.edge(np.abs(np.hypot(x - cx - bx, y - by) - br) - 0.035))
            r.fill("#4FB3D6", r.edge(np.hypot(x - cx - bx + br * 0.35, y - by - br * 0.35) - br * 0.18))
    r.ao = 1 - 0.35 * np.exp(-((y - 2.3) / 0.12) ** 2) - 0.35 * np.exp(-((y - 7.9) / 0.12) ** 2)
    r.fill("#06210F", smooth(18.0, 18.3, y), rough=0.3)                 # into the mouth
    # ---- hammered copper
    W = 2 * PI * 3.7
    r = A.region("mug", (512, 0, 512, 256), (W, 10.4))
    x, y = r.x, r.y
    d1, d2, who = cells(x, y, 0.92, 11, W, 0.55)
    dent = np.minimum(d1, 0.62) ** 2
    body = smooth(1.0, 1.3, y) * smooth(9.4, 9.1, y)
    r.fill("#D98A5E", metal=0.85)
    r.times((0.95 + 0.10 * who) * (1.05 - 0.35 * dent * body) * (0.92 + 0.16 * noise(x, y, 1.6, 4, W)))
    seam = np.clip(1 - (d2 - d1) * 8, 0, 1) * body
    r.fill("#A85A35", seam * 0.40)
    r.fill("#FFD0A8", np.clip(1 - d1 * 2.2, 0, 1) * body * 0.45)
    r.fill("#6E3520", np.clip(smooth(1.1, 0.2, y) * 0.55 + 0.6 * np.exp(-((y - 9.3) / 0.12) ** 2), 0, 1))
    r.h += dent * 0.16 * body
    r.rough = 0.27 + 0.16 * noise(x, y, 0.8, 9, W) + 0.15 * seam
    r = A.region("handle", (0, 512, 256, 64), (12.0, 2.8))
    r.fill("#D98A5E", rough=0.30, metal=0.85)
    d1, d2, who = cells(r.x, r.y, 0.65, 21, 0, 0.5)
    r.times((0.9 + 0.2 * who) * (1.04 - 0.4 * np.minimum(d1, 0.6) ** 2))
    r.h += 0.10 * np.minimum(d1, 0.6) ** 2
    # ---- foam of the ayran: a skin of bubbles
    r = A.region("foam", (512, 256, 256, 256), (16.0, 16.0), centre=True)
    x, y = r.x, r.y
    r.fill("#F7F3E8", rough=0.55)
    for step, seed, amt in ((0.95, 31, 1.0), (0.48, 32, 0.6), (0.27, 33, 0.35)):
        d1, d2, who = cells(x, y, step, seed)
        r.h += np.clip(1 - (d1 / 0.60) ** 2, 0, 1) * (who > 0.25) * amt * step * 0.20
        r.fill("#B9AD94", np.clip(1 - (d2 - d1) * 6, 0, 1) * 0.55 * amt)
        r.fill("#FFFFFF", np.clip(1 - np.hypot(d1, 0.1) * 3.6, 0, 1) * 0.6)
    r.times(1 - 0.10 * noise(x, y, 1.8, 35))
    # ---- turnip juice: dark purple; a pink ring of froth where it touches the glass
    W = 2 * PI * 2.88
    r = A.region("salgam", (768, 256, 128, 256), (W, 14.8))             # the outline of the liquid: 2.9 cm of bottom, 11.8 cm of side
    x, y = r.x, r.y - 2.9
    r.fill("#6E0E4C", rough=0.12)
    r.fill("#A01C6C", smooth(7.0, 12.0, y) * 0.8)
    r.fill("#40072D", smooth(4.0, 0.0, y) * 0.8)
    r.times(1 + 0.25 * (noise(x, y, 1.6, 41, W) - 0.5))
    r.fill("#C25A8E", smooth(11.2, 11.5, y) * (0.55 + 0.45 * (noise(x, y, 0.4, 42, W) > 0.4)))
    r = A.region("salgam_top", (896, 256, 128, 128), (6.4, 6.4), centre=True)
    x, y = r.x, r.y
    r.fill("#841459", rough=0.10)
    r.times(1 + 0.25 * (noise(x, y, 0.9, 43) - 0.5))
    d1, _, who = cells(x, y, 0.36, 44)
    m = np.clip((0.34 * who + 0.1 - d1) * 8, 0, 1) * np.clip(smooth(2.1, 2.85, np.hypot(x, y)) + (noise(x, y, 0.9, 45) > 0.72) * 0.8, 0, 1)
    r.fill("#D77BA8", m * 0.85, rough=0.3)
    r.h += m * 0.03
    # ---- lemonade
    W = 2 * PI * 2.98
    r = A.region("lemon", (768, 512, 128, 256), (W, 13.7))
    x, y = r.x, r.y - 3.0
    r.fill("#F6D347", rough=0.15)
    r.fill("#FFF0A0", smooth(6.0, 10.6, y) * 0.75)
    r.fill("#E9B52A", smooth(3.0, 0.0, y) * 0.7)
    r.times(1 + 0.10 * (noise(x, y, 1.4, 51, W) - 0.5))
    d1, _, who = cells(x, y, 0.55, 52, W)                               # flesh of the lemons
    r.fill("#FFF8CF", np.clip((0.16 - d1) * 9, 0, 1) * (who > 0.5) * 0.8)
    r = A.region("lemon_top", (896, 384, 128, 128), (6.6, 6.6), centre=True)
    x, y = r.x, r.y
    r.fill("#F9DD62", rough=0.12)
    r.times(1 + 0.12 * (noise(x, y, 0.8, 53) - 0.5))
    for cx, cy, a, s in ((-0.95, 0.75, 0.4, 0.92), (1.15, -0.55, 1.0, 0.85), (-0.55, -1.55, 0.1, 0.72)):      # ice
        u, v = (x - cx) * math.cos(a) + (y - cy) * math.sin(a), -(x - cx) * math.sin(a) + (y - cy) * math.cos(a)
        d = np.hypot(np.maximum(np.abs(u) - s + 0.25, 0), np.maximum(np.abs(v) - s + 0.25, 0)) - 0.25
        r.fill("#E3F3EE", r.edge(d, 0.10) * 0.85, rough=0.06)
        r.fill("#FFFFFF", r.edge(np.abs(d + 0.09) - 0.05) * 0.8)
        r.h += 0.10 * smooth(0.02, -0.2, d)
    # ---- carrot, straw, lemon slice, mint
    r = A.region("carrot", (0, 576, 256, 64), (17.5, 4.2))
    x, y = r.x, r.y
    r.fill("#EE7A1E", rough=0.42)
    r.times(1 + 0.25 * (noise(x * 0.18, y, 0.16, 61) - 0.5))
    r.fill("#F8A047", (np.abs(np.mod(y, 1.05) - 0.52) < 0.10) * 0.5 * noise(x, y, 1.5, 62))
    r.fill("#9C2F4A", smooth(13.0, 10.5, x) * 0.55)                     # the juice has dyed it below
    r.fill("#F9B25C", (x > 17.0) * 0.8)
    r.h += 0.02 * noise(x * 0.2, y, 0.2, 63)
    r = A.region("straw", (0, 640, 256, 64), (20.0, 1.9))
    r.fill("#F7F4EC", rough=0.35)
    r.fill("#D8263C", r.edge(np.abs(np.mod(r.x + r.y / 1.9 * 2.0, 2.0) - 1.0) - 0.48))
    r = A.region("slice", (256, 512, 256, 256), (5.6, 5.6), centre=True)
    x, y = r.x, r.y
    R, T, n = np.hypot(x, y), np.arctan2(y, x), 9
    r.fill("#F2C21C", rough=0.45)                                       # rind
    r.fill("#FFF6CC", r.edge(R - 2.42, 0.08), rough=0.5)
    k = np.abs(np.mod(T / (2 * PI) * n, 1.0) - 0.5) * 2 * PI / n        # angle from the middle of a segment
    d = np.maximum(R - 2.16, np.maximum(0.26 - R, R * np.sin(k - PI / n) + 0.065))
    seg = r.edge(d, 0.07)
    r.fill("#F9D33C", seg, rough=0.22)
    r.fill("#FFEE9A", seg * (noise(T * n * 1.4, R, 0.28, 71) > 0.62) * 0.7)                                   # juice bags
    r.fill("#E9B21C", seg * smooth(1.5, 2.1, R) * 0.35)
    r.h += 0.05 * smooth(0.0, -0.25, d) + 0.03 * noise(T * n * 1.4, R, 0.28, 72) * seg
    r = A.region("rind", (0, 704, 256, 32), (17.6, 0.6))
    r.fill("#F3C41E", rough=0.42)
    m = np.clip(1 - cells(r.x, r.y, 0.16, 73)[0] * 2.4, 0, 1)
    r.times(1 - 0.16 * m)
    r.h -= 0.012 * m
    r = A.region("mint", (512, 512, 128, 256), (2.2, 3.8))
    x, y = r.x - 1.1, r.y
    r.fill("#3E9A3C", rough=0.5)
    vein = np.minimum(np.abs(x), np.abs(np.mod(y - np.abs(x) * 0.9, 0.55) - 0.27) * 0.75 + 0.015)
    r.fill("#86CF62", np.clip(1 - vein / 0.05, 0, 1) * 0.8)
    r.times(1 + 0.22 * (noise(x, y, 0.5, 81) - 0.5) - 0.18 * smooth(1.2, 0.0, y))
    r.h += 0.05 * smooth(0.0, 0.22, vein)
    A.save()
    return A.r


def paint_bill():
    """A ten: numbers, ornament lines and a rocket where others have a head. No words on it."""
    A = Atlas("T_Club_Bill", 512)
    ink, pale, warm, blue, red = "#1F5A4A", "#DDF0C8", "#E9702A", "#23476E", "#C8364A"
    for name, px in (("front", (0, 0, 512, 256)), ("back", (0, 256, 512, 256))):
        front = name == "front"
        r = A.region(name, px, (15.0, 7.0), centre=True)
        x, y = r.x, r.y
        r.fill(pale, rough=0.78)
        r.times(1 - 0.07 * noise(x, y, 1.7, 5) - 0.05 * noise(x, y, 0.2, 6))
        r.fill("#BFE0A4", (np.mod(np.arctan2(y, x / 1.25) / (2 * PI) * 36, 1) < 0.5) * smooth(7.5, 2.4, np.hypot(x / 1.25, y)) * 0.75)       # rays
        for q in range(5):
            r.fill("#8FC58C", r.edge(np.abs(y - (q - 2) * 1.05 - 0.35 * np.sin(x * 1.3 + q * 1.1)) - 0.028) * 0.8)
        box = lambda a, b, c: np.hypot(np.maximum(np.abs(x) - a + c, 0), np.maximum(np.abs(y) - b + c, 0)) - c
        r.fill(ink, r.edge(np.abs(box(7.1, 3.1, 0.5)) - 0.09))
        r.fill(ink, r.edge(np.abs(box(6.8, 2.8, 0.4)) - 0.03))
        d = np.hypot(x / 1.18, y) - 2.15                                # medal
        r.fill("#F6F8E4", r.edge(d))
        if front:
            r.fill(blue, r.edge(d + 0.10))
            for sx, sy, s in ((-1.5, 0.9, 0.24), (1.45, 1.15, 0.28), (-1.65, -0.5, 0.20), (1.75, -0.25, 0.22), (-0.95, 1.55, 0.18), (1.0, -1.35, 0.18), (-1.05, -1.35, 0.24)):
                r.fill("#FFE9A0", np.clip((s ** 0.6 - np.abs(x - sx) ** 0.6 - np.abs(y - sy) ** 0.6) * 12, 0, 1))
            u, v = x * math.cos(0.42) - y * math.sin(0.42), x * math.sin(0.42) + y * math.cos(0.42)           # rocket, leaning
            w = np.where(v > -0.9, 0.52 * np.sqrt(np.clip(1 - ((v + 0.25) / 1.75) ** 2, 0, 1)), 0)
            for col, a, b in (("#F2B530", 0.40, 1.0), (warm, 0.20, 0.65)):
                r.fill(col, r.edge(np.abs(u) - a * np.clip(1 + (v + 0.85) / b, 0, 1)) * (v < -0.80) * (v > -0.85 - b))
            r.fill(red, r.edge(np.maximum(np.abs(u) - 0.95 + np.clip(v + 0.95, 0, 9) * 0.9, np.maximum(-0.95 - v, v + 0.15))))
            r.fill("#F4F1E6", r.edge(np.abs(u) - w) * (w > 0))
            r.fill(red, r.edge(np.abs(u) - w) * (v > 0.75) * (w > 0))
            r.fill(blue, r.edge(np.hypot(u, v - 0.22) - 0.25))
            r.fill("#8FD3E8", r.edge(np.hypot(u, v - 0.22) - 0.17))
        else:
            r.fill(warm, r.edge(np.abs(np.hypot(x / 1.18, y) - 1.75) - 0.05))
            r.fill(ink, r.text("10", 1.85, 0, 0, 0.06))
        r.fill(ink, r.edge(np.abs(d) - 0.07))
        r.fill(warm, r.edge(np.abs(d - 0.20) - 0.04))
        for sx, sy in ((-1, 1), (1, -1)) if front else ((-1, 1), (1, -1), (-1, -1), (1, 1)):
            r.fill(ink, r.edge(np.hypot((x - sx * 5.72) / 1.28, y - sy * 1.95) - 0.70))
            r.fill(pale, r.edge(np.abs(np.hypot((x - sx * 5.72) / 1.28, y - sy * 1.95) - 0.61) - 0.018))
            r.fill(pale, r.text("10", 0.82, sx * 5.72, sy * 1.95, 0.05))
        for sx, sy in ((1, 1), (-1, -1)) if front else ():              # a rosette where there is no number
            ro, th = np.hypot(x - sx * 5.72, y - sy * 1.95), np.arctan2(y - sy * 1.95, x - sx * 5.72)
            for col, a, b, n, ph in ((ink, 0.53, 0.20, 8, 0), (ink, 0.53, 0.20, 8, PI), (warm, 0.27, 0.10, 8, PI / 2)):
                r.fill(col, r.edge(np.abs(ro - a - b * np.cos(n * th + ph)) / np.sqrt(1 + (b * n * np.sin(n * th + ph) / np.maximum(ro, 0.1)) ** 2) - 0.032))
            r.fill(warm, r.edge(ro - 0.09))
        side = (np.abs(x) > 3.05) * (np.abs(x) < 6.45)                  # a braid between two lines on both sides of the medal
        for col, q in ((ink, 0), (warm, 2 * PI / 3), (ink, 4 * PI / 3)):
            r.fill(col, side * r.edge(np.abs(y - 0.30 * np.sin(np.abs(x) * 3.7 + q)) / np.sqrt(1 + (1.11 * np.cos(np.abs(x) * 3.7 + q)) ** 2) - 0.030))
        r.fill(ink, side * (r.edge(np.abs(np.abs(y) - 0.52) - 0.035) + r.edge(np.abs(np.abs(y) - 0.64) - 0.014)))
        crease = np.abs(x - 0.4 + 0.15 * np.sin(y * 2))                 # long folded in a pocket
        r.times(1 - 0.16 * np.exp(-(crease / 0.05) ** 2) - 0.10 * np.exp(-((y + 0.2 + 0.1 * np.sin(x)) / 0.05) ** 2))
        r.times(1 - 0.22 * smooth(-0.35, 0.0, np.maximum(np.abs(x) - 7.5, np.abs(y) - 3.5)))
        ridge = lambda s, q: np.abs(noise(x * math.cos(q) + y * math.sin(q), y * math.cos(q) - x * math.sin(q), s, int(q * 100)) - 0.5)
        r.h += 0.10 * ridge(1.6, 0.6) + 0.05 * ridge(0.8, 1.9) - 0.03 * np.exp(-(crease / 0.08) ** 2)
    A.save({"N": 2, "ORM": 8})
    return A.r


# ==================================================================== the things
def rod(r, n):
    return lambda j, i: (r * math.cos(2 * PI * i / n), r * math.sin(2 * PI * i / n))


def soda(T):
    m = Mesh("SM_Club_Drink_Soda")
    m.turned([(2.55, 0.0), (2.88, 0.30), (3.0, 0.95), (3.0, 4.6), (3.0, 8.3), (2.90, 9.4), (2.52, 10.8), (1.98, 12.2), (1.52, 13.4), (1.30, 14.5), (1.25, 15.7), (1.50, 15.85), (1.52, 16.30), (1.34, 16.45),
              (1.34, 17.15), (1.22, 17.35), (0.98, 17.30), (0.94, 16.6), (0, 16.3)], 24, T["soda"])
    m.turned([(0, 0.35), (2.0, 0.15), (2.55, 0.0)], 12, T["soda"])
    return [m]


def ayran(T):
    m = Mesh("SM_Club_Drink_Ayran")
    m.turned([(0, 0.25), (2.55, 0.12), (2.80, 0.0)], 13, T["mug"])
    m.turned([(2.80, 0.0), (3.10, 0.12), (3.42, 0.80), (3.62, 2.2), (3.70, 4.4), (3.70, 6.6), (3.62, 8.6), (3.66, 9.1), (3.84, 9.25), (3.86, 9.45), (3.70, 9.55)], 26, T["mug"])
    R = random.Random(4)
    hills = [(R.uniform(0, 2 * PI), R.uniform(0.10, 0.28), R.choice((2, 3, 4))) for _ in range(5)]
    foam = [(3.72, 9.50), (3.62, 9.74), (3.20, 10.02), (2.55, 10.22), (1.75, 10.34), (0.9, 10.39), (0, 10.36)]          # low, and level with the rim all round

    def lump(j, a):                                                     # uneven, but not at the rim
        r, z = foam[j]
        wob = sum(h * math.sin(n * a + p + j * 0.9) for p, h, n in hills) * 0.35 if j > 1 else 0.0
        return r * (1 + 0.03 * wob), z + wob * (1.0 if j < 5 else 0.5)
    m.turned(foam, 26, T["foam"], mod=lump, planar=True)
    m.tube([(0, 3.45, 8.35), (0, 4.35, 8.62), (0, 5.25, 8.35), (0, 5.72, 7.45), (0, 5.72, 6.1), (0, 5.45, 4.7), (0, 4.75, 3.55), (0, 3.45, 2.85)], T["handle"], 8,
           lambda j, i: (0.62 * math.cos(PI * i / 4), 0.24 * math.sin(PI * i / 4)), caps=False, side=(1, 0, 0))
    return [m]


def glass(g, ro, ri, h, flute=0.0, seg=24):
    """Straight tumbler with a thick bottom. flute: how deep the grooves of its lower part are."""
    prof = [(0, 0.10), (ro * 0.80, 0.0), (ro * 0.95, 0.12), (ro, 0.65), (ro, h * 0.62), (ro, h - 0.22), (ro - 0.09, h), (ri + 0.04, h), (ri, h - 0.22), (ri, 0.97), (0, 0.92)]
    g.turned(prof, seg, None, GLASS, lambda j, a: (prof[j][0] - (flute * (round((a + PI / 2) / (2 * PI) * seg) % 2) if j in (3, 4) else 0), prof[j][1]))


def liquid(q, r, h, side, top, seg=24):
    q.turned([(0, 0.0), (r * 0.94, 0.0), (r, 0.14), (r, h)], seg, side)
    q.turned([(r, h), (r - 0.22, h - 0.10), (0, h - 0.13)], seg, top, planar=True)


def salgam(T):
    g = Mesh("SM_Club_Drink_Salgam")
    rr = random.Random(7)
    cut = [[rr.uniform(-0.05, 0.05) for _ in range(8)] for _ in range(4)]
    form = ((1, -0.72), (1, 0.72), (0.72, 1), (-0.72, 1), (-1, 0.72), (-1, -0.72), (-0.72, -1), (0.72, -1))   # square with broken edges, thinner below
    g.tube([(-1.55, 0.75, 1.25), (-0.30, 0.42, 6.0), (1.55, -0.10, 13.0), (2.93, -0.50, 18.2)], T["carrot"], 8,
           lambda j, i: (form[i][0] * (0.44, 0.50, 0.56, 0.52)[j] + cut[j][i], form[i][1] * (0.44, 0.50, 0.56, 0.52)[j]), side=(0, 1, 0))
    glass(g, 3.20, 2.95, 14.5)
    q = Mesh("SM_Club_Drink_Salgam_Liquid")
    liquid(q, 2.88, 11.8, T["salgam"], T["salgam_top"])
    return [g, q]


def limonata(T):
    g = Mesh("SM_Club_Drink_Limonata")
    g.tube([(1.7, -0.2, 1.3), (0.2, -0.7, 7.0), (-1.55, -1.25, 13.4), (-2.05, -1.4, 15.2), (-2.45, -1.5, 16.0), (-3.2, -1.65, 16.7), (-5.0, -2.0, 17.9)], T["straw"], 8, rod(0.29, 8), side=(0, 1, 0))
    # slice on the rim, standing on the rim's radius
    a, n = math.radians(62), 18
    e, s_ = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0))
    c, R, th = e * 3.35 + V((0, 0, 14.0)), 2.55, 0.24
    ring = [(R * math.cos(2 * PI * i / n), R * math.sin(2 * PI * i / n)) for i in range(n)]
    at = lambda x, y, s, k: c + e * x * k + V((0, 0, y * k)) + s_ * s * th
    for s in (1, -1):
        b = len(g.v)
        g.v += [tuple(at(x, y, s, 0.97)) for x, y in ring] + [tuple(c + s_ * s * th * 1.05)]
        for i in range(n):
            j = (i + 1) % n
            f = [(b + i, T["slice"].uv(ring[i][0] * 1.05, ring[i][1] * 1.05)), (b + j, T["slice"].uv(ring[j][0] * 1.05, ring[j][1] * 1.05)), (b + n, T["slice"].uv(0, 0))][::-s]
            g.face([q[0] for q in f], [q[1] for q in f], BAKED)
    g.grid([[at(x, y, s, k) for x, y in ring] for s, k in ((-1, 0.97), (0, 1.0), (1, 0.97))], lambda j, i: T["rind"].uv(17.6 * i / n, 0.3 * j), closed=True, flip=True)
    # mint
    tip = V((1.7, 0.4, 15.0))
    g.tube([(0.1, 0.2, 1.3), (1.15, 0.32, 10.0), tip], T["mint"], 4, rod(0.10, 4), caps=False)
    for d, up, L, z in (((-0.9, 0.45), 0.75, 2.9, 0.0), ((0.95, -0.45), 0.85, 2.8, 0.1), ((-0.35, -1.0), 1.0, 2.6, 0.15), ((-0.1, 0.4), 2.6, 2.4, 0.2)):
        d = (V((*d, 0)).normalized() + V((0, 0, up))).normalized()
        w = d.cross(V((0, 0, 1))).normalized()
        n_, rows, ts = w.cross(d), [], (0.0, 0.22, 0.52, 0.80, 1.0)
        for t in ts:
            wide = 0.95 * math.sin(PI * min(1, 0.06 + 0.94 * t)) ** 0.75 * (1 - 0.25 * t)
            mid = tip + V((0, 0, z - 0.25)) + d * L * t - V((0, 0, 0.9 * t * t))
            rows.append([mid + w * wide * s + n_ * 0.28 * wide * abs(s) for s in (-1, 0, 1)])
        uv = lambda j, i: T["mint"].uv(1.1 + (i - 1) * 1.0, 0.1 + ts[j] * 3.6)
        g.grid(rows, uv)
        g.grid([[p - n_ * 0.02 for p in row] for row in rows], uv, flip=True)
    glass(g, 3.50, 3.05, 13.0, 0.16)
    q = Mesh("SM_Club_Drink_Limonata_Liquid")
    liquid(q, 2.98, 10.6, T["lemon"], T["lemon_top"])
    return [g, q]


def bill(T):
    """Two sheets of 14 quads: seen from both sides without a two-sided material."""
    m, R, nx, ny, P = Mesh("SM_Club_Bill"), random.Random(12), 7, 2, []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x, y = -7.5 + 15.0 * i / nx, -3.5 + 7.0 * j / ny
            z = 1.15 * math.cos(x / 7.5 * 1.35) + 0.42 * math.sin(x * 0.62 + 0.8) * (y / 3.5) + R.uniform(-0.22, 0.22) + (0.55 if (i, j) == (nx, ny) else 0) - (0.35 if (i, j) == (0, 0) else 0)
            row.append(V((x * 0.985 + R.uniform(-0.08, 0.08), y + R.uniform(-0.10, 0.10), z - 0.25)))
        P.append(row)
    for name, s, down in (("front", 1, 0.0), ("back", -1, 0.04)):
        b = len(m.v)
        m.v += [tuple(p - V((0, 0, down))) for row in P for p in row]
        for j in range(ny):
            for i in range(nx):                                         # the same diagonals above and below, else the sheets would cut each other
                for tri in (((j, i), (j, i + 1), (j + 1, i + 1)), ((j, i), (j + 1, i + 1), (j + 1, i))):
                    tri = tri[::s]
                    m.face([b + a * (nx + 1) + c for a, c in tri], [T[name].uv(s * (-7.5 + 15.0 * c / nx), -3.5 + 7.0 * a / ny) for a, c in tri], BILL)
    return [m]


# ==================================================================== looks for the pictures
def material(n):
    if n in bpy.data.materials:
        return bpy.data.materials[n]
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    t = m.node_tree
    b = next(x for x in t.nodes if x.type == "BSDF_PRINCIPLED")
    new, link = t.nodes.new, t.links.new
    if n == GLASS:                                                      # like M_Club_Glass in the game: thin in the middle, denser at the edge
        f, r = new("ShaderNodeFresnel"), new("ShaderNodeMapRange")
        f.inputs["IOR"].default_value = 1.35
        for k, v in (("From Min", 0.02), ("From Max", 0.6), ("To Min", 0.05), ("To Max", 0.55)):
            r.inputs[k].default_value = v
        link(f.outputs[0], r.inputs["Value"])
        link(r.outputs[0], b.inputs["Alpha"])
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.10, 0.15, 0.16, 1), 0.05
        return m
    pic = {k: new("ShaderNodeTexImage") for k in ("BC", "N", "ORM")}
    for k, q in pic.items():
        q.image = bpy.data.images["%s_%s" % ("T_Club_Bill" if n == BILL else "T_Club_Drinks", k)]
    link(pic["BC"].outputs[0], b.inputs["Base Color"])
    s, g, c, nm, inv = new("ShaderNodeSeparateColor"), new("ShaderNodeSeparateColor"), new("ShaderNodeCombineColor"), new("ShaderNodeNormalMap"), new("ShaderNodeMath")
    link(pic["ORM"].outputs[0], s.inputs[0])
    link(s.outputs[1], b.inputs["Roughness"])
    link(s.outputs[2], b.inputs["Metallic"])
    inv.operation = "SUBTRACT"                                          # the file has the game's green (down)
    inv.inputs[0].default_value = 1.0
    link(pic["N"].outputs[0], g.inputs[0])
    link(g.outputs[1], inv.inputs[1])
    link(g.outputs[0], c.inputs[0])
    link(inv.outputs[0], c.inputs[1])
    link(g.outputs[2], c.inputs[2])
    link(c.outputs[0], nm.inputs["Color"])
    link(nm.outputs[0], b.inputs["Normal"])
    return m


def pictures(obs, only):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 48, True
    sc.render.resolution_x, sc.render.resolution_y = 960, 600
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    next(x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND").inputs[0].default_value = (0.16, 0.15, 0.20, 1)

    def add(name, data, loc=(0, 0, 0)):
        o = bpy.data.objects.new(name, data)
        o.location = loc
        sc.collection.objects.link(o)
        return o
    for loc, e, col, size in (((0.6, -0.5, 0.9), 14, (1, 0.93, 0.85), 0.5), ((-0.7, 0.5, 0.6), 7, (0.75, 0.8, 1.0), 0.5), ((0.1, 0.8, 0.3), 4, (1, 0.6, 0.85), 0.3)):
        L = bpy.data.lights.new("l", "AREA")
        L.energy, L.color, L.size = e, col, size
        add("l", L, loc).rotation_euler = (V((0, 0, 0.08)) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    me = bpy.data.meshes.new("floor")
    me.from_pydata([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [], [(0, 1, 2, 3)])
    fl = bpy.data.materials.new("floor")
    fl.use_nodes = True
    next(x for x in fl.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.05, 0.035, 0.06, 1)
    me.materials.append(fl)
    add("floor", me)
    cam = add("c", bpy.data.cameras.new("c"))
    cam.data.clip_start = 0.01
    sc.camera = cam
    os.makedirs(SHOTS, exist_ok=True)

    def shot(name, show, eye, aim, lens):
        if only and name not in only:
            return
        for o in obs.values():
            o.hide_render = True
        for n, loc, turn, k in show:
            o = obs["SM_Club_" + n]
            o.hide_render, o.location, o.scale, o.rotation_euler = False, loc, (1, 1, k), turn
        cam.location, cam.data.lens = eye, lens
        cam.rotation_euler = (V(aim) - V(eye)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(SHOTS, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("[PROP] shot " + sc.render.filepath)

    def drink(k, loc, level=1.0):
        s = [("Drink_" + k, loc, (0, 0, 0), 1)]
        if "SM_Club_Drink_%s_Liquid" % k in obs:
            s.append(("Drink_%s_Liquid" % k, (loc[0], loc[1], loc[2] + 0.01), (0, 0, 0), level))
        return s
    kinds = ("Soda", "Salgam", "Ayran", "Limonata")
    shot("row", [q for i, k in enumerate(kinds) for q in drink(k, (0, -0.18 + 0.12 * i, 0))], (0.60, 0.0, 0.26), (0, 0, 0.085), 45)
    for k in kinds:                                                     # as the guest at the bar sees it, and as the one who holds it, half empty
        shot(k.lower(), drink(k, (0, 0, 0)), (0.36, -0.10, 0.22), (0, 0, 0.085), 42)
        shot(k.lower() + "_held", drink(k, (0, 0, 0), 0.5), (-0.33, 0.12, 0.27), (0, 0, 0.085), 42)
    shot("bill", [("Bill", (0, 0, 0.02), (0, 0, PI / 2 + 0.35), 1)], (0.30, 0.0, 0.22), (0, 0, 0.0), 50)
    shot("bill_back", [("Bill", (0, 0, 0.05), (PI, 0, PI / 2 + 0.2), 1)], (0.30, 0.0, 0.22), (0, 0, 0.03), 50)


if __name__ == "__main__":
    args = [q for a in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) for q in a.split(",")]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(TEX, exist_ok=True)
    T, B = paint_drinks(), paint_bill()
    obs = {}
    for m in soda(T) + salgam(T) + ayran(T) + limonata(T) + bill(B):
        ob = obs[m.name] = m.object()
        for o in bpy.context.scene.objects:
            o.select_set(o == ob)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, m.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, use_triangles=True)
    if "none" not in args:
        pictures(obs, args)
