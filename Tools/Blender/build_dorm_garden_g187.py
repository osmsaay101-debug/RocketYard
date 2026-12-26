"""
G-189: the plants are not in the game any more (the user did not want them), only SM_Dorm_WallLamp is.
Dorm yard garden (G-187): planted tyres, a drum, wall beds, hedge, ivy, a pallet box, edging stones, a wild tuft and the wall lamp.

  blender --background --factory-startup --python Tools/Blender/build_dorm_garden_g187.py -- [TyreA BedB Lamp ...] [tex=512] [nolod]
  (no names = all)

The far copies (LOD/<name>_LOD2.fbx, _LOD3.fbx) are put together from the same pieces: fewer and bigger leaves of two triangles,
flowers as small discs, the solid parts reduced.

Like the trees of G-29 every plant is made in two steps: a "sheet" with the solid parts and a few dozen template leaves, flowers
and stones goes through dorm_detail_kit (unwrap + bake); the real plant then borrows the UVs of those templates.
Leaves are single-sided (two-sided material); their normals lean outwards, so a bush is lit like one soft body.

Axes: metres, Z up, ground at z = 0, origin in the middle. Things that stand against a wall (Bed, Ivy, WallLamp) have the wall
plane at Y = 0 and reach to -Y in Blender. The import flips Y, so in UNREAL the wall is at Y = 0 and they reach to +Y:
an actor with yaw 0 belongs on a wall whose free side looks to +Y.
"""
import math
import os
import random
import sys
from contextlib import contextmanager

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from build_dorm_trees_g29 import GOLD, UP, Nodes, lerp, step, strip, strip_faces, tube
from dorm_detail_kit import Asset, shoot, style

PI, X, Y = math.pi, Vector((1, 0, 0)), Vector((0, 1, 0))
OVAL = [(0.0, 0.0), (0.36, 1.0), (0.72, 0.72), (1.0, 0.0)]                          # 4 triangles
LONG = [(0.0, 0.30), (0.25, 0.88), (0.5, 1.0), (0.78, 0.68), (1.0, 0.0)]            # 7
GRASS = [(0.0, 0.7), (0.35, 1.0), (0.7, 0.7), (1.0, 0.0)]                           # 5
PINNA = [(0.0, 0.0), (0.38, 1.0), (1.0, 0.0)]                                       # 2

# pr runs from fresh (0) to deep green (0.9); above that a few tired leaves
GREENS = {
    "lf_fresh": ([(0.0, "#B4D45C"), (0.3, "#7DB23C"), (0.6, "#4A8A2F"), (0.88, "#2C6129"), (1.0, "#A3A045")], True),
    "lf_deep": ([(0.0, "#8CBF50"), (0.3, "#559539"), (0.6, "#33722F"), (0.88, "#1F4E29"), (1.0, "#7E8A3A")], True),
    "lf_hedge": ([(0.0, "#A9CC55"), (0.3, "#6BA339"), (0.6, "#3F7D2D"), (0.88, "#25552A"), (1.0, "#8E9440")], True),
    "lf_ivy": ([(0.0, "#A3C95A"), (0.3, "#5E9A3D"), (0.6, "#347031"), (0.88, "#1E4B2A"), (1.0, "#A08A3E")], False),
    "lf_grass": ([(0.0, "#C3D670"), (0.3, "#8DB845"), (0.6, "#5A9235"), (0.88, "#356B2D"), (1.0, "#C9B871")], False),
    "lf_blue": ([(0.0, "#A9CBA0"), (0.3, "#74A67C"), (0.6, "#4A8060"), (0.88, "#2F5F49"), (1.0, "#8D9A63")], True),
}
# middle, inside of the petals, outside
BLOOMS = {
    "fl_red": ("#6E1410", "#B81F1A", "#E23B2C"), "fl_orange": ("#7A3A10", "#E2641A", "#F89A2E"), "fl_yellow": ("#B8741A", "#F0B322", "#FBD94A"),
    "fl_white": ("#E9B32A", "#E7E6D6", "#FBF8EC"), "fl_pink": ("#E8C24A", "#D7497F", "#F08DB0"), "fl_violet": ("#EFE3B0", "#6A43B0", "#9C74D8"),
    "fl_sky": ("#F2E6A8", "#4A6FC8", "#86A8EA"),
}


# -- materials -------------------------------------------------------------------------------------------------------
def mat_leaf(name, tones, veins):
    """pc = (along 0..1, across -1..1, seed), pr = tone."""
    q = Nodes(name)
    av = q.f("ABSOLUTE", q.y)
    streak = q.noise(q.vec(q.f("MULTIPLY", q.x, 1.8), q.f("MULTIPLY", q.y, 2.4), q.z), 1.5, 4.0, 0.65)
    blot = q.noise(q.vec(q.f("MULTIPLY", q.x, 4.0), q.y, q.f("ADD", q.z, 9.0)), 1.0, 4.0, 0.6)
    col = q.tones(q.f("ADD", q.pr, q.f("MULTIPLY", q.f("SUBTRACT", blot, 0.5), 0.22)), tones)
    col = q.shade(col, q.ramp(streak, 0.3, 0.7, (0.84, 1.16)))
    col = q.mix(q.f("MULTIPLY", q.ramp(av, 0.72, 1.0), 0.28), col, "#D6E08A")         # light catches the rim
    vein = q.ramp(av, 0.15, 0.04)
    h = q.f("SUBTRACT", q.f("MULTIPLY", streak, 0.4), q.f("MULTIPLY", vein, 0.8))
    if veins:
        w = q.f("SINE", q.f("MULTIPLY", q.f("SUBTRACT", q.x, q.f("MULTIPLY", av, 0.18)), 44.0))
        side = q.ramp(w, 0.7, 1.0)
        vein = q.f("MAXIMUM", vein, q.f("MULTIPLY", side, 0.45))
        h = q.f("SUBTRACT", h, q.f("MULTIPLY", side, 0.45))
    col = q.mix(q.f("MULTIPLY", vein, 0.24), col, "#DCE6A0")
    col = q.shade(col, q.ramp(q.x, 0.0, 0.38, (0.55, 1.0)))                            # shadow where it leaves the stem
    q.end(col, q.ramp(streak, 0.3, 0.7, (0.50, 0.68)), h, 0.0022)


def mat_bloom(name, c):
    """pc = (distance from the middle 0..1, angle, seed), pr = tone."""
    q = Nodes(name)
    streak = q.noise(q.vec(q.f("MULTIPLY", q.x, 0.8), q.f("MULTIPLY", q.y, 5.0), q.z), 2.0, 3.0, 0.6)
    col = q.mix(q.ramp(q.f("ADD", q.x, q.f("MULTIPLY", q.f("SUBTRACT", streak, 0.5), 0.5)), 0.25, 0.85), c[1], c[2])
    col = q.shade(col, q.f("ADD", q.f("MULTIPLY", q.pr, 0.28), q.ramp(streak, 0.3, 0.7, (0.76, 0.98))))
    eye = q.ramp(q.x, 0.30, 0.20)
    col = q.mix(eye, col, c[0])
    q.end(col, 0.6, q.f("ADD", q.f("MULTIPLY", streak, 0.5), eye), 0.003)


def mat_mass(name, dark, light):
    """The inside of a bush: leaves in the shade."""
    q = Nodes(name)
    pos = q.geo.outputs["Position"]
    warp = q.noise(pos, 9.0, 3.0)
    v = q.n("ShaderNodeVectorMath", {0: q.mul(pos, (1.0, 1.0, 1.5)), 1: q.mul(q.vec(warp, warp, warp), (0.05, 0.07, 0.03))}, operation="ADD").outputs[0]
    cell = q.n("ShaderNodeTexVoronoi", {"Vector": v, "Scale": 26.0})
    tone = q.n("ShaderNodeSeparateXYZ", {0: cell.outputs["Color"]}).outputs[0]
    near = q.ramp(cell.outputs["Distance"], 0.65, 0.05)
    col = q.shade(q.mix(tone, dark, light), q.ramp(near, 0.0, 1.0, (0.35, 1.0)))
    q.end(col, 0.85, near, 0.02)


def wash(q, col, pos, z, on, lost):
    """Lime wash brushed over col where `on` is 1; lost: how much of it is gone."""
    fine, big = q.noise(pos, 34.0, 8.0, 0.7), q.noise(pos, 7.0, 5.0, 0.62)
    brush = q.noise(q.mul(pos, (9.0, 9.0, 40.0)), 2.0, 5.0, 0.6)
    there = q.f("MULTIPLY", on, q.ramp(q.f("ADD", q.f("MULTIPLY", big, 0.65), q.f("MULTIPLY", fine, 0.35)), lost - 0.03, lost + 0.02))
    white = q.shade(q.mix(q.ramp(big, 0.35, 0.65), "#ECE7DA", "#D3CCBA"), q.ramp(brush, 0.3, 0.7, (0.90, 1.06)))
    col = q.mix(there, col, white)
    splash = q.f("MULTIPLY", q.ramp(z, 0.10, 0.0), q.ramp(fine, 0.3, 0.6))
    return q.mix(q.f("MULTIPLY", splash, 0.75), col, "#5B4631"), there, fine, brush


def mat_stone(name):
    q = Nodes(name)
    pos = q.geo.outputs["Position"]
    z = q.n("ShaderNodeSeparateXYZ", {0: pos}).outputs[2]
    grain = q.noise(pos, 18.0, 8.0, 0.7)
    col = q.mix(q.ramp(grain, 0.35, 0.65), "#7C7467", "#A39A8A")
    col, there, fine, brush = wash(q, col, pos, z, 1.0, 0.45)
    moss = q.f("MULTIPLY", q.ramp(q.noise(pos, 12.0, 6.0, 0.7), 0.56, 0.64), q.ramp(z, 0.13, 0.02))
    col = q.cavity(q.mix(q.f("MULTIPLY", moss, 0.6), col, "#66803A"), 0.03)
    q.end(col, 0.9, q.f("ADD", q.f("MULTIPLY", there, 0.45), q.f("ADD", grain, q.f("MULTIPLY", brush, 0.25))), 0.010)


