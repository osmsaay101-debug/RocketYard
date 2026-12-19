"""
The makeshift prison kitchen of the dorm island (G-27): shack, counter, stove, barrel grill and its coals, fish rack,
pallet table, two stools and the broken concrete in front. Built on dorm_detail_kit.py.

  blender.exe --background --factory-startup --python build_dorm_kitchen_g27.py -- [asset names without SM_Dorm_Kitchen_] [tex=512]

The open side / front of everything faces +X. Metres, Z up, ground at z = 0.
Points the game uses (Blender axes): PAN = middle of the frying pan's inner bottom (stove), grill grate = (0, 0, 0.90).
"""
import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import dorm_detail_kit as kit
from dorm_detail_kit import Asset, lin, shoot, style
from mathutils import Euler, Matrix, Vector, noise
from mathutils.geometry import intersect_line_line_2d

PI = math.pi
PAN = (0.0, -0.17, 0.91)

style("enamel_white", rust=0.05, wear=0.06, streaks=0.2)
style("paint_teal", like="paint_blue", a="#4E8F88", b="#376A66", wear=0.7, rust=0.45)
style("paint_gas", like="paint_blue", a="#2C62A6", b="#234D82", wear=0.4, rust=0.25)
style("door_paint", like="paint_green", a="#93A58F", b="#748772", under="#9A7F5E", wear=0.85, rust=0.0, bump=0.3)
style("tin_rust", like="tin", rust=0.62)
style("tin_clean", like="tin", rust=0.2, rough=0.42)
style("alu", like="tin", a="#A6A8A4", b="#8A8C88", rust=0.0, rough=0.45, wear=0.5)
style("brass", like="steel", a="#A98743", b="#7E6330", under="#D0B26A", rust=0.0)
style("blade", like="steel", a="#A9AEB0", b="#8B9092", rust=0.2, rough=0.3)
style("soot", kind="plain", a="#1D1A18", b="#100E0D", under="#37312C", wear=0.3, rough=0.95, bump=0.3, dust=0.1)
style("pan_black", like="iron_cast", a="#1E1D1D", b="#141313", under="#4A4745", rust=0.12, rough=0.5)
style("slab", like="concrete", a="#9A958A", b="#78736A", dust=0.3)
style("dirt", kind="plain", a="#6B5840", b="#4A3C2B", under="#8A7558", wear=0.4, rough=0.98, bump=0.9, dust=0.2)
style("stone", kind="plain", a="#7F7A70", b="#5C5850", under="#A39D90", wear=0.4, rough=0.95, bump=0.6)
style("burlap", like="cloth_canvas", a="#A88C5E", b="#866C45", under="#C4AB7E", bump=0.5)
style("cloth_red", like="cloth_canvas", a="#A8443A", b="#82332C", under="#C9857A")
style("cloth_blue", like="cloth_canvas", a="#5F7E98", b="#476178", under="#9DB2C2")
style("cloth_white", like="cloth_canvas", a="#CFC8B6", b="#AFA792", under="#E4DFD1")
style("glass_green", kind="plain", a="#5E7F62", b="#46634B", under="#9DB89F", wear=0.15, rough=0.12, bump=0.02, streaks=0.3)
style("glass_brown", like="glass_green", a="#5A3417", b="#3F2410", under="#8E6238")
style("glass_clear", like="glass_green", a="#B9C7BF", b="#9BABA3", under="#DCE5E0")
style("bulb", like="glass_green", a="#FFF0C4", b="#F6DD9E", under="#FFF6DC", streaks=0.0, grime=0.2)
style("label", kind="plain", a="#C9B893", b="#A8966E", under="#E3D7BA", wear=0.4, rough=0.9, bump=0.1)
style("hose", like="rubber", a="#C4602A", b="#9A4A20", under="#D99468")
style("plastic_red", like="plastic_orange", a="#B5352B", b="#8F2820", under="#C9685C", wear=0.35)
style("flesh", kind="plain", a="#D9907C", b="#B85F52", under="#EBC1B2", wear=0.3, rough=0.4, bump=0.15, dust=0.0, streaks=0.1, grime=0.3)
style("dry_flesh", kind="plain", a="#C99A62", b="#9C6B3C", under="#E3C08C", wear=0.3, rough=0.6, bump=0.4, dust=0.0, grime=0.6)
style("dry_skin", kind="plain", a="#7F6B50", b="#574936", under="#B59C74", wear=0.4, rough=0.5, bump=0.4, dust=0.0)
style("fish_silver", kind="plain", a="#8FA0A6", b="#5D7078", under="#C9D3D5", wear=0.3, rough=0.25, bump=0.15, dust=0.0, streaks=0.0)
style("potato", kind="plain", a="#A98552", b="#7F613A", under="#C7A878", wear=0.3, rough=0.85, bump=0.3, dust=0.2)
style("onion", kind="plain", a="#B5692E", b="#8E4A22", under="#D9A468", wear=0.2, rough=0.4, bump=0.1, dust=0.1)
style("tomato", kind="plain", a="#B8301F", b="#8E2318", under="#D9694E", wear=0.05, rough=0.25, bump=0.02, dust=0.1)
style("leaf", kind="plain", a="#6E8F45", b="#4C6B30", under="#A5B97C", wear=0.3, rough=0.6, bump=0.3, dust=0.1)
style("coal_dead", kind="plain", a="#2A2725", b="#151312", under="#57524D", wear=0.35, rough=0.92, bump=0.6, dust=0.0, streaks=0.0)
style("coal_glow", kind="plain", a="#241C19", b="#120E0C", under="#4A4038", wear=0.2, rough=0.9, bump=0.6, dust=0.0, streaks=0.0, grime=0.1)
style("ember_ash", like="ash", a="#6E6862", b="#3B3632", dust=0.0, streaks=0.0)
style("carve", kind="plain", a="#2B1F15", b="#1C140D", under="#3E2E20", wear=0.1, rough=0.95)
style("scar", kind="plain", a="#C9AE84", b="#A98E66", under="#DCC6A2", wear=0.1, rough=0.95, dust=0.0)
style("branch", like="wood_weathered", a="#7E6A50", b="#54442F", under="#A98C64", bump=0.8)


def T(x, y, z):
    return Matrix.Translation((x, y, z))


def axes(x, y, z):
    """Rotation whose local axes point along the given world vectors."""
    return Matrix((x, y, z)).transposed().to_4x4()


TO_X = axes((0, 1, 0), (0, 0, 1), (1, 0, 0))   # local x -> Y, y -> Z, z -> X: standing in a wall that looks at +X
TO_Y = axes((1, 0, 0), (0, 0, 1), (0, -1, 0))  # local x -> X, y -> Z, z -> -Y


def circle(r, n, z=0.0, start=0.0):
    return [(r * math.cos(start + 2 * PI * k / n), r * math.sin(start + 2 * PI * k / n), z) for k in range(n)]


