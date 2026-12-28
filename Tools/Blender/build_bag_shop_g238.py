"""
G-238 / G-240: the belt bag in four levels for the upgrade bench, and four new things of the black market: a home-made smoke bomb, a twin-bell alarm clock,
a pair of felt soles and a prison pass with a wax seal. And the icon of the bag.

  blender --background --factory-startup --python Tools/Blender/build_bag_shop_g238.py -- [names] [bake] [icon] [sheet]
  names: Bag_L1 Bag_L2 Bag_L3 Bag_L4 SmokeBomb AlarmClock FeltSoles PassPaper; without bake: only pictures with the procedural materials
  icon: SourceArt/UI/Theme/IronBrass/T_Icon_Bag.png, from the baked Bag_L3; sheet: one picture of all (Saved/BagShopG238/_Sheet.png)
SourceArt/Art/Tools/Bag: SM_Tool_Bag_L<n>.fbx, Textures/T_Tool_Bag_L<n>_{BC,N,ORM}.png; SourceArt/Art/Props/Shop: SM_Shop_<Name>.fbx, Textures/T_Shop_<Name>_...

Built with the front to -y (the paint looks at positions) and turned at the export: the front is +X in Unreal, the width runs along Y, Z up,
the origin in the middle of the underside. Small things are built about half a metre big and shrink at the export (last number of THINGS).
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_trade_goods_g98 as g98                                                                # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from build_dorm_gym_g27 import exact, hard                                                         # noqa: E402
from build_trade_goods_g98 import FRONT, NEAR, _curve, dashes, inside, line, twist                 # noqa: E402
from build_workzones_g35_kit import COATS, layer                                                   # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
T, Rot = Matrix.Translation, Matrix.Rotation
BAGS = os.path.join(kit.ROOT, "SourceArt", "Art", "Tools", "Bag")
SHOP = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Shop")
LOOK = os.path.join(kit.ROOT, "Saved", "BagShopG238")
UP = Vector((0, 0, 1))


# ---- materials ------------------------------------------------------------------------------------------------------
def canvas(light, stain, low=0.05):
    """Woven, creased, stained and dirty below"""
    def fn(m):
        x = lambda N: N.xyz(N.pos)
        layer(m, light, lambda N: N.ramp(N.mul(N.m("SINE", N.mul(N.m("ADD", x(N)[0], x(N)[1]), 850.0)), N.m("SINE", N.mul(x(N)[2], 850.0))), 0.0, 0.7, 0.55), depth=0.0012, keep=0.6)
        layer(m, stain, lambda N: N.ramp(N.noise(N.vec(N.pos, (1.0, 1.0, 0.35)), 21.0, 3.0, 0.5, 0.8), 0.52, 0.68, 0.40), depth=-0.0045, keep=0.7)       # creases that run down
        layer(m, light, lambda N: N.ramp(N.noise(N.pos, 6.0, 5.0, 0.6), 0.54, 0.70, 0.55), keep=0.5)                                                   # bleached by the sun
        layer(m, stain, lambda N: N.ramp(N.noise(N.pos, 7.5, 6.0, 0.62), 0.60, 0.70, 0.45), keep=0.5)
        layer(m, stain, lambda N: N.mul(line(N, N.noise(N.pos, 7.5, 6.0, 0.62), 0.60, 0.010), 0.45), keep=0.4)
        layer(m, stain, lambda N: N.ramp(N.m("ADD", x(N)[2], N.mul(N.noise(N.pos, 13.0, 6.0), 0.06)), low + 0.055, low, 0.60), keep=0.4)
    return fn


def seamed(w, h, base, thread="#DCCB98", insets=(0.010,), dark="#2B2418", top=True):
    """A sewn piece w x h, pc = (across from its middle, up from its middle)"""
    def fn(m):
        if base:
            base(m)
        x = lambda N: N.xyz(N.pc)
        ex, ez = lambda N: N.m("SUBTRACT", w / 2, N.m("ABSOLUTE", x(N)[0])), lambda N: N.m("SUBTRACT", h / 2, N.m("ABSOLUTE", x(N)[1]) if top else N.mul(x(N)[1], -1.0))
        rim = lambda N: N.m("MINIMUM", ex(N), ez(N))
        along = lambda N: N.m("ADD", x(N)[0], x(N)[1])
        for d in insets:
            layer(m, dark, lambda N, d=d: line(N, rim(N), d, 0.0030), depth=-0.004, keep=0.4)
            layer(m, thread, lambda N, d=d: N.mul(line(N, rim(N), d, 0.0019), dashes(N, along(N), 0.0135, 0.64)), depth=0.003)
    return fn


def belt(half, thread="#D8BE86", hole=0.0050, dark="#2A170C"):
    """Two rows of stitches along a strap, pc = (along, across)"""
    def fn(m):
        rim = lambda N: N.m("ABSOLUTE", N.xyz(N.pc)[1])
        layer(m, dark, lambda N: line(N, rim(N), half - hole, 0.0024), depth=-0.003, keep=0.5)
        layer(m, thread, lambda N: N.mul(line(N, rim(N), half - hole, 0.0016), dashes(N, N.xyz(N.pc)[0], 0.0120, 0.64)), depth=0.003)
    return fn


def webbing(stripe):
    """Woven strap: ribs across, one faded stripe along"""
    def fn(m):
        x = lambda N: N.xyz(N.pc)
        layer(m, "#4A412A", lambda N: N.ramp(N.m("SINE", N.mul(N.m("ADD", x(N)[0], N.m("ABSOLUTE", x(N)[1])), 2 * PI / 0.0085)), 0.0, 0.9, 0.55), depth=-0.003, keep=0.5)
        layer(m, stripe, lambda N: N.mul(line(N, x(N)[1], 0.0, 0.0050), N.ramp(N.noise(N.pos, 18.0, 5.0), 0.74, 0.44, 0.85)), keep=0.35)
    return fn


def patch(cross, check=None):
    """A patch sewn on by a clumsy hand, pc = (x, y) of a square -1..1"""
    def fn(m):
        x = lambda N: N.xyz(N.pc)
        if check:
            for i in (0, 1):
                layer(m, check, lambda N, i=i: N.mul(N.m("LESS_THAN", N.m("FRACT", N.mul(x(N)[i], 1.9)), 0.5), 0.55), keep=0.2)
        rim = lambda N: N.m("MAXIMUM", N.m("ABSOLUTE", x(N)[0]), N.m("ABSOLUTE", x(N)[1]))
        layer(m, cross, lambda N: N.mul(inside(N, rim(N), 0.74, 0.98), N.m("LESS_THAN", N.m("FRACT", N.mul(N.m("ADD", x(N)[0], x(N)[1]), 2.7)), 0.36)), depth=0.004)
    return fn


CLOTH = dict(kind="plain", wear=0.35, rough=0.94, bump=0.30, grime=0.65, **NEAR)
style("b1_canvas", a="#A3905F", b="#857348", under="#CDBC8C", **CLOTH)
style("b1_lining", a="#8A3A2E", b="#642720", under="#B4604E", **CLOTH)
style("b1_patch", a="#5F7480", b="#46585F", under="#93A6AC", **CLOTH)
style("b1_patch2", a="#A4512F", b="#7F3B22", under="#D08A62", **CLOTH)
style("b_rope", kind="plain", a="#CDB079", b="#A88850", under="#E8D3A2", wear=0.35, rough=0.92, bump=0.4, grime=0.5, **NEAR)
style("b_web", kind="plain", a="#776945", b="#5C5034", under="#A3946A", wear=0.4, rough=0.92, bump=0.2, grime=0.5, **NEAR)
style("b2_canvas", a="#968552", b="#76683E", under="#C2B17C", **CLOTH)
style("b3_canvas", a="#8A7F50", b="#6A613B", under="#B8AC78", **CLOTH)
style("b4_canvas", a="#626A48", b="#495036", under="#929A70", **CLOTH)
_hide = dict(like="leather_black", wear=0.6, rough=0.52, bump=0.35, grime=0.45, **NEAR)
style("b3_leather", a="#8A4E28", b="#633317", under="#C88B54", **_hide)
style("b4_leather", a="#6A3319", b="#47200F", under="#AE6A3A", **_hide)
style("b_iron", kind="plain", a="#8B8F90", b="#6B6F70", under="#D8DCDD", wear=0.6, rough=0.38, metal=0.4, bump=0.12, grime=0.5, **NEAR)
style("b_brass", kind="plain", a="#D6A23C", b="#A9782A", under="#FFE39A", wear=0.6, rough=0.28, metal=0.45, bump=0.06, grime=0.45, **NEAR)
style("b_button", kind="wood", a="#7A5230", b="#58381F", under="#B08258", wear=0.5, rough=0.55, bump=0.3, grime=0.5, **NEAR)
COATS.update({"b1_canvas": canvas("#BBA877", "#5E4E30"), "b1_lining": canvas("#A35444", "#46180F"), "b2_canvas": canvas("#B09F6C", "#544628"), "b3_canvas": canvas("#A5996A", "#4A4226"),
              "b4_canvas": canvas("#7F875F", "#2F3422"), "b_rope": twist(0.026, "#7A5C32"), "b_web": webbing("#A84430"), "b1_patch": patch("#E6D6A6"), "b1_patch2": patch("#E6D6A6", "#D9B07A")})


def sewn(name, like, w, h, **kw):
    """A style of its own for a sewn piece of this size"""
    key = "%s_%s_%d_%d" % (like, name, w * 1000, h * 1000)
    if key not in kit.STYLES:
        style(key, like=like)
        COATS[key] = seamed(w, h, COATS.get(like), **kw)
    return key


def strap_of(like, wide, **kw):
    key = "%s_s%d" % (like, wide * 1000)
    if key not in kit.STYLES:
        style(key, like=like)
        COATS[key] = belt(wide / 2, **kw)
    return key


# ---- shapes ---------------------------------------------------------------------------------------------------------
class Soft(tk.Shaft):
    """A body of cloth: a tk.Shaft that is not quite even"""
    def __init__(self, rows, square, soft=0.006, seed=1.0):
        super().__init__(rows, square)
        self.soft, self.seed = soft, seed

    def at(self, z, g, out=0.0):
        p = super().at(z, g, out)
        n = Vector((p.x, p.y, 0)).normalized()
        return p + n * self.soft * noise.noise(Vector((p.x * 7, p.y * 7, z * 9 + self.seed))) * min(1.0, z / 0.05)

    def front(self, x, z, out=0.0):
        """The point of the front (-y) at x"""
        a, b = -PI, 0.0
        for _ in range(26):
            c = (a + b) / 2
            a, b = (c, b) if self.at(z, c, out).x < x else (a, c)
        return self.at(z, (a + b) / 2, out)


class Made(g98.Thing):
    def __init__(self, name, seed=238):
        kit.Asset.__init__(self, name, seed)
        self.glow, self.spin, self.lit = self.bm.faces.layers.int.new("glow"), None, False

    def rope(self, pts, r, mat="b_rope", segs=6, closed=False):
        """A tube whose paint knows where it is: along it and round it"""
        with exact(self):
            self.tube(pts, r, mat, segs=segs, closed=closed)

    def band(self, pts, ups, wide, thick, mat, closed=False, tip=0.0, ends=True):
        """A strap along pts, ups: which way its good side looks at each"""
        P, rows, runs, run = [Vector(p) for p in pts], [], [], 0.0
        c = len(P)
        for i, p in enumerate(P):
            d = (P[(i + 1) % c] - P[i - 1]) if closed else (P[min(i + 1, c - 1)] - P[max(i - 1, 0)])
            d.normalize()
            s = d.cross(Vector(ups[i])).normalized()
            n, w = s.cross(d), wide / 2 * (tip if tip and i == c - 1 else 1.0)
            run += (p - P[i - 1]).length if i else 0.0
            runs.append(run)
            rows.append([p + s * w * a + n * thick * b for a, b in ((-1, 0), (-0.90, 1), (0.90, 1), (1, 0))])
        if closed:
            rows.append(rows[0])
            runs.append(run + (P[0] - P[-1]).length)
        elif ends:
            rows, runs = [[rows[0][0].lerp(rows[0][-1], 0.5)]] + rows + [[rows[-1][0].lerp(rows[-1][-1], 0.5)]], [0.0] + runs + [run]
        self.grid(rows, mat, lambda i, k: (runs[i], (-1, -0.90, 0.90, 1)[k] * wide / 2, 0.0), loop=True)

    def rivet(self, p, n, mat="b_brass", r=0.006):
        self.lathe([(r, -0.0015), (r * 0.84, r * 0.42), (0, r * 0.62)], p, mat, UP.rotation_difference(Vector(n)).to_matrix().to_4x4(), segs=7)

    def buckle(self, q, w, h, mat, r=0.0042):
        """A frame w x h with its pin, on q (looks to -y)"""
        w, h = w / 2, h / 2
        self.tube([q @ Vector((u * w, -0.003 * abs(u), v * h)) for u, v in ((-1, -0.7), (-0.7, -1), (0.7, -1), (1, -0.7), (1, 0.7), (0.7, 1), (-0.7, 1), (-1, 0.7))], r, mat, segs=5, closed=True)
        self.tube([q @ Vector((0, -0.001, h)), q @ Vector((0, -0.006, 0)), q @ Vector((0, -0.005, -h * 1.12))], r * 0.75, mat, segs=4)

    def ring(self, at, right, up, w, h, r, mat):
        """A D ring"""
        at, right, up = Vector(at), Vector(right), Vector(up)
        self.tube([at + right * w * u + up * h * v for u, v in ((-1, -0.7), (1, -0.7), (0.95, 0.4), (0.5, 1), (-0.5, 1), (-0.95, 0.4))], r, mat, segs=6, closed=True)

    def cloth_patch(self, body, x, z, w, h, turn, mat):
        """A square of cloth that follows the body"""
        n, rows = 4, []
        c, s = cos(turn), sin(turn)
        for lift, grow in ((-0.002, 1.05), (0.0035, 1.0)):
            rows.append([[body.front(x + (u * w * c - v * h * s) / 2 * grow, z + (u * w * s + v * h * c) / 2 * grow, lift) for u in np.linspace(-1, 1, n + 1)] for v in np.linspace(-1, 1, n + 1)])
        at = lambda i, k: (k / n * 2 - 1, i / n * 2 - 1, 0.0)
        self.grid(rows[1], mat, at, to=lambda p: Vector((0, -1, 0)))
        rim = [(i, 0) for i in range(n)] + [(n, k) for k in range(n)] + [(i, n) for i in range(n, 0, -1)] + [(0, k) for k in range(n, 0, -1)]
        self.grid([[rows[1][i][k] for i, k in rim], [rows[0][i][k] for i, k in rim]], mat, lambda i, k: at(*rim[k]), loop=True)

    def pocket(self, M, w, h, d, cloth, lid, lid_h, sink=0.022, close="button", metal="b_iron", tab="b3_leather"):
        """A sewn-on pocket on the frame M (x across, -y out, z up; the origin on the body), with its lid"""
        us, fs = (-1, -1, -0.90, -0.55, 0.0, 0.55, 0.90, 1, 1), (None, 0.36, 0.82, 0.99, 1.0, 0.99, 0.82, 0.36, None)
        rows = []
        for j, v in enumerate(us):
            row = []
            for k, u in enumerate(us):
                out = sink if fs[j] is None or fs[k] is None else -d * fs[j] * fs[k] * (1.0 - 0.13 * v)
                pull = 1 - 0.05 * (abs(u * v) ** 4)
                row.append(M @ Vector((u * w / 2 * pull, out, v * h / 2 * pull)))
            rows.append(row)
        out = -(M.to_3x3() @ Vector((0, 1, 0)))
        with self.fine(1.15):
            self.grid(rows, sewn("pocket", cloth, w, h), lambda i, k: (us[k] * w / 2, us[i] * h / 2, 0.0), to=lambda p: out, crease=1.3)
        # the lid
        nx, W = 6, w + 0.014
        path = [(sink * 0.6, h / 2 + 0.006), (-d * 0.35, h / 2 + 0.011), (-d * 0.86, h / 2 + 0.003), (-d - 0.009, h / 2 - lid_h * 0.30), (-d - 0.011, h / 2 - lid_h * 0.62), (-d - 0.010, h / 2 - lid_h * 0.86), (-d - 0.008, h / 2 - lid_h)]
        half = [1, 1, 1, 1, 1, 0.965, 0.82]
        L = sum(math.dist(p, q) for p, q in zip(path, path[1:]))
        run = [0.0]
        for p, q in zip(path, path[1:]):
            run.append(run[-1] + math.dist(p, q))
        def lid_at(i, k, t=0.0):
            u = k / nx * 2 - 1
            y, z = path[i]
            return M @ Vector((u * W / 2 * half[i], y + 0.35 * d * abs(u) ** 5 * (i > 0) - t, z - 0.004 * (1 - u * u) * (i > 3)))
        mat = sewn("lid", lid, W, 2 * L, insets=(0.009,), top=False)
        with self.fine(1.15):
            self.grid([[lid_at(i, k, 0.005) for k in range(nx + 1)] for i in range(len(path))], mat, lambda i, k: ((k / nx * 2 - 1) * W / 2, -run[i], 0.0), to=lambda p: out, crease=1.3)
        with self.fine(0.4):                                                                       # its other side is seen past the pocket
            self.grid([[lid_at(i, k, -0.001) for k in range(nx + 1)] for i in range(len(path))], lid, lambda i, k: (0.0, 0.0, 0.0), to=lambda p: -out, crease=3.0)
        E = [(i, 0) for i in range(len(path))] + [(len(path) - 1, k) for k in range(1, nx + 1)] + [(i, nx) for i in range(len(path) - 2, -1, -1)]
        self.grid([[lid_at(i, k, 0.005) for i, k in E], [lid_at(i, k, -0.001) for i, k in E]], mat, lambda i, k: (0.0, 0.0, 0.0))
        front = M @ T((0, -d - 0.016, h / 2 - lid_h * 0.80))
        if close == "button":
            for r in (0.015,):
                with hard(self, 0.6):
                    self.lathe([(r, -0.004), (r, 0.004), (r * 0.80, 0.007), (r * 0.55, 0.0050), (0, 0.0050)], front.translation, "b_button", front.to_3x3().to_4x4() @ FRONT, segs=12)
            for u in (-0.0035, 0.0035):
                self.box((0.0028, 0.003, 0.009), front @ Vector((u, -0.0055, 0)), "b_rope", rot=front.to_3x3().to_4x4(), bevel=0.0)
        else:
            t = strap_of(tab, 0.026)
            P = [M @ Vector((0, y - 0.0065, z)) for y, z in path[2:6]] + [M @ Vector((0, -d - 0.014, h / 2 - lid_h * 1.22)), M @ Vector((0, -d - 0.009, h / 2 - lid_h * 1.42))]
            self.band(P, [M.to_3x3() @ Vector((0, -1, 0.7 if i == 0 else 0)) for i in range(len(P))], 0.026, 0.0045, t, tip=0.45)
            self.buckle(M @ T((0, -d - 0.021, h / 2 - lid_h * 0.98)), 0.038, 0.029, metal, r=0.0034)

    def flap(self, body, H, W, z_end, back, mat, cut=0.05, out=0.010, dome=0.014, nx=12, n=4, thick=0.006, insets=(0.011, 0.021), wave=0.004):
        """The lid of the bag: from the back over the top down the front. Returns surf(x, f): a point of it and its normal, f = 0 (back) .. 1 (its end)"""
        def column(u):
            x = u * W / 2
            yb, yf = -body.front(x, H - 0.012, out).y, body.front(x, H - 0.012, out).y
            pts = [Vector((x, -body.front(x, back, out).y, back)), Vector((x, yb, H - 0.012)), Vector((x, yb * 0.55, H + dome)), Vector((x, 0, H + dome * 1.35)), Vector((x, yf * 0.58, H + dome)), Vector((x, yf * 1.02, H - 0.014))]
            for i in range(1, n + 1):
                z = H - 0.014 + (z_end - H + 0.014) * i / n
                p = body.front(x, z, out + 0.004 * (i == n))
                pts.append(Vector((x, p.y, z - wave * sin(u * 4.0 + 0.8) * i / n)))
            return _curve(pts, 2)
        cols = [column(k / nx * 2 - 1) for k in range(nx + 1)]
        mid = cols[nx // 2]
        run = [0.0]
        for p, q in zip(mid, mid[1:]):
            run.append(run[-1] + (q - p).length)
        L, m = run[-1], len(mid)

        def point(i, k, lift=0.0):
            end = max(0.0, run[i] - (L - cut)) / cut
            half = W / 2 - cut * (1 - math.sqrt(max(0.0, 1 - end * end)))
            f = (k / nx - 0.5) * 2 * half / W + 0.5                                                 # where that x lies between the columns
            j = min(nx - 1, int(f * nx))
            p = cols[j][i].lerp(cols[j + 1][i], f * nx - j)
            a, b = cols[j][max(0, i - 1)], cols[j][min(m - 1, i + 1)]
            d = (b - a).normalized()
            n = Vector((0, d.z, -d.y))
            n = -n if n.dot(p - Vector((0, 0, H * 0.55))) < 0 else n
            return p + n * lift, n, half
        style_ = sewn("flap", mat, W, 2 * L, insets=insets, top=False)
        with self.fine(1.15):
            self.grid([[point(i, k, thick)[0] for k in range(nx + 1)] for i in range(m)], style_, lambda i, k: ((k / nx * 2 - 1) * point(i, k)[2], -run[i], 0.0), to=lambda p: Vector((0, p.y, p.z - H * 0.55)))
        E = [(i, 0) for i in range(m)] + [(m - 1, k) for k in range(1, nx + 1)] + [(i, nx) for i in range(m - 2, -1, -1)]
        self.grid([[point(i, k, thick)[0] for i, k in E], [point(i, k, -0.002)[0] for i, k in E]], style_, lambda i, k: (0.0, 0.0, 0.0))

        def surf(x, f, lift=0.0):
            g = max(0.0, min(m - 1.0001, f * (m - 1)))
            i, w = int(g), g - int(g)
            k = (x / W + 0.5) * nx
            j = max(0, min(nx - 1, int(k)))
            at = lambda i_: cols[j][i_].lerp(cols[j + 1][i_], k - j)
            d = (at(min(m - 1, i + 1)) - at(max(0, i - 1))).normalized()
            n = Vector((0, d.z, -d.y))
            p = at(i).lerp(at(i + 1), w)
            n = -n if n.dot(p - Vector((0, 0, H * 0.55))) < 0 else n
            return p + n * (thick + lift), n
        surf.edge = [(point(i, k, thick), k) for i, k in E]
        return surf

    def hem(self, surf, wide, mat, thick=0.0035):
        """Leather round the edge of a lid"""
        P, N = [], []
        mid = Vector((0, 0, 0))
        for (p, n, half), k in surf.edge:
            s = 1.0 if p.x > 0 else -1.0
            P.append(p - n * 0.0004)
            N.append(n)
        c = sum(P, Vector()) / len(P)
        Q = []
        for i, p in enumerate(P):                                                                  # a little inwards from the edge
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            s = d.cross(N[i]).normalized()
            s = -s if s.dot(Vector((-p.x, 0, 0)) if abs(d.x) < 0.7 else Vector((0, 0, 1))) < 0 else s
            Q.append(p + s * (wide / 2 - 0.004))
        self.band(Q, N, wide, thick, mat)

    def carry(self, W, H, top, wide, mat, at_z, thick=0.006, back=0.05, lean=0.0):
        """The shoulder strap, slack behind the lid"""
        x = W / 2
        arc = _curve([(-x, 0.004, at_z), (-x + 0.004, 0.018, at_z + 0.5 * (H - at_z) + 0.02), (-x * 0.72, back * 0.8, H + (top - H) * 0.62), (-x * 0.25, back, top - 0.004), (x * 0.25, back, top + lean),
                      (x * 0.72, back * 0.8, H + (top - H) * 0.60), (x - 0.004, 0.018, at_z + 0.5 * (H - at_z) + 0.02), (x, 0.004, at_z)], 3)
        self.band(arc, [Vector((p.x, 0.02, max(0.0, p.z - H * 0.75) * 1.4)) for p in arc], wide, thick, mat)
        return arc

    # -- the end of it
    def finish_made(self, scale, tex, bake):
        ob = self.done(tex=tex, samples=24, bake=bake)
        if not bake:
            return ob
        lo, hi = (Vector([f(v.co[i] for v in ob.data.vertices) for i in range(3)]) for f in (min, max))
        ob.data.transform(Rot(PI / 2, 4, "Z") @ Matrix.Scale(scale, 4) @ T(Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))))
        for a in ("glow",):
            if a in ob.data.attributes:
                ob.data.attributes.remove(ob.data.attributes[a])
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, self.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                                 use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        S = (hi - lo) * scale * 100
        print("[G238] %s: %d tris, Unreal cm X=%.1f Y=%.1f Z=%.1f" % (self.name, sum(len(p.vertices) - 2 for p in ob.data.polygons), S.y, S.x, S.z))
        return ob


def on(body, x, z, lift=0.0):
    """The frame of a pocket on the front of the body"""
    p, q, r = body.front(x, z, lift), body.front(x + 0.03, z, lift), body.front(x - 0.03, z, lift)
    right = (q - r).normalized()
    return T(p) @ Matrix((right, UP.cross(right), UP)).transposed().to_4x4()


def beside(body, s, z, lift=0.0):
    """The same on the right (s = 1) or left side"""
    return T(body.at(z, 0 if s > 0 else PI, lift)) @ Rot(s * PI / 2, 4, "Z")


def skin(a, body, mat, zs, segs=36, dome=0.012):
    """The body itself, closed above and below"""
    ang = [2 * PI * k / segs for k in range(segs)]
    top = zs[-1]
    rows = [[Vector((0, 0, 0.004))]] + [[body.at(z, g) for g in ang] for z in zs]
    rows += [[Vector((p.x * 0.93, p.y * 0.78, top + dome * 0.75)) for p in rows[-1]], [Vector((0, 0, top + dome))]]
    a.grid(rows, mat, lambda i, k: (0.0, 0.0, 0.0), loop=True, crease=1.2)


def piping(a, body, z, mat, r=0.0042, out=0.001, segs=36):
    a.tube([body.at(z, 2 * PI * k / segs, out) for k in range(segs)], r, mat, segs=5, closed=True)


def frayed(a, p, d, r):
    """The end of a rope: bound, then open"""
    q = UP.rotation_difference(Vector(d)).to_matrix().to_4x4()
    a.lathe([(r * 1.25, -r * 1.4), (r * 1.25, 0), (r * 1.05, r * 0.6), (r * 1.7, r * 2.6), (r * 1.2, r * 3.0), (0, r * 2.2)], p, "b_rope", q, segs=8)


def bow(a, at, r, size, mat="b_rope", drop=0.12, segs=6):
    """A knot with two loops and two hanging ends; at = on the front, looks to -y"""
    at = Vector(at)
    a.rope([at + Vector((0.9 * r * cos(g), -r * 0.9 - 0.9 * r * abs(cos(g)) * 0.2, 1.5 * r * sin(g))) for g in np.linspace(0, 2 * PI, 9)[:-1]], r * 1.1, mat, segs=6, closed=True)
    for s in (-1, 1):
        a.rope(_curve([at + Vector(p) for p in ((0, -r, 0), (s * size * 0.55, -r * 2.4, size * 0.30), (s * size, -r * 2.2, size * 0.02), (s * size * 0.80, -r * 1.8, -size * 0.34), (s * size * 0.30, -r * 1.8, -size * 0.14), (0, -r, 0))], 3), r * 0.92, mat, segs=segs)
        end = [(0, -r, 0), (s * size * 0.22, -r * 2.6, -size * 0.35), (s * size * (0.34 + 0.05 * s), -r * 2.4, -drop * 0.6), (s * size * 0.36, -r * 2.2, -drop * (1.0 + 0.16 * s))]
        P = _curve([at + Vector(p) for p in end], 3)
        a.rope(P, r * 0.92, mat, segs=segs)
        frayed(a, P[-1], P[-1] - P[-2], r * 0.92)


# ---- the bag --------------------------------------------------------------------------------------------------------
def Bag_L1():
    """A worn canvas pouch, tied with a rope"""
    a = Made("SM_Tool_Bag_L1")
    n, segs = 9, 45
    rows = [(0.000, 0.120, 0.058, 0), (0.007, 0.158, 0.082, 0), (0.030, 0.183, 0.099, 0), (0.075, 0.198, 0.108, 0), (0.125, 0.194, 0.105, 0.010), (0.170, 0.172, 0.093, 0.030), (0.205, 0.138, 0.076, 0.060), (0.226, 0.112, 0.062, 0.090),
            (0.240, 0.104, 0.058, 0.095), (0.256, 0.116, 0.064, 0.120), (0.280, 0.141, 0.080, 0.155), (0.298, 0.154, 0.090, 0.170)]
    inner = [(0.300, 0.148, 0.084, 0.170), (0.280, 0.130, 0.071, 0.155), (0.256, 0.104, 0.054, 0.120), (0.244, 0.060, 0.030, 0.05)]
    body = Soft([r[:3] for r in rows], 2.7, soft=0.010, seed=4.0)

    def ringed(z, rx, ry, amp, k):
        g = 2 * PI * k / segs
        p = tk.Shaft([(0, rx, ry), (1, rx, ry)], 2.7).at(z, g)
        f = 1 + amp * cos(n * g + 0.5 * sin(2 * g)) + 0.05 * noise.noise(Vector((p.x * 8, p.y * 8, z * 8 + 4)))
        return Vector((p.x * f + 0.05 * max(0, z - 0.24) * 1.2, p.y * f, z + (0.010 * sin(3 * g + 1) + 0.006 * cos(n * g)) * max(0, (z - 0.24) / 0.06)))
    a.grid([[Vector((0, 0, 0.004))]] + [[ringed(*r, k) for k in range(segs)] for r in rows], "b1_canvas", lambda i, k: (0, 0, 0), loop=True, crease=2.0)
    a.grid([[ringed(*rows[-1], k) for k in range(segs)]] + [[ringed(*r, k) for k in range(segs)] for r in inner] + [[Vector((0, 0, 0.240))]], "b1_lining", lambda i, k: (0, 0, 0), loop=True, crease=2.0)
    a.cloth_patch(body, 0.088, 0.082, 0.098, 0.086, 0.16, "b1_patch")
    a.cloth_patch(body, -0.112, 0.128, 0.066, 0.060, -0.24, "b1_patch2")
    # a rope twice round the neck, a bow in front
    for z, o, s in ((0.234, 0.006, 0.0), (0.249, 0.007, 0.6)):
        a.rope([Vector((0.112 * cos(g), 0.064 * sin(g), z + 0.003 * sin(g + s))) * 1.0 + Vector((o * cos(g), o * sin(g), 0)) for g in np.linspace(0, 2 * PI, 29)[:-1]], 0.0085, segs=6, closed=True)
    bow(a, (0.012, -0.074, 0.240), 0.0080, 0.078, drop=0.115)
    # and one to carry it by, through two rope eyes at the sides
    arc = _curve([(-0.118, 0.004, 0.236), (-0.170, 0.020, 0.275), (-0.176, 0.045, 0.330), (-0.105, 0.062, 0.374), (0.010, 0.066, 0.388), (0.115, 0.060, 0.370), (0.180, 0.040, 0.322), (0.170, 0.018, 0.270), (0.118, 0.004, 0.236)], 3)
    a.rope(arc, 0.0095, segs=7)
    for s in (-1, 1):
        a.rope([Vector((0.124 * s, 0.006, 0.240)) + Vector((0.013 * cos(g) * s, 0.014 * sin(g), 0.012 * cos(g))) for g in np.linspace(0, 2 * PI, 9)[:-1]], 0.0075, segs=6, closed=True)
    return a


def strapped(a, surf, body, x, wide, z_tip, mat, metal, z_buckle, frame=(0.056, 0.042), f0=0.02):
    """A strap over the lid down the front, through a buckle"""
    F = np.linspace(f0, 0.985, 12)
    P, N = zip(*[surf(x, f, 0.001) for f in F])
    P, N = list(P), list(N)
    for z in np.linspace(P[-1].z, z_tip, 4)[1:]:
        P.append(Vector((x, body.front(x, z, 0.012).y, z)))
        N.append(Vector((0, -1, 0)))
    a.band(P, N, wide, 0.0060, mat, tip=0.45)
    y = min(body.front(x, z_buckle, 0.016).y, *[p.y for p in P if abs(p.z - z_buckle) < 0.03]) - 0.007
    q = T((x, y, z_buckle))
    a.buckle(q, frame[0], frame[1], metal, r=0.0046)
    w = wide / 2 + 0.004
    a.band([q @ Vector((-w - 0.001, 0.010, -frame[1] * 0.95)), q @ Vector((-w, -0.002, -frame[1] * 0.95)), q @ Vector((w, -0.002, -frame[1] * 0.95)), q @ Vector((w + 0.001, 0.010, -frame[1] * 0.95))], [Vector((-0.8, -0.6, 0)), Vector((-0.5, -1, 0)), Vector((0.5, -1, 0)), Vector((0.8, -0.6, 0))], 0.013, 0.0030, mat)


def sides(a, W, z0, z1, metal, mat, wide=0.034):
    """Leather loops with rings that hold the strap; returns the height the strap starts at"""
    for s in (-1, 1):
        P = [Vector((s * (W / 2 - 0.010), 0.002, z0)), Vector((s * (W / 2 + 0.002), 0.002, z0 + 0.4 * (z1 - z0))), Vector((s * (W / 2 + 0.003), 0.002, z1)), Vector((s * (W / 2 + 0.011), 0.002, z1 + 0.010)), Vector((s * (W / 2 + 0.013), 0.002, z1 + 0.002))]
        a.band(P, [Vector((s, 0, 0))] * 3 + [Vector((s, 0, 0.8)), Vector((s, 0, 0))], wide, 0.0050, mat)
        a.rivet((s * (W / 2 + 0.008), 0.002, z0 + 0.55 * (z1 - z0)), (s, 0, 0), metal, r=0.0066)
        a.ring((s * (W / 2 + 0.010), 0.002, z1 + 0.014), (0, 1, 0), (0.2 * s, 0, 1), wide * 0.66, 0.017, 0.0042, metal)
    return z1 + 0.030


def Bag_L2():
    """Canvas with a lid, a woven strap and one pocket at the side"""
    a = Made("SM_Tool_Bag_L2")
    H, body = 0.262, Soft([(0.0, 0.158, 0.058), (0.012, 0.180, 0.076), (0.06, 0.190, 0.090), (0.13, 0.188, 0.090), (0.20, 0.180, 0.078), (0.262, 0.168, 0.058)], 4.2, soft=0.009, seed=7.0)
    skin(a, body, "b2_canvas", (0.002, 0.012, 0.035, 0.08, 0.14, 0.20, 0.24, 0.262))
    piping(a, body, 0.014, "b_web")
    surf = a.flap(body, H, 0.342, 0.108, 0.20, "b2_canvas", cut=0.060, insets=(0.012,))
    web = "b_web"
    strapped(a, surf, body, 0.0, 0.040, 0.050, web, "b_iron", 0.098)
    a.cloth_patch(body, -0.108, 0.060, 0.070, 0.058, 0.12, "b1_patch2")
    a.pocket(beside(body, 1, 0.098, -0.004), 0.108, 0.125, 0.036, "b2_canvas", "b2_canvas", 0.052)
    for s in (-1, 1):
        a.band([(s * 0.176, 0.002, 0.170), (s * 0.184, 0.002, 0.205), (s * 0.182, 0.002, 0.240)], [Vector((s, 0, 0))] * 3, 0.036, 0.005, web)
        a.ring((s * 0.184, 0.002, 0.250), (0, 1, 0), (0, 0, 1), 0.023, 0.014, 0.0040, "b_iron")
    a.carry(0.372, H, 0.350, 0.036, web, 0.256, back=0.045)
    return a


def Bag_L3():
    """Canvas trimmed with leather, two pockets in front"""
    a = Made("SM_Tool_Bag_L3")
    H, body = 0.300, Soft([(0.0, 0.180, 0.070), (0.012, 0.202, 0.088), (0.07, 0.212, 0.098), (0.15, 0.210, 0.096), (0.23, 0.204, 0.084), (0.300, 0.194, 0.064)], 4.8, soft=0.007, seed=12.0)
    skin(a, body, "b3_canvas", (0.002, 0.012, 0.035, 0.08, 0.15, 0.22, 0.27, 0.300))
    # a leather bottom, drawn up at the corners
    ang = [2 * PI * k / 40 for k in range(40)]
    edge = lambda g: 0.036 + 0.026 * abs(sin(2 * g)) ** 3
    a.grid([[body.at(0.001, g, -0.02) for g in ang], [body.at(0.001, g, 0.002) for g in ang], [body.at(0.012, g, 0.0050) for g in ang], [body.at(edge(g) * 0.6, g, 0.0050) for g in ang], [body.at(edge(g), g, 0.0050) for g in ang], [body.at(edge(g) + 0.001, g, -0.001) for g in ang]],
           "b3_leather", lambda i, k: (0.0, 0.0, 0.0), loop=True)
    hemmed = strap_of("b3_leather", 0.024)
    surf = a.flap(body, H, 0.392, 0.176, 0.225, "b3_canvas", cut=0.050, insets=())
    a.hem(surf, 0.024, hemmed)
    for s in (-1, 1):
        a.pocket(on(body, 0.101 * s, 0.100, -0.004), 0.158, 0.116, 0.034, "b3_canvas", "b3_leather", 0.046, close="strap", metal="b_brass")
    lth = strap_of("b3_leather", 0.038)
    strapped(a, surf, body, 0.0, 0.038, 0.128, lth, "b_brass", 0.166, frame=(0.054, 0.040))
    for x, f in ((-0.150, 0.80), (0.150, 0.80)):
        p, n = surf(x, f)
        a.rivet(p + n * 0.0005, n, "b_brass", r=0.0068)
    z = sides(a, 0.420, 0.150, 0.236, "b_brass", strap_of("b3_leather", 0.034))
    a.carry(0.436, H, 0.392, 0.038, lth, z, back=0.055)
    return a


def Bag_L4():
    """The big sturdy one: thick canvas, leather lid, buckles and corners of metal, pockets all round"""
    a = Made("SM_Tool_Bag_L4")
    H, body = 0.336, Soft([(0.0, 0.192, 0.084), (0.012, 0.212, 0.102), (0.08, 0.220, 0.110), (0.17, 0.219, 0.108), (0.27, 0.214, 0.096), (0.336, 0.205, 0.076)], 5.4, soft=0.005, seed=19.0)
    skin(a, body, "b4_canvas", (0.002, 0.012, 0.035, 0.09, 0.17, 0.25, 0.30, 0.336), segs=32)
    ang = [2 * PI * k / 32 for k in range(32)]
    a.grid([[body.at(0.001, g, -0.02) for g in ang], [body.at(0.001, g, 0.002) for g in ang], [body.at(0.012, g, 0.0055) for g in ang], [body.at(0.048, g, 0.0055) for g in ang], [body.at(0.050, g, -0.001) for g in ang]], "b4_leather", lambda i, k: (0.0, 0.0, 0.0), loop=True)
    hemmed = strap_of("b4_leather", 0.022, thread="#E8C878")
    surf = a.flap(body, H, 0.420, 0.170, 0.260, "b4_leather", cut=0.050, insets=(0.028,), wave=0.002, nx=8, n=3)
    a.hem(surf, 0.022, hemmed)
    # metal on the corners of the lid
    for s in (-1, 1):
        for f, x in ((0.93, 0.172), (0.83, 0.192), (0.95, 0.128)):
            p, n = surf(s * x, f, 0.003)
            a.rivet(p, n, "b_brass", r=0.0078)
    # corners of the bottom
    for s, f in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        g0 = math.atan2(f * 0.62, s)
        G = [g0 + 0.44 * (k / 5 - 0.5) * 2 for k in range(6)]
        cap = [[body.at(z, g, o) for g in G] for z, o in ((0.0, -0.030), (-0.0015, 0.004), (0.012, 0.0095), (0.050, 0.0095), (0.052, 0.004))]
        for r in cap[3:]:
            for k in range(6):
                r[k] = r[k] - Vector((0, 0, 0.022 * abs(k / 2.5 - 1) ** 2))
        a.grid(cap, "b_iron", lambda i, k: (0.01 * k, 0.01 * i, 0.0))
        for k, z in ((1, 0.021), (4, 0.021)):
            a.rivet(body.at(z, G[k], 0.0095), body.normal(z, G[k]), "b_brass", r=0.0056)
    lth = strap_of("b4_leather", 0.040, thread="#E8C878")
    for s in (-1, 1):
        strapped(a, surf, body, 0.118 * s, 0.040, 0.080, lth, "b_brass", 0.146, frame=(0.060, 0.046))
    a.pocket(on(body, 0.0, 0.104, -0.004), 0.164, 0.110, 0.036, "b4_canvas", "b4_leather", 0.046, close="strap", metal="b_brass", tab="b4_leather")
    for s in (-1, 1):
        a.pocket(beside(body, s, 0.120, -0.004), 0.132, 0.146, 0.040, "b4_canvas", "b4_leather", 0.056, close="strap", metal="b_brass", tab="b4_leather")
    z = sides(a, 0.436, 0.215, 0.276, "b_iron", strap_of("b4_leather", 0.036, thread="#E8C878"), wide=0.036)
    arc = a.carry(0.456, H, 0.436, 0.042, lth, z, back=0.062, thick=0.007)
    a.band([p + Vector((0, 0.001, 0.0075)) for p in arc[8:14]], [Vector((p.x, 0.02, (p.z - H * 0.75) * 1.4)) for p in arc[8:14]], 0.060, 0.010, "b4_canvas")
    # a handle on the lid
    P = [Vector((x, y, z_)) for x, y, z_ in ((-0.070, -0.004, 0.358), (-0.060, -0.004, 0.374), (-0.030, -0.004, 0.384), (0.030, -0.004, 0.384), (0.060, -0.004, 0.374), (0.070, -0.004, 0.358))]
    a.tube(_curve(P, 2), 0.0085, "b4_leather", segs=6)
    for s in (-1, 1):
        a.box((0.030, 0.034, 0.008), (0.070 * s, -0.004, 0.3625), "b_iron", bevel=0.003)
    return a


# ---- the things of the shop -------------------------------------------------------------------------------------------
style("t_tin", kind="metal", a="#A4A79F", b="#7E827B", under="#DDE0DA", wear=0.55, rough=0.42, metal=0.35, rust=0.30, bump=0.25, edge=0.005, dust=0.0, streaks=0.35)
style("t_lid", like="t_tin", a="#8F938C", b="#6C706A")
style("t_tape", kind="plain", a="#8E9598", b="#747B7F", under="#C4CACC", wear=0.35, rough=0.44, bump=0.25, grime=0.55, **NEAR)
style("t_black", kind="plain", a="#2B2C30", b="#1E1F22", under="#5C5E64", wear=0.35, rough=0.38, bump=0.20, grime=0.35, **NEAR)
style("t_rag", kind="plain", a="#B5452F", b="#8C301F", under="#DE8468", wear=0.35, rough=0.95, bump=0.4, grime=0.6, **NEAR)
style("t_fuse", kind="plain", a="#D9C79A", b="#B8A272", under="#F2E6C2", wear=0.2, rough=0.92, bump=0.3, grime=0.3, **NEAR)
style("c_paint", kind="plain", a="#C23A2A", b="#A02A1E", under="#D9CDB8", wear=0.60, rough=0.30, metal=0.05, bump=0.10, grime=0.55, **NEAR)
style("c_dial", kind="plain", a="#F2E8CE", b="#E6D8B4", under="#FFFFFF", wear=0.0, rough=0.35, bump=0.0, grime=0.20, **NEAR)
style("c_hand", kind="plain", a="#22252B", b="#16181C", under="#5E646E", wear=0.3, rough=0.35, bump=0.0, grime=0.0, **NEAR)
style("c_back", kind="plain", a="#9A9E9C", b="#7B7F7D", under="#DCE0DE", wear=0.5, rough=0.40, metal=0.35, bump=0.15, grime=0.6, **NEAR)
style("f_felt", kind="plain", a="#8C8E88", b="#70736E", under="#B9BBB4", wear=0.25, rough=0.98, bump=0.55, grime=0.35, **NEAR)
style("f_under", kind="plain", a="#4F5558", b="#3C4144", under="#7C8487", wear=0.25, rough=0.98, bump=0.55, grime=0.35, **NEAR)
style("f_heel", kind="plain", a="#A85F38", b="#864726", under="#D69A70", wear=0.4, rough=0.80, bump=0.35, grime=0.4, **NEAR)
style("p_paper", kind="plain", a="#E8D9AE", b="#D8C48F", under="#F8EFD2", wear=0.35, rough=0.90, bump=0.18, grime=0.40, **NEAR)
style("p_back", like="p_paper", a="#D9C795", b="#C4AE76")
style("p_wax", kind="plain", a="#B4201C", b="#8E1412", under="#E8655A", wear=0.35, rough=0.20, bump=0.12, grime=0.35, **NEAR)
style("p_ribbon", kind="plain", a="#8E1F22", b="#6C1417", under="#C85A58", wear=0.35, rough=0.60, bump=0.2, grime=0.3, **NEAR)


def _tin(m):
    g = lambda N: N.m("ARCTAN2", N.xyz(N.pos)[0], N.mul(N.xyz(N.pos)[1], -1.0))                    # 0 = front
    z = lambda N: N.xyz(N.pos)[2]
    shape = lambda N: N.m("ADD", N.m("ABSOLUTE", N.m("SUBTRACT", g(N), 0.35)), N.mul(N.m("SUBTRACT", N.noise(N.pos, 13.0, 5.0, 0.6), 0.5), 2.2))
    paper = lambda N: N.mul(N.ramp(shape(N), 1.02, 0.98), inside(N, z(N), 0.052, 0.262))
    layer(m, "#D9C89C", paper, rough=0.92, metal=0.0, depth=0.004, keep=0.15)                      # what is left of its label, nothing on it
    layer(m, "#5E7C54", lambda N: N.mul(paper(N), inside(N, z(N), 0.074, 0.100)), keep=0.3)
    layer(m, "#C9883A", lambda N: N.mul(paper(N), inside(N, z(N), 0.108, 0.114)), keep=0.3)
    layer(m, "#8A7448", lambda N: N.mul(N.ramp(shape(N), 0.84, 1.0, 0.7), N.m("LESS_THAN", shape(N), 1.0), inside(N, z(N), 0.052, 0.262)), keep=0.4)
    layer(m, "#1B1815", lambda N: N.ramp(N.m("ADD", z(N), N.mul(N.noise(N.pos, 9.0, 6.0), 0.13)), 0.345, 0.420, 0.80), rough=0.95, metal=0.0, keep=0.25)      # soot


def _tape(m):
    x = lambda N: N.xyz(N.pc)
    layer(m, "#B4BBBE", lambda N: N.ramp(N.noise(N.vec(N.pc, (0.15, 1.0, 0.0)), 130.0, 2.0, 0.5), 0.50, 0.66, 0.40), keep=0.6)
    layer(m, "#5C6367", lambda N: N.ramp(N.noise(N.vec(N.pc, (1.0, 0.25, 0.0)), 34.0, 4.0, 0.6, 1.0), 0.54, 0.66, 0.55), depth=-0.005, keep=0.5)


def _face(m):
    """No figures: strokes for the hours, long ones for the quarters"""
    def pol(N, x0=0.0, z0=0.215):
        p = N.xyz(N.pos)
        x, z = N.m("SUBTRACT", p[0], x0), N.m("SUBTRACT", p[2], z0)
        return N.m("SQRT", N.m("ADD", N.mul(x, x), N.mul(z, z))), N.m("ARCTAN2", x, z)
    layer(m, "#CDB987", lambda N: N.ramp(pol(N)[0], 0.095, 0.155, 0.55), keep=0.5)
    ink = "#2A211A"
    layer(m, ink, lambda N: line(N, pol(N)[0], 0.141, 0.0016))
    layer(m, ink, lambda N: line(N, pol(N)[0], 0.130, 0.0013))
    layer(m, ink, lambda N: N.mul(N.ramp(N.m("ABSOLUTE", N.m("SINE", N.mul(pol(N)[1], 30.0))), 0.22, 0.12), inside(N, pol(N)[0], 0.130, 0.141)))
    layer(m, ink, lambda N: N.mul(N.ramp(N.m("ABSOLUTE", N.m("SINE", N.mul(pol(N)[1], 6.0))), 0.20, 0.15), inside(N, pol(N)[0], 0.104, 0.124)))
    layer(m, "#B23A26", lambda N: N.mul(N.ramp(N.m("ABSOLUTE", N.m("SINE", N.mul(pol(N)[1], 2.0))), 0.105, 0.080), inside(N, pol(N)[0], 0.094, 0.126)))
    small = lambda N: pol(N, 0.0, 0.215 - 0.056)
    layer(m, "#E0D0A4", lambda N: N.m("LESS_THAN", small(N)[0], 0.030), depth=-0.002)
    layer(m, ink, lambda N: line(N, small(N)[0], 0.030, 0.0013))
    layer(m, ink, lambda N: N.mul(N.ramp(N.m("ABSOLUTE", N.m("SINE", N.mul(small(N)[1], 6.0))), 0.26, 0.16), inside(N, small(N)[0], 0.022, 0.030)))


def _felt(fleck):
    def fn(m):
        layer(m, fleck, lambda N: N.ramp(N.noise(N.vec(N.pos, (1.0, 1.0, 0.4)), 90.0, 4.0, 0.7, 2.0), 0.55, 0.66, 0.60), depth=0.003, keep=0.4)
        layer(m, "#2E302E", lambda N: N.ramp(N.noise(N.pos, 70.0, 5.0, 0.7, 1.5), 0.60, 0.70, 0.55), depth=-0.004, keep=0.4)
        layer(m, "#3A2E20", lambda N: N.mul(line(N, N.xyz(N.pc)[1], 0.0165, 0.0036), 0.8), depth=-0.008, keep=0.4)      # pc = (along the edge, distance from it)
        layer(m, "#F0DCA6", lambda N: N.mul(line(N, N.xyz(N.pc)[1], 0.0165, 0.0026), dashes(N, N.xyz(N.pc)[0], 0.026, 0.62)), depth=0.004)
    return fn


def _pass(m):
    """pc = (across, up along the paper); strokes that say nothing"""
    x = lambda N: N.xyz(N.pc)
    ink = "#4A3524"
    rim = lambda N: N.m("MAXIMUM", N.m("SUBTRACT", N.m("ABSOLUTE", x(N)[0]), 0.150), N.m("SUBTRACT", N.m("ABSOLUTE", N.m("SUBTRACT", x(N)[1], 0.215)), 0.195))
    layer(m, "#B4935A", lambda N: N.ramp(N.m("ADD", rim(N), N.mul(N.noise(N.pc, 11.0, 6.0), 0.05)), 0.018, 0.050, 0.70), keep=0.4)
    for d, w in ((0.0, 0.0024), (-0.008, 0.0012)):
        layer(m, "#7A2C22", lambda N, d=d, w=w: N.mul(line(N, rim(N), d, w), N.ramp(N.noise(N.pos, 40.0), 0.26, 0.42)), keep=0.2)
    # the head of the form: a dark bar with a row of bars, like a window
    bar = lambda N: N.mul(inside(N, x(N)[0], -0.125, 0.125), inside(N, x(N)[1], 0.338, 0.382))
    layer(m, "#3F4F5E", lambda N: N.mul(bar(N), N.ramp(N.noise(N.pc, 45.0, 5.0), 0.84, 0.62, 0.92)), keep=0.2)
    layer(m, "#E8D9AE", lambda N: N.mul(bar(N), inside(N, x(N)[1], 0.346, 0.374), N.m("LESS_THAN", N.m("FRACT", N.mul(x(N)[0], 44.0)), 0.36)), keep=0.2)
    # a picture of nobody
    box = lambda N: N.mul(inside(N, x(N)[0], -0.125, -0.045), inside(N, x(N)[1], 0.222, 0.322))
    dist = lambda N, u, v, k: N.m("SQRT", N.m("ADD", N.mul(N.m("SUBTRACT", x(N)[0], u), N.m("SUBTRACT", x(N)[0], u)), N.mul(N.m("SUBTRACT", x(N)[1], v), N.m("SUBTRACT", x(N)[1], v), k)))
    layer(m, "#B9A678", box, keep=0.3)
    layer(m, "#54452F", lambda N: N.mul(box(N), N.m("MAXIMUM", N.ramp(dist(N, -0.085, 0.282, 0.72), 0.0195, 0.0180), N.ramp(dist(N, -0.085, 0.222, 0.80), 0.036, 0.034))), keep=0.2)
    layer(m, ink, lambda N: N.mul(N.m("SUBTRACT", N.mul(inside(N, x(N)[0], -0.128, -0.042), inside(N, x(N)[1], 0.219, 0.325)), box(N)), 0.9), keep=0.2)
    # lines of writing: waves
    wavy = lambda N, v, s: N.m("SUBTRACT", x(N)[1], N.m("ADD", v, N.mul(N.m("SUBTRACT", N.noise(N.vec(N.pc, (1.0, 0.0, 0.0)), 150.0 + s, 2.0, 0.6), 0.5), 0.017)))
    for i, (v, a, b) in enumerate(((0.312, -0.025, 0.120), (0.290, -0.025, 0.095), (0.268, -0.025, 0.118), (0.246, -0.025, 0.060), (0.190, -0.125, 0.118), (0.168, -0.125, 0.100), (0.146, -0.125, 0.030), (0.124, -0.125, 0.010), (0.070, -0.125, -0.020))):
        words = lambda N, i=i: N.m("GREATER_THAN", N.m("FRACT", N.m("ADD", N.mul(x(N)[0], 19.0 + 2.3 * (i % 3)), 0.37 * i)), 0.17)
        layer(m, ink, lambda N, v=v, a=a, b=b, i=i, words=words: N.mul(line(N, wavy(N, v, 13.0 * i), 0.0, 0.0024), inside(N, x(N)[0], a, b), words(N), 0.88), keep=0.2)
        layer(m, "#A88F5C", lambda N, v=v, a=a, b=b: N.mul(line(N, x(N)[1], v - 0.009, 0.0009), inside(N, x(N)[0], a, b)), keep=0.3)
    for v in (0.148, 0.288):                                                                       # it was folded twice
        layer(m, "#9A7F4A", lambda N, v=v: N.mul(line(N, x(N)[1], v, 0.0040), 0.28), depth=-0.002, keep=0.4)
    layer(m, "#A5814A", lambda N: N.mul(line(N, dist(N, 0.060, 0.215, 1.0), 0.048, 0.0040), N.ramp(N.noise(N.pc, 14.0), 0.44, 0.60, 0.6)), keep=0.5)      # a mug stood on it


def _seal(m):
    """pc = (x, z) of the seal, 1 = the edge of the stamp: a barred window"""
    x = lambda N: N.xyz(N.pc)
    r = lambda N: N.m("SQRT", N.m("ADD", N.mul(x(N)[0], x(N)[0]), N.mul(x(N)[1], x(N)[1])))
    layer(m, "#6E0D0C", lambda N: line(N, r(N), 0.86, 0.070), depth=-0.006, keep=0.4)
    win = lambda N: N.m("LESS_THAN", N.m("MAXIMUM", N.m("ABSOLUTE", x(N)[0]), N.m("ABSOLUTE", x(N)[1])), 0.50)
    layer(m, "#6E0D0C", win, depth=-0.006, keep=0.4)
    layer(m, "#E05A4C", lambda N: N.mul(win(N), N.m("LESS_THAN", N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", N.mul(N.m("ADD", x(N)[0], 0.5), 3.0)), 0.5)), 0.20)), depth=0.008, keep=0.4)
    layer(m, "#E05A4C", lambda N: N.mul(win(N), line(N, x(N)[1], 0.0, 0.10)), depth=0.008, keep=0.4)


COATS.update({"t_tin": _tin, "t_tape": _tape, "t_black": _tape, "c_dial": _face, "f_felt": _felt("#B4B6AE"), "f_under": _felt("#70787B"), "p_paper": _pass, "p_wax": _seal, "p_ribbon": belt(0.011, thread="#D98A5A", hole=0.0028),
              "t_lid": lambda m: layer(m, "#1B1815", lambda N: N.ramp(N.noise(N.pos, 14.0, 6.0), 0.40, 0.62, 0.75), rough=0.95, metal=0.0, keep=0.3),
              "t_black": lambda m: layer(m, "#5A5D63", lambda N: N.ramp(N.noise(N.vec(N.pc, (0.3, 1.0, 0.0)), 60.0, 3.0), 0.56, 0.68, 0.5), depth=-0.003, keep=0.5),
              "t_rag": canvas("#CF6A50", "#3E1812", low=-1.0),
              "t_fuse": lambda m: (twist(0.020, "#A0442E")(m), layer(m, "#1A1512", lambda N: N.ramp(N.xyz(N.pc)[0], 0.108, 0.128, 0.95), rough=0.98, keep=0.1), layer(m, "#D8622A", lambda N: N.mul(line(N, N.xyz(N.pc)[0], 0.112, 0.006), N.ramp(N.noise(N.pos, 70.0), 0.45, 0.60, 0.8)), keep=0.2)),
              "c_paint": lambda m: (layer(m, "#8E9290", lambda N: N.ramp(N.noise(N.pos, 13.0, 8.0, 0.68), 0.625, 0.645, 0.95), rough=0.45, metal=0.35, depth=-0.004, keep=0.2),
                                    layer(m, "#6A3A1E", lambda N: N.mul(line(N, N.noise(N.pos, 13.0, 8.0, 0.68), 0.625, 0.010), 0.7), rough=0.8, keep=0.3))})


def SmokeBomb():
    """A tin can, tape, a rag in its mouth and a fuse"""
    a = Made("SM_Shop_SmokeBomb")
    R, H, n = 0.146, 0.335, 30
    prof = [(R - 0.012, 0.004), (R + 0.004, 0.000), (R + 0.006, 0.010), (R + 0.001, 0.018), (R, 0.030), (R, 0.085), (R - 0.005, 0.095), (R, 0.105), (R - 0.005, 0.115), (R, 0.125), (R, 0.170), (R, 0.205), (R - 0.005, 0.215), (R, 0.225), (R - 0.005, 0.235), (R, 0.245), (R, 0.300),
            (R + 0.001, 0.315), (R + 0.006, 0.325), (R + 0.004, 0.335), (R - 0.008, 0.335)]

    def shell(r, z, g):
        dent = sum(d * math.exp(-(((g - g0 + PI) % (2 * PI) - PI) / 0.42) ** 2 - ((z - z0) / 0.050) ** 2) for g0, z0, d in ((-2.35, 0.23, 0.026), (0.35, 0.09, 0.018), (1.9, 0.18, 0.024)))
        r = r - dent
        return Vector((r * cos(g), r * sin(g), z))
    ang = [2 * PI * k / n for k in range(n)]
    a.grid([[Vector((0, 0, 0.007))]] + [[shell(r, z, g) for g in ang] for r, z in prof], "t_tin", lambda i, k: (0, 0, 0), loop=True, crease=1.1)
    a.lathe([(R - 0.008, H), (R - 0.010, H - 0.012), (0.062, H - 0.010), (0.054, H - 0.002), (0.046, H - 0.004), (0.044, H - 0.03)], (0, 0, 0), "t_lid", segs=n)
    # tape: twice round, once over the top
    for z0, tilt, wide, mat, g0, turns in ((0.268, 0.012, 0.050, "t_tape", 0.9, 1.10), (0.052, -0.010, 0.046, "t_tape", -1.0, 1.08)):
        G = np.linspace(g0, g0 + 2 * PI * turns, 29)
        P = [shell(R + 0.0010 + 0.0032 * i / 28, z0 + tilt * sin(g + 0.4), g) for i, g in enumerate(G)]
        P[-1] += Vector((P[-1].x, P[-1].y, 0)).normalized() * 0.010                                # its end came loose
        a.band(P, [Vector((p.x, p.y, 0)) for p in P], wide, 0.0036, mat)
    for turn, side in ((0.62, 0.062), (0.62 + PI / 2, 0.066)):
        c, s = cos(turn), sin(turn)
        over = [(-R + 0.0002, 0.206), (-R - 0.0050, 0.234), (-R - 0.0068, 0.292), (-R - 0.0072, 0.324), (-R - 0.0010, H + 0.0015), (-R + 0.014, H - 0.004), (-R + 0.030, H - 0.0095), (-side - 0.004, H - 0.0085), (-side + 0.014, H + 0.004)]
        for sg in (-1, 1):
            P = [Vector((u * c * -sg, u * s * -sg, z)) for u, z in over]
            a.band(P, [Vector((p.x, p.y, 0)).normalized() + Vector((0, 0, w)) for p, w in zip(P, (0, 0, 0, 0.25, 2.5, 9, 9, 9, 4))], 0.036, 0.0034, "t_black")
    # the rag, and the fuse out of it
    lump = lambda i, k: Vector(((0.050 * sin(PI * i / 7) ** 0.7 * (1 + 0.16 * cos(5 * 2 * PI * k / 14 + i))) * cos(2 * PI * k / 14), (0.050 * sin(PI * i / 7) ** 0.7 * (1 + 0.16 * cos(5 * 2 * PI * k / 14 + i))) * sin(2 * PI * k / 14), H + 0.008 - 0.026 * cos(PI * i / 7)))
    a.grid([[lump(0, 0)]] + [[lump(i, k) for k in range(14)] for i in range(1, 7)] + [[lump(7, 0)]], "t_rag", lambda i, k: (0, 0, 0), loop=True, crease=2.0)
    P = _curve([(0.0, 0.0, H + 0.015), (0.004, -0.002, H + 0.045), (0.022, -0.016, H + 0.072), (0.052, -0.030, H + 0.082), (0.074, -0.040, H + 0.100)], 4)
    a.rope(P, 0.0098, "t_fuse", segs=8)
    # string round the middle, tied in front
    for z, o in ((0.158, 0.0), (0.168, 0.7)):
        a.rope([shell(R + 0.0035, z + 0.005 * sin(g + o), g) for g in np.linspace(0, 2 * PI, 25)[:-1]], 0.0052, segs=4, closed=True)
    p = shell(R + 0.002, 0.163, -PI / 2 + 0.55)
    with a.moved(T(p) @ Rot(0.55, 4, "Z")):
        bow(a, (0, 0, 0), 0.0050, 0.046, drop=0.062, segs=5)
    return a


def AlarmClock():
    """Two bells, a hammer between them, wound up from behind"""
    a = Made("SM_Shop_AlarmClock")
    C = Vector((0, 0, 0.215))
    with hard(a, 0.55):
        a.lathe([(0, -0.074), (0.118, -0.074), (0.128, -0.068), (0.150, -0.066), (0.168, -0.050), (0.170, 0.046)], C, "c_paint", FRONT, segs=36)
        a.lathe([(0.168, 0.040), (0.182, 0.044), (0.186, 0.058), (0.180, 0.072), (0.166, 0.078), (0.154, 0.074), (0.149, 0.060)], C, "b_brass", FRONT, segs=36)
        a.lathe([(0.151, 0.0605), (0, 0.0605)], C, "c_dial", FRONT, segs=36)
        a.lathe([(0.176, -0.052), (0.176, -0.040), (0.168, -0.036)], C, "b_brass", FRONT, segs=36)
    y = -0.0605
    for ang_, long, wide, tail, d in ((-0.92, 0.076, 0.0115, 0.020, 0.006), (0.98, 0.112, 0.0085, 0.026, 0.011)):      # ten past ten
        M = T(C + Vector((0, y - d, 0))) @ Rot(ang_, 4, "Y")
        with a.moved(M):
            a.plate([(-wide * 0.45, -tail), (wide * 0.45, -tail), (wide * 0.5, 0), (wide, long * 0.72), (0, long), (-wide, long * 0.72), (-wide * 0.5, 0)], -0.0022, 0.0022, "c_hand", bevel=0.0)
    with a.moved(T(C + Vector((0, y - 0.003, -0.056))) @ Rot(2.5, 4, "Y")):
        a.box((0.0045, 0.002, 0.036), (0, 0, 0.008), "c_paint", bevel=0.0)
    a.lathe([(0.0125, 0.058), (0.0125, 0.076), (0.008, 0.081), (0, 0.082)], C, "b_brass", FRONT, segs=12)
    # feet
    for s in (-1, 1):
        p, q = Vector((0.112 * s, 0.0, 0.092)), Vector((0.158 * s, -0.010, 0.012))
        d = (q - p).normalized()
        turn = UP.rotation_difference(d).to_matrix().to_4x4()
        with hard(a, 0.7):
            a.lathe([(0.022, -0.012), (0.022, 0.004), (0.014, 0.014), (0.012, 0.058), (0.018, 0.070), (0.0225, 0.080), (0.0205, 0.092), (0.010, 0.099), (0, 0.100)], p, "b_brass", turn, segs=12)
    a.lathe([(0.014, -0.010), (0.012, 0.050), (0.017, 0.060), (0, 0.066)], (0, 0.046, 0.066), "b_brass", UP.rotation_difference(Vector((0, 0.35, -1))).to_matrix().to_4x4(), segs=10)
    # bells
    for s in (-1, 1):
        lean = Rot(0.46 * s, 4, "Y")
        at = Vector((0.092 * s, 0, 0.384))
        a.cyl(0.0085, 0.060, at - lean @ Vector((0, 0, 0.014)), "c_back", rot=lean, segs=8)
        with hard(a, 0.6):
            a.lathe([(0, 0.036), (0.052, 0.012), (0.066, -0.004), (0.074, -0.004), (0.074, 0.004), (0.069, 0.010), (0.064, 0.032), (0.049, 0.052), (0.026, 0.063), (0, 0.066)], at, "b_brass", lean, segs=24)
            a.lathe([(0.013, 0.062), (0.013, 0.072), (0.007, 0.079), (0, 0.080)], at, "c_back", lean, segs=8)
    # hammer
    a.tube([(0, 0, 0.375), (0.004, 0, 0.405), (0.006, 0, 0.436)], 0.0062, "c_back", segs=6)
    with hard(a, 0.6):
        a.lathe([(0, -0.030), (0.0135, -0.030), (0.0165, -0.024), (0.0165, -0.010), (0.010, -0.005), (0.010, 0.005), (0.0165, 0.010), (0.0165, 0.024), (0.0135, 0.030), (0, 0.030)], (0.006, 0, 0.440), "c_back", Rot(PI / 2, 4, "Y"), segs=12)
    # the handle over them
    a.tube(_curve([(-0.130, 0, 0.448), (-0.126, 0, 0.478), (-0.080, 0, 0.506), (0, 0, 0.516), (0.080, 0, 0.506), (0.126, 0, 0.478), (0.130, 0, 0.448)], 3), 0.0078, "b_brass", segs=8)
    # behind: plate, two winders, a knob, holes for the sound
    with hard(a, 0.6):
        a.lathe([(0, 0.0), (0.108, 0.0), (0.112, -0.003), (0.112, -0.008)], C + Vector((0, 0.080, 0)), "c_back", Rot(-PI / 2, 4, "X"), segs=28)
    for x, z, t in ((-0.050, 0.020, 0.5), (0.050, 0.020, -0.3)):
        p = C + Vector((x, 0.080, z))
        a.cyl(0.0095, 0.024, p + Vector((0, 0.010, 0)), "b_brass", rot=Rot(-PI / 2, 4, "X"), segs=8)
        with a.moved(T(p + Vector((0, 0.022, 0))) @ Rot(t, 4, "Y")):
            for s in (-1, 1):
                a.plate([(0.004 * s, -0.007), (0.020 * s, -0.015), (0.033 * s, -0.011), (0.036 * s, 0.0), (0.033 * s, 0.011), (0.020 * s, 0.015), (0.004 * s, 0.007)], -0.003, 0.003, "b_brass", bevel=0.0012)
    with hard(a, 0.6):
        a.lathe([(0.008, 0), (0.008, 0.012), (0.017, 0.013), (0.017, 0.022), (0, 0.024)], C + Vector((0, 0.080, -0.050)), "b_brass", Rot(-PI / 2, 4, "X"), segs=12)
    for k in range(6):
        g = 2 * PI * k / 6 + PI / 6
        a.rivet(C + Vector((0.096 * cos(g), 0.0805, 0.096 * sin(g))), (0, 1, 0), "c_back", r=0.006)
    return a


def sole_line(s, n=40):
    """The outline of a sole 0.52 long, as (x, z) from the heel up; s = -1 the left one"""
    # z, inner x, outer x of a right foot
    R = [(0.000, 0.000, 0.000), (0.012, -0.040, 0.042), (0.050, -0.064, 0.066), (0.110, -0.070, 0.070), (0.190, -0.050, 0.074), (0.260, -0.046, 0.084), (0.340, -0.074, 0.096), (0.410, -0.090, 0.092), (0.465, -0.084, 0.066), (0.500, -0.060, 0.026), (0.518, -0.026, -0.020)]
    left, right = [Vector((i, z, 0)) for z, i, o in R], [Vector((o, z, 0)) for z, i, o in R]
    P = _curve(right, 4) + _curve(left, 4)[::-1][1:-1]
    L = [0.0]
    for p, q in zip(P, P[1:] + P[:1]):
        L.append(L[-1] + (q - p).length)
    out = []
    for t in np.linspace(0, L[-1], n, endpoint=False):
        i = max(j for j in range(len(P)) if L[j] <= t)
        out.append(P[i].lerp(P[(i + 1) % len(P)], (t - L[i]) / max(1e-9, L[i + 1] - L[i])))
    return [Vector((p.x * s, p.y, 0)) for p in out], L[-1]


def slab(a, line_, y0, y1, mat, round_=0.006, deep=0.026):
    """A flat piece of felt with soft edges, between y0 (front) and y1; pc = (along the edge, distance from it)"""
    P, L = line_
    n = len(P)
    mid = sum(P, Vector()) / n
    N = []
    for k in range(n):
        d = (P[(k + 1) % n] - P[k - 1]).normalized()
        q = Vector((d.y, -d.x, 0))
        N.append(-q if q.dot(P[k] - mid) < 0 else q)
    at = lambda k, inset, y: Vector((P[k].x - N[k].x * inset, y, P[k].y - N[k].y * inset))
    rows = [(deep, y0), (round_, y0), (0.0, y0 + round_), (0.0, y1 - round_), (round_, y1), (deep, y1)]
    cx, cz = mid.x, mid.y
    tip = lambda y: [Vector((cx, y, cz))]
    G = [tip(y0)] + [[at(k, i, y) for k in range(n)] for i, y in rows] + [tip(y1)]
    D = [0.06] + [i for i, y in rows] + [0.06]
    a.grid(G, mat, lambda i, k: (L * k / n, D[i], 0.0), loop=True, crease=1.2)


def FeltSoles():
    """A pair, standing on the heels, one a little behind the other, tied up"""
    a = Made("SM_Shop_FeltSoles")
    for s, M in ((1, T((0.024, 0.042, 0.004)) @ Rot(0.11, 4, "Y")), (-1, T((-0.022, -0.012, 0.004)) @ Rot(-0.10, 4, "Y"))):
        full = sole_line(s, 36)
        with a.moved(M):
            slab(a, full, -0.022, 0.000, "f_felt")
            slab(a, full, 0.001, 0.020, "f_under")
            pad = []                                                                               # a pad for the heel, its upper edge an arc
            for g in np.linspace(0, 2 * PI, 27)[:-1]:
                c, q = cos(g), sin(g)
                pad.append(Vector((0.050 * math.copysign(abs(c) ** 0.8, c) * (0.90 if q < 0 else 1.0), 0.078 + (0.050 if q > 0 else 0.060) * math.copysign(abs(q) ** 0.8, q), 0)))
            slab(a, (pad, sum((p - pad[i - 1]).length for i, p in enumerate(pad))), -0.032, -0.020, "f_heel", round_=0.004)
    # string drawn tight round both, twice, and a bow
    hull = [(-0.100, -0.041), (-0.040, -0.041), (0.010, -0.040), (0.060, -0.018), (0.120, 0.012), (0.134, 0.022), (0.134, 0.058), (0.124, 0.069), (0.060, 0.070), (-0.004, 0.068), (-0.060, 0.040), (-0.118, 0.016), (-0.130, 0.006), (-0.130, -0.028), (-0.121, -0.039)]
    for z, wob in ((0.222, 0.006), (0.238, -0.005)):
        a.rope([Vector((x, y, z + wob * sin(9 * x + (2 if y > 0.01 else 0)))) for x, y in hull], 0.0070, segs=6, closed=True)
    bow(a, (-0.036, -0.043, 0.230), 0.0070, 0.070, drop=0.110)
    return a


def PassPaper():
    """A form on old paper, its upper end still rolled, a red seal with a ribbon below"""
    a = Made("SM_Shop_PassPaper")
    W, step = 0.340, 0.0165
    # the paper from the side: s = length along it, h = its heading (0 = up, + = backwards)
    y, z, s, h = 0.0, 0.0, 0.0, 0.0
    path = [(0.0, 0.0, 0.0)]
    Q = []
    while s < 0.86:
        if s < 0.05:
            h = -0.95 + 0.95 * (s / 0.05) * 0.75
        elif s < 0.40:
            h = -0.24 + 0.46 * (s - 0.05) / 0.35
        else:
            r = 0.043 - 0.040 * (s - 0.40) / 0.60                                                  # the roll gets narrower inside
            h += ds / r if s > 0.40 else 0.0
        ds = step if s < 0.40 else 0.0115
        y, z, s = y + sin(h) * ds, z + cos(h) * ds, s + ds
        path.append((y, z, s))
    n, nx = len(path), 8

    def P(i, k, lift=0.0):
        u = k / nx * 2 - 1
        y_, z_, s_ = path[i]
        a_, b_ = path[max(0, i - 1)], path[min(n - 1, i + 1)]
        d = Vector((0, b_[0] - a_[0], b_[1] - a_[1])).normalized()
        nrm = Vector((0, -d.z, d.y))                                                               # the written side
        flat = max(0.0, 1 - s_ / 0.40)
        w = W / 2 * (1.0 + 0.004 * sin(s_ * 60))
        return Vector((u * w + 0.010 * (s_ - 0.4) * (s_ > 0.40), y_ - 0.030 * flat * u * u * u * (1 if u > 0 else -0.3) + 0.004 * sin(3 * u + s_ * 9) * (s_ < 0.40), z_ + 0.012 * flat * max(0, -u) ** 3)) + nrm * lift
    pc = lambda i, k: ((k / nx * 2 - 1) * W / 2, path[i][2], 0.0)
    rows = range(n)
    face = lambda lift, way, mat: a.grid([[P(i, k, lift) for k in range(nx + 1)] for i in rows], mat, pc, to=None, crease=3.0)
    # both sides in one closed skin: its outside is known then
    E = [[P(i, k, 0.0014) for k in range(nx + 1)] + [P(i, k, -0.0014) for k in range(nx, -1, -1)] for i in rows]
    m = 2 * (nx + 1)
    side = lambda i, k: ((min(k, m - 1 - k) / nx * 2 - 1) * W / 2, path[i][2] if k <= nx else 0.9, 0.0)      # nothing is written behind
    a.grid(E, "p_paper", side, loop=True, crease=1.2)
    for i in (0, n - 1):
        a.grid([[P(i, k, 0.0014) for k in range(nx + 1)], [P(i, k, -0.0014) for k in range(nx + 1)]], "p_back", lambda *_: (0.3, 0.9, 0.0), crease=3.0)
    # the seal and its ribbon
    i0 = min(rows, key=lambda i: abs(path[i][2] - 0.105))
    c = P(i0, 6, 0.0014) + Vector((0.004, 0, 0))
    up_ = (P(i0 + 1, 6) - P(i0 - 1, 6)).normalized()
    right = (P(i0, 7) - P(i0, 5)).normalized()
    nrm = up_.cross(-right).normalized()
    nrm = -nrm if nrm.y > 0 else nrm
    M = T(c + nrm * 0.0040) @ Matrix((right, -nrm, nrm.cross(-right).normalized() if nrm.cross(-right).z > 0 else nrm.cross(right).normalized())).transposed().to_4x4()
    for s_, t, long in ((-1, 0.30, 0.105), (1, -0.22, 0.118)):
        d = Vector((sin(t) * 1.0, 0, -cos(t)))
        pts = [M @ (d * (long * f) + Vector((0, -0.003 - 0.012 * sin(f * 2.6), 0))) for f in (0.25, 0.4, 0.6, 0.8, 1.0)]
        a.band(pts, [nrm] * 5, 0.024, 0.0022, "p_ribbon")
    n2, R = 28, 0.043
    edge = lambda g: 1.0 + 0.10 * sin(3 * g + 0.6) + 0.07 * sin(5 * g + 2.0) + 0.04 * sin(8 * g)
    rr = [(1.0, 0.0010, 1), (1.06, -0.007, 1), (0.98, -0.0135, 1), (0.84, -0.0155, 0.7), (0.72, -0.0125, 0.0), (0.66, -0.0105, 0.0), (0.30, -0.0105, 0.0)]
    G = [[M @ Vector((R * r * (1 + (edge(2 * PI * k / n2) - 1) * e) * cos(2 * PI * k / n2), y_, R * r * (1 + (edge(2 * PI * k / n2) - 1) * e) * sin(2 * PI * k / n2))) for k in range(n2)] for r, y_, e in rr] + [[M @ Vector((0, -0.0105, 0))]]
    with a.fine(1.5):
        a.grid(G, "p_wax", lambda i, k: (rr[i][0] / 0.72 * cos(2 * PI * k / n2), rr[i][0] / 0.72 * sin(2 * PI * k / n2), 0.0) if i < len(rr) else (0.0, 0.0, 0.0), loop=True, crease=1.0)
    return a


THINGS = {"Bag_L1": (Bag_L1, BAGS, 1.0), "Bag_L2": (Bag_L2, BAGS, 1.0), "Bag_L3": (Bag_L3, BAGS, 1.0), "Bag_L4": (Bag_L4, BAGS, 1.0),
          "SmokeBomb": (SmokeBomb, SHOP, 0.45), "AlarmClock": (AlarmClock, SHOP, 0.465), "FeltSoles": (FeltSoles, SHOP, 0.54), "PassPaper": (PassPaper, SHOP, 0.55)}


# ---- pictures -------------------------------------------------------------------------------------------------------
def look(name, ob, turned):
    """Front and back; turned: a baked one, it looks to +x"""
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    lo, hi = (Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
    mid, r = (lo + hi) / 2, (hi - lo).length / 2
    for tag, eye in (("", Vector((0.50, -1.0, 0.42))), ("_back", Vector((-0.6, 1.0, 0.40)))):
        eye = Rot(PI / 2, 4, "Z") @ eye if turned else eye
        tk.studio(name + tag, mid + eye.normalized() * r * 4.6, mid, size=(900, 900), lens=74)


def sheet(names):
    tiles = []
    for tag in ("", "_back"):
        for n in names:
            im = bpy.data.images.load(os.path.join(LOOK, n + tag + ".png"))
            x = np.empty(im.size[0] * im.size[1] * 4, np.float32)
            im.pixels.foreach_get(x)
            x = x.reshape(im.size[1], im.size[0], 4)
            tiles.append((x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2]) / 4)
    k = len(names)
    order = [tiles[0:4], tiles[k:k + 4], tiles[4:8], tiles[k + 4:k + 8]] if k == 8 else [tiles[:k], tiles[k:]]
    x = np.concatenate([np.concatenate(r, 1) for r in order][::-1], 0)
    im = bpy.data.images.new("out", x.shape[1], x.shape[0])
    im.pixels.foreach_set(x.ravel())
    im.filepath_raw, im.file_format = os.path.join(LOOK, "_Sheet.png"), "PNG"
    im.save()
    print("[G238] sheet", im.filepath_raw)


def into(folder):
    kit.OUT = tk.OUT = folder
    kit.TEX, tk.LOOK = os.path.join(folder, "Textures"), LOOK
    os.makedirs(kit.TEX, exist_ok=True)


if __name__ == "__main__":
    words = tk.words()
    os.makedirs(LOOK, exist_ok=True)
    picked = [w for w in words if w in THINGS]
    for name in picked or ([] if {"icon", "sheet"} & set(words) else list(THINGS)):
        make, folder, scale = THINGS[name]
        into(folder)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        thing = make()
        full = thing.name
        ob = thing.finish_made(scale, 1024, "bake" in words)
        if "bake" in words:                                                                        # look at what was exported, with its sheets
            bpy.ops.wm.read_factory_settings(use_empty=True)
            ob = tk.baked(full)[0]
        look(name, ob, "bake" in words)
    if "icon" in words:
        into(BAGS)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obs = tk.baked("SM_Tool_Bag_L3")
        tk.icon("Bag", obs, (1.0, 0.50, 0.42), 0.0, None, energy=0.9)
        os.replace(os.path.join(tk.ICONS, "T_Icon_IB_Bag.png"), os.path.join(tk.ICONS, "T_Icon_Bag.png"))
    if "sheet" in words:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sheet(list(THINGS))