def mat_tyre(name):
    q = Nodes(name)
    pos = q.geo.outputs["Position"]
    x, y, z = q.n("ShaderNodeSeparateXYZ", {0: pos}).outputs
    r = q.f("SQRT", q.f("ADD", q.f("MULTIPLY", x, x), q.f("MULTIPLY", y, y)))
    grain, big = q.noise(pos, 26.0, 7.0, 0.7), q.noise(pos, 5.0, 4.0)
    col = q.mix(q.ramp(grain, 0.35, 0.65), "#232222", "#3D3B39")
    edge = q.f("ADD", q.f("ADD", z, q.f("MULTIPLY", q.f("SUBTRACT", big, 0.5), 0.16)), q.f("MULTIPLY", q.f("SUBTRACT", r, 0.45), -0.35))
    col, there, fine, brush = wash(q, col, pos, z, q.ramp(edge, 0.205, 0.225), 0.42)
    dust = q.f("MULTIPLY", q.ramp(z, 0.22, 0.0), q.ramp(grain, 0.3, 0.65))
    col = q.mix(q.f("MULTIPLY", dust, 0.6), col, "#7A674C")
    ring = q.ramp(q.f("SINE", q.f("MULTIPLY", r, 190.0)), 0.6, 1.0)
    col = q.cavity(col, 0.05)
    q.end(col, q.ramp(there, 0.0, 1.0, (0.78, 0.92)), q.f("SUBTRACT", q.f("ADD", grain, q.f("MULTIPLY", there, 0.35)), q.f("MULTIPLY", ring, 0.5)), 0.006)


def mat_soil(name):
    q = Nodes(name)
    pos = q.geo.outputs["Position"]
    crumb = q.n("ShaderNodeTexVoronoi", {"Vector": pos, "Scale": 55.0}).outputs["Distance"]
    n1, n2 = q.noise(pos, 16.0, 8.0, 0.72), q.noise(pos, 4.0, 4.0)
    col = q.mix(q.ramp(n1, 0.35, 0.65), "#2A1C12", "#54391F")
    col = q.shade(col, q.ramp(n2, 0.3, 0.7, (0.75, 1.15)))
    chip = q.ramp(q.n("ShaderNodeTexVoronoi", {"Vector": pos, "Scale": 34.0}).outputs["Distance"], 0.12, 0.08)
    col = q.mix(q.f("MULTIPLY", chip, 0.6), col, "#8A7250")
    q.end(q.cavity(col, 0.05), 0.95, q.f("SUBTRACT", n1, q.f("MULTIPLY", crumb, 0.8)), 0.018)


def mat_stalk(name, a, b):
    q = Nodes(name)
    g = q.noise(q.mul(q.pc, (60.0, 60.0, 9.0)), 1.6, 5.0, 0.65)
    q.end(q.mix(q.ramp(q.f("ADD", g, q.f("MULTIPLY", q.f("SUBTRACT", q.pr, 0.5), 0.3)), 0.32, 0.68), a, b), 0.75, g, 0.004)