class Kit(Asset):
    """Asset with a movable frame (so that a mug or a pallet can be placed as a whole) and a few more part shapes."""

    frame = Matrix.Identity(4)
    lod = 1.0  # scales the segment counts of round parts

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None):
        r = rot.to_4x4() if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix().to_4x4()
        super().add(tmp, mat, (0, 0, 0), self.frame @ Matrix.Translation(Vector(loc)) @ r, smooth, pc)

    @contextlib.contextmanager
    def at(self, loc=(0, 0, 0), rot=(0, 0, 0)):
        old = self.frame
        r = rot.to_4x4() if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix().to_4x4()
        self.frame = old @ Matrix.Translation(Vector(loc)) @ r
        yield
        self.frame = old

    def u(self, a, b):
        return self.rng.uniform(a, b)

    def beam(self, p0, p1, w, t, mat, up=(0, 0, 1), **kw):
        """Box from point to point: w = width across, t = thickness along `up`."""
        p0, p1 = Vector(p0), Vector(p1)
        x = (p1 - p0).normalized()
        y = Vector(up).cross(x).normalized()
        self.box(((p1 - p0).length, w, t), (p0 + p1) * 0.5, mat, rot=axes(x, y, x.cross(y)), **kw)

    def lathe(self, profile, loc, mat, rot=(0, 0, 0), segs=24):
        super().lathe(profile, loc, mat, rot, max(9, round(segs * self.lod)))

    def tube(self, pts, r, mat, segs=10, closed=False, smooth_path=0):
        super().tube(pts, r, mat, max(min(segs, 4), round(segs * self.lod)), closed, smooth_path)

    def nail(self, loc, normal=(0, 0, 1), r=0.007, mat="steel_rusty"):
        """Nail head, without the hidden bottom."""
        q = Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix()
        t = bmesh.new()
        n = 5 if self.lod == 1 else 4
        lo, hi = ([t.verts.new(c) for c in circle(k * r, n, z)] for k, z in ((1.0, -0.0025), (0.7, 0.0025)))
        for k in range(n):
            t.faces.new((lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k]))
        t.faces.new(hi)
        self.add(t, mat, loc, q)

    def faint(self):
        """The face added last is never seen (the bottom of a slab): hardly any texture for it."""
        self.bm.faces.ensure_lookup_table()
        self.bm.faces[-1][self.td] = 0.08

    def shell(self, fn, nu, nv, th, mat, loc=(0, 0, 0), rot=(0, 0, 0), hole=None, smooth=True):
        """Thin solid skin on fn(u, v), u and v from 0 to 1. hole(u, v) -> True leaves that cell out."""
        g = [[Vector(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
        t, lay = bmesh.new(), []
        for s in (0.5, -0.5):
            rows = []
            for j in range(nv + 1):
                row = []
                for i in range(nu + 1):
                    du = g[j][min(i + 1, nu)] - g[j][max(i - 1, 0)]
                    dv = g[min(j + 1, nv)][i] - g[max(j - 1, 0)][i]
                    n = du.cross(dv)
                    row.append(t.verts.new(g[j][i] + (n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))) * s * th))
                rows.append(row)
            lay.append(rows)
        cells_ = [(i, j) for i in range(nu) for j in range(nv) if not (hole and hole((i + 0.5) / nu, (j + 0.5) / nv))]
        keep = set(cells_)
        for i, j in cells_:
            for lv in lay:
                t.faces.new((lv[j][i], lv[j][i + 1], lv[j + 1][i + 1], lv[j + 1][i])).smooth = smooth
            for (di, dj), (a, b) in (((0, -1), ((i, j), (i + 1, j))), ((0, 1), ((i, j + 1), (i + 1, j + 1))),
                                     ((-1, 0), ((i, j), (i, j + 1))), ((1, 0), ((i + 1, j), (i + 1, j + 1)))):
                if (i + di, j + dj) not in keep:
                    t.faces.new((lay[0][a[1]][a[0]], lay[0][b[1]][b[0]], lay[1][b[1]][b[0]], lay[1][a[1]][a[0]]))
        for v in [v for v in t.verts if not v.link_faces]:
            t.verts.remove(v)
        self.add(t, mat, loc, rot)

    def tin(self, w, l, loc, mat, rot=(0, 0, 0), rows=2, bent=0.0, fold=0.0, hole=None, pitch=0.15, amp=0.02):
        """Corrugated sheet, w across the waves. bent: corners curl up; fold: one corner bent far up; hole: (x, y, radius)."""
        ph = self.u(0, 6)

        def fn(u, v):
            x, y = (u - 0.5) * w, (v - 0.5) * l
            z = amp * math.sin(2 * PI * x / pitch) + 0.004 * math.sin(ph + 2.2 * x + 1.4 * y)
            z += bent * abs(2 * u - 1) ** 5 * abs(2 * v - 1) ** 3 + fold * max(0.0, (u + v - 1.55) / 0.45) ** 1.5
            return x, y, z

        def out(u, v):
            x, y = (u - 0.5) * w - hole[0], (v - 0.5) * l - hole[1]
            return math.hypot(x, y) < hole[2] * (1 + 0.5 * noise.noise((x * 9, y * 9, ph)))
        n = int(round(w / pitch * 4))  # four steps a wave; smooth shading rounds them
        if not hole:
            return self.shell(fn, n, rows, 0.0016, mat, loc, rot)
        c, d = hole[1] / l + 0.5, hole[2] * 1.3 / l
        vs = [0.0] + [c + d * (k / 3 - 1) for k in range(7)] + [1.0]  # rows only where the hole is
        at = lambda v: vs[int(v * 8)] + (vs[min(8, int(v * 8) + 1)] - vs[int(v * 8)]) * (v * 8 - int(v * 8))
        self.shell(lambda u, v: fn(u, vs[round(v * 8)]), n, 8, 0.0016, mat, loc, rot, hole=lambda u, v: out(u, at(v)))

    def loft(self, rings, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True):
        """Closed skin through rings of points (all the same count), flat caps."""
        t = bmesh.new()
        R = [[t.verts.new(p) for p in r] for r in rings]
        n = len(R[0])
        for A, B in zip(R, R[1:]):
            for k in range(n):
                t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k])).smooth = smooth
        t.faces.new(R[0])
        t.faces.new(R[-1])
        self.add(t, mat, loc, rot)

    def limb(self, p0, p1, r0, r1, mat="branch", wob=0.015, n=6, segs=9):
        """A grown branch or log: crooked, knotty, thinner at the end."""
        p0, p1 = Vector(p0), Vector(p1)
        d = (p1 - p0).normalized()
        x = d.orthogonal().normalized()
        y, sd, rings, run = d.cross(x), self.u(0, 99), [], {}
        t = bmesh.new()
        for j in range(n + 1):
            f = j / n
            c = p0.lerp(p1, f) + (x * noise.noise((sd, f * 2.5, 0)) + y * noise.noise((sd, f * 2.5, 7))) * wob * 2 * max(0.0, math.sin(PI * f)) ** 0.5
            row = []
            for k in range(segs):
                a = 2 * PI * k / segs
                r = (r0 + (r1 - r0) * f) * (1 + 0.22 * noise.noise((sd + math.cos(a), math.sin(a), f * 7)))
                v = t.verts.new(c + (x * math.cos(a) + y * math.sin(a)) * r)
                run[v] = (f * (p1 - p0).length, r * math.cos(a), r * math.sin(a))
                row.append(v)
            rings.append(row)
        for A, B in zip(rings, rings[1:]):
            for k in range(segs):
                t.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k])).smooth = True
        t.faces.new(rings[0])
        t.faces.new(rings[-1])
        self.add(t, mat, pc=lambda v: run[v])

    def prism(self, pts, th, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0):
        """Flat outline (x, y) given a thickness along z."""
        t = bmesh.new()
        lo, hi = ([t.verts.new((x, y, z)) for x, y in pts] for z in (-th / 2, th / 2))
        n = len(pts)
        for k in range(n):
            t.faces.new((lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k]))
        t.faces.new(lo)
        t.faces.new(hi)
        if bevel:
            bmesh.ops.bevel(t, geom=list(t.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
        self.add(t, mat, loc, rot)

    def lump(self, r, loc, mat, scale=(1, 1, 1), sub=1, rough=0.25, smooth=False, rot=None):
        """Stone, coal, potato. sub 0: 20 triangles, 1: 80."""
        t = bmesh.new()
        bmesh.ops.create_icosphere(t, subdivisions=sub + 1, radius=r)
        sd = self.u(0, 99)
        for v in t.verts:
            v.co *= 1 + rough * 1.6 * noise.noise(v.co / r * 1.1 + Vector((sd, 0, 0)))
            v.co = Vector([v.co[i] * scale[i] for i in range(3)])
        self.add(t, mat, loc, rot or (0, 0, self.u(0, 6)), smooth=smooth)

    def lash(self, c, axis, r, turns=3, rr=0.006, mat="rope", pitch=2.1):
        """Rope wound round a joint."""
        q = Vector((0, 0, 1)).rotation_difference(Vector(axis)).to_matrix()
        self.tube([Vector(c) + q @ Vector((r * math.cos(k * 2 * PI / 7), r * math.sin(k * 2 * PI / 7), (k / 7 - turns / 2) * rr * pitch)) for k in range(turns * 7 + 1)], rr, mat, segs=4)

    def hollow(self, prof, mat, n=20, dent=0.0, h=1.0):
        """Like lathe(), but with one dent in the side."""
        sd, t, rings, n = self.u(0, 6), bmesh.new(), [], max(9, round(n * self.lod))
        for rr, z in prof:
            if rr == 0:
                rings.append([t.verts.new((0, 0, z))])
                continue
            row = []
            for k in range(n):
                a = 2 * PI * k / n
                d = rr * (1 - dent * max(0.0, math.cos(a - sd)) ** 5 * math.sin(PI * min(1.0, 0.1 + 0.8 * z / h)))
                row.append(t.verts.new((d * math.cos(a), d * math.sin(a), z)))
            rings.append(row)
        for A, B in zip(rings, rings[1:]):
            for k in range(n):
                vs = list(dict.fromkeys((A[k % len(A)], A[(k + 1) % n % len(A)], B[(k + 1) % n % len(B)], B[k % len(B)])))
                if len(vs) > 2:
                    t.faces.new(vs).smooth = True
        self.add(t, mat)

    # ---- kitchen clutter, each standing on its own z = 0 ------------------------------------------------------------
    def plate(self, r=0.115, mat="enamel_white", rim="paint_blue", segs=18):
        self.lathe([(0, 0.0), (r * 0.6, 0.0), (r, 0.018), (r, 0.0205), (r * 0.6, 0.0035), (0, 0.0035)], (0, 0, 0), mat, segs=segs)
        if rim:
            self.tube(circle(r, segs, 0.0195), 0.0028, rim, segs=5, closed=True)

    def mug(self, r=0.041, h=0.08, mat="enamel_white", rim="paint_blue", segs=14):
        self.lathe([(0, 0), (r * 0.93, 0), (r, 0.006), (r, h), (r - 0.003, h), (r - 0.003, 0.006), (0, 0.005)], (0, 0, 0), mat, segs=segs)
        self.tube(circle(r, segs, h), 0.0025, rim, segs=5, closed=True)
        self.tube([(r - 0.002, 0, h * 0.82), (r + 0.024, 0, h * 0.78), (r + 0.026, 0, h * 0.4), (r - 0.002, 0, h * 0.25)], 0.004, rim, segs=6, smooth_path=2)

    def can(self, r=0.038, h=0.11, mat="tin_clean", label=None, open_=False, dent=0.0):
        prof = [(0, 0.001), (r, 0), (r * 1.03, 0.003), (r, 0.006), (r, h * 0.35), (r * 0.98, h * 0.4), (r, h * 0.45), (r * 0.98, h * 0.55), (r, h * 0.6), (r, h - 0.006), (r * 1.03, h - 0.003), (r, h)]
        if label:  # the paper hides the rings
            prof = prof[:4] + prof[9:]
        prof += [(r - 0.003, h - 0.001), (r - 0.003, 0.004), (0, 0.004)] if open_ else [(r - 0.003, h - 0.004), (0, h - 0.004)]
        self.hollow(prof, mat, 16, dent if not label else 0.0, h)
        if label:
            self.lathe([(r * 1.002, h * 0.12), (r * 1.03, h * 0.13), (r * 1.03, h * 0.87), (r * 1.002, h * 0.88)], (0, 0, 0), label, segs=16)
        if open_:  # the lid still hangs on
            self.cyl(r * 0.93, 0.0015, (-r * 1.05 - r * 0.3, 0, h + r * 0.85), mat, rot=(0, 1.25, 0), segs=14)

    def jar(self, r=0.045, h=0.13, glass="glass_clear", fill=None, lid="paint_red"):
        self.lathe([(0, 0), (r * 0.9, 0), (r, 0.01), (r, h * 0.74), (r * 0.8, h * 0.86), (0, h * 0.86)], (0, 0, 0), glass, segs=16)
        if fill:  # what is inside shows as a coloured band
            self.lathe([(r * 1.0, 0.012), (r * 1.012, 0.014), (r * 1.012, h * 0.55), (r * 1.0, h * 0.56)], (0, 0, 0), fill, segs=16)
        self.lathe([(0, h * 0.85), (r * 0.86, h * 0.85), (r * 0.88, h * 0.86), (r * 0.88, h * 0.98), (r * 0.82, h), (0, h)], (0, 0, 0), lid, segs=16)

    def bottle(self, r=0.034, h=0.25, mat="glass_brown", label="label", stop=True):
        self.lathe([(0, 0), (r * 0.9, 0), (r, 0.008), (r, h * 0.56), (r * 0.85, h * 0.66), (r * 0.42, h * 0.78), (r * 0.38, h * 0.95), (r * 0.46, h * 0.955), (r * 0.46, h), (r * 0.3, h), (r * 0.28, h * 0.9), (0, h * 0.9)], (0, 0, 0), mat, segs=16)
        if label:
            self.lathe([(r, h * 0.2), (r * 1.02, h * 0.205), (r * 1.02, h * 0.45), (r, h * 0.455)], (0, 0, 0), label, segs=16)
        if stop:
            self.cyl(r * 0.3, 0.03, (0, 0, h + 0.005), "burlap", segs=8, r2=r * 0.36)

    def pot(self, r=0.12, h=0.15, mat="alu", lid=False, dent=0.07):
        self.hollow([(0, 0), (r * 0.9, 0), (r * 0.98, 0.012), (r, h * 0.5), (r, h), (r * 1.05, h + 0.003), (r * 1.04, h + 0.006), (r - 0.004, h + 0.003), (r - 0.004, 0.012), (0, 0.006)], mat, 22, dent, h)
        for s in (1, -1):
            self.tube([(-0.035, s * r * 0.99, h * 0.78), (-0.03, s * (r + 0.03), h * 0.8), (0.03, s * (r + 0.03), h * 0.8), (0.035, s * r * 0.99, h * 0.78)], 0.0045, mat, segs=6, smooth_path=2)
            for x in (-0.035, 0.035):
                self.cyl(0.009, 0.006, (x, s * r * 0.97, h * 0.78), mat, rot=(PI / 2, 0, 0), segs=8)
        if lid:
            with self.at((0.006, 0.0, h + 0.004), (0.03, 0.015, 0)):
                self.lathe([(0, 0.004), (r * 1.0, 0), (r * 1.04, 0.002), (r * 1.03, 0.006), (r * 0.7, 0.022), (0, 0.03)], (0, 0, 0), mat, segs=22)
                self.lathe([(0, 0.028), (0.008, 0.028), (0.007, 0.042), (0.017, 0.048), (0.015, 0.06), (0, 0.063)], (0, 0, 0), "wood_charred", segs=12)

    def frying_pan(self, r=0.15, mat="pan_black", handle=0.0):
        """Bottom at z = 0, inner bottom at z = 0.005. handle: direction angle."""
        b = r * 0.82
        self.lathe([(0, 0), (b, 0), (b + 0.006, 0.004), (r, 0.042), (r + 0.004, 0.044), (r + 0.002, 0.047), (r - 0.004, 0.044), (b, 0.007), (b - 0.008, 0.005), (0, 0.005)], (0, 0, 0), mat, segs=26)
        with self.at((0, 0, 0), (0, 0, handle)):
            self.box((0.06, 0.03, 0.005), (r + 0.015, 0, 0.034), mat, rot=(0, -0.25, 0), bevel=0.0015)
            for y in (-0.008, 0.008):
                self.nail((r - 0.007, y, 0.034), (-1, 0, 0.3), 0.005, "steel")
            self.beam((r + 0.03, 0, 0.037), (r + 0.205, 0, 0.065), 0.024, 0.012, mat, bevel=0.004, segs=2 if self.lod == 1 else 1)
            self.tube([(r + 0.215 + p[0], p[1], 0.0668) for p in circle(0.011, 8)], 0.0035, mat, segs=5, closed=True)

    def pallet(self, L=1.2, W=0.8, H=0.144, mat="wood_pale", boards=6, broken=()):
        """Deck boards along x on three stringers; base on z = 0."""
        t = 0.018
        for x in (-L / 2 + 0.05, 0, L / 2 - 0.05):
            self.box((0.08, W, H - 2 * t), (x, 0, H / 2), mat, bevel=0.005 if self.lod == 1 else 0)
        pitch, cuts = W / boards, 2 if self.lod == 1 else 0
        for i in range(boards):
            y = -W / 2 + pitch * (i + 0.5)
            w = pitch * self.u(0.72, 0.86)
            if i in broken:
                self.box((L * 0.6, w, t), (-L * 0.2, y, H - t / 2), mat, rot=(0, 0, self.u(-0.02, 0.02)), bevel=0.003)
            else:
                self.box((L + self.u(-0.015, 0.015), w, t), (0, y, H - t / 2), mat, rot=(0, 0, self.u(-0.01, 0.01)), bevel=0.003, warp=0.002 if cuts else 0, cuts=cuts)
            for x in (-L / 2 + 0.05, 0, L / 2 - 0.05):
                if not (i in broken and x > 0):
                    self.nail((x + self.u(-0.02, 0.02), y + self.u(-0.02, 0.02), H + 0.001), r=0.006)
        for y in (-W / 2 + 0.05, 0, W / 2 - 0.05):
            self.box((L, 0.095, t), (0, y, t / 2), mat, bevel=0.003 if cuts else 0)

    def cinder(self, L=0.39, W=0.19, H=0.19, mat="concrete"):
        for s in (1, -1):
            self.box((L, 0.033, H), (0, s * (W / 2 - 0.0165), H / 2), mat, bevel=0.005)
        for x in (-L / 2 + 0.0165, 0, L / 2 - 0.0165):
            self.box((0.033, W - 0.06, H * 0.985), (x, 0, H / 2), mat, bevel=0.0)

    def crate(self, L, W, H, mat="wood_pale", slats=3, t=0.011):
        """Open wooden crate, base on z = 0."""
        for sx in (1, -1):
            for sy in (1, -1):
                self.box((0.03, 0.03, H - 0.004), (sx * (L / 2 - t - 0.015), sy * (W / 2 - t - 0.015), H / 2), mat, bevel=0.003)
        h = H / slats
        for i in range(slats):
            z = h * (i + 0.5)
            for s in (1, -1):
                self.box((L, t, h * self.u(0.74, 0.86)), (0, s * (W / 2 - t / 2), z), mat, rot=(0, self.u(-0.012, 0.012), 0), bevel=0.0025, warp=0.002, cuts=2)
                self.box((t, W - 2 * t - 0.001, h * self.u(0.74, 0.86)), (s * (L / 2 - t / 2), 0, z), mat, rot=(self.u(-0.012, 0.012), 0, 0), bevel=0.0025)
                for e in (1, -1):
                    self.nail((e * (L / 2 - 0.022), s * (W / 2 + 0.001), z + self.u(-0.01, 0.01)), (0, s, 0), 0.0045)
        n = max(3, int(W / 0.1))
        for i in range(n):
            self.box((L - 0.03, W / n * 0.85, t), (0, -W / 2 + W / n * (i + 0.5), t / 2), mat, bevel=0.002)

    def rag(self, w, h, mat, seed=0.0, back=0.35):
        """Cloth over a line that runs along local x at z = 0; hangs on the -y and the +y side of it."""
        def fn(u, v):
            s = v * (1 + back) - back  # behind the line first, then down the front
            z = -abs(s) * h * (1 + 0.06 * math.sin(7 * u + seed))
            k = min(1.0, abs(s) * 4)
            y = (0.008 if s > 0 else -0.008) * min(1, abs(s) * 12) + k * (0.018 * math.sin(u * 13 + seed) + 0.01 * math.sin(u * 29 + 2 * seed))
            return (u - 0.5) * w * (1 - 0.12 * k) + 0.02 * k * math.sin(3 * u + seed), y * 0.9, z + (0.004 if abs(s) < 0.02 else 0)
        self.shell(fn, round(14 * self.lod), round(8 * self.lod), 0.003, mat)

    def bucket(self, r=0.14, h=0.25, mat="tin"):
        self.lathe([(0, 0.01), (r * 0.74, 0.01), (r * 0.75, 0), (r * 0.78, 0), (r * 0.86, h * 0.45), (r * 0.875, h * 0.47), (r * 0.87, h * 0.5), (r, h), (r + 0.006, h + 0.003), (r, h + 0.006), (r - 0.004, h), (r * 0.76, 0.02), (0, 0.02)], (0, 0, 0), mat, segs=20)
        self.tube([((r + 0.006) * math.sin(t) * 0.99, -(r + 0.004) * math.cos(t), h * 0.93 + 0.012 * math.sin(t)) for t in [k * PI / 8 for k in range(9)]], 0.003, "steel", segs=5)  # bail, folded down
        for s in (1, -1):
            self.box((0.025, 0.005, 0.03), (0, s * (r * 0.985), h * 0.93), mat, bevel=0.001)

    def sack(self, w, d, h, mat="burlap", seed=0.0, tied=True, n=30):
        """A filled sack standing on z = 0, with a tied neck (or open)."""
        prof = [(0.0, 0.80), (0.06, 0.97), (0.15, 1.04), (0.25, 1.06), (0.38, 1.04), (0.5, 1.0), (0.62, 0.94), (0.72, 0.84), (0.80, 0.70), (0.86, 0.50), (0.92, 0.24), (1.0, 0.42)]
        if not tied:
            prof = [(0.0, 0.80), (0.06, 0.97), (0.15, 1.04), (0.25, 1.06), (0.38, 1.05), (0.5, 1.02), (0.62, 0.99), (0.75, 0.95), (0.88, 0.91), (1.0, 0.88)]

        def p(f, s, t):
            c, q = math.cos(t), math.sin(t)
            s *= 1 + (0.030 + 0.085 * max(0.0, f - 0.45)) * math.sin(9 * t + 3 * math.sin(2 * t + seed)) + 0.05 * noise.noise((c * 3, q * 3 + seed, f * 9))
            return (w / 2 * s * math.copysign(abs(c) ** 0.75, c) * (1 + 0.1 * noise.noise((c * 1.5 + seed, q * 1.5, f * 3))),
                    d / 2 * s * math.copysign(abs(q) ** 0.75, q) * (1 + 0.14 * noise.noise((c * 2, q * 2 + seed, f * 4))), h * f)
        self.loft([[p(f, s, 2 * PI * k / n) for k in range(n)] for f, s in prof], mat)
        if tied:
            self.lash((0, 0, h * 0.92), (0, 0, 1), max(w, d) * 0.125, 2, 0.005)

    def onion(self, r=0.034, segs=12):
        self.lathe([(0, -r * 0.94), (r * 0.6, -r * 0.85), (r, -r * 0.2), (r * 0.87, r * 0.42), (r * 0.35, r * 0.84), (r * 0.12, r * 1.5), (0, r * 1.5)], (0, 0, 0), "onion", segs=segs)


# ---- paint on top of the kit's materials ----------------------------------------------------------------------------
def overlay(mat, colour, mask):
    """mask(n, pos) builds nodes and returns a 0..1 socket: there the material turns into `colour`."""
    nt = kit._material(mat).node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    geo = next(x for x in nt.nodes if x.type == "NEW_GEOMETRY")

    def n(t, ins=None, out=0, **props):
        x = nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            if hasattr(v, "is_output"):
                nt.links.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x.outputs[out]
    f = mask(n, geo.outputs["Position"])
    x = nt.nodes.new("ShaderNodeMix")
    x.data_type = "RGBA"
    cols = [i for i in x.inputs if i.type == "RGBA"]
    nt.links.new(f, x.inputs[0])
    nt.links.new(bs.inputs["Base Color"].links[0].from_socket, cols[0])
    cols[1].default_value = lin(colour)
    nt.links.new(next(o for o in x.outputs if o.type == "RGBA"), bs.inputs["Base Color"])


def soot(mat, centre, radius, strength=0.92, colour="#120F0D"):
    def mask(n, pos):
        d = n("ShaderNodeVectorMath", {0: pos, 1: centre}, "Value", operation="DISTANCE")
        w = n("ShaderNodeMath", {0: n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 2.2 / radius, "Detail": 6.0}), 1: radius * 1.1}, operation="MULTIPLY")
        s = n("ShaderNodeMath", {0: d, 1: w}, operation="ADD")
        return n("ShaderNodeMapRange", {"Value": s, "From Min": radius * 1.5, "From Max": radius * 0.7, "To Max": strength})
    overlay(mat, colour, mask)


def cracks(mat, scale=1.6, width=0.012, colour="#3A342C", strength=0.8):
    def mask(n, pos):
        w = n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 5.0, "Detail": 6.0}, "Color")
        p = n("ShaderNodeVectorMath", {0: pos, 1: n("ShaderNodeVectorMath", {0: w, 1: (0.22, 0.22, 0.22)}, operation="MULTIPLY")}, operation="ADD")
        e = n("ShaderNodeTexVoronoi", {"Vector": p, "Scale": scale}, feature="DISTANCE_TO_EDGE")
        some = n("ShaderNodeMapRange", {"Value": n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 0.9}), "From Min": 0.44, "From Max": 0.56})
        return n("ShaderNodeMath", {0: n("ShaderNodeMapRange", {"Value": e, "From Min": width, "From Max": 0.0, "To Max": strength}), 1: some}, operation="MULTIPLY")
    overlay(mat, colour, mask)


def weave(mat, pitch=0.014, colour="#54401F", strength=0.65):
    """Coarse threads of sack cloth."""
    def mask(n, pos):
        out = None
        for d in ((1.0, 1.0, 0.0), (0.0, 0.0, 1.0)):
            k = n("ShaderNodeVectorMath", {0: pos, 1: d}, "Value", operation="DOT_PRODUCT")
            w = n("ShaderNodeMath", {0: n("ShaderNodeMath", {0: k, 1: 2 * PI / pitch}, operation="MULTIPLY")}, operation="SINE")
            out = w if out is None else n("ShaderNodeMath", {0: out, 1: w}, operation="MAXIMUM")
        return n("ShaderNodeMapRange", {"Value": out, "From Min": 0.45, "From Max": 1.0, "To Max": strength})
    overlay(mat, colour, mask)