# -- a plant ---------------------------------------------------------------------------------------------------------
class Garden:
    def __init__(self, name, seed, wall=False):
        self.a, self.R, self.wall = Asset(name, seed), random.Random(seed), wall
        self.parts, self.real, self.slot, self.libs, self.kind = [], [], 0, {}, {}
        self.keep = 0.10                                                              # how much of the solid parts LOD 3 keeps
        for k, (tones, veins) in GREENS.items():
            mat_leaf(k, tones, veins)
        for k, c in BLOOMS.items():
            mat_bloom(k, c)
        mat_mass("mass", "#122A16", "#33662B")
        mat_stone("wash_stone")
        mat_tyre("tyre")
        mat_soil("soil")
        mat_stalk("stalk", "#4F7A30", "#8FAE55")
        mat_stalk("woody", "#4A3A2A", "#8E765A")
        for k in ("wash_stone", "tyre"):
            kit.STYLES.setdefault(k, {})                                              # the kit asks for the name; the material is there already

    # step 1: the sheet
    def _off(self, z=5.0):
        self.slot += 1
        return Vector((60 + (self.slot % 12) * 1.2, 60 + (self.slot // 12) * 2.5, z))

    def part(self, co, faces, mat, pc, pr, density=1.0, here=True):
        a, off = self.a, Vector() if here else self._off()
        if mat not in a.mats:
            a.mats.append(mat)
        n0, f0, vs = len(a.bm.verts), len(a.bm.faces), []
        for i, c in enumerate(co):
            v = a.bm.verts.new(Vector(c) + off)
            v[a.pc], v[a.pr] = Vector(pc[i]), pr
            vs.append(v)
        for f in faces:
            g = a.bm.faces.new([vs[k] for k in f])
            g.material_index, g.smooth, g[a.td] = a.mats.index(mat), True, density
        self.parts.append((n0, f0, [tuple(f) for f in faces], len(co)))
        if here:
            self.put(len(self.parts) - 1, co)
        return len(self.parts) - 1

    @contextmanager
    def solid(self, density=1.0, here=True):
        """What the kit adds inside is a one-off part (here) or a template to put down many times: use got["id"], got["co"]."""
        bm, got = self.a.bm, {}
        n0, f0, self.a.density = len(bm.verts), len(bm.faces), density
        yield got
        self.a.density = 1.0
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.verts.index_update()
        co = [v.co.copy() for v in bm.verts[n0:]]
        self.parts.append((n0, f0, [tuple(v.index - n0 for v in f.verts) for f in bm.faces[f0:]], len(co)))
        got["id"], got["co"] = len(self.parts) - 1, co
        if here:
            self.put(got["id"], co)
        else:
            off = self._off(0.0)                                                      # same height: the dirt comes from the ground up
            for v in bm.verts[n0:]:
                v.co += off

    def put(self, tid, co, soft=None):
        """soft: (direction, weight) the normals lean to"""
        assert len(co) == self.parts[tid][3]
        if self.wall:
            for c in co:
                c.y = min(c.y, -0.004)
        self.real.append((tid, co, soft))

    def leaves(self, mat, shape, n, length, width, density=3.0, top=0.93):
        key = (mat, tuple(shape))
        if key not in self.libs:
            out = []
            for i in range(n):
                tone, seed = i / (n - 1) * top if i < n - 1 else 1.0, self.R.uniform(0, 90)
                co = strip(Vector(), Y, X, length, width, shape, lambda d, t: d, UP)
                pc = []
                for t, hw in shape:
                    pc += [(t, 0.0, seed)] if hw <= 0 else [(t, -1.0, seed), (t, 1.0, seed)]
                tid = self.part(co, strip_faces(shape), mat, pc, tone, density, here=False)
                m = len(co) - 1
                wide = 1 if shape[0][1] <= 0 else 4 if m == 8 else 2                      # first corner of the widest row
                self.kind[tid] = ("leaf", [0, wide, m, wide + 1], 0.12)
                out.append((tone, tid))
            self.libs[key] = (shape, out)
        return self.libs[key]

    def near(self, lib, tone):
        if self.R.random() > 0.015:
            tone = min(0.9, max(0.0, tone))
        else:
            tone = 1.0
        return self.R.choice(sorted(lib[1], key=lambda x: abs(x[0] - tone))[:3 if tone < 1 else 1])[1]

    def flat(self, mat, pts, faces, n, size, density=3.0):
        """Templates from an outline in the plane: pts (x, y, z), pc for blooms is (radius, angle) and for leaves (along, across)."""
        out = []
        for i in range(n):
            seed = self.R.uniform(0, 90)
            if mat.startswith("fl_"):
                pc = [(math.hypot(p[0], p[1]), math.atan2(p[1], p[0]), seed) for p in pts]
            else:
                wide = max(p[0] for p in pts)
                pc = [(p[1], p[0] / wide, seed) for p in pts]
            tone = i / max(1, n - 1) * (1.0 if mat.startswith("fl_") else 0.93)
            tid = self.part([Vector((p[0], p[1], 0)) * size for p in pts], faces, mat, pc, tone, density, here=False)
            m = len(pts) - 1
            self.kind[tid] = ("bloom", [1 + round(k * m / 6) % m for k in range(6)], 0.0) if mat.startswith("fl_") else ("leaf", [0, 2, 4, 6], 0.30)
            out.append((tone, tid))
        return (pts, out)

    def bloom(self, mat, petals, rich=False, cup=0.18, n=3, size=0.05):
        """rich: broad petals (3 triangles each), otherwise 2 triangles each"""
        key = (mat, petals, rich)
        if key not in self.libs:
            pts, w = [(0.0, 0.0, 0.05)], 2 * PI / petals
            for k in range(petals):
                for u, r, z in ((0.0, 0.48, cup * 0.4), (0.18, 0.95, cup), (0.80, 1.0, cup)) if rich else ((0.0, 0.66, cup * 0.6), (0.5, 1.0, cup)):
                    pts.append((r * math.cos(w * (k + u)), r * math.sin(w * (k + u)), z))
            m = len(pts) - 1
            self.libs[key] = self.flat(mat, pts, [(0, 1 + k, 1 + (k + 1) % m) for k in range(m)], n, size, 4.0)
        return self.libs[key]

    # step 2: the pieces of the real plant
    def leaf(self, lib, tone, p, d, up, L, W, sag=0.3, roll=0.0, soft=None):
        w = d.cross(up)
        w = d.orthogonal() if w.length < 1e-3 else w
        w = Matrix.Rotation(roll, 3, d) @ w.normalized()
        self.put(self.near(lib, tone), strip(Vector(p), d, w, L, W, lib[0], lambda q, t: (q - UP * sag * t).normalized(), up), soft)

    def flower(self, lib, p, nrm, r, soft=None):
        n = Vector(nrm).normalized()
        u = Matrix.Rotation(self.R.uniform(0, 2 * PI), 3, n) @ n.orthogonal().normalized()
        v = n.cross(u)
        self.put(self.R.choice(lib[1])[1], [Vector(p) + (u * a + v * b + n * c) * r for a, b, c in lib[0]], soft or (n, 0.4))

    def stem(self, p, q, r, bow=0.0, mat="stalk", soft=None):
        """A thin three-sided stalk; bow bends it to the side."""
        if ("stem", mat) not in self.libs:
            co, f, pc = tube([(0, 0, 0), (0, 0, 0.2), (0, 0, 0.4)], [0.006, 0.005, 0.004], 3)
            self.libs[("stem", mat)] = self.part(co, f, mat, pc, 0.5, 1.5, here=False)
            self.kind[self.libs[("stem", mat)]] = ("stem", [0, 6, 7, 1], 0.0)
        p, q = Vector(p), Vector(q)
        self.put(self.libs[("stem", mat)], tube([p, p.lerp(q, 0.5) + self.rnd() * bow, q], [r, r * 0.85, r * 0.7], 3)[0], soft)

    def rnd(self):
        R = self.R
        return Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized()

    def mound(self, c, size, n, lib, L, W, tone=(0.12, 0.7), low=-0.25, sag=0.35, lumps=0.14, core=0.74, out=0.45):
        """A bush: leaves over a lumpy ball, a dark inside so that nobody looks through. Returns top(v): a point on it."""
        c, (rx, ry, rz), R, s = Vector(c), size, self.R, self.R.uniform(0, 50)

        def at(v, k=1.0):
            m = k * (1 + lumps * 1.8 * noise.noise(v * 2.1 + Vector((s, s, s))))
            return c + Vector((v.x * rx, v.y * ry, v.z * rz)) * m

        for i in range(n):
            z = 1 - (i + 0.5) / n * (1 - low)
            g, h = i * GOLD + R.uniform(-0.25, 0.25), math.sqrt(1 - z * z)
            v = Vector((h * math.cos(g), h * math.sin(g), z))
            nv = Vector((v.x / rx, v.y / ry, v.z / rz + 0.25 / rz)).normalized()
            k = R.random() ** 0.6
            ln = L * R.uniform(0.75, 1.2)
            d = (nv.cross(self.rnd()).normalized() + nv * R.uniform(out * 0.4, out * 1.6) - UP * 0.15).normalized()
            t = lerp(tone[1], tone[0], k * (0.45 + 0.55 * step(z, -0.3, 0.8))) + R.uniform(-0.10, 0.10)
            self.leaf(lib, t, at(v, lerp(0.80, 0.98, k)) - d * ln * 0.45, d, nv, ln, W * ln / L, sag, R.uniform(-0.5, 0.5), (nv, 0.6))
        if core:
            segs, rows, co, faces = 9, 4, [], []
            for j in range(rows):
                e = lerp(math.asin(max(-0.95, low - 0.25)), 1.15, j / (rows - 1))
                for i in range(segs):
                    g = 2 * PI * i / segs
                    co.append(at(Vector((math.cos(e) * math.cos(g), math.cos(e) * math.sin(g), math.sin(e))), core))
            co.append(at(UP, core))
            for j in range(rows - 1):
                for i in range(segs):
                    k = (i + 1) % segs
                    faces.append((j * segs + i, j * segs + k, j * segs + segs + k, j * segs + segs + i))
            faces += [((rows - 1) * segs + i, (rows - 1) * segs + (i + 1) % segs, len(co) - 1) for i in range(segs)]
            self.part(co, faces, "mass", [tuple(p) for p in co], 0.5, 0.45)
        return at

    def dots(self, at, lib, n, r, zlo=0.1, lift=1.0, stem=0.0):
        """Flowers over a mound"""
        R, a0 = self.R, self.R.uniform(0, 6)
        for i in range(n):
            z = lerp(0.97, zlo, (i + 0.5) / n) + R.uniform(-0.05, 0.05)
            h, g = math.sqrt(max(0, 1 - z * z)), a0 + i * GOLD + R.uniform(-0.2, 0.2)
            v = Vector((h * math.cos(g), h * math.sin(g), z))
            p = at(v, lift)
            n_ = (v + UP * 0.35 + self.rnd() * 0.25).normalized()
            if stem:
                self.stem(at(v, 0.7), p + n_ * stem, 0.0035, 0.01)
            self.flower(lib if not isinstance(lib, list) else R.choice(lib), p + n_ * stem, n_, r * R.uniform(0.82, 1.15))

    def ball(self, p, lib, r, n=9, small=0.022):
        """A geranium head: little flowers over a ball"""
        for i in range(n):
            z = 1 - (i + 0.5) / n * 1.35
            h, g = math.sqrt(1 - z * z), i * GOLD
            v = Vector((h * math.cos(g), h * math.sin(g), z))
            self.flower(lib, Vector(p) + v * r * 0.8, v, small * self.R.uniform(0.9, 1.15), (v, 0.6))

    def fan(self, p, lib, n, L, W, lean=(0.1, 0.9), sag=0.5, tone=(0.1, 0.65), foot=0.03):
        """Blades that rise from one place"""
        R, a0 = self.R, self.R.uniform(0, 6)
        for i in range(n):
            u, g = (i + 0.5) / n, a0 + i * GOLD + R.uniform(-0.2, 0.2)
            o = Vector((math.cos(g), math.sin(g), 0))
            le = lerp(*lean, u) + R.uniform(-0.08, 0.08)
            d = (UP * math.cos(le) + o * math.sin(le)).normalized()
            ln = L * R.uniform(0.75, 1.08) * lerp(1.0, 0.8, u)
            self.leaf(lib, lerp(*tone, R.random()), Vector(p) + o * foot * R.random() - UP * 0.03, d, (UP - o * 0.6).normalized(), ln, W * R.uniform(0.8, 1.15), sag * R.uniform(0.7, 1.4), R.uniform(-0.3, 0.3), ((UP + o * 0.4).normalized(), 0.55))

    def fern(self, p, n, L, lib, pairs=13):
        R, a0 = self.R, self.R.uniform(0, 6)
        if "rib" not in self.libs:
            co, f, pc = tube([(0, 0, 0.1 * k) for k in range(5)], [0.005] * 5, 3)
            self.libs["rib"] = self.part(co, f, "stalk", pc, 0.4, 1.2, here=False)
            self.kind[self.libs["rib"]] = ("stem", [0, 12, 13, 1], 0.0)
        for i in range(n):
            g = a0 + 2 * PI * i / n + R.uniform(-0.2, 0.2)
            o, s = Vector((math.cos(g), math.sin(g), 0)), Vector((-math.sin(g), math.cos(g), 0))
            e0, e1, ln = R.uniform(1.0, 1.4), R.uniform(-0.75, -0.15), L * R.uniform(0.8, 1.08)
            q, path, fine = Vector(p) + o * 0.02 - UP * 0.03, [], 16
            for k in range(fine + 1):
                path.append(q.copy())
                e = lerp(e0, e1, (k / fine) ** 1.2)
                q = q + (o * math.cos(e) + UP * math.sin(e) + s * 0.10 * math.sin(k * 0.3 + i)) * ln / fine
            self.put(self.libs["rib"], tube([path[k] for k in (0, 4, 8, 12, 16)], [0.0055, 0.005, 0.004, 0.003, 0.0015], 3)[0], (UP, 0.6))
            base = R.uniform(0.15, 0.55)
            for j in range(pairs):
                u = lerp(0.14, 0.98, j / (pairs - 1))
                k = min(fine - 1, int(u * fine))
                b, tg = path[k].lerp(path[k + 1], u * fine - k), (path[k + 1] - path[k]).normalized()
                up = s.cross(tg)
                up = up if up.z > 0 else -up
                l = L * 0.27 * math.sin(PI * (0.10 + 0.88 * u) ** 0.85) ** 0.75 + 0.012
                for sg in (1, -1):
                    d = (s * sg + tg * 0.45 - UP * 0.12).normalized()
                    self.leaf(lib, base + R.uniform(-0.08, 0.08) - 0.12 * u, b, d, up, l, ln * 0.075, 0.25, 0.0, ((up + UP * 0.5).normalized(), 0.6))

    def spire(self, p, h, lib, r=0.028, n=17, lean=None):
        """A tall bloom: flowers round the upper half of a stalk"""
        R, p = self.R, Vector(p)
        top = p + UP * h + (lean or Vector((R.uniform(-0.05, 0.05), R.uniform(-0.05, 0.05), 0)))
        self.stem(p - UP * 0.04, top, 0.0065, 0.012)
        for i in range(n):
            u = lerp(0.42, 1.0, i / (n - 1))
            o = Vector((math.cos(i * GOLD), math.sin(i * GOLD), 0))
            k = lerp(1.15, 0.5, i / (n - 1))
            self.flower(lib, p.lerp(top, u) + o * r * 0.62 * k, (o - UP * lerp(0.15, -0.7, i / (n - 1))).normalized(), r * k * R.uniform(0.9, 1.1), (o, 0.5))

    def stones(self, n=7, u=9, v=5, density=1.6):
        """Templates of rough edging stones, 1 m long each way of nothing: about 0.21 x 0.17 x 0.19 (5 cm of it in the ground)"""
        out = []
        for i in range(n):
            t, s = bmesh.new(), Vector((self.R.uniform(0, 90), 3.0, i * 7.0))
            bmesh.ops.create_uvsphere(t, u_segments=u, v_segments=v, radius=1.0)
            pw = lambda a, e: math.copysign(abs(a) ** e, a)
            for w in t.verts:
                c = w.co
                k = 1 + 0.30 * noise.noise(c * 1.3 + s)
                w.co = Vector((pw(c.x, 0.55) * 0.100, pw(c.y, 0.60) * 0.078, pw(c.z, 0.55) * 0.088)) * k + Vector((0, 0, 0.045))
            with self.solid(density, here=False) as got:
                self.a.add(t, "wash_stone", smooth=True)
            out.append((got["id"], got["co"]))
        return out

    def row(self, lib, p, q, pitch=0.2):
        """Stones side by side from p to q (both ends belong to the row, so rows can be put end to end)"""
        R, p, q = self.R, Vector(p), Vector(q)
        ln, n = (q - p).length, max(1, round((q - p).length / pitch))
        w = [R.uniform(0.7, 1.3) for _ in range(n)]
        d, x, last = (q - p) / ln, 0.0, None
        yaw = math.atan2(d.y, d.x)
        for k in w:
            b = ln * k / sum(w)
            tid, co = R.choice([s for s in lib if s is not last])
            last = next(s for s in lib if s[0] == tid)
            m = Matrix.Rotation(yaw + R.choice((0, PI)) + R.uniform(-0.12, 0.12), 3, "Z") @ Matrix.Rotation(R.uniform(-0.13, 0.13), 3, "Y")
            sc = Vector((b / 0.2 * 1.03, R.uniform(0.85, 1.12), R.uniform(0.74, 1.22)))
            c = p + d * (x + b / 2) + Vector((-d.y, d.x, 0)) * R.uniform(-0.014, 0.014)
            self.put(tid, [c + m @ Vector((v.x * sc.x, v.y * sc.y, v.z * sc.z)) for v in co])
            x += b

    def bed(self, x0, x1, y0, y1, z, density=0.45, nx=12, ny=5):
        """Bumpy soil, its rim goes down into the ground"""
        co, faces = [], []
        for j in range(ny + 1):
            for i in range(nx + 1):
                p = Vector((lerp(x0, x1, i / nx), lerp(y0, y1, j / ny), 0))
                rim = i in (0, nx) or j in (0, ny)
                p.z = -0.05 if rim and not (self.wall and j == ny) else z + 0.05 * noise.noise(p * 3.7) + 0.02 * j / ny
                co.append(p)
        for j in range(ny):
            for i in range(nx):
                k = j * (nx + 1) + i
                faces.append((k, k + 1, k + nx + 2, k + nx + 1))
        self.part(co, faces, "soil", [tuple(c) for c in co], 0.5, density)

    def disc(self, r, z, density=0.7):
        co, faces, segs = [Vector((0, 0, z + 0.03))], [], 14
        for rr, dz in ((0.55, 0.022), (1.0, 0.0)):
            co += [Vector((rr * r * math.cos(2 * PI * k / segs), rr * r * math.sin(2 * PI * k / segs), z + dz + 0.012 * math.sin(k * 2.4))) for k in range(segs)]
        for k in range(segs):
            j = (k + 1) % segs
            faces += [(0, 1 + k, 1 + j), (1 + k, 1 + segs + k, 1 + segs + j, 1 + j)]
        self.part(co, faces, "soil", [tuple(c) for c in co], 0.5, density)

    # -- bake, put together, export ----------------------------------------------------------------------------------
    def finish(self, tex, shots):
        sheet = self.a.finish(tex=tex, preview=False)
        sm, uv0 = sheet.data, sheet.data.uv_layers.active.data
        co, faces, uvs, smooth, soft = [], [], [], [], []
        for tid, pts, sf in self.real:
            v0, f0, fs, _ = self.parts[tid]
            b = len(co)
            co += [tuple(p) for p in pts]
            for i, f in enumerate(fs):
                p = sm.polygons[f0 + i]
                at = {sm.loops[li].vertex_index - v0: uv0[li].uv.copy() for li in p.loop_indices}
                faces.append([b + k for k in f])
                uvs += [at[k] for k in f]
                smooth.append(p.use_smooth)
                soft += [sf] * len(f)
        name, mat = self.a.name, sm.materials[0]
        bpy.data.objects.remove(sheet)
        sm.name = "sheet"
        me = bpy.data.meshes.new(name)
        me.from_pydata(co, [], faces)
        me.materials.append(mat)
        layer = me.uv_layers.new(name="UVMap")
        for i, u in enumerate(uvs):
            layer.data[i].uv = u
        me.polygons.foreach_set("use_smooth", smooth)
        me.update()
        nr = [c.vector.copy() for c in me.corner_normals]
        for i, s in enumerate(soft):
            if s:
                n = nr[i].lerp(Vector(s[0]), s[1])
                nr[i] = n.normalized() if n.length > 0.05 else Vector(s[0])
        me.normals_split_custom_set(nr)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        lo, hi = [Vector([f(c[i] for c in co) for i in range(3)]) for f in (min, max)]
        print("[GARDEN] %s: %d tris, Unreal cm x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, %d pieces" % (
            name, sum(len(f) - 2 for f in faces), lo.x * 100, hi.x * 100, -hi.y * 100, -lo.y * 100, lo.z * 100, hi.z * 100, len(self.real)))
        if "nolod" in sys.argv or not self.keep:
            far = []
        else:
            far = [self.far(ob, uvs, level) for level in (2, 3)]
        if self.wall:
            backdrop()
        pictures(name, lo, hi, shots)
        for level, o in enumerate(far, 2):                                             # the far copies, for the eye
            ob.hide_render, o.hide_render = True, False
            pictures(name, lo, hi, [("_L%d" % level, *shots[0][1:])])
            o.hide_render = True

    def far(self, ob, uvs, level):
        """LOD 2 or 3 from the pieces: every kth leaf, but bigger"""
        k_leaf, k_bloom, cut = (2.2, 1.35, 0.34) if level == 2 else (5.5, 3.2, self.keep)
        co, faces, uv, nr, sco, sf, suv = [], [], [], [], [], [], []
        seen, at = {"leaf": 0.5, "bloom": 0.5, "stem": 0.5}, 0
        for tid, pts, soft in self.real:
            fs, uvv, mine = self.parts[tid][2], {}, []
            for f in fs:
                for i in f:
                    uvv[i] = uvs[at]
                    mine.append(uvs[at])
                    at += 1
            if tid not in self.kind:
                b = len(sco)
                sco += [tuple(p) for p in pts]
                sf += [[b + i for i in f] for f in fs]
                suv += mine
                continue
            kind, ix, pull = self.kind[tid]
            if kind == "stem" and (pts[-1] - pts[0]).length < (0.10 if level == 2 else 0.25):
                continue
            k = {"leaf": k_leaf, "bloom": k_bloom, "stem": 1.0}[kind]
            seen[kind] += 1.0 / k
            if seen[kind] < 1.0:
                continue
            seen[kind] -= 1.0
            if kind == "bloom" and level == 3:
                ix = [ix[0], ix[1], ix[3], ix[4]]
            q, w = [Vector(pts[i]) for i in ix], [uvv[i].copy() for i in ix]
            um, pm = sum(w, Vector((0, 0))) / len(w), sum(q, Vector()) / len(q)
            if kind == "leaf":
                grow, root = min(1.12 * math.sqrt(k), 2.3), q[0]
                d = q[2] - q[0]
                slim = d.length > 6 * (q[3] - q[1]).length                              # a blade of grass gets broader, not longer
                d.normalize()
                gl = min(grow, 1.08) if slim else grow
                gw = min(grow * grow / gl, 3.5)
                q = [root + d * (v - root).dot(d) * gl + ((v - root) - d * (v - root).dot(d)) * gw for v in q]
                w = [u.lerp(um, pull) for u in w]
            elif kind == "bloom":                                                      # a spot in the middle of a petal: the whole picture would show the gaps
                c = uvv[0].lerp((uvv[2] + uvv[3]) / 2 if len(pts) % 3 == 1 and len(fs) > 15 else uvv[2], 0.66)
                q, w = [pm + (v - pm) * 0.92 * math.sqrt(k) for v in q], [c + (u - uvv[0]) * 0.10 for u in w]
            if self.wall:
                for v in q:
                    v.y = min(v.y, -0.004)
            n = (q[1] - q[0]).cross(q[2] - q[0]) + (q[2] - q[0]).cross(q[3] - q[0])
            n = n.normalized() if n.length > 1e-9 else UP
            if soft:
                if n.dot(Vector(soft[0])) < 0 and kind != "stem":
                    q.reverse()
                    w.reverse()
                    n = -n
                n = n.lerp(Vector(soft[0]), max(soft[1], 0.6)).normalized()
            b = len(co)
            co += [tuple(v) for v in q]
            faces.append([b + i for i in range(len(q))])
            uv += w
            nr += [n] * len(q)
        me = bpy.data.meshes.new("solid")
        me.from_pydata(sco, [], sf)
        me.uv_layers.new(name="UVMap")
        for i, u in enumerate(suv):
            me.uv_layers[0].data[i].uv = u
        o = bpy.data.objects.new("solid", me)
        bpy.context.scene.collection.objects.link(o)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        if sf:
            me.shade_smooth()
            md = o.modifiers.new("d", "DECIMATE")
            md.ratio, md.use_collapse_triangulate = cut if len(sf) > 1000 else min(0.75, cut * 2.2), True
            bpy.ops.object.modifier_apply(modifier="d")
            me = o.data
        nr = [c.vector.copy() for c in me.corner_normals] + nr
        uv = [d.uv.copy() for d in me.uv_layers[0].data] + uv
        b = len(me.vertices)
        co = [tuple(v.co) for v in me.vertices] + co
        faces = [list(f.vertices) for f in me.polygons] + [[b + i for i in f] for f in faces]
        bpy.data.objects.remove(o)
        name, ob.name = ob.name, "near"
        out = bpy.data.meshes.new(name)
        out.from_pydata(co, [], faces)
        out.materials.append(ob.data.materials[0])
        lay = out.uv_layers.new(name="UVMap")
        for i, u in enumerate(uv):
            lay.data[i].uv = u
        out.shade_smooth()
        out.normals_split_custom_set(nr)
        o = bpy.data.objects.new(name, out)
        bpy.context.scene.collection.objects.link(o)
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        os.makedirs(os.path.join(kit.OUT, "LOD"), exist_ok=True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, "LOD", "%s_LOD%d.fbx" % (name, level)), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        o.name, o.hide_render = "far%d" % level, True
        ob.name = name
        print("[GARDEN] %s LOD%d: %d tris" % (name, level, sum(len(f) - 2 for f in faces)))
        return o


def backdrop():
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0.002, 2), rotation=(PI / 2, 0, 0))
    o = bpy.context.object
    o.scale = (12, 8, 1)
    m = bpy.data.materials.new("wall")
    m.use_nodes = True
    next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.50, 0.46, 0.39, 1)
    o.data.materials.append(m)


def pictures(name, lo, hi, shots):
    lo = Vector((lo.x, lo.y, max(lo.z, 0.001) if "Garden" in name else lo.z))      # the ground of the picture is the ground of the yard
    for tag, cam, zoom, tgt in shots:
        mid = (lo + hi) / 2 if tgt is None else Vector(tgt)
        half = (hi - lo) / 2 * zoom
        shoot(name + tag, (Vector((*(mid - half).xy, max(0.001, (mid - half).z) if "Garden" in name else (mid - half).z)), mid + half), cam, size=(1000, 700), target=mid)


# -- the pieces ------------------------------------------------------------------------------------------------------
def tyre_body(g):
    """Truck tyre, lying: 1.05 m wide, 0.32 high, block tread"""
    prof = [(0.300, 0.14), (0.285, 0.25), (0.296, 0.295), (0.345, 0.318), (0.420, 0.320), (0.480, 0.292), (0.512, 0.235), (0.520, 0.150), (0.512, 0.060), (0.470, 0.0), (0.440, -0.045)]
    segs, t, rings = 63, bmesh.new(), []
    for j, (r, z) in enumerate(prof):
        ring = []
        for k in range(segs):
            q = 2 * PI * k / segs
            lug = (0.012 if (k + (j == 7)) % 3 else -0.020) if j in (6, 7, 8) else (0.006 if k % 3 else -0.012) if j == 5 else 0.0
            sagg = 0.006 * math.sin(2 * q + 0.7) + 0.004 * math.sin(3 * q)
            ring.append(t.verts.new(((r + lug + sagg) * math.cos(q), (r + lug + sagg) * math.sin(q), z + (sagg * 0.8 if z > 0.1 else 0))))
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        for k in range(segs):
            t.faces.new((A[k], B[k], B[(k + 1) % segs], A[(k + 1) % segs]))
    with g.solid(1.0):
        g.a.add(t, "tyre", smooth=True)
    g.disc(0.31, 0.235)


SHOT = [("", (0.8, -1.35, 0.62), 1.0, None), ("_b", (-1.0, -0.6, 0.35), 0.8, None)]