def look(name, eye, target, lens=35):
    """One more picture, from an eye point (shoot() only knows a direction)."""
    d = Vector(eye) - Vector(target)
    r = d.length * 13.5 / lens / math.sqrt(3)
    shoot("SM_Dorm_Kitchen_" + name, ((-r, -r, -r), (r, r, r)), tuple(d), lens=lens, target=target)


# ---- broken concrete --------------------------------------------------------------------------------------------------
def cells(rng, hx, hy, n, gap, relax=3):
    """Voronoi cells of the rectangle +-hx, +-hy, shrunk by gap / 2: list of (polygon, centre)."""
    P = [Vector((rng.uniform(-hx, hx), rng.uniform(-hy, hy))) for _ in range(n)]
    for step in range(relax + 1):
        out = []
        for i, p in enumerate(P):
            poly = [Vector(c) for c in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
            for j, q in enumerate(P):
                if i == j:
                    continue
                d = (q - p).normalized()
                lim = (p + q).dot(d) / 2 - (gap / 2 if step == relax else 0)
                new = []
                for a, b in zip(poly, poly[1:] + poly[:1]):
                    da, db = a.dot(d) - lim, b.dot(d) - lim
                    if da <= 0:
                        new.append(a)
                    if da * db < 0:
                        new.append(a.lerp(b, da / (da - db)))
                poly = new
            out.append((poly, sum(poly, Vector((0, 0))) / len(poly)))
        P = [c for _, c in out]
    return out


def crosses(pts):
    """Does this closed outline cut itself?"""
    n = len(pts)
    E = [(pts[i].to_2d(), pts[(i + 1) % n].to_2d()) for i in range(n)]
    return any(intersect_line_line_2d(*E[i], *E[j]) for i in range(n) for j in range(i + 2, n) if (j + 1) % n != i)


def slab_piece(a, poly, c, z1, mat, hx, hy, step=0.22, jit=0.035, rim=0.05, tilt=0.0, bevel=0.01):
    """One broken slab from z = 0 up to z1: neighbours share the same jagged line, the outer edge is chipped inwards."""
    for calm in (1.0, 0.6, 0.3, 0.1, 0.0):  # a small or sharp piece gets a calmer outline
        pts = []
        for p, q in zip(poly, poly[1:] + poly[:1]):
            m = max(1, round((q - p).length / step))
            for k in range(m):
                s = p.lerp(q, k / m)
                v = noise.noise_vector((s.x * 2.6, s.y * 2.6, 3.3)) + 0.5 * noise.noise_vector((s.x * 8, s.y * 8, 1.3))
                w = Vector((v.x, v.y)) * jit * calm
                for ax, lim in ((0, hx), (1, hy)):
                    if abs(abs(s[ax]) - lim) < 1e-4:
                        w[ax] = -math.copysign(calm * rim * (abs(noise.noise((s.x * 1.1, s.y * 1.1, 9.0))) * 1.6 + abs(noise.noise((s.x * 5, s.y * 5, 4.0))) * 0.3), s[ax])
                        w[ax] = max(-0.4 * abs(s[ax] - c[ax]), min(0.4 * abs(s[ax] - c[ax]), w[ax]))  # a small piece must not fold over
                pts.append(s + w)
        inner = [s + (c - s).normalized() * bevel * 1.5 for s in pts]
        if not crosses(pts) and not crosses(inner):
            break
    tx, ty = a.u(-tilt, tilt), a.u(-tilt, tilt)
    t = bmesh.new()
    rows = [[], [], []]
    for s in pts:
        z = z1 + (s.x - c.x) * tx + (s.y - c.y) * ty
        b = bevel * (a.u(0.6, 1.2) if a.rng.random() > 0.12 else a.u(1.5, 2.4))
        e = s + (c - s).normalized() * b * 1.3
        rows[0].append(t.verts.new((s.x, s.y, 0)))
        rows[1].append(t.verts.new((s.x, s.y, max(0.004, z - b * 0.8))))
        rows[2].append(t.verts.new((e.x, e.y, z)))
    n = len(pts)
    for A, B in zip(rows, rows[1:]):
        for k in range(n):
            t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]))
    t.faces.new(rows[2])
    t.faces.new(rows[0])
    a.add(t, mat)
    a.faint()


# ---- 1. the shack -------------------------------------------------------------------------------------------------------
def Shack(tex):
    a = Kit("SM_Dorm_Kitchen_Shack", seed=11)
    S, ang = 0.10, math.atan(0.10)

    def rp(x, y, h=0.0):  # a point h above the underside of the rafters
        return Vector((x, y, 2.79 + S * x + h))
    roof = Euler((0, -ang, 0)).to_matrix().to_4x4()
    woods = ("wood_weathered", "wood_pale", "wood_dark", "wood_weathered")

    # floor
    a.lod = 0.6
    a.density = 0.2
    a.box((5.40, 6.80, 0.044), (0, 0, 0.0225), "dirt", bevel=0)
    a.density = 0.9
    for poly, c in cells(a.rng, 2.8, 3.5, 9, 0.012):
        slab_piece(a, poly, c, 0.06, "slab", 2.8, 3.5, step=0.36, rim=0.06)

    # posts: timber, log, pipe, whatever was there
    for (x, y, kind, h) in ((-2.6, -3.3, "sq", 2.43), (-2.6, -1.1, "sq2", 2.43), (-2.6, 1.1, "log", 2.43), (-2.6, 3.3, "sq", 2.43),
                            (0, -3.3, "log", 2.79), (0, 3.3, "pipe", 2.79), (2.55, -3.3, "log2", 2.905), (2.55, 3.3, "pipe", 2.905)):
        if kind in ("sq", "sq2"):
            a.box((0.1, 0.1 if kind == "sq" else 0.12, h - 0.06), (x, y, 0.06 + (h - 0.06) / 2), "wood_weathered" if kind == "sq" else "wood_dark", bevel=0.008, warp=0.004, cuts=1)
        elif kind == "pipe":
            a.cyl(0.048, h - 0.06, (x, y, 0.06 + (h - 0.06) / 2), "steel_rusty", segs=16)
            a.box((0.2, 0.2, 0.012), (x, y, 0.066), "steel_rusty", bevel=0.002)
            for sx in (1, -1):
                for sy in (1, -1):
                    a.bolt((x + sx * 0.075, y + sy * 0.075, 0.072), r=0.012)
            a.box((0.16, 0.12, 0.01), (x, y, h - 0.005), "steel_rusty", bevel=0.002)
            a.lathe([(0.048, 1.3), (0.054, 1.305), (0.054, 1.4), (0.048, 1.405)], (x, y, 0), "tin", segs=16)  # sleeve where two pipes meet
        else:
            a.limb((x, y, 0.06), (x, y, h), 0.07 if kind == "log" else 0.085, 0.055 if kind == "log" else 0.07, "wood_weathered", wob=0.012, n=6, segs=12)
            a.lathe([(0.0, 0.06), (0.15, 0.06), (0.135, 0.1), (0.09, 0.125), (0.0, 0.125)], (x, y, 0), "concrete", segs=12)

    # beams: timber at the back, a rusty I-beam over the open front
    a.box((0.1, 4.0, 0.1), (-2.6, -1.6, 2.48), "wood_weathered", bevel=0.007, warp=0.004, cuts=1)
    a.box((0.09, 3.2, 0.1), (-2.6, 2.02, 2.48), "wood_dark", bevel=0.007, warp=0.004, cuts=1)
    I = [(-0.045, -0.07), (0.045, -0.07), (0.045, -0.06), (0.005, -0.056), (0.005, 0.056), (0.045, 0.06), (0.045, 0.07), (-0.045, 0.07), (-0.045, 0.06), (-0.005, 0.056), (-0.005, -0.056), (-0.045, -0.06)]
    a.prism(I, 7.1, "steel_rusty", (2.55, 0, 2.975), TO_Y)
    a.lash((2.55, -3.3, 2.83), (0, 0, 1), 0.082, 4, 0.009)
    for y, s in ((-3.23, 1), (3.25, -1)):  # welded gussets
        a.prism([(0, 0), (0, -0.2), (s * 0.16, 0)], 0.008, "steel_rusty", (2.55, y, 2.905), TO_X)
    for x, y in ((-2.6, -1.1), (-2.6, 1.1)):
        for s in (1, -1):
            a.beam((x + 0.061, y, 2.1), (x + 0.061, y + s * 0.35, 2.46), 0.07, 0.022, "wood_pale", up=(1, 0, 0), bevel=0.003)
            a.nail((x + 0.074, y + s * 0.03, 2.13), (1, 0, 0))
            a.nail((x + 0.074, y + s * 0.32, 2.43), (1, 0, 0))

    # rafters and purlins
    a.density = 0.7
    for i in range(7):
        y = -3.3 + 1.1 * i
        if i == 4:
            a.tube([rp(-2.9, y, 0.06), rp(2.92, y, 0.06)], 0.038, "steel_rusty", segs=12)
            for x in (-2.6, 2.55):
                a.box((0.08, 0.1, 0.024), rp(x, y, 0.011), "wood_dark", rot=roof, bevel=0.003)
        else:
            a.box((5.84 + a.u(-0.1, 0.05), 0.055, 0.11), rp(a.u(-0.03, 0.03), y, 0.055), a.rng.choice(("wood_weathered", "wood_dark", "wood_weathered")), rot=roof, bevel=0.005)
        a.nail(rp(2.5, y + 0.03, 0.02), (0, 1, 0), 0.008)
    for x in (-2.75, -1.4, -0.03, 1.4, 2.75):
        k, m = a.u(-0.9, 0.9), a.rng.choice(("wood_pale", "wood_weathered"))
        a.box((0.07, 3.9 + k, 0.036), rp(x, -3.65 + (3.9 + k) / 2, 0.128), m, rot=roof, bevel=0)
        a.box((0.06, 3.9 - k, 0.036), rp(x + 0.07, 3.65 - (3.9 - k) / 2, 0.128), "wood_weathered", rot=roof, bevel=0)

    # roof sheets: the front row laps over the back one
    a.density = 0.5
    q = Matrix.Rotation(PI / 2, 4, "Z")
    front = Euler((0, -ang + 0.0075, 0)).to_matrix().to_4x4() @ q
    low = ["tin", "steel_rusty", "tin_rust", "tin", "tin_rust", "tin", "steel_rusty", "tin_rust"]
    up = ["tin_rust", "tin", "paint_teal", "tin_rust", "tin", "tin_rust", "tin", "steel_rusty"]
    for i in range(8):
        y, lift = -3.15 + 0.9 * i, 0.005 * (i % 2)
        a.tin(1.05, 3.1, rp(-1.47 + a.u(-0.06, 0.03), y, 0.170 + lift), low[i], roof @ q, rows=2 if i in (0, 5) else 1, bent=0.05 if i in (0, 5) else 0.0)
        a.tin(1.05, 3.08, rp(1.47 + a.u(-0.03, 0.07), y, 0.188 + lift), up[i], front, rows=2 if i in (0, 7) else 1,
              fold=0.10 if i == 7 else 0.0, bent=0.045 if i == 0 else 0.0, hole=(-0.05, -0.35, 0.17) if i == 4 else None)
    # the hole (seen from inside) and its patch, roof nails
    hx, hy = 1.12, 0.50
    a.shell(lambda u, v: ((u - 0.5) * 0.62, (v - 0.5) * 0.56, 0.012 * math.sin(5 * u + 3 * v) + 0.02 * (2 * v - 1) ** 4), 6, 5, 0.002, "paint_yellow", rp(hx, hy, 0.218), roof @ Matrix.Rotation(0.12, 4, "Z"))
    for sx, sy in ((-0.26, -0.22), (0.26, -0.24), (0.27, 0.22), (-0.25, 0.25), (0, 0.24), (0, -0.25)):
        a.bolt(rp(hx + sx, hy + sy, 0.226), r=0.011)
    for x in (-2.75, -1.4, 1.4, 2.75):
        for i in range(8):
            a.nail(rp(x, -3.175 + 0.9 * i + 0.3 * (i % 3 - 1), 0.194 if x < 0 else 0.21), r=0.012)
    # stones and weighted ropes keep it down in the wind
    for x, y, r in ((-2.3, -2.6, 0.13), (-2.2, 1.5, 0.15), (-0.2, -0.8, 0.12), (0.15, 2.5, 0.14), (2.3, -1.5, 0.13), (2.5, 1.8, 0.12), (-2.45, 1.82, 0.09)):
        a.lump(r, rp(x, y, 0.17 + r * 0.62), "stone", (1.15, 0.9, 0.66), smooth=True)
    for x, w in ((-0.75, 0.0), (1.9, 1.0)):
        e = 2.79 + S * x
        a.tube([(x, -3.71, 1.9 + 0.1 * w), (x, -3.70, e - 0.07), rp(x, -3.63, 0.215)] + [rp(x, -3.63 + 1.21 * k, 0.200 + 0.014 * (x > 0) + 0.005 * (k % 2)) for k in range(1, 6)] + [rp(x, 3.63, 0.215), (x, 3.70, e - 0.07), (x, 3.71, 2.0)], 0.009, "rope", segs=6)
        for s, z in ((-1, 1.9 + 0.1 * w), (1, 2.0)):
            a.lump(0.1, (x, s * 3.71, z - 0.07), "stone", (0.9, 0.8, 1.1), sub=1 if s < 0 else 0, smooth=True)
            a.lash((x, s * 3.71, z - 0.06), (0.2, 1, 0), 0.103, 1, 0.008)

    # back wall (-X): planks, tin, a piece of pallet
    a.density = 0.8
    for y0, y1, z, m in ((-3.35, 0.2, 0.36, "wood_weathered"), (0.1, 1.18, 0.33, "wood_dark"), (-3.35, 1.15, 1.22, "wood_pale"), (1.05, 3.35, 1.28, "wood_weathered"), (-3.35, 3.35, 2.12, "wood_weathered")):
        a.box((0.036, y1 - y0, 0.075), (-2.669, (y0 + y1) / 2, z), m, bevel=0.004, warp=0.003, cuts=1)
    y = -3.36
    while y < -1.2:
        w = a.u(0.12, 0.2)
        h0, h1 = a.u(0.08, 0.13), a.u(2.28, 2.5)
        a.box((0.02, w, h1 - h0), (-2.699, y + w / 2, (h0 + h1) / 2), a.rng.choice(woods), rot=(a.u(-0.008, 0.008), 0, 0), bevel=0.003, warp=0.004, cuts=1)
        for z in (0.36, 1.22, 2.12):
            for s in (0.25, 0.75) if z > 1 else (0.5,):
                a.nail((-2.711, y + w * s, z + a.u(-0.015, 0.015)), (-1, 0, 0))
        y += w + a.u(0.006, 0.026)
    a.density = 0.65
    a.tin(1.05, 2.3, (-2.708, -0.62, 1.25), "paint_teal", TO_X, rows=2, bent=-0.03)
    a.tin(1.05, 2.2, (-2.714, 0.28, 1.2), "steel_rusty", TO_X, rows=1)
    a.tin(0.45, 2.2, (-2.72, 0.97, 1.25), "tin_rust", TO_X @ Matrix.Rotation(0.02, 4, "Z"), rows=1)
    a.density = 0.8
    with a.at((-2.715, 2.22, 0.66), TO_X):
        a.pallet(2.0, 1.1, 0.10, "wood_pale", boards=7, broken=(4,))
    z = 1.235
    while z < 2.25:
        h = a.u(0.13, 0.19)
        a.box((0.02, 2.24 + a.u(-0.04, 0.08), h), (-2.699, 2.24 + a.u(-0.02, 0.02), z + h / 2), a.rng.choice(woods), rot=(a.u(-0.01, 0.01), 0, 0), bevel=0.003, warp=0.003, cuts=1)
        for yy in (1.72, 2.62, 3.28):
            a.nail((-2.711, yy, z + h / 2), (-1, 0, 0))
        z += h + a.u(0.006, 0.022)
    for yy in (1.72, 2.62):
        a.box((0.03, 0.07, 0.78), (-2.672, yy, 1.70), "wood_weathered", bevel=0.003)

    # -Y wall: planks nailed to the posts, then tin
    z = 0.09
    while z < 2.28:
        h = a.u(0.13, 0.2)
        a.box((2.72 + a.u(-0.06, 0.1), 0.022, h), (-1.32 + a.u(-0.03, 0.03), -3.364, z + h / 2), a.rng.choice(woods), rot=(0, a.u(-0.008, 0.008), 0), bevel=0.003, warp=0.004, cuts=1)
        for x in (-2.6, 0.0):
            for f in (0.3, 0.7):
                if f < 0.5 or x < 0:
                    a.nail((x + a.u(-0.02, 0.02), -3.377, z + h * f), (0, -1, 0))
        z += h + a.u(0.006, 0.03)
    a.box((0.07, 0.03, 2.2), (-1.35, -3.336, 1.2), "wood_dark", bevel=0.004)
    for z in (0.4, 1.25, 2.15):
        a.box((2.66, 0.036, 0.08), (1.31, -3.366, z), "wood_weathered", bevel=0.004, warp=0.002, cuts=1)
    a.density = 0.65
    a.tin(1.05, 2.25, (0.56, -3.401, 1.24), "tin_rust", TO_Y, rows=1)
    a.tin(1.05, 2.05, (1.46, -3.407, 1.14), "tin", TO_Y, rows=2, bent=0.04)
    a.density = 0.8
    x = 1.99
    while x < 2.6:
        w = a.u(0.13, 0.17)
        h1 = a.u(2.2, 2.45)
        a.box((w, 0.02, h1 - 0.1), (x + w / 2, -3.395, 0.1 + (h1 - 0.1) / 2), a.rng.choice(("wood_weathered", "wood_pale")), rot=(0, a.u(-0.008, 0.008), 0), bevel=0.003, warp=0.003, cuts=1)
        for z in (0.4, 1.25, 2.15):
            a.nail((x + w / 2, -3.407, z), (0, -1, 0))
        x += w + a.u(0.01, 0.03)

    # +Y side: half height
    for i, xc in enumerate((-1.95, -0.72)):
        with a.at((xc, 3.46, 0.57), TO_Y):
            a.pallet(1.2, 0.99, 0.11, ("wood_pale", "wood_weathered")[i], boards=6, broken=(2,) if i else ())
    z = 0.1
    while z < 0.95:
        h = a.u(0.13, 0.19)
        a.box((2.66, 0.022, h), (1.31, 3.365, z + h / 2), a.rng.choice(woods), rot=(0, a.u(-0.01, 0.01), 0), bevel=0.003, warp=0.003, cuts=1)
        for x in (0.75, 1.6):
            a.nail((x, 3.378, z + h / 2), (0, 1, 0))
        z += h + a.u(0.008, 0.03)
    for x in (0.75, 1.6, 2.4, 0.12):
        a.box((0.07, 0.035, 0.98), (x, 3.336, 0.57), "wood_weathered", bevel=0.004)
    a.box((5.3, 0.17, 0.034), (-0.02, 3.4, 1.083), "wood_weathered", bevel=0.006, warp=0.003, cuts=3)
    for x, z in ((0.0, 0.8), (2.55, 0.8), (2.55, 0.35), (0.0, 0.35)):
        a.lash((x, 3.315, z), (0, 0, 1), 0.07, 2, 0.007)

    # ---- on the walls ----
    a.density = 1.25
    sx, sz = -2.43, 1.72  # the shelf on the back wall
    a.box((0.22, 2.5, 0.026), (sx, 0, sz), "wood_pale", bevel=0.004, warp=0.002, cuts=1)
    for y in (-1.1, 1.1):
        a.prism([(0, 0), (0.2, 0), (0.2, -0.025), (0.03, -0.2), (0, -0.2)], 0.028, "wood_dark", (-2.545, y, sz - 0.014), TO_Y, bevel=0.003)
    put = [("jar", -1.1), ("can", -0.96), ("can2", -0.85), ("jar2", -0.7), ("mug", -0.46), ("bottle", 0.12), ("jar", 0.28), ("jar3", 0.48), ("can", 0.62), ("mug2", 0.76), ("bottle2", 0.91), ("can3", 1.08)]
    for kind, y in put:
        with a.at((sx + a.u(-0.03, 0.04), y, sz + 0.014), (0, 0, a.u(-1.2, 1.2))):
            if kind == "jar":
                a.jar(0.05, 0.15, fill="onion")
            elif kind == "jar2":
                a.jar(0.043, 0.12, "glass_green", lid="tin")
            elif kind == "jar3":
                a.jar(0.048, 0.14, fill="leaf", lid="paint_white")
            elif kind == "can":
                a.can(label="paint_red")
            elif kind == "can2":
                a.can(0.045, 0.12, label="label")
            elif kind == "can3":
                a.can(0.05, 0.14, "tin_rust", open_=True, dent=0.1)
            elif kind == "mug":
                a.mug()
            elif kind == "mug2":
                a.mug(mat="paint_blue", rim="steel_dark")
            elif kind == "bottle":
                a.bottle()
            else:
                a.bottle(0.037, 0.23, "glass_green")

    # bar with pans and a ladle, back wall near +Y
    bz, bx = 1.86, -2.49
    a.tube([(bx, 1.16, bz), (bx, 3.25, bz)], 0.011, "steel_rusty", segs=8)
    for y in (1.2, 2.22, 3.2):
        a.box((0.17, 0.03, 0.03), (-2.565, y, bz), "steel_rusty", bevel=0.002)

    def hook(x, y, z):
        a.tube([(x, y, z + 0.013), (x + 0.014, y, z + 0.008), (x + 0.015, y, z - 0.03), (x, y, z - 0.05), (x - 0.012, y, z - 0.04)], 0.003, "steel", segs=5)
    for y, r, m in ((1.62, 0.11, "tin"), (2.98, 0.14, "pan_black")):
        hook(bx, y, bz)  # the pan hangs by the ring of its handle and opens to the room
        with a.at((bx - 0.067, y, bz - 0.06 - r - 0.215), axes((0, 0, 1), (0, -1, 0), (1, 0, 0))):
            a.frying_pan(r, m)
    hook(bx, 2.12, bz)
    a.tube([(bx, 2.12, bz - 0.048), (bx + 0.005, 2.12, bz - 0.2), (bx + 0.01, 2.12, bz - 0.36), (bx + 0.02, 2.12, bz - 0.4)], 0.005, "steel", segs=6, smooth_path=2)
    a.lathe([(0.0, -0.035), (0.025, -0.03), (0.042, 0), (0.039, 0), (0.023, -0.027), (0.0, -0.031)], (bx + 0.06, 2.12, bz - 0.4), "steel", segs=14)
    hook(bx, 2.4, bz)
    with a.at((bx, 2.4, bz - 0.05), (0, 0, PI / 2)):
        a.tube([(0, 0, 0.0), (0, 0, -0.24)], 0.0045, "steel", segs=6)
        a.prism([(-0.035, 0), (0.035, 0), (0.042, -0.1), (-0.042, -0.1)], 0.003, "steel", (0, 0, -0.23), TO_Y)
    hook(bx, 2.64, bz)
    with a.at((bx, 2.64, bz - 0.055), (0, 0, PI / 2)):
        a.rag(0.2, 0.36, "cloth_blue", 2.0, back=0.3)
    # tea towel line along the +Y side, above the half wall
    line = lambda x: 2.12 + 0.08 * ((x - 1.275) / 1.275) ** 2
    a.tube([(x, 3.22, line(x)) for x in [2.55 * k / 8 for k in range(9)]], 0.005, "rope", segs=5)
    for x in (0, 2.55):
        a.lash((x, 3.28, 2.2), (0, 0, 1), 0.068, 2, 0.006)
    for x, w, h, m, sd in ((0.72, 0.5, 0.55, "cloth_white", 0.4), (1.42, 0.42, 0.42, "cloth_red", 3.1), (1.92, 0.3, 0.5, "cloth_blue", 5.0)):
        with a.at((x, 3.22, line(x) + 0.005)):
            a.rag(w, h, m, sd)
    # the -Y wall: an enamel basin, a chopping board and a string of onions on nails
    with a.at((-0.75, -3.335, 1.62), axes((1, 0, 0), (0, 0, -1), (0, 1, 0))):
        a.lathe([(0, 0), (0.13, 0), (0.18, 0.07), (0.2, 0.075), (0.2, 0.08), (0.175, 0.075), (0.128, 0.004), (0, 0.004)], (0, 0, 0), "enamel_white", segs=24)
        a.tube(circle(0.2, 24, 0.077), 0.004, "paint_blue", segs=5, closed=True)
    a.beam((-0.75, -3.36, 1.825), (-0.75, -3.255, 1.835), 0.008, 0.008, "steel_rusty", bevel=0.001)
    a.box((0.2, 0.02, 0.32), (-1.85, -3.335, 1.6), "wood_pale", rot=(0.04, 0.03, 0), bevel=0.006, segs=2)
    a.tube([(-1.85, -3.335, 1.75), (-1.89, -3.325, 1.82), (-1.85, -3.32, 1.86), (-1.81, -3.325, 1.82), (-1.85, -3.335, 1.75)], 0.004, "rope", segs=5)
    a.beam((-1.85, -3.36, 1.848), (-1.85, -3.31, 1.852), 0.008, 0.008, "steel_rusty", bevel=0.001)
    a.tube([(0.35, -3.335, 2.16), (0.35, -3.30, 2.0), (0.35, -3.29, 1.3)], 0.006, "rope", segs=5)
    for k in range(7):
        an = k * 2.4
        with a.at((0.35 + 0.033 * math.cos(an), -3.285 + 0.02 * math.sin(an), 1.82 - 0.06 * k), (0.5 * math.cos(an), 0.5 * math.sin(an), 0)):
            a.onion(segs=10)
    # bare bulb, its cable along a rafter and down to a switch
    b = rp(0.3, 0.075)
    a.tube([(-2.585, -1.168, 1.38), (-2.585, -1.168, 2.34), (-2.538, -1.02, 2.46), (-2.53, -0.2, 2.50), rp(-2.3, 0.045, 0.035), rp(-1.2, 0.045, 0.06), rp(0.2, 0.045, 0.04), rp(0.28, 0.065, -0.02), (b.x, b.y, 2.64)], 0.005, "rubber", segs=6, smooth_path=2)
    a.box((0.07, 0.028, 0.09), (-2.585, -1.174, 1.34), "ceramic", bevel=0.006, segs=2)
    a.box((0.012, 0.012, 0.025), (-2.585, -1.192, 1.345), "rubber", rot=(0.4, 0, 0), bevel=0.002)
    a.lathe([(0, 0), (0.008, 0), (0.02, -0.02), (0.021, -0.055), (0.018, -0.057), (0, -0.057)], (b.x, b.y, 2.645), "rubber", segs=14)
    a.lathe([(0.013, -0.05), (0.015, -0.07), (0.03, -0.1), (0.033, -0.12), (0.026, -0.14), (0.012, -0.151), (0, -0.153)], (b.x, b.y, 2.645), "bulb", segs=16)

    cracks("slab", 1.3, 0.010)
    soot("slab", (-1.9, 1.9, 0.06), 0.55, 0.6, "#2A241E")
    a.finish(tex=tex, cam=(1.0, -0.75, 0.35), samples=16)
    look("Shack_in", (1.9, -1.7, 1.75), (-2.6, 1.2, 1.35), 24)
    look("Shack_in2", (-0.6, 1.9, 1.7), (0.4, -3.4, 1.7), 20)
    look("Shack_back", (-6.5, 6.0, 4.6), (0, 0, 1.6), 40)