def tyre_a(tex):
    g = Garden("SM_Dorm_Garden_TyreA", 1871)
    tyre_body(g)
    lib = g.leaves("lf_fresh", OVAL, 26, 0.12, 0.085)
    red, org = g.bloom("fl_red", 5), g.bloom("fl_orange", 7, True)
    at = g.mound((0, 0, 0.27), (0.35, 0.35, 0.26), 330, lib, 0.120, 0.084, low=-0.05, out=0.85)
    R = g.R
    for i in range(12):                                                               # geranium heads
        q, h = i * GOLD, math.sqrt((i + 0.4) / 12) * 0.84
        v = Vector((h * math.cos(q), h * math.sin(q), math.sqrt(1 - h * h)))
        p = at(v, 1.05) + (UP * 0.6 + v).normalized() * R.uniform(0.05, 0.11)
        g.stem(at(v, 0.6), p, 0.0045, 0.012)
        g.ball(p, red, 0.060, 9, 0.036)
    g.dots(at, org, 16, 0.052, 0.05, 1.02, 0.025)
    g.finish(tex, SHOT)


def tyre_b(tex):
    g = Garden("SM_Dorm_Garden_TyreB", 1872)
    tyre_body(g)
    R = g.R
    lib, small = g.leaves("lf_fresh", OVAL, 24, 0.10, 0.06), g.leaves("lf_deep", OVAL, 18, 0.06, 0.045)
    yel, whi = g.bloom("fl_yellow", 7, True), g.bloom("fl_white", 8, True)
    at = g.mound((0, 0, 0.27), (0.31, 0.31, 0.27), 280, lib, 0.105, 0.058, low=0.0, out=0.7)
    for lb, n, r in ((yel, 18, 0.052), (whi, 16, 0.046)):
        g.dots(at, lb, n, r, 0.12, 1.08, 0.035)
    for i in range(13):                                                               # greens that hang over the rim
        q = 2 * PI * i / 13 + R.uniform(-0.2, 0.2)
        o, s = Vector((math.cos(q), math.sin(q), 0)), Vector((-math.sin(q), math.cos(q), 0))
        ln, sw = R.uniform(0.6, 1.0), R.uniform(-0.12, 0.12)
        path = [o * r + s * sw * u + UP * z for u, r, z in ((0.0, 0.24, 0.27), (0.4, 0.38, 0.35), (0.7, 0.50, 0.325), (1.0, 0.56, lerp(0.26, 0.08, ln)))]
        for a_, b_ in zip(path, path[1:]):
            g.stem(a_, b_, 0.004, 0.0)
        for k in range(15):
            u = (k + 0.5) / 15 * 2.98
            p = path[int(u)].lerp(path[int(u) + 1], u % 1)
            d = (o * 0.5 + s * (1 if k % 2 else -1) * R.uniform(0.6, 1.2) + UP * R.uniform(-0.3, 0.3)).normalized()
            up = (o * step(u, 1.4, 2.6) + UP * 0.6).normalized()
            g.leaf(small, R.uniform(0.0, 0.5), p + up * 0.008, d, up, R.uniform(0.055, 0.08), 0.050, 0.4, R.uniform(-0.3, 0.3), (up, 0.6))
    g.finish(tex, SHOT)


def drum(tex):
    g = Garden("SM_Dorm_Garden_Drum", 1873)
    style("drum_blue", like="paint_blue", a="#5C86A0", b="#466C86", under="#7A5B45", wear=0.75, rust=0.62, rough=0.7, dust=0.35, streaks=0.5, bump=0.25)
    prof = [(0.268, 0.40), (0.272, 0.49), (0.283, 0.502), (0.297, 0.500), (0.302, 0.488), (0.295, 0.474), (0.284, 0.460), (0.284, 0.326), (0.291, 0.312), (0.284, 0.298),
            (0.284, 0.156), (0.291, 0.142), (0.284, 0.128), (0.284, 0.020), (0.296, 0.012), (0.296, -0.045)]
    segs, t, rings = 32, bmesh.new(), []
    dents = [(0.6, 0.23, 0.08, 0.028), (-1.3, 0.38, 0.065, 0.022), (-2.1, 0.12, 0.07, 0.024), (2.6, 0.30, 0.09, 0.028), (-0.4, 0.50, 0.06, 0.016)]
    for r, z in prof:
        ring = []
        for k in range(segs):
            q = 2 * PI * k / segs
            push = sum(dp * math.exp(-((math.atan2(math.sin(q - a), math.cos(q - a)) * 0.29) ** 2 + (z - zz) ** 2) / wd ** 2) for a, zz, wd, dp in dents)
            rr = r - push + 0.004 * math.sin(2 * q + 1)
            ring.append(t.verts.new((rr * math.cos(q), rr * math.sin(q), z)))
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        for k in range(segs):
            t.faces.new((A[k], B[k], B[(k + 1) % segs], A[(k + 1) % segs]))
    with g.solid(1.0):
        g.a.add(t, "drum_blue", smooth=True)
    g.disc(0.275, 0.435)
    R = g.R
    for i in range(5):
        q = 2 * PI * i / 5 + 0.4
        g.stem((0.04 * math.cos(q), 0.04 * math.sin(q), 0.42), (0.17 * math.cos(q), 0.17 * math.sin(q), 0.74), 0.014, 0.02, "woody")
    lib = g.leaves("lf_deep", OVAL, 28, 0.10, 0.062)
    at = g.mound((0, 0, 0.83), (0.40, 0.40, 0.35), 590, lib, 0.098, 0.060, tone=(0.02, 0.68), low=-0.93, lumps=0.2, out=0.55)
    g.dots(at, g.bloom("fl_pink", 5), 56, 0.041, -0.65, 0.99)
    g.finish(tex, [("", (0.8, -1.35, 0.35), 1.0, None), ("_b", (0.9, -1.0, 0.2), 0.55, (0, 0, 0.35))])


def bed_a(tex):
    g = Garden("SM_Dorm_Garden_BedA", 1874, True)
    R = g.R
    g.bed(-1.42, 1.42, -0.80, 0.0, 0.085)
    edge(g)
    broad, fresh, deep = g.leaves("lf_fresh", LONG, 14, 0.42, 0.15, 1.5), g.leaves("lf_fresh", OVAL, 22, 0.10, 0.06), g.leaves("lf_deep", OVAL, 22, 0.10, 0.06)
    red, org, yel, whi, pin = g.bloom("fl_red", 5, True), g.bloom("fl_orange", 7, True), g.bloom("fl_yellow", 7, True), g.bloom("fl_white", 5), g.bloom("fl_pink", 5)
    for x, h in ((-1.08, 0.80), (-0.02, 0.88), (1.02, 0.76)):                          # tall broad-leaved ones against the wall
        for k in range(3):
            p = Vector((x + (k - 1) * 0.13, -0.20 - 0.05 * (k % 2), 0.08))
            top = p + Vector((R.uniform(-0.04, 0.04), -0.03, h * R.uniform(0.84, 1.0) - 0.06))
            g.stem(p, top, 0.010, 0.01)
            for i in range(5):
                q = i * 2.5 + k * 1.3
                o = Vector((math.cos(q), math.sin(q) * 0.7 - 0.35, 0)).normalized()
                g.leaf(broad, R.uniform(0.05, 0.5), p.lerp(top, 0.12 + 0.17 * i), (o + UP * 0.62).normalized(), (UP - o * 0.5).normalized(), R.uniform(0.32, 0.44), R.uniform(0.11, 0.15), 0.42, R.uniform(-0.3, 0.3), ((UP + o * 0.4 - Y * 0.4).normalized(), 0.5))
            for i in range(4):
                o = Vector((math.cos(i * 2.2), math.sin(i * 2.2), 0.3))
                g.flower(red if k != 1 else org, top + o * 0.035 + UP * 0.03 * (i - 1), o + UP * 0.4 - Y * 0.5, R.uniform(0.060, 0.074))
    for x in (-0.56, 0.52):                                                            # shrubs between them
        at = g.mound((x, -0.27, 0.27), (0.27, 0.23, 0.30), 150, deep, 0.120, 0.072, low=-0.4, out=0.6)
        g.dots(at, whi, 17, 0.040, 0.0)
    for x, lb, rr in ((-1.02, yel, 0.20), (-0.30, org, 0.19), (0.30, yel, 0.18), (0.98, org, 0.21)):   # marigolds
        at = g.mound((x, -0.47, 0.15), (rr, 0.17, 0.20), 78, fresh, 0.105, 0.056, low=-0.2, out=0.8)
        g.dots(at, lb, 11, 0.056, 0.15, 1.04, 0.015)
    for i, x in enumerate((-1.20, -0.66, 0.0, 0.64, 1.20)):                            # a low carpet behind the stones
        at = g.mound((x, -0.665, 0.10), (0.17, 0.10, 0.10), 46, deep if i % 2 else fresh, 0.070, 0.040, low=0.0, out=0.5)
        g.dots(at, pin if i % 2 == 0 else whi, 10, 0.032, 0.1, 1.04)
    g.finish(tex, WALLSHOT)


WALLSHOT = [("", (0.45, -1.35, 0.42), 0.92, None), ("_b", (-0.9, -0.9, 0.35), 0.5, (-0.7, -0.45, 0.35))]


def edge(g):
    lib = g.stones()
    g.row(lib, (-1.50, -0.815, 0), (1.50, -0.815, 0), 0.2)
    for s in (1, -1):
        g.row(lib, (s * 1.415, -0.725, 0), (s * 1.415, -0.015, 0), 0.19)


def bed_b(tex):
    g = Garden("SM_Dorm_Garden_BedB", 1875, True)
    R = g.R
    g.bed(-1.42, 1.42, -0.80, 0.0, 0.085)
    edge(g)
    pin, gra = g.leaves("lf_fresh", PINNA, 16, 0.12, 0.035, 2.5), g.leaves("lf_grass", GRASS, 18, 0.45, 0.022, 2.0)
    blu, dp = g.leaves("lf_blue", LONG, 12, 0.26, 0.13, 1.8), g.leaves("lf_deep", OVAL, 20, 0.08, 0.05)
    vio, sky, whi, pnk = g.bloom("fl_violet", 5), g.bloom("fl_sky", 5), g.bloom("fl_white", 7, True), g.bloom("fl_pink", 5)
    for x, y, ln in ((-0.78, -0.36, 0.60), (0.30, -0.38, 0.64), (1.02, -0.36, 0.52)):
        g.fern((x, y, 0.09), 9, ln, pin, 12)
    for x, y, h, lb in ((-1.26, -0.17, 0.80, vio), (-1.10, -0.24, 0.68, vio), (-0.40, -0.15, 0.90, sky), (-0.24, -0.23, 0.76, vio), (-0.08, -0.15, 0.84, vio), (0.72, -0.16, 0.86, pnk), (0.86, -0.24, 0.72, vio), (0.62, -0.25, 0.70, pnk)):
        g.spire((x, y, 0.08), h, lb, 0.047, 20)
        g.fan((x, y, 0.09), dp, 6, 0.17, 0.075, (0.3, 1.1), 0.4, (0.2, 0.6))
    for x, y, h in ((-1.20, -0.44, 0.48), (-0.22, -0.40, 0.56), (0.76, -0.42, 0.50), (1.24, -0.22, 0.50)):
        g.fan((x, y, 0.09), gra, 28, h, 0.027, (0.05, 0.75), 0.75, (0.0, 0.7), 0.05)
    for x in (-0.55, 0.52, 1.18):                                                      # broad blue-green rosettes
        g.fan((x, -0.62, 0.09), blu, 11, 0.24, 0.115, (0.35, 1.15), 0.5, (0.0, 0.6), 0.03)
    for i, x in enumerate((-1.18, -0.86, -0.12, 0.22, 0.84)):
        at = g.mound((x, -0.655, 0.10), (0.16, 0.105, 0.11), 56, dp, 0.080, 0.050, low=0.0, out=0.5)
        g.dots(at, whi if i % 2 == 0 else vio, 8, 0.036, 0.2, 1.05, 0.012)
    g.finish(tex, WALLSHOT)


def hedge(tex):
    g = Garden("SM_Dorm_Garden_Hedge", 1876)
    R, H, W = g.R, 0.80, 0.185
    # the clipped outline, from the front foot over the top to the back foot, with rounded corners
    out = [(-W + 0.03, -0.05), (-W + 0.012, 0.10), (-W, 0.30), (-W, 0.52), (-W + 0.004, 0.66), (-W + 0.035, H - 0.045), (-W + 0.09, H)]
    out = out + [(0.0, H + 0.008)] + [(-y, z) for y, z in reversed(out)]
    ln = [0.0]
    for a, b in zip(out, out[1:]):
        ln.append(ln[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))

    def surf(x, s, inset=0.0):
        """x runs over -1..1 and fits its neighbour (the bumps repeat every 2 m); s 0..1 over the outline"""
        d = s * ln[-1]
        i = next(k for k in range(len(out) - 1) if d <= ln[k + 1] + 1e-6)
        u = (d - ln[i]) / (ln[i + 1] - ln[i])
        y, z = lerp(out[i][0], out[i + 1][0], u), lerp(out[i][1], out[i + 1][1], u)
        n = Vector((0, -(out[i + 1][1] - out[i][1]), out[i + 1][0] - out[i][0])).normalized()
        n = (n + Vector((0, y / W * 0.5, max(0.0, z / H - 0.6)))).normalized()
        q = Vector((math.cos(PI * x) * 0.9, math.sin(PI * x) * 0.9, 0))
        b = 0.055 * noise.noise(q * 2.2 + Vector((y * 3, y * 5, z * 3.5))) + 0.02 * noise.noise(q * 6 + Vector((y * 9, 4, z * 9)))
        return Vector((x, y, z)) + n * (b - inset), n

    nx, ns, co, faces = 13, 12, [], []
    for i in range(nx + 1):
        co += [surf(0.955 * (-1 + 2 * i / nx), j / ns, 0.05)[0] for j in range(ns + 1)]
    for i in range(nx):
        for j in range(ns):
            k = i * (ns + 1) + j
            faces.append((k, k + 1, k + ns + 2, k + ns + 1)[::-1])
    faces += [tuple(range(ns + 1)), tuple(range(nx * (ns + 1), (nx + 1) * (ns + 1)))[::-1]]
    g.part(co, faces, "mass", [tuple(c) for c in co], 0.5, 0.5)
    lib = g.leaves("lf_hedge", OVAL, 32, 0.08, 0.05)
    n = 1700
    for i in range(n):
        x, s = -1 + 2 * ((i * 0.61803399) % 1.0), 0.035 + 0.93 * (i + 0.5) / n
        deep = R.random()
        p, v = surf(x, s, lerp(-0.012, 0.045, deep))
        d = (v.cross(g.rnd()).normalized() + v * R.uniform(0.15, 0.8) + UP * 0.25).normalized()
        L = R.uniform(0.070, 0.100)
        t = lerp(0.10, 0.62, deep) + 0.28 * step(p.z, 0.45, 0.0) - 0.12 * v.z + R.uniform(-0.1, 0.1)
        g.leaf(lib, t, p - d * L * 0.4, d, v, L, L * 0.60, 0.25, R.uniform(-0.5, 0.5), (v, 0.62))
    for sx in (1, -1):                                                                 # the ends, for the last one in a row
        for i in range(110):
            y, z = R.uniform(-W, W) * 0.95, R.uniform(0.03, H - 0.01)
            v = Vector((sx, y * 0.8, 0.15)).normalized()
            d = (v.cross(g.rnd()).normalized() + v * 0.2).normalized()
            g.leaf(lib, R.uniform(0.25, 0.7) + 0.2 * step(z, 0.4, 0), Vector((sx * (1.0 - R.uniform(0, 0.035)), y, z)) - d * 0.04, d, v, 0.088, 0.053, 0.25, 0.0, (v, 0.6))
    for i in range(34):                                                                # shoots the shears missed
        p, v = surf(R.uniform(-0.97, 0.97), R.uniform(0.22, 0.78), 0.02)
        d = (v * 0.5 + UP * 1.0 + g.rnd() * 0.35).normalized()
        h = R.uniform(0.06, 0.13)
        g.stem(p, p + d * h, 0.003, 0.004)
        for k in range(5):
            o = (d.cross(g.rnd()).normalized() + d * 0.8).normalized()
            g.leaf(lib, R.uniform(0.0, 0.2), p + d * h * (0.45 + 0.13 * k), o, (d - o * 0.4).normalized(), 0.055, 0.032, 0.2, 0.0, ((v + UP).normalized(), 0.5))
    g.finish(tex, [("", (0.7, -1.35, 0.5), 0.95, None), ("_b", (0.5, -1.0, 0.25), 0.4, (0.5, -0.15, 0.6))])


def ivy(name, seed, tex, full):
    g = Garden(name, seed, True)
    g.keep = 0.30
    R, s = g.R, Vector((seed * 1.37 % 40, 3.3, seed * 0.77 % 30))
    nz = lambda x, z, f, o=0.0: noise.noise(Vector((x * f, z * f, o)) + s)

    def edge_(x, z):
        """> 0 inside the plant; the outline is ragged, some windows of bare wall stay open"""
        top = (3.12 if full else 3.02) + (0.42 if full else 0.20) * noise.noise(Vector((x * 1.6, 5.0, 0)) + s) + 0.26 * noise.noise(Vector((x * 4.5, 9.0, 0)) + s) - 0.28 * (abs(x) / 1.45) ** 2
        side = 0.62 + (0.62 if full else 0.56) * step(z, 0.2, 1.7) + 0.40 * nz(0.0 if x > 0 else 7.0, z, 1.7)
        return min((top - z) / 0.5, (min(side, 1.42) - abs(x)) / 0.35, 1.0)

    # stems: a handful leave the ground and wander up, side shoots leave them
    paths = []
    for i in range(6 if full else 5):
        x, z, h = lerp(-0.62, 0.62, i / (5 if full else 4)) + R.uniform(-0.06, 0.06), -0.05, R.uniform(-0.25, 0.25)
        pts = [Vector((x, -0.035, z))]
        while (edge_(x, z) > 0.15 or len(pts) < 6) and len(pts) < 17:
            h = max(-0.75, min(0.75, h + R.gauss(0, 0.28) + 0.10 * x))
            x, z = x + math.sin(h) * 0.21, z + math.cos(h) * 0.21
            pts.append(Vector((x, -0.028 - 0.012 * R.random(), z)))
        paths.append((pts, R.uniform(0.014, 0.022)))
    for pts, r in list(paths):
        for _ in range(4):
            i = R.randint(2, max(3, len(pts) - 3))
            i = min(i, len(pts) - 1)
            x, z, h = pts[i].x, pts[i].z, R.choice((-1, 1)) * R.uniform(0.6, 1.2)
            q = [pts[i].copy()]
            for _ in range(R.randint(4, 6)):
                h += R.gauss(0, 0.25) - 0.12 * math.copysign(1, h)
                x, z = x + math.sin(h) * 0.16, z + math.cos(h) * 0.16
                if edge_(x, z) < -0.2 or abs(x) > 1.46:
                    break
                q.append(Vector((x, -0.026 - 0.01 * R.random(), z)))
            if len(q) > 2:
                paths.append((q, 0.0075))
    for pts, r in paths:
        k = len(pts) - 1
        c, f, pc = tube(pts, [lerp(r, r * 0.35, i / k) for i in range(k + 1)], 5 if r > 0.01 else 3)
        g.part(c, f, "woody", pc, R.random(), 0.8)
    thick = lambda x, z: 0.045 + (0.105 if full else 0.062) * max(0.0, 0.55 + 1.1 * nz(x, z, 2.3, 4.0))
    out = [(0.0, 0.0, 0.0), (-0.30, -0.04, -0.03), (-0.56, 0.32, -0.06), (-0.27, 0.46, 0.0), (0.0, 1.0, -0.05), (0.27, 0.46, 0.0), (0.56, 0.32, -0.06), (0.30, -0.04, -0.03)]
    lib = g.flat("lf_ivy", out, [(0, 2, 1), (0, 4, 3, 2), (0, 6, 5, 4), (0, 7, 6)], 34, 0.13, 3.4)
    if not full:
        flo = g.bloom("fl_pink", 5)
    want, got, tries = (1170 if full else 870), 0, 0
    spots = [(p.x, p.z) for pts, _ in paths for p in pts]

    def hang(x, z, y, tone, L, v):
        d = (Vector((R.gauss(0, 0.55), -0.30, -1.0))).normalized()
        n = (v + UP * 0.15 + g.rnd() * 0.28).normalized()
        n = (n - d * n.dot(d)).normalized()
        u = d.cross(n)
        g.put(g.near(lib, tone), [Vector((x, y, z)) + (u * a + d * b + n * c) * L - d * L * 0.4 for a, b, c in out], (v, 0.55))

    while got < want and tries < 60000:
        tries += 1
        x, z = R.uniform(-1.46, 1.46), 0.12 + 3.05 * R.random() ** 0.92
        e = edge_(x, z)
        p = min(1.0, max(0.0, e * 1.6 + 0.12)) * lerp(0.07, 1.0, step(z, 0.35, 1.25))
        p *= step(nz(x, z, 2.9, 11.0), *((-0.62, -0.25) if full else (-0.46, -0.10)))
        if R.random() > p or min((abs(x - a) + abs(z - b) for a, b in spots), default=9) > 0.36:   # leaves need a shoot near by
            continue
        got += 1
        t, k = thick(x, z) * min(1.0, 0.45 + max(0, e)), R.random() ** 0.55
        gx, gz = (thick(x + 0.05, z) - thick(x - 0.05, z)) * 10, (thick(x, z + 0.05) - thick(x, z - 0.05)) * 10
        v = Vector((-gx * 0.8, -1.0, 0.30 - gz * 0.8)).normalized()
        hang(x, z, -0.012 - t * k, lerp(0.86, 0.20, k) - (0.12 if t > 0.12 else 0) + R.uniform(-0.13, 0.13), R.uniform(0.105, 0.155) * (1.0 if full else 0.9), v)
        if not full and got % 13 == 0 and k > 0.6:
            for _ in range(2):
                o = (v + g.rnd() * 0.5).normalized()
                g.flower(flo, Vector((x + R.uniform(-0.05, 0.05), -0.035 - t, z + R.uniform(-0.05, 0.05))), Vector((o.x, -abs(o.y), o.z)), R.uniform(0.030, 0.038))
    for pts, r in paths:                                                               # a leaf here and there along the bare shoots
        for p in pts[1:] + [pts[-1]] * 3:
            if p == pts[-1] or R.random() < (0.55 if r < 0.01 else 0.22) and p.z > 0.15:
                hang(p.x + R.uniform(-0.05, 0.05), p.z, -0.05, R.uniform(0.05, 0.4), R.uniform(0.08, 0.12), Vector((0, -1, 0.2)).normalized())
    g.finish(tex, [("", (0.35, -1.35, 0.08), 0.95, None), ("_b", (-0.9, -0.8, -0.1), 0.42, (0.0, -0.1, 1.5))])