# ---- 2. counter -----------------------------------------------------------------------------------------------------------
def fresh_fish(a, L, cut=0.52):
    """Lying on its side on z = 0: length along x (head at 0), back towards +y; cut through behind the belly."""
    prof = [(0.0, 0.012, 0.010), (0.04, 0.042, 0.026), (0.11, 0.075, 0.04), (0.2, 0.105, 0.05), (0.32, 0.125, 0.054), (0.45, 0.122, 0.05), (0.6, 0.098, 0.04), (0.75, 0.062, 0.026), (0.87, 0.034, 0.014), (0.93, 0.032, 0.008)]

    def at(u):
        for p, q in zip(prof, prof[1:]):
            if u <= q[0]:
                f = (u - p[0]) / (q[0] - p[0])
                return p[1] + (q[1] - p[1]) * f, p[2] + (q[2] - p[2]) * f
        return prof[-1][1:]

    def ring(u, k=1.0, dx=0.0):
        h, w = at(u)
        return [(u * L + dx, h * L * k * math.cos(t), 0.054 * L + w * L * k * math.sin(t)) for t in [2 * PI * i / 12 for i in range(12)]]
    us = [p[0] for p in prof]
    a.loft([ring(u) for u in us if u < cut] + [ring(cut)], "fish_silver")
    a.loft([ring(cut, 0.93), ring(cut, 0.93, 0.003)], "flesh")
    with a.at((0.028, -0.012, 0), (0, 0, -0.10)):
        a.loft([ring(cut + 0.015)] + [ring(u) for u in us if u > cut + 0.015], "fish_silver")
        a.loft([ring(cut + 0.015, 0.93, -0.003), ring(cut + 0.015, 0.93)], "flesh")
        a.shell(lambda u, v: ((0.91 + v * (0.08 + 0.10 * abs(2 * u - 1))) * L, (2 * u - 1) * (0.03 + 0.12 * v) * L, 0.054 * L + 0.004 * math.sin(9 * u)), 8, 2, 0.003, "fish_silver")
    a.shell(lambda u, v: ((0.2 + 0.28 * u) * L, (at(0.2 + 0.28 * u)[0] - 0.01 + v * 0.06 * math.sin(PI * min(1, u * 1.15 + 0.12))) * L, 0.054 * L), 6, 1, 0.003, "fish_silver")
    a.shell(lambda u, v: ((0.22 + 0.11 * v) * L, (-0.02 - 0.05 * v + (u - 0.5) * 0.07 * (0.3 + v)) * L, (0.105 + 0.012 * v) * L), 3, 2, 0.002, "fish_silver")
    a.sphere(0.0078, (0.075 * L, 0.018 * L, 0.088 * L), "ceramic", (1, 1, 0.6), u=10, v=6)
    a.sphere(0.0048, (0.075 * L, 0.018 * L, 0.0975 * L), "soot", (1, 1, 0.5), u=8, v=5)
    g = at(0.15)  # gill cover
    a.tube([((0.15 + 0.02 * math.cos(t)) * L, g[0] * L * 0.98 * math.cos(t), 0.054 * L + g[1] * L * 1.02 * math.sin(t)) for t in [0.35 + 2.4 * k / 7 for k in range(8)]], 0.0016, "soot", segs=4)