def pallet_box(tex):
    g = Garden("SM_Dorm_Garden_PalletBox", 1877)
    a, R, g.keep = g.a, g.R, 0.42                                                      # boards fall apart when they lose more
    style("board", like="wood_weathered", a="#A88C66", b="#77603F", under="#C9AE82", wear=0.5, dust=0.35)
    style("board2", like="wood_weathered", a="#94846C", b="#675A48", under="#B7A688", wear=0.5, dust=0.35)
    style("cane", like="wood_pale", a="#B89B5E", b="#8F7440", wear=0.3)
    with g.solid(1.0):
        for sy in (1, -1):
            for k in range(3):
                a.box((R.uniform(1.17, 1.22), 0.020, 0.132), (R.uniform(-0.01, 0.01), sy * 0.236 + R.uniform(-0.003, 0.003), 0.065 + 0.150 * k - 0.012), R.choice(("board", "board2")), rot=(R.uniform(-0.03, 0.03), R.uniform(-0.012, 0.012), 0), bevel=0.005)
        for sx in (1, -1):
            for k in range(3):
                a.box((0.020, 0.448, 0.132), (sx * 0.572, 0, 0.065 + 0.150 * k - 0.006), R.choice(("board", "board2")), rot=(R.uniform(-0.015, 0.015), 0, 0), bevel=0.005)
            for sy in (1, -1):
                a.box((0.075, 0.032, 0.515), (sx * 0.520, sy * 0.262, 0.205), "board2", rot=(0, R.uniform(-0.02, 0.02), 0), bevel=0.005)
        a.box((0.080, 0.030, 0.485), (0.02, -0.262, 0.190), "board", bevel=0.005)
        a.box((0.080, 0.030, 0.485), (-0.03, 0.262, 0.190), "board", bevel=0.005)
        for sx in (0.545, 0.495, 0.02, -0.495, -0.545):                                # nail heads
            for z in (0.055, 0.205, 0.352):
                a.cyl(0.007, 0.004, (sx, -0.279, z), "steel_rusty", rot=(PI / 2, 0, 0), segs=5)
    co = [Vector((lerp(-0.565, 0.565, i / 8), lerp(-0.23, 0.23, j / 3), 0.385 + 0.035 * noise.noise(Vector((i * 0.9, j * 0.8, 3))))) for j in range(4) for i in range(9)]
    g.part(co, [(j * 9 + i, j * 9 + i + 1, j * 9 + i + 10, j * 9 + i + 9) for j in range(3) for i in range(8)], "soil", [tuple(c) for c in co], 0.5, 0.7)
    fresh, deep, gra, blu = g.leaves("lf_fresh", OVAL, 24, 0.09, 0.055), g.leaves("lf_deep", OVAL, 20, 0.09, 0.055), g.leaves("lf_grass", GRASS, 12, 0.30, 0.012, 2.5), g.leaves("lf_blue", OVAL, 12, 0.07, 0.025)
    with g.solid(1.5):                                                                 # fruit: template ball at its own place, the others borrow it
        pass
    tom = []
    for i, col in enumerate(("#C93320", "#D9562A", "#9FB344")):
        style("tom%d" % i, kind="plain", a=col, b=col, under=col, wear=0.05, rough=0.32, bump=0.02, dust=0.0, grime=0.1, streaks=0.0)
        with g.solid(2.0, here=False) as got:
            a.sphere(0.034, (0, 0, 0), "tom%d" % i, scale=(1, 1, 0.86), u=8, v=5)
        tom.append(got)
    for sx in (-0.30, 0.27):                                                           # tomatoes tied to canes
        foot, tip = Vector((sx, 0.05, 0.36)), Vector((sx + R.uniform(-0.03, 0.03), 0.09, 1.30))
        with g.solid(0.8):
            a.tube([foot, tip], 0.0095, "cane", segs=6)
        for z in (0.62, 0.86, 1.08):
            p = foot.lerp(tip, (z - 0.36) / 0.94)
            with g.solid(1.0):
                a.tube([p + Vector((0.015 * math.cos(q), 0.015 * math.sin(q), 0.004 * math.sin(3 * q))) for q in [2 * PI * k / 7 for k in range(7)]], 0.0035, "rope", segs=3, closed=True)
        last = foot + X * 0.02
        for k in range(1, 6):
            q = foot.lerp(tip, k / 5.4) + Vector((0.025 * math.cos(k * 2.3), 0.025 * math.sin(k * 2.3), 0))
            g.stem(last, q, 0.007, 0.004)
            last = q
        for k in range(13):                                                            # feathered leaves
            z, q = 0.50 + 0.062 * k, k * GOLD
            o, s = Vector((math.cos(q), math.sin(q), 0)), Vector((-math.sin(q), math.cos(q), 0))
            p, ln = foot.lerp(tip, (z - 0.36) / 0.94), lerp(0.25, 0.13, k / 12)
            path = [p + o * ln * u + UP * (0.05 * math.sin(u * 2.6) - 0.09 * u * u) for u in (0.0, 0.5, 1.0)]
            g.put(g.libs[("stem", "stalk")], tube(path, [0.004, 0.0035, 0.002], 3)[0])
            t = R.uniform(0.15, 0.55)
            for u, sg in ((0.35, 1), (0.42, -1), (0.62, 1), (0.70, -1), (0.88, 1), (0.93, -1), (1.0, 0)):
                b = path[0].lerp(path[1], u * 2) if u < 0.5 else path[1].lerp(path[2], u * 2 - 1)
                d = (o * (0.55 if sg else 1) + s * sg - UP * 0.25).normalized()
                g.leaf(deep, t + R.uniform(-0.1, 0.1), b, d, UP, ln * R.uniform(0.50, 0.66), ln * 0.33, 0.5, R.uniform(-0.2, 0.2), ((UP + o * 0.5).normalized(), 0.5))
        for k, (z, q) in enumerate(((0.60, -1.2), (0.63, -1.9), (0.57, -1.6), (0.80, -2.6), (0.84, -0.7), (0.80, -0.9), (1.00, -1.7))):
            c = foot.lerp(tip, (z - 0.36) / 0.94) + Vector((math.cos(q), math.sin(q), 0)) * R.uniform(0.075, 0.10)
            got = tom[2] if z > 0.9 else tom[k % 2]
            sc = R.uniform(0.85, 1.15)
            g.put(got["id"], [c + v * sc for v in got["co"]])
            g.stem(c + UP * 0.028, foot.lerp(tip, (z - 0.30) / 0.94), 0.003)
    for x, y, lib, n, r in ((-0.47, -0.10, fresh, 66, 0.125), (-0.12, -0.12, deep, 58, 0.11), (0.46, -0.08, fresh, 66, 0.13), (-0.02, 0.13, fresh, 45, 0.10)):
        g.mound((x, y, 0.43), (r, r * 0.95, r * 1.15), n, lib, 0.080, 0.050, low=-0.2, out=0.6)
    g.fan((0.15, -0.11, 0.39), gra, 34, 0.27, 0.011, (0.05, 0.6), 0.4, (0.0, 0.6), 0.05)
    g.fan((0.27, -0.14, 0.39), blu, 40, 0.13, 0.026, (0.1, 1.2), 0.3, (0.0, 0.6), 0.06)
    g.finish(tex, [("", (0.7, -1.35, 0.45), 0.95, None), ("_b", (-0.6, -1.2, 0.4), 0.5, (-0.2, -0.05, 0.55))])


def stones(tex):
    g = Garden("SM_Dorm_Garden_Stones", 1878)
    g.keep = 0                                                                         # nothing but stones: the engine reduces it well
    g.row(g.stones(9, 12, 8, 1.0), (-1, 0, 0), (1, 0, 0), 0.2)
    g.finish(tex, [("", (0.5, -1.35, 0.6), 0.9, None), ("_b", (0.5, -1.35, 0.6), 0.35, (0.4, 0, 0.06))])


def tuft(tex):
    g = Garden("SM_Dorm_Garden_WildTuft", 1879)
    R = g.R
    gra, dp = g.leaves("lf_grass", GRASS, 22, 0.40, 0.022, 2.0), g.leaves("lf_fresh", OVAL, 12, 0.10, 0.04)
    g.fan((0, 0, -0.02), gra, 95, 0.46, 0.022, (0.02, 0.95), 0.75, (0.0, 0.75), 0.11)
    g.fan((0, 0, 0.0), dp, 22, 0.13, 0.045, (0.6, 1.3), 0.3, (0.1, 0.6), 0.10)
    for i in range(17):
        q, r = i * GOLD, 0.21 * math.sqrt((i + 0.5) / 17)
        o = Vector((math.cos(q), math.sin(q), 0))
        p = o * r + UP * R.uniform(0.27, 0.47)
        g.stem(o * r * 0.35 - UP * 0.04, p, 0.0028, 0.015)
        lb = (g.bloom("fl_white", 7, True, n=2), g.bloom("fl_yellow", 5, n=2), g.bloom("fl_violet", 5, n=2))[i % 3]
        g.flower(lb, p, UP + o * 0.6 + g.rnd() * 0.2, R.uniform(0.026, 0.034))
    g.finish(min(tex, 512), [("", (0.8, -1.35, 0.5), 1.0, None)])