def Counter(tex):
    a = Kit("SM_Dorm_Kitchen_Counter", seed=5)
    # three uprights out of sawn pallets
    a.density = 0.85
    for y, m, b in ((-1.10, "wood_weathered", ()), (0.42, "wood_pale", (3,)), (1.125, "wood_weathered", ())):
        with a.at((0, y, 0.425), axes((0, 0, 1), (1, 0, 0), (0, 1, 0))):
            a.pallet(0.85, 0.6, 0.11, m, boards=5, broken=b)
    for z, m in ((0.2, "wood_weathered"), (0.45, "wood_dark"), (0.69, "wood_pale")):  # back boards
        a.box((0.02, 2.36, 0.15), (-0.311, 0.06, z), m, rot=(a.u(-0.01, 0.01), 0, 0), bevel=0.003, warp=0.003, cuts=3)
        for y in (-1.05, 0.475, 1.18):
            a.nail((-0.322, y, z), (-1, 0, 0))
    a.box((0.045, 2.38, 0.07), (0.3225, 0.05, 0.815), "wood_weathered", bevel=0.005, warp=0.0015, cuts=2)  # front rail
    for i, x in enumerate((-0.2, -0.04, 0.12)):  # low shelf, left bay
        a.box((0.145, 1.38, 0.022), (x, -0.285, 0.14), ("wood_weathered", "wood_pale", "wood_dark")[i], rot=(0, 0, a.u(-0.01, 0.01)), bevel=0.003, warp=0.002, cuts=2)
    for y in (-0.93, 0.34):
        a.box((0.5, 0.04, 0.044), (-0.03, y, 0.107), "wood_dark", bevel=0.004)
        for x in (-0.22, 0.18):
            a.box((0.05, 0.04, 0.086), (x, y, 0.043), "wood_dark", bevel=0.003)

    # the top: an old panel door, then rails round the basin
    a.density = 1.35
    y0, y1 = -1.22, 0.50
    L, yc = y1 - y0, (y0 + y1) / 2
    a.box((0.65, L, 0.044), (0.015, yc, 0.874), "door_paint", bevel=0.003)
    for x in (-0.265, 0.295):
        a.box((0.10, L, 0.02), (x, yc, 0.89), "door_paint", bevel=0.005, segs=2)
    for y, w in ((y0 + 0.06, 0.12), (-0.28, 0.11), (y1 - 0.05, 0.10)):
        a.box((0.461, w, 0.0195), (0.015, y, 0.89), "door_paint", bevel=0.005, segs=2)
    a.box((0.05, 0.16, 0.003), (0.292, -0.28, 0.9005), "steel_rusty", bevel=0.001)
    a.lathe([(0, 0.0), (0.02, 0), (0.022, 0.004), (0.014, 0.006), (0.012, 0.002), (0, 0.002)], (0.292, -0.30, 0.9015), "brass", segs=14)  # where the knob was
    a.box((0.006, 0.018, 0.001), (0.292, -0.25, 0.9022), "soot", bevel=0)
    for y in (-0.95, -0.2):  # old hinges on the back edge
        a.box((0.06, 0.1, 0.004), (-0.285, y, 0.901), "steel_rusty", bevel=0.001)
        a.cyl(0.007, 0.1, (-0.32, y, 0.899), "steel_rusty", rot=(PI / 2, 0, 0), segs=8)
        for s in (-0.03, 0.03):
            a.bolt((-0.28, y + s, 0.903), r=0.005)
    # steel sheet nailed over the cutting end
    a.shell(lambda u, v: (min(0.3475, -0.32 + u * 0.7), 0.10 + (v - 0.5) * 0.46, 0.9035 + 0.0015 * math.sin(9 * u + 4 * v) - 0.035 * max(0.0, u - 0.95) / 0.05), 20, 5, 0.002, "tin")
    for x in (-0.28, 0.0, 0.27):
        for y in (-0.11, 0.31):
            a.nail((x, y, 0.907), r=0.006)
    by, br = 0.83, 0.205
    for x in (-0.262, 0.287):
        a.box((0.11, 0.72, 0.03), (x, 0.872, 0.885), "wood_pale" if x > 0 else "wood_weathered", bevel=0.005, warp=0.0015, cuts=2)
    for y, w in ((0.562, 0.10), (1.15, 0.16)):
        a.box((0.435, w, 0.03), (0.0125, y, 0.884), "wood_dark", bevel=0.004)
    # plastic basin hanging by its rim, hose into the bucket
    a.lathe([(0, 0.745), (0.14, 0.745), (0.155, 0.755), (br, 0.9), (br + 0.028, 0.902), (br + 0.03, 0.895), (br + 0.034, 0.896), (br + 0.033, 0.909), (br - 0.003, 0.909), (0.15, 0.76), (0.135, 0.751), (0, 0.750)], (0.012, by, 0), "plastic_blue", segs=28)
    a.lathe([(0.0, 0.751), (0.02, 0.751), (0.022, 0.7535), (0.012, 0.7535), (0, 0.7515)], (0.012, by, 0), "steel", segs=12)
    a.tube([(0.012, by, 0.75), (0.012, by, 0.66), (0.02, by - 0.01, 0.52), (0.03, by - 0.02, 0.36), (0.03, by - 0.03, 0.2)], 0.016, "hose", segs=8, smooth_path=3)
    with a.at((0.03, by - 0.03, 0), (0, 0, 0.2)):
        a.bucket(0.15, 0.27, "tin_rust")
        a.lathe([(0, 0.15), (0.128, 0.15), (0.128, 0.152), (0, 0.154)], (0, 0, 0), "glass_green", segs=16)  # waste water
    # water canister on a bracket above the basin
    for y in (0.6, 1.06):
        a.box((0.04, 0.05, 0.58), (-0.275, y, 1.19), "wood_weathered", bevel=0.004, warp=0.002, cuts=2)
        a.beam((-0.255, y, 1.02), (-0.08, y, 1.205), 0.035, 0.025, "wood_dark", up=(0, 1, 0), bevel=0.003)
    a.box((0.26, 0.58, 0.024), (-0.125, 0.83, 1.222), "wood_pale", bevel=0.004, warp=0.002, cuts=2)
    z0 = 1.234
    a.box((0.17, 0.36, 0.27), (-0.155, 0.83, z0 + 0.135), "plastic_white", bevel=0.028, segs=3)
    for y in (0.74, 0.92):  # pressed ribs
        a.box((0.176, 0.05, 0.17), (-0.155, y, z0 + 0.13), "plastic_white", bevel=0.01, segs=2)
    a.tube([(-0.155, 0.70, z0 + 0.262), (-0.155, 0.715, z0 + 0.305), (-0.155, 0.77, z0 + 0.325), (-0.155, 0.825, z0 + 0.305), (-0.155, 0.84, z0 + 0.262)], 0.012, "plastic_white", segs=8, smooth_path=2)
    a.cyl(0.028, 0.03, (-0.155, 0.935, z0 + 0.283), "plastic_blue", segs=14, bevel=0.004)
    a.cyl(0.013, 0.05, (-0.052, 0.83, z0 + 0.04), "brass", rot=(0, PI / 2, 0), segs=10)
    a.tube([(-0.035, 0.83, z0 + 0.04), (-0.005, 0.83, z0 + 0.04), (0.012, 0.83, z0 + 0.025), (0.012, 0.83, z0 - 0.02)], 0.009, "brass", segs=8, smooth_path=2)
    a.box((0.01, 0.045, 0.006), (-0.02, 0.83, z0 + 0.062), "brass", bevel=0.002)
    a.cyl(0.005, 0.02, (-0.02, 0.83, z0 + 0.052), "brass", segs=6)
    a.tube([(-0.295, 0.60, 1.40), (-0.25, 0.63, 1.40), (-0.063, 0.645, 1.40), (-0.063, 1.015, 1.40), (-0.25, 1.03, 1.40), (-0.295, 1.06, 1.40)], 0.005, "rope", segs=5)

    # chopping board, half-cut fish, knife
    a.density = 1.7
    with a.at((0.06, 0.10, 0.9075), (0, 0, 0.12)):
        a.box((0.29, 0.43, 0.028), (0, 0, 0.0145), "wood_pale", bevel=0.005, segs=2)
        for k in range(16):  # knife scars
            a.box((a.u(0.04, 0.12), 0.0022, 0.0012), (a.u(-0.07, 0.07), a.u(-0.17, 0.15), 0.0286), "scar", rot=(0, 0, a.u(-0.5, 0.5)), bevel=0)
        with a.at((-0.02, -0.19, 0.0285), (0, 0, PI / 2 + 0.06)):
            fresh_fish(a, 0.36)
        with a.at((0.112, 0.1, 0.030), (0, 0, -1.8)):
            a.prism([(0, 0.012), (0.17, 0.016), (0.185, 0.008), (0.165, -0.014), (0.0, -0.02)], 0.002, "blade", (0.0, 0, 0.004))
            a.box((0.115, 0.022, 0.017), (-0.057, 0.0, 0.008), "wood_dark", bevel=0.004, segs=2)
            for x in (-0.09, -0.06, -0.03):
                a.cyl(0.003, 0.0185, (x, 0, 0.008), "brass", segs=6)
    # plates, pot, cans
    with a.at((-0.14, -0.49, 0.9)):
        for k in range(6):
            with a.at((a.u(-0.005, 0.005), a.u(-0.005, 0.005), 0.0075 * k), (a.u(-0.01, 0.01), a.u(-0.01, 0.01), a.u(0, 1))):
                a.plate(0.12, rim="paint_blue" if k in (1, 3, 5) else None, segs=20)
    with a.at((-0.09, -0.86, 0.897), (0, 0, 0.5)):
        a.pot(0.135, 0.17, "alu", dent=0.12)
    for x, y, kw in ((0.2, -0.60, dict(label="paint_red")), (0.12, -0.70, dict(label="label", open_=True)), (0.2, -0.75, dict(mat="tin_rust", dent=0.2, r=0.033, h=0.09))):
        with a.at((x, y, 0.896), (0, 0, a.u(0, 6))):
            a.can(**kw)
    with a.at((0.17, -0.45, 0.896), (0, 0, 2.0)):
        a.mug()
    with a.at((-0.1, -0.27, 0.9)):
        a.bottle(0.033, 0.24, "glass_green")
    with a.at((-0.2, -1.14, 0.9)):
        a.jar(0.042, 0.12, fill="potato", lid="tin")
    with a.at((0.35, -0.62, 0.893), (0, 0, -PI / 2)):  # dish cloth over the front edge
        a.rag(0.22, 0.3, "cloth_red", 1.0, back=0.02)

    # crate of vegetables, a sack and a pot on the low shelf
    a.density = 1.0
    with a.at((0.0, -0.42, 0.152), (0, 0, PI / 2 + 0.05)):
        a.crate(0.5, 0.36, 0.2, "wood_pale", slats=2)
        a.box((0.44, 0.30, 0.1), (0, 0, 0.065), "dirt", bevel=0.01)
        a.density = 1.4
        for i in range(8):
            a.lump(0.042, (a.u(-0.2, -0.04), a.u(-0.12, 0.12), 0.145 + 0.03 * (i % 3)), "potato", (1.3, 0.95, 0.85), rough=0.15, smooth=True)
        for i in range(5):
            with a.at((0.02 + 0.055 * (i % 3), 0.09 - 0.06 * (i // 3) - 0.01 * i, 0.15 + 0.012 * (i % 2)), (a.u(-0.6, 0.6), a.u(-0.6, 0.6), 0)):
                a.onion()
        for i in range(5):
            a.sphere(0.035, (0.03 + 0.065 * (i % 3), -0.10 + 0.065 * (i // 3), 0.15 + 0.01 * i), "tomato", (1, 1, 0.82), u=12, v=7)
    a.density = 1.0
    with a.at((-0.02, 0.13, 0.152), (0, 0, 0.3)):
        a.sack(0.3, 0.27, 0.38, seed=2.0)
    with a.at((0.05, -0.82, 0.152)):
        a.pot(0.1, 0.12, "paint_orange", lid=True)

    soot("door_paint", (-0.1, -0.86, 0.9), 0.15, 0.75, "#241E19")
    weave("burlap")

    def flank(lo, hi, bars, top):  # the fish lies along x + 0.18 y = 0.047: dark barred back, pale belly
        def mask(n, pos):
            s = n("ShaderNodeVectorMath", {0: pos, 1: (1.0, 0.18, 0.0)}, "Value", operation="DOT_PRODUCT")
            b = n("ShaderNodeTexNoise", {"Vector": n("ShaderNodeVectorMath", {0: pos, 1: (12.0, 90.0, 12.0)}, operation="MULTIPLY"), "Scale": 1.0, "Detail": 2.0})
            w = n("ShaderNodeMath", {0: s, 1: n("ShaderNodeMath", {0: b, 1: bars}, operation="MULTIPLY")}, operation="ADD")
            return n("ShaderNodeMapRange", {"Value": w, "From Min": lo, "From Max": hi, "To Max": top})
        return mask
    overlay("fish_silver", "#1E3440", flank(0.084, 0.068, 0.05, 0.92))
    overlay("fish_silver", "#E4E6DF", flank(0.062, 0.080, 0.0, 0.8))
    a.finish(tex=tex, cam=(1.0, -0.45, 0.65))
    look("Counter_top", (1.0, 0.1, 1.6), (-0.05, 0.05, 0.88), 32)
    look("Counter_left", (0.9, -1.2, 1.45), (-0.05, -0.55, 0.7), 30)


# ---- 3. stove -------------------------------------------------------------------------------------------------------------
def angle_iron(a, p0, p1, w, mat, d1, d2, t=0.004):
    """L profile from point to point, legs along d1 and d2."""
    p0, p1, d1, d2 = Vector(p0), Vector(p1), Vector(d1), Vector(d2)
    a.beam(p0 + d1 * w / 2, p1 + d1 * w / 2, w, t, mat, up=d2, bevel=0.001)
    a.beam(p0 + d2 * w / 2, p1 + d2 * w / 2, w, t, mat, up=d1, bevel=0.001)


def Stove(tex):
    a = Kit("SM_Dorm_Kitchen_Stove", seed=7)
    hx, hy, zt = 0.23, 0.39, 0.78
    for sx in (1, -1):
        for sy in (1, -1):
            angle_iron(a, (sx * hx, sy * hy, 0), (sx * hx, sy * hy, zt - 0.004), 0.035, "steel_rusty", (-sx, 0, 0), (0, -sy, 0))
            a.box((0.06, 0.06, 0.006), (sx * (hx - 0.016), sy * (hy - 0.016), 0.003), "steel_rusty", bevel=0.001)
    for z in (0.22, zt - 0.004):
        for s in (1, -1):
            angle_iron(a, (s * hx, -hy, z), (s * hx, hy, z), 0.035, "steel_rusty", (-s, 0, 0), (0, 0, -1))
            angle_iron(a, (-hx, s * hy, z), (hx, s * hy, z), 0.035, "steel_rusty", (0, -s, 0), (0, 0, -1))
            for e in (1, -1):  # weld beads
                a.lump(0.009, (s * (hx - 0.003), e * (hy - 0.003), z - 0.036), "steel_dark", sub=0, rough=0.4, smooth=True)
    a.beam((-hx + 0.004, -hy + 0.02, 0.25), (-hx + 0.004, hy - 0.02, 0.72), 0.03, 0.005, "steel_rusty", up=(1, 0, 0), bevel=0.001)  # brace
    a.shell(lambda u, v: ((u - 0.5) * 0.48, (v - 0.5) * 0.80, 0.0015 * math.sin(7 * u + 11 * v)), 6, 8, 0.003, "steel_dark", (0, 0, zt))
    for i in range(4):
        a.box((0.1, 0.74, 0.016), (-0.165 + 0.11 * i, 0, 0.23), "wood_weathered", rot=(0, 0, a.u(-0.015, 0.015)), bevel=0.003, warp=0.002, cuts=2)

    # the stove
    a.density = 1.4
    z0 = zt + 0.0015
    for sx in (1, -1):
        for sy in (1, -1):
            a.cyl(0.014, 0.016, (sx * 0.14, sy * 0.28, z0 + 0.008), "rubber", segs=10)
    a.box((0.36, 0.66, 0.074), (0, 0, z0 + 0.053), "paint_green", bevel=0.008, segs=2)
    a.box((0.345, 0.645, 0.006), (0, 0, z0 + 0.0905), "steel", bevel=0.002)
    a.box((0.006, 0.63, 0.05), (0.181, 0, z0 + 0.052), "steel_dark", bevel=0.002)
    ztop = z0 + 0.0935  # 0.875
    for y in (-0.17, 0.17):
        a.lathe([(0.052, 0.0), (0.112, 0.0), (0.118, 0.006), (0.112, 0.007), (0.06, 0.0025), (0.05, 0.003)], (0, y, ztop - 0.0005), "steel_dark", segs=24)
        a.lathe([(0, 0.0), (0.04, 0.0), (0.042, 0.010), (0.036, 0.013), (0.034, 0.011), (0.0, 0.011)], (0, y, ztop), "brass", segs=20)
        a.lathe([(0, 0.0115), (0.031, 0.0115), (0.032, 0.014), (0.027, 0.018), (0.0, 0.0195)], (0, y, ztop), "iron_cast", segs=20)
        for x, yy, _ in circle(0.0415, 12):
            a.box((0.004, 0.005, 0.005), (x, y + yy, ztop + 0.006), "soot", rot=(0, 0, math.atan2(yy, x)), bevel=0)
        for c, s, _ in circle(1.0, 4, start=PI / 4):  # pan support
            a.tube([(0.112 * c, y + 0.112 * s, ztop + 0.003), (0.108 * c, y + 0.108 * s, 0.9), (0.045 * c, y + 0.045 * s, 0.9)], 0.005, "iron_cast", segs=7, smooth_path=2)
        a.tube([(p[0], y + p[1], ztop + 0.009) for p in circle(0.112, 20)], 0.0045, "iron_cast", segs=6, closed=True)
    for y in (-0.2, 0.2):
        with a.at((0.184, y, z0 + 0.052), (0, PI / 2, 0)):
            a.lathe([(0, 0), (0.027, 0), (0.027, 0.003), (0.02, 0.005), (0.019, 0.024), (0.016, 0.026), (0, 0.026)], (0, 0, 0), "rubber", segs=18)
            a.box((0.034, 0.007, 0.012), (0, 0, 0.026), "rubber", rot=(0, 0, 0.5), bevel=0.002)
        a.box((0.002, 0.008, 0.008), (0.1845, y + 0.05, z0 + 0.052), "paint_red", bevel=0)
    a.box((0.003, 0.11, 0.022), (0.1845, 0, z0 + 0.052), "label", bevel=0.001)
    # wind shield out of an opened tin, at the back
    a.shell(lambda u, v: (-0.205 + 0.05 * max(0.0, abs(2 * u - 1) - 0.8) / 0.2 + 0.006 * math.sin(14 * u), (u - 0.5) * 0.74, z0 + v * 0.27 * (1 - 0.05 * math.sin(8 * u))), 18, 4, 0.002, "tin_rust")
    for y in (-0.25, 0.25):
        a.bolt((-0.197, y, z0 + 0.03), normal=(1, 0, 0), r=0.007)
        a.box((0.03, 0.03, 0.003), (-0.192, y, z0 + 0.0025), "steel_rusty", bevel=0.0005)

    # frying pan (empty) with its inner bottom at PAN, and a pot
    with a.at((PAN[0], PAN[1], PAN[2] - 0.005)):
        a.frying_pan(0.155, "pan_black", handle=-0.35)
    with a.at((0.0, 0.17, 0.905), (0, 0, 0.6)):
        a.pot(0.115, 0.15, "alu", lid=True, dent=0.1)

    # gas cylinder, valve and hose
    a.density = 1.1
    with a.at((-0.02, 0.63, 0), (0, 0, 0.5)):
        a.lathe([(0.118, 0), (0.126, 0), (0.126, 0.05), (0.118, 0.05)], (0, 0, 0), "paint_gas", segs=20)
        a.lathe([(0, 0.035), (0.1, 0.035), (0.14, 0.06), (0.152, 0.10), (0.152, 0.265), (0.156, 0.269), (0.156, 0.281), (0.152, 0.285), (0.152, 0.43), (0.138, 0.48), (0.09, 0.515), (0.035, 0.528), (0, 0.528)], (0, 0, 0), "paint_gas", segs=26)
        a.shell(lambda u, v: (0.095 * math.cos(0.5 + 5.3 * u), 0.095 * math.sin(0.5 + 5.3 * u), 0.505 + v * (0.12 + 0.015 * math.sin(6 * PI * u))), 20, 5, 0.005, "paint_gas", hole=lambda u, v: 0.4 < v < 0.8 and (0.18 < u < 0.34 or 0.62 < u < 0.78))
        a.cyl(0.018, 0.05, (0, 0, 0.55), "brass", segs=10)
        a.cyl(0.011, 0.07, (0, 0.02, 0.565), "brass", rot=(PI / 2, 0, 0), segs=8)
        a.lathe([(0, 0), (0.026, 0), (0.028, 0.006), (0.026, 0.014), (0, 0.016)], (0, 0, 0.575), "paint_red", segs=14)
        a.cyl(0.02, 0.03, (0, -0.02, 0.565), "steel", rot=(PI / 2, 0, 0), segs=12, bevel=0.003)
    a.tube([(-0.005, 0.60, 0.565), (-0.05, 0.54, 0.65), (-0.16, 0.49, 0.66), (-0.262, 0.42, 0.7), (-0.268, 0.33, 0.81), (-0.265, 0.26, 0.862), (-0.215, 0.22, 0.855), (-0.17, 0.21, 0.835)], 0.0085, "hose", segs=8, smooth_path=4)

    # below: oil, tins, matches, a rag on the rail
    a.density = 1.2
    with a.at((0.02, -0.2, 0.238), (0, 0, 0.3)):
        a.bottle(0.04, 0.27, "glass_clear", label="paint_yellow")
    with a.at((-0.08, -0.06, 0.238)):
        a.can(0.052, 0.14, "tin_rust", label="paint_blue")
    with a.at((0.08, 0.04, 0.238)):
        a.can(0.038, 0.1, open_=True, dent=0.15)
    a.box((0.055, 0.1, 0.022), (0.1, 0.2, 0.2495), "paint_red", rot=(0, 0, 0.4), bevel=0.002)
    a.box((0.04, 0.101, 0.0235), (0.1, 0.2, 0.2495), "label", rot=(0, 0, 0.4), bevel=0.001)
    with a.at((-0.08, 0.2, 0.238)):
        a.pot(0.085, 0.09, "enamel_white")
    with a.at((0.243, 0.0, 0.778), (0, 0, -PI / 2)):
        a.rag(0.17, 0.28, "cloth_white", 2.2, back=0.0)

    for m in ("steel", "tin_rust", "steel_dark"):
        soot(m, (-0.02, -0.17, 0.9), 0.17, 0.85)
    soot("alu", (0, 0.17, 0.895), 0.10, 0.9)
    a.finish(tex=tex, cam=(1.0, -0.75, 0.6))
    look("Stove_top", (0.75, -0.35, 1.5), (-0.02, 0.05, 0.9), 35)


# ---- 4. barrel grill and 5. its coals -------------------------------------------------------------------------------------
AX, BR, BL = 0.905, 0.29, 0.88  # axis height, radius and length of the barrel


def half_barrel(a, top, mat, inside):
    s0 = 0 if top else PI

    def skin(r, rib):
        def fn(u, v):
            k = r + rib * (math.exp(-((v - 0.33) / 0.022) ** 2) + math.exp(-((v - 0.67) / 0.022) ** 2))
            an = s0 + PI * u
            d = 1 - 0.02 * math.exp(-((u - 0.3) ** 2 + (v - 0.5) ** 2) / 0.01)  # a dent
            return k * d * math.cos(an), (v - 0.5) * BL, k * d * math.sin(an)
        return fn
    vs = [0, 0.02, 0.15, 0.29, 0.31, 0.33, 0.35, 0.37, 0.5, 0.63, 0.65, 0.67, 0.69, 0.71, 0.85, 0.98, 1]
    f, g = skin(BR, 0.008), skin(BR - 0.0035, 0.006)
    a.shell(lambda u, v: f(u, vs[round(v * (len(vs) - 1))]), 16, len(vs) - 1, 0.003, mat)
    a.shell(lambda u, v: g(u, 0.005 + 0.99 * v), 16, 8, 0.002, inside)
    n = 16
    for s in (1, -1):  # end discs, slightly inside, with the rolled rim
        pts = [((BR - 0.002) * math.cos(s0 + PI * k / n), (BR - 0.002) * math.sin(s0 + PI * k / n)) for k in range(n + 1)]
        a.prism(pts, 0.003, mat, (0, s * (BL / 2 - 0.012), 0), TO_Y)
        a.prism([(x * 0.985, z * 0.985) for x, z in pts], 0.002, inside, (0, s * (BL / 2 - 0.015), 0), TO_Y)
        a.tube([(BR * math.cos(s0 + PI * k / n), s * BL / 2, BR * math.sin(s0 + PI * k / n)) for k in range(n + 1)], 0.006, mat, segs=6)


def BarrelGrill(tex):
    a = Kit("SM_Dorm_Kitchen_BarrelGrill", seed=9)
    with a.at((0, 0, AX)):
        half_barrel(a, False, "paint_blue", "soot")
    for s in (1, -1):  # edge irons on the cut
        a.box((0.02, BL - 0.03, 0.004), (s * (BR - 0.008), 0, AX + 0.001), "steel_rusty", bevel=0.001)
    # lid, hinged at the back and leaning open on a chain
    hz, th = AX + 0.008, math.radians(100)
    with a.at((-BR - 0.004, 0, hz), (0, -th, 0)):
        with a.at((BR + 0.004, 0, 0)):
            half_barrel(a, True, "paint_blue", "soot")
            for y in (-0.16, 0.16):
                a.beam((0.27, y, 0.11), (0.318, y, 0.13), 0.018, 0.006, "steel_rusty", up=(0, 1, 0), bevel=0.001)
            a.cyl(0.014, 0.38, (0.324, 0, 0.132), "wood_charred", rot=(PI / 2, 0, 0), segs=12, bevel=0.003)
            a.cyl(0.032, 0.10, (0.0, 0.25, 0.33), "steel_rusty", segs=14)  # vent pipe with a cap
            a.lathe([(0, 0.02), (0.055, 0), (0.056, 0.003), (0, 0.025)], (0.0, 0.25, 0.39), "tin_rust", segs=14)
            for x, y, _ in circle(0.027, 3):
                a.cyl(0.003, 0.04, (x, 0.25 + y, 0.386), "steel_rusty", segs=5)
    for y in (-0.3, 0.3):
        a.cyl(0.009, 0.1, (-BR - 0.008, y, hz), "steel", rot=(PI / 2, 0, 0), segs=10)
        a.box((0.004, 0.09, 0.07), (-BR - 0.003, y, hz - 0.042), "steel_rusty", rot=(0, -0.1, 0), bevel=0.001)
        for s in (-0.025, 0.025):
            a.bolt((-BR - 0.005, y + s, hz - 0.05), normal=(-1, 0, -0.1), r=0.007)
    # chain from the rim to the lid, at the +Y end
    p0, p1 = Vector((0.02, BL / 2 + 0.014, AX - 0.02)), Vector((-BR - 0.012, BL / 2 + 0.014, hz)) + Vector((math.cos(th), 0, math.sin(th))) * 0.33
    for p in (p0, p1):
        a.cyl(0.006, 0.03, p - Vector((0, 0.008, 0)), "steel_rusty", rot=(PI / 2, 0, 0), segs=8)
    n = 17
    for k in range(n):
        f = (k + 0.5) / n
        c = p0.lerp(p1, f) - Vector((0, 0, 0.05 * math.sin(PI * f)))
        d = (p1 - p0 - Vector((0, 0, 0.05 * PI * math.cos(PI * f)))).normalized()
        side = Vector((0, 1, 0)) if k % 2 else d.cross(Vector((0, 1, 0))).normalized()
        hl = (p1 - p0).length / n * 0.72
        a.tube([c + d * hl * x + side * 0.0075 * y for x, y in ((1, 0), (0.6, 1), (-0.6, 1), (-1, 0), (-0.6, -1), (0.6, -1))], 0.0024, "steel", segs=5, closed=True)

    # grate: the top of the bars is at z = 0.90
    a.density = 1.3
    rr = 0.0042
    for i in range(15):
        x = -0.245 + 0.035 * i
        a.tube([(x, -0.395, 0.9 - rr), (x, 0.395, 0.9 - rr)], rr, "iron_cast", segs=8)
    for y in (-0.36, -0.12, 0.12, 0.36):
        a.tube([(-0.268, y, 0.9 - 3 * rr), (0.268, y, 0.9 - 3 * rr)], rr, "iron_cast", segs=8)
    a.tube([(-0.262, -0.395, 0.9 - 2 * rr), (0.262, -0.395, 0.9 - 2 * rr), (0.262, 0.395, 0.9 - 2 * rr), (-0.262, 0.395, 0.9 - 2 * rr)], 0.005, "iron_cast", segs=7, closed=True)
    for s in (1, -1):
        a.tube([(-0.06, s * 0.395, 0.893), (-0.055, s * 0.39, 0.925), (0.055, s * 0.39, 0.925), (0.06, s * 0.395, 0.893)], 0.005, "steel_rusty", segs=7, smooth_path=2)
        for x in (-0.2, 0.2):  # lugs that carry it
            a.box((0.03, 0.03, 0.006), (x, s * 0.41, 0.8815), "steel_rusty", bevel=0.001)
            a.box((0.03, 0.004, 0.03), (x, s * 0.4235, 0.867), "steel_rusty", bevel=0.001)
    # frame: angle-iron legs, saddles, low shelf
    a.density = 1.0
    for sy in (1, -1):
        for sx in (1, -1):
            a.beam((sx * 0.322, sy * 0.36, 0), (sx * 0.286, sy * 0.36, 0.82), 0.036, 0.005, "steel_rusty", up=(0, 1, 0), bevel=0.001)
            a.beam((sx * 0.338, sy * 0.343, 0), (sx * 0.302, sy * 0.343, 0.82), 0.036, 0.005, "steel_rusty", up=(1, 0, 0), bevel=0.001)
            a.box((0.055, 0.055, 0.006), (sx * 0.325, sy * 0.35, 0.003), "steel_rusty", bevel=0.001)
            for z in (0.80, 0.815):
                a.lump(0.011, (sx * 0.283, sy * 0.36, z), "steel_dark", sub=0, rough=0.5, smooth=True)
        a.beam((-0.31, sy * 0.365, 0.585), (0.31, sy * 0.365, 0.585), 0.005, 0.04, "steel_rusty", bevel=0.001)
        a.beam((-0.325, sy * 0.365, 0.21), (0.325, sy * 0.365, 0.21), 0.005, 0.035, "steel_rusty", bevel=0.001)
        a.prism([(-0.1, -0.02), (0.1, -0.02), (0.1, 0.038), (0.05, 0.025), (0, 0.021), (-0.05, 0.025), (-0.1, 0.038)], 0.006, "steel_rusty", (0, sy * 0.365, 0.594), TO_Y)
    for s in (1, -1):
        a.beam((s * 0.312, -0.36, 0.21), (s * 0.312, 0.36, 0.21), 0.005, 0.035, "steel_rusty", bevel=0.001)
    for i in range(5):
        a.box((0.112, 0.82, 0.018), (-0.244 + 0.122 * i, a.u(-0.01, 0.01), 0.2365), ("wood_weathered", "wood_dark", "wood_pale")[i % 3], rot=(0, 0, a.u(-0.01, 0.01)), bevel=0.003, warp=0.001, cuts=2)
    # charcoal sack (open, a few lumps fell out), lighter fluid, an old tin
    zs = 0.246
    with a.at((-0.02, 0.17, zs), (0, 0, 0.2)):
        a.sack(0.34, 0.30, 0.28, seed=4.0, tied=False)
        for i in range(19):
            an, r = i * 2.4, 0.031 * math.sqrt(i)
            a.lump(a.u(0.024, 0.034), (r * math.cos(an) * 1.1, r * math.sin(an) * 0.95, 0.298 - r * 0.12), "coal_dead", (1.2, 0.9, 0.8), sub=0 if i % 2 else 1, rough=0.4)
        a.tube([(0.148 * math.cos(t) * (1 + 0.05 * math.sin(5 * t)), 0.130 * math.sin(t), 0.282 + 0.006 * math.sin(4 * t)) for t in [2 * PI * i / 18 for i in range(18)]], 0.012, "burlap", segs=7, closed=True)  # rolled rim
    for x, y in ((0.19, -0.04), (0.22, 0.02), (0.1, -0.1), (0.2, -0.14)):
        a.lump(0.026, (x, y, zs + 0.018), "coal_dead", (1.2, 0.9, 0.8), rough=0.4)
    with a.at((0.02, -0.26, zs)):
        a.can(0.05, 0.16, "paint_red", dent=0.08)
        a.lathe([(0, 0.155), (0.02, 0.155), (0.012, 0.185), (0.006, 0.2), (0, 0.2)], (0, 0, 0), "plastic_white", segs=12)
    with a.at((-0.17, -0.27, zs)):
        a.can(0.042, 0.11, "tin_rust", open_=True, dent=0.15)
    # tongs and a wire brush hang on a rail at the -Y end
    ry = -BL / 2 - 0.045
    a.tube([(-0.15, -BL / 2 + 0.01, 0.83), (-0.15, ry, 0.835), (0.15, ry, 0.835), (0.15, -BL / 2 + 0.01, 0.83)], 0.005, "steel_rusty", segs=7)
    ty = ry - 0.012
    for s in (1, -1):
        a.beam((0.07, ty, 0.842), (0.07 + s * 0.028, ty, 0.50), 0.014, 0.0035, "steel", up=(1, 0, 0), bevel=0.0008)
        a.beam((0.07 + s * 0.028, ty, 0.505), (0.07 + s * 0.014, ty, 0.455), 0.03, 0.0035, "steel", up=(1, 0, 0), bevel=0.0008)
    a.tube([(0.07, ry + 0.011 * math.cos(t), 0.835 + 0.013 * math.sin(t)) for t in [k * PI / 4 for k in range(8)]], 0.003, "steel", segs=5, closed=True)
    a.box((0.03, 0.02, 0.23), (-0.07, ty - 0.004, 0.70), "wood_pale", bevel=0.005, segs=2)
    a.box((0.034, 0.028, 0.08), (-0.07, ty - 0.026, 0.625), "steel_dark", bevel=0.004)
    a.tube([(-0.07, ty, 0.80), (-0.07, ry - 0.008, 0.835), (-0.07, ry, 0.843), (-0.07, ry + 0.008, 0.835), (-0.07, ry + 0.002, 0.80)], 0.003, "rope", segs=5)

    weave("burlap")
    for m in ("paint_blue", "steel_rusty"):
        soot(m, (0, 0, 0.60), 0.26, 0.8)
        soot(m, (-0.6, 0.0, 1.3), 0.14, 0.6)
    a.finish(tex=tex, cam=(1.0, -0.9, 0.6))
    look("BarrelGrill_top", (0.85, -0.25, 1.6), (0, 0, 0.88), 35)


def GrillCoals(tex):
    a = Kit("SM_Dorm_Kitchen_GrillCoals", seed=3)

    def bed(u, v):  # ash, higher in the middle, inside the barrel skin everywhere
        x, y = (u - 0.5) * 0.40, (v - 0.5) * 0.80
        return x, y, 0.748 - 0.028 * (2 * u - 1) ** 2 - 0.03 * (2 * v - 1) ** 6 + 0.02 * noise.noise((x * 14, y * 14, 2))
    a.shell(bed, 12, 18, 0.012, "ember_ash")
    a.density = 1.3
    for i in range(8):
        for j in range(16):
            if a.rng.random() < 0.18:
                continue
            x, y = -0.170 + 0.0485 * i + a.u(-0.014, 0.014), -0.36 + 0.048 * j + a.u(-0.015, 0.015)
            mid = math.hypot(x / 0.2, y / 0.4)
            hot = a.rng.random() < 1.05 - 0.75 * mid
            z = bed(x / 0.40 + 0.5, y / 0.8 + 0.5)[2] + a.u(0.008, 0.024) + (0.018 if a.rng.random() < 0.2 and mid < 0.7 else 0)
            a.lump(a.u(0.02, 0.031), (x, y, z), "coal_glow" if hot else "coal_dead", (1.25, 0.9, 0.8), sub=1 if (i + j) % 2 else 0, rough=0.45, rot=(a.u(-0.5, 0.5), a.u(-0.5, 0.5), a.u(0, 6)))

    def glow(scale, lo, hi, w):
        def mask(n, pos):
            big = n("ShaderNodeMapRange", {"Value": n("ShaderNodeTexNoise", {"Vector": pos, "Scale": scale, "Detail": 5.0, "Roughness": 0.7}), "From Min": lo, "From Max": hi})
            wn = n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 60.0, "Detail": 3.0}, "Color")
            p = n("ShaderNodeVectorMath", {0: pos, 1: n("ShaderNodeVectorMath", {0: wn, 1: (0.02, 0.02, 0.02)}, operation="MULTIPLY")}, operation="ADD")
            line = n("ShaderNodeMapRange", {"Value": n("ShaderNodeTexVoronoi", {"Vector": p, "Scale": 55.0}, feature="DISTANCE_TO_EDGE"), "From Min": w, "From Max": w * 0.35})
            return n("ShaderNodeMath", {0: big, 1: line}, operation="MAXIMUM")
        return mask
    spots = lambda scale, lo, hi, top: lambda n, pos: n("ShaderNodeMapRange", {"Value": n("ShaderNodeTexNoise", {"Vector": pos, "Scale": scale, "Detail": 6.0, "Roughness": 0.7}), "From Min": lo, "From Max": hi, "To Max": top})
    overlay("coal_glow", "#B3260A", glow(30.0, 0.49, 0.57, 0.11))
    overlay("coal_glow", "#FF5A18", glow(30.0, 0.55, 0.62, 0.065))
    overlay("coal_glow", "#FFA040", glow(30.0, 0.66, 0.74, 0.02))
    overlay("ember_ash", "#E0481A", spots(17.0, 0.56, 0.66, 1.0))
    overlay("coal_dead", "#8C8780", spots(40.0, 0.58, 0.75, 0.7))
    a.finish(tex=tex, cam=(1.0, -0.6, 1.1))


# ---- 6. fish rack ---------------------------------------------------------------------------------------------------------
def dry_fish(a, L, seed):
    """Split fish hanging by the tail: tail fin from z = 0 down, head at the bottom, the open belly towards +x."""
    H = [(0.0, 0.032), (0.12, 0.045), (0.3, 0.095), (0.5, 0.128), (0.68, 0.13), (0.82, 0.118), (0.92, 0.092), (0.97, 0.06), (1.0, 0.03)]

    def h(v):
        for p, q in zip(H, H[1:]):
            if v <= q[0]:
                return p[1] + (q[1] - p[1]) * (v - p[0]) / (q[0] - p[0])
        return H[-1][1]
    bend = 0.05 * math.sin(seed * 3)
    sway = lambda v: 0.04 * L * math.sin(2.5 * v + seed) * v

    def skin(inset, open_):
        def fn(u, v):
            split = min(1.0, max(0.0, (v - 0.14) / 0.2)) * min(1.0, max(0.0, (0.9 - v) / 0.1))
            ph = (2 * u - 1) * (PI - 0.03 - open_ * split)
            k = h(v) * L - inset
            x, y = -k * math.cos(ph), k * 0.55 * (1 + 0.75 * split) * math.sin(ph) * (1 + 0.08 * math.sin(9 * v + seed))
            return x + bend * L * math.sin(PI * v), y + sway(v), -(0.17 + 0.83 * v) * L
        return fn
    a.shell(skin(0.0, 1.30), 10, 7, 0.003, "dry_skin")
    a.shell(skin(0.0065, 1.36), 8, 6, 0.003, "dry_flesh")
    a.shell(lambda u, v: ((2 * u - 1) * (0.028 + 0.10 * (1 - v)) * L, 0.006 * math.sin(8 * u + seed), (-0.19 * v - (1 - v) * 0.055 * (1 - abs(2 * u - 1))) * L), 6, 2, 0.003, "dry_skin")

    def fin(u, v):
        w = 0.35 + 0.35 * u
        return (bend * math.sin(PI * w) - h(w) + 0.012 - v * 0.05 * math.sin(PI * min(1.0, u + 0.1))) * L, sway(w), -(0.17 + 0.83 * w) * L
    a.shell(fin, 5, 1, 0.0025, "dry_skin")
    ex = skin(0.0, 0.0)
    for u, s in ((0.3, -1), (0.7, 1)):
        a.sphere(0.012 * L / 0.4, ex(u, 0.905), "dry_flesh", (1, 0.5, 1), u=7, v=4)
        a.sphere(0.0075 * L / 0.4, Vector(ex(u, 0.905)) + Vector((0, s * 0.0035, 0)), "soot", (1, 0.7, 1), u=6, v=3)
        a.tube([Vector(ex(0.5 + s * w, 0.80 + 0.025 * math.sin(PI * k / 4))) * 1.004 for k, w in enumerate((0.03, 0.10, 0.17, 0.23, 0.28))], 0.0022, "soot", segs=3)  # gill cover
        b = Vector(ex(0.5 + s * 0.2, 0.74))
        a.shell(lambda p, q: b + Vector(((p - 0.5) * 0.035 * (0.5 + q), s * (0.004 + 0.02 * q), 0.11 * L * q)), 2, 1, 0.002, "dry_skin")  # breast fins


def FishRack(tex):
    a = Kit("SM_Dorm_Kitchen_FishRack", seed=21)
    top = 1.76
    for y in (-0.92, 0.92):
        for s in (1, -1):
            a.limb((s * 0.38, y + s * 0.022, 0), (-s * 0.055, y + s * 0.022, top + 0.10), 0.027, 0.019, wob=0.012, n=8)
        a.lash((0, y, top - 0.13), (0, 1, 0), 0.05, 4, 0.0065)
        a.lash((0, y, top - 0.13), (0.25, 0.9, 0.5), 0.053, 2, 0.0065)
        a.limb((-0.33, y - 0.06, 0.36), (0.33, y - 0.06, 0.38), 0.016, 0.013, wob=0.006, n=4)
        for s in (1, -1):
            a.lash((s * 0.295, y - 0.02, 0.37), (0, 1, 0), 0.038, 3, 0.005)
    a.limb((0, -1.06, top - 0.07), (0, 1.07, top - 0.07), 0.022, 0.018, wob=0.004, n=8)
    a.limb((-0.375, -0.97, 0.10), (-0.205, 1.0, 0.95), 0.015, 0.012, wob=0.01, n=6)  # brace at the back
    a.lash((-0.36, -0.93, 0.12), (0.3, 1, 0.4), 0.032, 2, 0.005)
    a.lash((-0.195, 0.93, 0.92), (0.3, 1, 0.4), 0.032, 2, 0.005)

    # two rows of fish
    for x, z, n in ((0.183, 1.03, 8), (-0.082, 1.46, 7)):
        a.limb((x, -1.04, z), (x, 1.04, z), 0.0155, 0.012, wob=0.003, n=8, segs=8)
        for y in (-0.92, 0.92):
            a.lash((x * 0.9, y + math.copysign(0.022, x), z), (math.copysign(0.25, x), 0, 1), 0.04, 3, 0.005)
        for i in range(n):
            y = -0.78 + 1.56 * i / (n - 1) + a.u(-0.02, 0.02)
            L = a.u(0.34, 0.48)
            zt = z - 0.035 - a.u(0, 0.015)
            a.density = 1.2
            with a.at((x, y, zt), (a.u(-0.05, 0.05), a.u(-0.06, 0.06), a.u(-0.55, 0.55) + (0.9 if i % 4 == 2 else 0))):
                dry_fish(a, L, a.u(0, 6))
                a.lash((0, 0, -0.165 * L), (0, 0, 1), 0.0155 * L / 0.4 + 0.002, 1, 0.003)
            a.density = 1.0
            e = zt - 0.16 * L
            a.tube([(x + 0.012, y, e), (x + 0.024, y + 0.004, z - 0.03), (x + 0.018, y, z + 0.011), (x, y - 0.002, z + 0.019), (x - 0.018, y, z + 0.011), (x - 0.024, y - 0.004, z - 0.03), (x - 0.012, y, e)], 0.0025, "rope", segs=4)

    # patched canvas shade over a ridge pole, held by two side poles
    a.limb((0, -1.08, top + 0.085), (0, 1.07, top + 0.085), 0.02, 0.016, wob=0.004, n=8)
    for s in (1, -1):
        a.limb((s * 0.43, -1.02, 1.625), (s * 0.43, 1.04, 1.625), 0.014, 0.011, wob=0.004, n=6, segs=8)
        for y in (-0.92, 0.92):
            a.limb((0.0, y - 0.055, top + 0.05), (s * 0.47, y - 0.055, 1.592), 0.013, 0.011, wob=0.003, n=3, segs=8)
            a.lash((s * 0.43, y - 0.05, 1.615), (0, 1, 0), 0.028, 2, 0.005)
        a.lash((0, s * 0.92 - 0.03, top + 0.06), (0, 1, 0), 0.045, 3, 0.006)

    def shade(u, v):
        x, y = (u - 0.5) * 1.02, (v - 0.5) * 2.06
        f = abs(x) / 0.43
        if f < 1:
            z = top + 0.112 - 0.225 * f - 0.02 * math.sin(PI * f) * (1 + 0.5 * math.sin(7 * y))
        else:
            z = 1.647 - (f - 1) * 0.43 * (1.1 + 0.4 * math.sin(11 * y))
        return x * (1 + 0.03 * math.sin(9 * y)), y * (1 - 0.018 * math.sin(PI * u) + 0.012 * math.sin(17 * u)), z + 0.016 + 0.005 * math.sin(13 * y + 4 * x)

    def on(u, v, d):
        p = shade(u, v)
        return p[0], p[1], p[2] + d
    a.shell(shade, 14, 18, 0.004, "cloth_canvas", hole=lambda u, v: (u > 0.92 and 0.3 < v < 0.37) or (u < 0.08 and 0.72 < v < 0.8))
    a.shell(lambda u, v: on(0.62 + 0.2 * u, 0.55 + 0.16 * v, 0.006), 4, 4, 0.003, "cloth_blue")
    for k in range(5):
        for s in (0, 1):
            a.tube([on(0.615 + 0.21 * k / 4, 0.55 + 0.16 * s - 0.01, 0.010), on(0.62 + 0.21 * k / 4, 0.55 + 0.16 * s + 0.01, 0.010)], 0.0025, "cloth_white", segs=4)
    for s in (1, -1):  # tied to the poles
        for v in (0.06, 0.28, 0.5, 0.72, 0.94):
            a.lash((s * 0.43, shade(0.5, v)[1], 1.628), (0, 1, 0), 0.026, 1, 0.0035)
    # rope bundle and floats on one leg, a bucket of salt below
    a.lash((0.275, 0.945, 0.48), (-0.23, 0, 1), 0.045, 3, 0.013, "cloth_blue")
    for k in range(3):
        a.sphere(0.028, (0.34 + 0.005 * k, 0.975 - 0.05 * k, 0.44 - 0.04 * (k % 2)), "plastic_orange", (1, 1, 0.8), u=9, v=6)
    with a.at((0.02, -0.55, 0)):
        a.bucket(0.13, 0.2, "tin_rust")
        a.lathe([(0, 0.15), (0.108, 0.14), (0.11, 0.142), (0.06, 0.165), (0, 0.175)], (0, 0, 0), "ceramic", segs=16)
    def bands(sc, lo, hi, top):  # ribs in the flesh, spots on the skin
        return lambda n, pos: n("ShaderNodeMapRange", {"Value": n("ShaderNodeTexNoise", {"Vector": n("ShaderNodeVectorMath", {0: pos, 1: sc}, operation="MULTIPLY"), "Scale": 1.0, "Detail": 4.0}), "From Min": lo, "From Max": hi, "To Max": top})
    overlay("dry_flesh", "#6E3F22", bands((18.0, 18.0, 110.0), 0.50, 0.62, 0.8))
    overlay("dry_flesh", "#E2B98A", bands((14.0, 14.0, 60.0), 0.58, 0.72, 0.7))
    overlay("dry_skin", "#2F2A24", bands((45.0, 45.0, 70.0), 0.52, 0.64, 0.75))
    overlay("dry_skin", "#B9AE94", bands((60.0, 60.0, 60.0), 0.60, 0.72, 0.6))
    a.finish(tex=tex, cam=(1.0, -0.75, 0.3))
    look("FishRack_near", (1.15, -0.5, 1.35), (0, 0.15, 1.05), 35)


# ---- 7. table, 8. stools ----------------------------------------------------------------------------------------------------
def PalletTable(tex):
    a = Kit("SM_Dorm_Kitchen_PalletTable", seed=31)
    for sx in (1, -1):
        for sy in (1, -1):
            for k in range(2):
                with a.at((sx * 0.42 + a.u(-0.012, 0.012), sy * 0.26 + a.u(-0.012, 0.012), 0.19 * k), (0, 0, a.u(-0.04, 0.04) + (PI / 2 if k else 0))):
                    a.cinder()
    with a.at((0, 0, 0.38), (0, 0, 0.012)):
        a.pallet(1.36, 0.84, 0.144, "wood_dark", boards=6)
    with a.at((0.01, 0.005, 0.5245), (0, 0, -0.015)):
        a.pallet(1.38, 0.84, 0.144, "wood_weathered", boards=6, broken=(0,))
    for x in (-0.6, 0.02, 0.6):
        a.box((0.09, 0.88, 0.038), (x, 0, 0.6875), "wood_dark", bevel=0.004)
    a.density = 1.7
    top, y = 0.735, -0.475
    ws = (0.17, 0.145, 0.185, 0.155, 0.17, 0.105)
    g = (0.95 - sum(ws)) / (len(ws) - 1)
    for i, w in enumerate(ws):  # plank top
        a.box((1.5 + a.u(-0.05, 0.02), w, 0.03), (a.u(-0.015, 0.015), y + w / 2, top - 0.015), ("wood_pale", "wood_weathered", "wood_pale", "wood_dark", "wood_weathered", "wood_pale")[i], rot=(0, 0, a.u(-0.004, 0.004)), bevel=0.005, segs=2, warp=0.0008, cuts=3)
        for x in (-0.6, 0.02, 0.6):
            for s in (0.28, 0.72):
                a.nail((x + a.u(-0.01, 0.01), y + w * s, top + 0.0012), r=0.006)
        y += w + g
    # tally marks cut into the top
    a.density = 1.8
    t = top + 0.0008
    for gx, gy, n in ((0.12, -0.36, 5), (0.22, -0.355, 5), (0.32, -0.365, 5), (0.42, -0.35, 3), (-0.40, 0.385, 5), (-0.30, 0.39, 4)):
        for k in range(min(n, 4)):
            a.box((0.004, a.u(0.05, 0.06), 0.0016), (gx + 0.015 * k, gy + a.u(-0.003, 0.003), t), "carve", rot=(0, 0, a.u(-0.12, 0.12)), bevel=0)
        if n == 5:
            a.box((0.004, 0.085, 0.0016), (gx + 0.022, gy, t + 0.0003), "carve", rot=(0, 0, 1.0), bevel=0)
    for k in range(14):
        a.box((a.u(0.03, 0.1), 0.002, 0.0012), (a.u(-0.6, 0.6), a.u(-0.4, 0.4), t), "scar", rot=(0, 0, a.u(-0.6, 0.6)), bevel=0)
    # what is left of lunch
    z = top + 0.0015
    for x, y, r in ((-0.44, -0.24, 0.12), (0.45, 0.19, 0.12), (-0.02, 0.27, 0.11)):
        with a.at((x, y, z)):
            a.plate(r, segs=24)
    with a.at((-0.44, -0.24, z + 0.0035), (0, 0, 0.6)):  # fish bones
        a.tube([(-0.07, 0, 0.004), (0, 0.006, 0.005), (0.06, 0, 0.004)], 0.002, "ceramic", segs=5)
        for k in range(7):
            a.tube([(-0.045 + 0.014 * k, -0.018 + 0.001 * k, 0.004), (-0.04 + 0.014 * k, 0.005, 0.006), (-0.045 + 0.014 * k, 0.025 - 0.001 * k, 0.004)], 0.0011, "ceramic", segs=4)
        a.lump(0.015, (-0.083, 0, 0.008), "dry_skin", (1.2, 0.9, 0.5), smooth=True)
        a.prism([(0.058, 0), (0.085, 0.018), (0.078, 0), (0.085, -0.018)], 0.0016, "dry_skin", (0, 0, 0.004))
    with a.at((-0.05, 0.27, z + 0.005), (0, 0, 0.8)):  # fork
        a.box((0.10, 0.008, 0.002), (0.10, 0, 0.019), "alu", rot=(0, -0.14, 0), bevel=0.0005)
        a.box((0.028, 0.022, 0.002), (0.042, 0, 0.0125), "alu", bevel=0.0005)
        for s in (-0.008, 0, 0.008):
            a.box((0.034, 0.0035, 0.002), (0.013, s, 0.011), "alu", rot=(0, 0.1, 0), bevel=0)
    for x, y, r, m in ((-0.24, -0.16, 0.7, "enamel_white"), (0.28, 0.06, 2.6, "enamel_white"), (0.14, 0.33, -0.6, "paint_green")):
        with a.at((x, y, z), (0, 0, r)):
            a.mug(mat=m)
            a.lathe([(0, 0.05), (0.0375, 0.05), (0.0375, 0.051), (0, 0.0515)], (0, 0, 0), "glass_brown", segs=14)
    with a.at((0.02, 0.02, z)):
        a.bottle(0.037, 0.27, "glass_brown")
    with a.at((0.56, -0.12, z + 0.034), (PI / 2, 0, 0.5)):  # an empty one lies on its side
        a.bottle(0.034, 0.24, "glass_green", stop=False)
    with a.at((-0.1, -0.03, z)):  # ashtray: a dented, cut-down tin
        a.hollow([(0, 0), (0.05, 0), (0.052, 0.003), (0.05, 0.028), (0.047, 0.029), (0.047, 0.005), (0, 0.005)], "tin_rust", 18, 0.2, 0.03)
        a.lathe([(0, 0.013), (0.043, 0.009), (0.043, 0.0095), (0, 0.016)], (0, 0, 0), "ember_ash", segs=14)
        for an, l in ((0.4, 0.045), (2.3, 0.035), (4.0, 0.04), (5.2, 0.03)):
            c = Vector((0.025 * math.cos(an), 0.025 * math.sin(an), 0.016))
            d = Vector((math.cos(an + 0.4), math.sin(an + 0.4), 0.45)).normalized()
            a.tube([c, c + d * l * 0.6], 0.004, "ceramic", segs=6)
            a.tube([c + d * l * 0.6, c + d * l], 0.0041, "onion", segs=6)
    for i, (x, y, r) in enumerate(((0.10, -0.18, 0.2), (0.16, -0.19, 1.3), (0.13, -0.13, 2.0))):  # playing cards
        a.box((0.062, 0.09, 0.001), (x, y, z + 0.0012 + 0.0012 * i), "label", rot=(0, 0, r), bevel=0)
        a.box((0.016, 0.02, 0.0004), (x, y, z + 0.0019 + 0.0012 * i), "tomato" if i != 1 else "carve", rot=(0, 0, r + PI / 4), bevel=0)
    soot("wood_pale", (0.47, -0.36, top), 0.07, 0.8, "#1E1610")
    a.finish(tex=tex, cam=(1.0, -1.2, 0.8))
    look("PalletTable_top", (0.55, -0.95, 1.5), (0, 0, 0.72), 35)


def CrateStool(tex):
    a = Kit("SM_Dorm_Kitchen_CrateStool", seed=41)
    L, W, H = 0.42, 0.38, 0.385  # L along x
    for sx in (1, -1):
        for sy in (1, -1):
            a.box((0.034, 0.034, H - 0.014), (sx * (L / 2 - 0.029), sy * (W / 2 - 0.029), (H - 0.014) / 2), "wood_weathered", bevel=0.004)
    z = 0.012
    for i, h in enumerate((0.105, 0.09, 0.11)):
        for s in (1, -1):
            m = ("wood_pale", "wood_weathered")[(i + (s > 0)) % 2]
            a.box((L, 0.012, h), (0, s * (W / 2 - 0.006), z + h / 2), m, rot=(0, a.u(-0.015, 0.015), 0), bevel=0.003, warp=0.003, cuts=3)
            a.box((0.012, W - 0.026, h), (s * (L / 2 - 0.006), 0, z + h / 2), "wood_pale", rot=(a.u(-0.015, 0.015), 0, 0), bevel=0.003, warp=0.002, cuts=2)
            for e in (1, -1):
                for k in (0.3, 0.7):
                    a.nail((e * (L / 2 - 0.026), s * (W / 2 + 0.001), z + h * k), (0, s, 0), 0.005)
                    a.nail((s * (L / 2 + 0.001), e * (W / 2 - 0.03), z + h * k), (s, 0, 0), 0.005)
        z += h + 0.022
    for i in range(4):
        w = L / 4
        a.box((w * 0.88, W - 0.004, 0.014), (-L / 2 + w * (i + 0.5), 0, H - 0.007), ("wood_weathered", "wood_pale")[i % 2], rot=(0, 0, a.u(-0.01, 0.01)), bevel=0.003, warp=0.001, cuts=2)
    a.tube([(0.208, -0.05, 0.19), (0.235, -0.045, 0.18), (0.24, 0, 0.165), (0.235, 0.045, 0.18), (0.208, 0.05, 0.19)], 0.007, "rope", segs=7, smooth_path=3)  # rope handle
    for y in (-0.05, 0.05):
        a.sphere(0.012, (0.213, y, 0.19), "rope", u=8, v=6)

    # cushion sewn from two sacks
    def skin(sgn):
        def fn(u, v):
            x, y = 2 * u - 1, 2 * v - 1
            r = max(0.0, (1 - abs(x) ** 3.2) * (1 - abs(y) ** 3.2)) ** 0.42
            sag = 1 - 0.28 * math.exp(-(x * x + y * y) / 0.18)
            wr = 0.006 * noise.noise((x * 2.2, y * 2.2, 1.0 + sgn)) + 0.0045 * math.sin(16 * math.atan2(y, x)) * max(abs(x), abs(y)) ** 3
            k = 1 + 0.05 * noise.noise((x, y, 3))
            z = 0.019 + ((0.052 * sag + wr) * r if sgn > 0 else -0.0185 * r)
            return Vector((x * 0.20 * k * (1 - 0.06 * y * y), y * 0.18 * k * (1 - 0.06 * x * x), z))
        return fn
    a.density = 1.4
    up, dn, N, t = skin(1), skin(-1), 16, bmesh.new()
    for f in (up, dn):
        g = [[t.verts.new(f(i / N, j / N)) for i in range(N + 1)] for j in range(N + 1)]
        for j in range(N):
            for i in range(N):
                t.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])).smooth = True
    bmesh.ops.remove_doubles(t, verts=t.verts, dist=0.0004)
    with a.at((0, 0, H)):
        a.add(t, "burlap")
        rim = [(i / N, 0) for i in range(N)] + [(1, i / N) for i in range(N)] + [(1 - i / N, 1) for i in range(N)] + [(0, 1 - i / N) for i in range(N)]
        a.tube([up(*p) for p in rim], 0.005, "rope", segs=6, closed=True)
        for k in range(0, len(rim), 2):  # stitches over the seam
            p = up(*rim[k])
            d = (Vector((0, 0, 0.019)) - p).normalized() * 0.016
            a.tube([p + d + Vector((0, 0, 0.016)), p - d * 0.35 + Vector((0, 0, 0.003)), p + d + Vector((0, 0, -0.008))], 0.0022, "cloth_white", segs=4)
        a.shell(lambda u, v: up(0.56 + 0.24 * u, 0.2 + 0.26 * v) + Vector((0, 0, 0.003)), 5, 5, 0.002, "cloth_blue")  # patch
        for k in range(6):
            for uu, vv, du, dv in ((0.56 + 0.048 * k, 0.2, 0, 0.02), (0.56 + 0.048 * k, 0.46, 0, 0.02), (0.56, 0.2 + 0.052 * k, 0.02, 0), (0.8, 0.2 + 0.052 * k, 0.02, 0)):
                a.tube([up(uu - du, vv - dv) + Vector((0, 0, 0.005)), up(uu + du, vv + dv) + Vector((0, 0, 0.005))], 0.0016, "cloth_white", segs=4)
        for x in (-0.16, 0.16):  # ties down the crate's sides
            for s in (1, -1):
                a.tube([(x, s * 0.178, 0.022), (x * 1.02, s * 0.195, -0.008), (x * 1.04, s * 0.196, -0.06), (x, s * 0.195, -0.11)], 0.004, "cloth_white", segs=5, smooth_path=2)
                a.nail((x, s * 0.1995, -0.10), (0, s, 0), 0.007)
    weave("burlap", 0.009)
    a.finish(tex=tex, cam=(1.0, -1.2, 0.75))


def BeerCrateStool(tex):
    a = Kit("SM_Dorm_Kitchen_BeerCrateStool", seed=43)
    L, W, D = 0.40, 0.31, 0.29  # crate standing on its end: L up, W along y, D along x with the open side to +x
    P = "plastic_red"
    with a.at((-D / 2, 0, L / 2), axes((0, 0, 1), (0, -1, 0), (1, 0, 0))):
        # local: x = up, z = out of the crate's mouth (world +x)
        for s in (1, -1):
            for z, h, t in ((0.012, 0.024, 0.016), (D - 0.016, 0.032, 0.02), (D * 0.56, 0.02, 0.013)):
                a.box((L, t, h), (0, s * (W / 2 - t / 2), z), P, bevel=0.003)
                a.box((t, W - 0.002, h), (s * (L / 2 - t / 2), 0, z), P, bevel=0.003)
            a.box((L - 0.02, 0.004, D * 0.5), (0, s * (W / 2 - 0.009), D * 0.29), P, bevel=0)
            a.box((0.004, W - 0.02, D * 0.5), (s * (L / 2 - 0.009), 0, D * 0.29), P, bevel=0)
            for k in range(6):
                a.box((0.012, 0.012, D - 0.01), (-L / 2 + 0.03 + (L - 0.06) * k / 5, s * (W / 2 - 0.0062), D / 2), P, bevel=0.002)
            for k in range(5):
                whole = k in (0, 4)
                a.box((0.012, 0.012, D - 0.01 if whole else D * 0.56), (s * (L / 2 - 0.0062), -W / 2 + 0.03 + (W - 0.06) * k / 4, D / 2 if whole else D * 0.285), P, bevel=0.002)
            for e in (1, -1):
                a.box((0.028, 0.028, D - 0.004), (s * (L / 2 - 0.014), e * (W / 2 - 0.014), D / 2), P, bevel=0.007, segs=2)
            a.box((0.18, 0.0025, 0.07), (0, s * (W / 2 + 0.0002), D * 0.3), "paint_white", bevel=0.0005)
        for k in range(8):  # ribbed base
            a.box((0.01, W - 0.02, 0.006), (-L / 2 + 0.025 + (L - 0.05) * k / 7, 0, 0.006), P, bevel=0.001)
        for k in range(6):
            a.box((L - 0.02, 0.01, 0.006), (0, -W / 2 + 0.025 + (W - 0.05) * k / 5, 0.009), P, bevel=0.001)
        for k in range(1, 4):  # bottle cells
            a.box((0.004, W - 0.02, 0.12), (-L / 2 + L * k / 4, 0, 0.07), P, bevel=0)
        for k in range(1, 3):
            a.box((L - 0.02, 0.004, 0.1195), (0, -W / 2 + W * k / 3, 0.07), P, bevel=0)
        for x, y in ((-0.15, -0.103), (-0.05, 0.0), (-0.15, 0.103)):  # forgotten empties
            with a.at((x - 0.012, y, 0.014)):
                a.bottle(0.034, 0.235, "glass_brown", stop=False)
    # plank seat lashed on
    z = L
    for i, (y, w) in enumerate(((-0.1, 0.185), (0.1, 0.19))):
        a.box((0.40, w, 0.028), (0.0, y, z + 0.014), ("wood_pale", "wood_weathered")[i], rot=(0, 0, a.u(-0.012, 0.012)), bevel=0.006, segs=2, warp=0.0012, cuts=3)
    for x in (-0.095, 0.085):
        for y in (-0.16, -0.06, 0.06, 0.16):
            a.nail((x, y, z + 0.029), r=0.006)
    for x in (-0.12, 0.10):
        for d in (0, 0.013):
            a.tube([(x + d, s * p, z + q) for s, p, q in ((-1, W / 2 - 0.012, -0.04), (-1, W / 2 + 0.006, -0.035), (-1, 0.202, -0.004), (-1, 0.2, 0.031), (0, 0, 0.032), (1, 0.2, 0.031), (1, 0.202, -0.004), (1, W / 2 + 0.006, -0.035), (1, W / 2 - 0.012, -0.04))], 0.006, "rope", segs=6)
    a.finish(tex=tex, cam=(1.0, -0.9, 0.6))


# ---- 9. apron -----------------------------------------------------------------------------------------------------------------
def Apron(tex):
    a = Kit("SM_Dorm_Kitchen_Apron", seed=52)
    hx, hy = 2.9, 3.5

    def edge(an):  # ragged outline of the dirt under it
        c, s = math.cos(an), math.sin(an)
        r = 1 / (abs(c / (hx - 0.08)) ** 5 + abs(s / (hy - 0.08)) ** 5) ** 0.2
        return r * (1 - 0.1 * abs(noise.noise((c * 3, s * 3, 5))))
    n = 64
    rings = [[(edge(2 * PI * k / n) * f * math.cos(2 * PI * k / n), edge(2 * PI * k / n) * f * math.sin(2 * PI * k / n), z) for k in range(n)]
             for f, z in ((1.0, 0.0), (0.985, 0.008), (0.9, 0.013), (0.3, 0.013))]
    a.density = 0.7
    a.loft(rings[::-1], "dirt", smooth=False)
    a.faint()
    a.density = 1.0
    laid = []
    for poly, c in cells(a.rng, hx, hy, 34, 0.06, relax=1):
        corner = any(abs(abs(p.x) - hx) < 1e-3 and abs(abs(p.y) - hy) < 1e-3 for p in poly)
        if corner and a.rng.random() < 0.6:
            continue  # this corner has broken away
        slab_piece(a, poly, c, a.u(0.03, 0.042), a.rng.choice(("slab", "slab", "concrete")), hx, hy, step=0.17, jit=0.06, rim=0.2, tilt=0.007, bevel=0.012)
        laid.append((poly, c))
    for poly, c in laid:  # stones and crumbs in the joints
        for p, q in zip(poly, poly[1:] + poly[:1]):
            if any(abs(abs(p[i]) - m) < 1e-3 and abs(abs(q[i]) - m) < 1e-3 for i, m in ((0, hx), (1, hy))):
                continue
            for k in range(int((q - p).length * 3.0)):
                s = p.lerp(q, a.rng.random())
                s = s + (s - c).normalized() * 0.018
                r = a.u(0.009, 0.02)
                a.lump(r, (s.x, s.y, 0.016 + r * 0.45), a.rng.choice(("stone", "concrete", "dirt")), (1.2, 0.9, 0.7), sub=0, rough=0.4)
            if a.rng.random() < 0.10:  # weeds
                s = p.lerp(q, a.u(0.2, 0.8)) + (p.lerp(q, 0.5) - c).normalized() * 0.03
                for b in range(6):
                    an, hgt, lean = a.u(0, 6.28), a.u(0.04, 0.09), a.u(0.2, 0.9)
                    d, o = Vector((math.cos(an), math.sin(an), 0)), Vector((-math.sin(an), math.cos(an), 0))
                    o *= 0.006
                    a.shell(lambda u, v: Vector((s.x, s.y, 0.012)) + d * (0.008 + lean * hgt * v * v) + o * (2 * u - 1) * (1 - 0.85 * v) + Vector((0, 0, hgt * v * (1 - 0.25 * lean * v))), 1, 2, 0.0012, "leaf")
    for k in range(26):  # broken bits round the edge
        an = a.u(0, 2 * PI)
        e, r = edge(an) * a.u(0.93, 1.0), a.u(0.02, 0.04)
        a.lump(r, (e * math.cos(an), e * math.sin(an), 0.008 + r * 0.3), "concrete", (1.3, 1.0, 0.55), sub=0 if r < 0.028 else 1, rough=0.45)
    for k in range(9):  # cold coals and two burnt sticks on the fire spot
        an, d = k * 2.4, 0.05 + 0.035 * k
        a.lump(a.u(0.012, 0.024), (0.7 + d * math.cos(an), -1.3 + d * math.sin(an), 0.046), "coal_dead", (1.3, 0.9, 0.7), sub=0, rough=0.45)
    a.limb((0.52, -1.44, 0.054), (0.86, -1.22, 0.060), 0.014, 0.009, "wood_charred", wob=0.006, n=4, segs=7)
    a.limb((0.75, -1.50, 0.053), (0.66, -1.16, 0.064), 0.011, 0.008, "wood_charred", wob=0.005, n=4, segs=7)
    for m in ("slab", "concrete", "dirt"):
        soot(m, (0.7, -1.3, 0.03), 0.42, 0.9, "#17120F")  # somebody's camp fire
    for m in ("slab", "concrete"):
        cracks(m, 1.1, 0.012)
        soot(m, (-1.2, 1.6, 0.03), 0.5, 0.35, "#3A2E22")  # old spill
    a.finish(tex=tex, cam=(1.0, -0.8, 0.7))
    look("Apron_near", (2.2, -3.0, 1.65), (0.3, -0.8, 0.0), 30)


ASSETS = dict(Shack=(Shack, 4096), Counter=(Counter, 2048), Stove=(Stove, 2048), BarrelGrill=(BarrelGrill, 2048), GrillCoals=(GrillCoals, 512), FishRack=(FishRack, 2048),
              PalletTable=(PalletTable, 2048), CrateStool=(CrateStool, 1024), BeerCrateStool=(BeerCrateStool, 1024), Apron=(Apron, 2048))

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    size = next((int(x[4:]) for x in args if x.startswith("tex=")), None)
    for name in [x for x in args if "=" not in x] or list(ASSETS):
        fn, tex = ASSETS[name]
        fn(size or tex)