# -- the wall lamp ---------------------------------------------------------------------------------------------------
REACH, TILT = 0.45, math.radians(17)


def lamp(tex):
    import build_dorm_gym_g27 as gym
    from build_dorm_gym_g27 import at, dens, frame, plate, strap, turn, weld_ring
    a = Asset("SM_Dorm_WallLamp", seed=1880)
    style("enamel_green", like="enamel_white", a="#2F5A45", b="#24483A", under="#5E3A27", wear=0.42, rust=0.0, rough=0.33, dust=0.0)
    style("enamel_in", like="enamel_white", a="#E4E1D6", b="#D2CDBE", wear=0.22, rust=0.18, dust=0.0, grime=0.5)
    style("cast", like="iron_cast", a="#46504C", b="#363F3C", under="#7D7F7A", rust=0.35, dust=0.0, bump=0.35)
    style("pipe", like="tin", a="#8B9190", b="#6F7675", dust=0.0, rust=0.4)
    for k in ("steel_rusty", "steel_dark", "steel"):
        style(k, dust=0.0)
    # wall plate with four bolts, a raised boss
    a.box((0.150, 0.016, 0.215), (0, -0.008, 0), "cast", bevel=0.006, segs=2)
    a.box((0.098, 0.014, 0.150), (0, -0.021, 0), "cast", bevel=0.006, segs=2)
    for u in (1, -1):
        for v in (1, -1):
            a.bolt((u * 0.060, -0.017, v * 0.092), normal=(0, -1, 0), r=0.011)
    # the arm: a tapering casting that swings out and comes down on the shade
    M = frame((0, math.sin(TILT), math.cos(TILT)), X, (0, -REACH, 0.045))              # local Z up through the shade; the light goes along -Z
    end, down = M @ Vector((0, 0, 0.0)), -(M.to_3x3() @ UP)
    way = gym.smooth_pts([(0, -0.02, -0.035), (0, -0.09, -0.005), (0, -0.21, 0.080), (0, -0.33, 0.128), (0, -0.415, 0.115), end + Vector((0, 0.004, 0.035)), end - down * 0.004], 4)
    rings, up0 = [], X
    for i, p in enumerate(way):
        d = (way[min(i + 1, len(way) - 1)] - way[max(i - 1, 0)]).normalized()
        s = d.cross(X).normalized()
        r = lerp(0.034, 0.019, step(i / (len(way) - 1), 0.0, 0.8))
        rings.append([p + (X * math.cos(q) * r * 0.86 + s * math.sin(q) * r) for q in [2 * PI * k / 12 for k in range(12)]])
    gym.loft(a, rings, "cast")
    weld_ring(a, (0, -0.030, -0.030), (0, -1, 0.35), 0.036, 0.006, 16)
    web = [Vector((0, -0.024, -0.070)), Vector((0, -0.085, -0.062)), Vector((0, -0.165, -0.010)), Vector((0, -0.270, 0.082)), Vector((0, -0.200, 0.066)), Vector((0, -0.085, -0.008))]
    plate(a, web, 0.012, "cast", 0.003)
    # shade: cap, dish (green outside, white inside), rolled rim
    with at(a, M):
        turn(a, [(0.018, 0.020), (0.034, 0.014), (0.040, 0.0), (0.041, -0.040), (0.050, -0.047), (0.050, -0.060), (0.040, -0.062)], (0, 0, 0), "cast", segs=20)
        for k in range(3):
            q = 2 * PI * k / 3 + 0.5
            a.bolt((0.041 * math.cos(q), 0.041 * math.sin(q), -0.020), "steel_rusty", (math.cos(q), math.sin(q), 0), 0.006)
        dish = [(0.044, -0.056), (0.066, -0.062), (0.098, -0.082), (0.128, -0.112), (0.160, -0.139), (0.198, -0.157), (0.207, -0.162)]
        turn(a, dish, (0, 0, 0), "enamel_green", segs=32)
        turn(a, [(r - 0.001, z - 0.004) for r, z in reversed(dish)] + [(0.0, -0.062)], (0, 0, 0), "enamel_in", segs=32)
        a.tube([Vector((0.2075 * math.cos(q), 0.2075 * math.sin(q), -0.164)) for q in [2 * PI * k / 32 for k in range(32)]], 0.0045, "enamel_green", segs=6, closed=True)
        turn(a, [(0.0, -0.064), (0.058, -0.066), (0.060, -0.074), (0.060, -0.094), (0.054, -0.100), (0.0, -0.100)], (0, 0, 0), "cast", segs=18)     # socket ring that holds the glass
        with dens(a, 0.8):                                                             # wire guard
            for rr, z in ((0.071, -0.096), (0.083, -0.165), (0.040, -0.226)):
                a.tube([Vector((rr * math.cos(q), rr * math.sin(q), z)) for q in [2 * PI * k / 20 for k in range(20)]], 0.0034, "steel_rusty", segs=5, closed=True)
            for k in range(6):
                q = 2 * PI * k / 6 + 0.26
                a.tube([Vector((r * math.cos(q), r * math.sin(q), z)) for r, z in ((0.062, -0.088), (0.071, -0.096), (0.084, -0.130), (0.084, -0.170), (0.070, -0.206), (0.040, -0.227))], 0.0034, "steel_rusty", segs=5, smooth_path=2)
    # conduit: out of the plate's top into a small box, then up the wall
    a.box((0.088, 0.052, 0.080), (0, -0.026, 0.165), "cast", bevel=0.007, segs=2)
    a.box((0.078, 0.008, 0.070), (0, -0.054, 0.165), "cast", bevel=0.003)
    for u in (1, -1):
        a.bolt((u * 0.029, -0.058, 0.165 + u * 0.025), "steel_rusty", (0, -1, 0), 0.006)
    a.tube([(0, -0.022, 0.09), (0, -0.022, 0.135)], 0.010, "pipe", segs=10)
    a.cyl(0.017, 0.016, (0, -0.022, 0.212), "steel_dark", segs=8, bevel=0.002)
    a.tube([(0, -0.022, 0.20), (0, -0.022, 0.62)], 0.011, "pipe", segs=10)
    for z in (0.30, 0.52):
        strap(a, [(-0.034, -0.002, z), (-0.017, -0.003, z), (-0.0135, -0.026, z), (0, -0.036, z), (0.0135, -0.026, z), (0.017, -0.003, z), (0.034, -0.002, z)], UP, 0.020, 0.003, "steel_rusty")
        for u in (1, -1):
            a.bolt((u * 0.027, -0.004, z), "steel_rusty", (0, -1, 0), 0.005)
    # the lead: from the box to the arm
    a.tube([(0.030, -0.040, 0.128), (0.034, -0.060, 0.095), (0.030, -0.120, 0.060), (0.018, -0.205, 0.100), (0.012, -0.30, 0.142), (0.006, -0.36, 0.146)], 0.0055, "rubber", segs=6, smooth_path=4)
    for t in a.bm.verts:
        t.co.y = min(t.co.y, 0.0)
    ob = a.finish(tex=tex, preview=False)
    lens(M)
    lo, hi = [Vector([f(v.co[i] for v in ob.data.vertices) for i in range(3)]) for f in (min, max)]
    print("[GARDEN] SM_Dorm_WallLamp: %d tris, Unreal cm x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (sum(len(p.vertices) - 2 for p in ob.data.polygons), lo.x * 100, hi.x * 100, -hi.y * 100, -lo.y * 100, lo.z * 100, hi.z * 100))
    backdrop()
    pictures("SM_Dorm_WallLamp", lo, hi, [("", (0.9, -1.0, 0.35), 0.9, None)])
    bpy.data.objects["KitGround"].location.z = -3
    pictures("SM_Dorm_WallLamp", lo, hi, [("_b", (0.8, -1.0, -0.65), 0.62, (0, -0.33, -0.02))])


def lens(M):
    """The glass in the guard: a round-ended jar, UV flat across it as seen from below"""
    segs, prof, co, uv = 20, [(0.052, -0.098), (0.066, -0.108), (0.070, -0.140), (0.067, -0.172), (0.054, -0.198), (0.030, -0.212)], [], []
    for r, z in prof:
        for k in range(segs):
            q = 2 * PI * k / segs
            co.append(M @ Vector((r * math.cos(q), r * math.sin(q), z)))
            uv.append((0.5 + r * math.cos(q) / 0.142, 0.5 + r * math.sin(q) / 0.142))
    co.append(M @ Vector((0, 0, -0.216)))
    uv.append((0.5, 0.5))
    faces = [(j * segs + k, (j + 1) * segs + k, (j + 1) * segs + (k + 1) % segs, j * segs + (k + 1) % segs) for j in range(len(prof) - 1) for k in range(segs)]
    faces += [((len(prof) - 1) * segs + k, len(co) - 1, (len(prof) - 1) * segs + (k + 1) % segs) for k in range(segs)]
    me = bpy.data.meshes.new("SM_Dorm_WallLamp_Glass")
    me.from_pydata([tuple(c) for c in co], [], faces)
    lay = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            lay.data[li].uv = uv[me.loops[li].vertex_index]
    m = bpy.data.materials.new("M_Glass")
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.75, 0.70, 0.55, 1), 0.15
    b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (1.0, 0.83, 0.55, 1), 1.2
    me.materials.append(m)
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    c, n = M @ Vector((0, 0, -0.155)), me.polygons[2 * segs].normal
    assert n.dot(me.polygons[2 * segs].center - c) > 0
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, me.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    low, d = M @ Vector((0, 0, -0.216)), M.to_3x3() @ Vector((0, 0, -1))
    print("[GARDEN] lens centre (Unreal cm) %.1f %.1f %.1f, lowest point %.1f %.1f %.1f, looks along %.3f %.3f %.3f" % (
        c.x * 100, -c.y * 100, c.z * 100, low.x * 100, -low.y * 100, low.z * 100, d.x, -d.y, d.z))


BUILD = {
    "TyreA": tyre_a, "TyreB": tyre_b, "Drum": drum, "BedA": bed_a, "BedB": bed_b, "Hedge": hedge,
    "IvyA": lambda tex: ivy("SM_Dorm_Garden_IvyA", 1881, tex, True), "IvyB": lambda tex: ivy("SM_Dorm_Garden_IvyB", 1889, tex, False),
    "PalletBox": pallet_box, "Stones": stones, "WildTuft": tuft, "Lamp": lamp,
}


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    size = next((int(x[4:]) for x in args if x.startswith("tex=")), 1024)
    todo = [x for x in args if x in BUILD] or list(BUILD)
    for key in todo:
        BUILD[key](size)
