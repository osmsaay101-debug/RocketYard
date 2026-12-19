"""
The old plank pier of the dorm island (G-28): 6 m segments placed end to end along X, plus the boards on the beach.
Built on dorm_detail_kit.py and the extra part shapes of build_dorm_kitchen_g27.py.

  blender.exe --background --factory-startup --python build_dorm_pier_g28.py -- [MidA MidB End Ramp] [tex=512] [row] [views=name,name]

  row: pictures of the finished files joined together (Ramp + MidA + MidB + MidA turned 180 + End); alone it builds nothing.

Metres, Z up. z = 0 is the walking surface, the sea is at z = -1.15. Segments reach from x = -3 to x = 3; the sea end looks at +X.
What has to match at every joint (x = +-3): the three long beams, the kerbs at y = +-1.62, half a plank gap, the worn lane in the middle.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
import build_dorm_kitchen_g27 as kitchen
import dorm_detail_kit as kit
from dorm_detail_kit import lin, shoot, style
from mathutils import Matrix, Vector, noise

PI = math.pi
SEA = -1.15
PILE_Y, PILE_R = 1.62, 0.13
BEAMS = (-1.15, 0.0, 1.15)
PLANK_T = 0.045
MAP_X, MAP_Y = 3.0, 1.85  # half size of the painted map on the deck

# dust is the brown of the ground: over water there is hardly any
WOOD = dict(dust=0.12, bump=0.8, edge=0.010)
style("deck_grey", like="wood_weathered", a="#A0917B", b="#6A5D4C", under="#C9BCA3", **{**WOOD, "wear": 0.6})
style("deck_brown", like="wood_weathered", a="#927657", b="#5E4A36", under="#BFA683", **WOOD)
style("deck_dark", like="wood_weathered", a="#776852", b="#473B2E", under="#AB9C82", **{**WOOD, "wear": 0.6})
style("deck_new", like="wood_pale", a="#C9A46C", b="#A27C4B", under="#E2C897", **{**WOOD, "wear": 0.35})
style("beam", like="wood_dark", a="#6F5B45", b="#43372A", under="#A08C70", **WOOD)
style("kerb", like="wood_weathered", a="#8C7A62", b="#574837", under="#BCAC91", **{**WOOD, "wear": 0.7})
style("pile", like="wood_weathered", a="#85735C", b="#4E4133", under="#B5A68D", dust=0.1, bump=1.3, edge=0.010)
style("endgrain", kind="wood", a="#A2927A", b="#5F5140", under="#C6B89E", wear=0.4, rough=0.95, bump=0.9, dust=0.0)
style("splinter", like="wood_pale", a="#C2A273", b="#94744A", under="#DCC296", dust=0.0)
style("iron", like="steel_rusty", rust=0.85, dust=0.0)
style("nail_new", like="steel", rust=0.15, dust=0.0)
style("wire", like="steel_rusty", a="#8B7F74", b="#6E5646", rust=0.5, dust=0.0)
style("sheet_patch", like="tin", a="#8E9698", b="#727A7C", rust=0.55, dust=0.1)
style("old_rope", like="rope", a="#B09C78", b="#8A7757", under="#CDBD9B", dust=0.0, bump=0.5)
style("barnacle", kind="plain", a="#A79F8A", b="#6F6A58", under="#D8D2C0", wear=0.4, rough=0.9, bump=0.4, dust=0.0, streaks=0.1, grime=0.9, edge=0.003)
style("mussel", kind="plain", a="#2A3040", b="#171A22", under="#6C7183", wear=0.35, rough=0.35, bump=0.2, dust=0.0, streaks=0.0, edge=0.003)
style("weed", kind="plain", a="#5E7230", b="#36481F", under="#8A9A4C", wear=0.2, rough=0.45, bump=0.3, dust=0.0, streaks=0.0, grime=0.3)
style("moss", kind="plain", a="#56652E", b="#3A4823", under="#7F8D45", wear=0.3, rough=0.97, bump=1.2, dust=0.0, streaks=0.0, grime=0.4)
style("ramp_board", like="wood_weathered", a="#B5A68C", b="#80705A", under="#D6CAB0", wear=0.6, dust=0.3, bump=0.8, edge=0.010)
style("ramp_sleeper", like="wood_dark", a="#7C6A54", b="#4B3E31", under="#A99A80", wear=0.6, dust=0.4, bump=1.0, edge=0.012)
style("beach", kind="plain", a="#D3B880", b="#C2A56E", under="#DCC492", wear=0.1, rough=0.98, bump=0.9, dust=0.0, streaks=0.0, grime=0.35)
style("shell_white", kind="plain", a="#E2D9C8", b="#C4B59E", under="#F4EFE4", wear=0.2, rough=0.5, bump=0.2, dust=0.0, streaks=0.0)

DECK = ("deck_grey", "deck_brown", "deck_dark", "deck_new")
IN_SEA = ("beam", "pile", "deck_new", "iron", "old_rope")  # what reaches down into the water


def smooth(x, a, b):
    u = min(1.0, max(0.0, (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


# ---- colour layers on top of the materials ---------------------------------------------------------------------------
class Nodes:
    """Short way to build shader nodes."""

    def __init__(self, nt):
        self.nt = nt
        self.bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")

    def set(self, sock, v):
        if hasattr(v, "is_output"):
            self.nt.links.new(v, sock)
        else:
            sock.default_value = v

    def n(self, t, ins=None, out=0, **props):
        x = self.nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            self.set(x.inputs[k], v)
        return x.outputs[out]


class Layers(Nodes):
    """One finished kit material: put(mask, colour, rough) paints over what is there."""

    def __init__(self, mat):
        super().__init__(kit._material(mat).node_tree)
        geo = next(x for x in self.nt.nodes if x.type == "NEW_GEOMETRY")
        self.pos, self.nor = geo.outputs["Position"], geo.outputs["Normal"]
        self.z = self.n("ShaderNodeSeparateXYZ", {0: self.pos}, 2)
        self.up = self.n("ShaderNodeSeparateXYZ", {0: self.nor}, 2)

    def m(self, op, a, b=0.0):
        return self.n("ShaderNodeMath", {0: a, 1: b}, operation=op)

    def ramp(self, v, lo, hi, top=1.0):
        return self.n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi, "To Max": top})

    def noise(self, scale, detail=6.0, stretch=(1, 1, 1), rough=0.62):
        v = self.n("ShaderNodeVectorMath", {0: self.pos, 1: stretch}, operation="MULTIPLY")
        return self.n("ShaderNodeTexNoise", {"Vector": v, "Scale": scale, "Detail": detail, "Roughness": rough})

    def band(self, z, lo, hi, soft):
        return self.m("MULTIPLY", self.ramp(z, lo - soft, lo + soft), self.ramp(z, hi + soft, hi - soft))

    def put(self, mask, colour, rough=None):
        for key, kind, v in (("Base Color", "RGBA", colour), ("Roughness", "VALUE", rough)):
            if v is None:
                continue
            s = self.bs.inputs[key]
            old = s.links[0].from_socket if s.is_linked else s.default_value
            x = self.n("ShaderNodeMix", data_type="RGBA" if kind == "RGBA" else "FLOAT").node
            ab = [i for i in x.inputs if i.type == kind][-2:]
            for sock, val in ((x.inputs[0], mask), (ab[0], old), (ab[1], v)):
                self.set(sock, val)
            self.nt.links.new(next(o for o in x.outputs if o.type == kind), s)


def sea_layers(mat):
    """Salt-bleached above, a dark wet band at the water line, green algae, murky below."""
    L = Layers(mat)
    wob = L.m("MULTIPLY", L.m("SUBTRACT", L.noise(3.0, 8.0, (1, 1, 0.5)), 0.5), 0.55)
    z = L.m("ADD", L.z, wob)
    if mat in ("pile", "beam"):
        salt = L.m("MULTIPLY", L.ramp(z, -0.62, -0.25), L.ramp(L.noise(6.0, 8.0, (1, 1, 0.16)), 0.42, 0.68, 0.6))
        L.put(salt, lin("#B9AF9D"))
        L.put(L.m("MULTIPLY", L.band(z, -0.62, -0.5, 0.05), L.ramp(L.noise(22.0), 0.4, 0.6, 0.55)), lin("#CFC9BB"))  # dried salt edge
    L.put(L.ramp(z, -0.58, -0.72, 0.86), lin("#2B241B"), 0.38)
    algae = L.m("MULTIPLY", L.band(z, -1.75, -0.86, 0.09), L.ramp(L.noise(9.0, 8.0, (1, 1, 0.35)), 0.36, 0.56, 0.9))
    L.put(algae, lin("#4C5F22"), 0.5)
    L.put(L.m("MULTIPLY", L.band(z, -1.35, -0.95, 0.06), L.ramp(L.noise(26.0, 8.0, (1, 1, 0.4)), 0.5, 0.62, 0.8)), lin("#7C8F36"), 0.5)
    spots = L.ramp(L.n("ShaderNodeTexVoronoi", {"Vector": L.pos, "Scale": 46.0}, "Distance"), 0.30, 0.22)
    L.put(L.m("MULTIPLY", L.m("MULTIPLY", spots, L.ramp(L.noise(5.0), 0.52, 0.6)), L.band(z, -1.6, -0.86, 0.06)), lin("#B9B29D"), 0.85)
    L.put(L.ramp(z, -1.5, -2.1, 0.8), lin("#30351F"), 0.6)


def rope_layer(mat):
    """The strands: slanting dark lines along the rope."""
    L = Layers(mat)
    pc = next(x for x in L.nt.nodes if x.type == "ATTRIBUTE" and x.attribute_name == "pc").outputs["Vector"]
    k = L.n("ShaderNodeVectorMath", {0: pc, 1: (1.0, 0.8, 0.8)}, "Value", operation="DOT_PRODUCT")
    s = L.m("ABSOLUTE", L.m("SINE", L.m("MULTIPLY", k, PI / 0.017)))
    L.put(L.ramp(s, 0.5, 0.0, 0.75), lin("#4E402B"))
    nrm = L.bs.inputs["Normal"]
    L.nt.links.new(L.n("ShaderNodeBump", {"Strength": 0.9, "Distance": 0.004, "Height": s, "Normal": nrm.links[0].from_socket}), nrm)


class Paint:
    """Picture seen from above on the planks: worn lane, moss, rust round the nails, droppings."""
    W, H = 2048, 1264

    def __init__(self, seed):
        self.r = np.random.default_rng(seed)
        self.x = np.linspace(-MAP_X, MAP_X, self.W, dtype=np.float32)[None, :]
        self.y = np.linspace(-MAP_Y, MAP_Y, self.H, dtype=np.float32)[:, None]
        self.c, self.a = np.zeros((self.H, self.W, 3), np.float32), np.zeros((self.H, self.W), np.float32)

    def fbm(self, fx, fy, octaves=5):
        """Noise 0..1 with fx, fy cells per metre."""
        out, amp, tot = 0.0, 1.0, 0.0
        for o in range(octaves):
            nx, ny = max(2, int(2 * MAP_X * fx * 2 ** o)), max(2, int(2 * MAP_Y * fy * 2 ** o))
            if nx > self.W / 2 or ny > self.H / 2:
                break
            g = self.r.random((ny + 2, nx + 2)).astype(np.float32)
            u, v = np.linspace(0, nx, self.W), np.linspace(0, ny, self.H)
            i, j = u.astype(int), v.astype(int)
            fu, fv = (u - i).astype(np.float32), (v - j).astype(np.float32)
            fu, fv = (fu * fu * (3 - 2 * fu))[None, :], (fv * fv * (3 - 2 * fv))[:, None]
            J, K = j[:, None], i[None, :]
            out = out + amp * ((g[J, K] * (1 - fu) + g[J, K + 1] * fu) * (1 - fv) + (g[J + 1, K] * (1 - fu) + g[J + 1, K + 1] * fu) * fv)
            tot += amp
            amp *= 0.55
        return np.clip((out / tot - 0.5) * 1.9 + 0.5, 0, 1)

    def warp(self, m, reach):
        """Shift every point of m by up to `reach` metres: ragged outlines instead of square noise cells."""
        px = reach * self.W / MAP_X
        dx, dy = (((self.fbm(f, f, 6) - 0.5) * px).astype(int) for f in (3.1, 3.7))
        j, i = np.mgrid[0:self.H, 0:self.W]
        return m[np.clip(j + dy, 0, self.H - 1), np.clip(i + dx, 0, self.W - 1)]

    @staticmethod
    def st(v, a, b):
        u = np.clip((v - a) / (b - a), 0, 1)
        return u * u * (3 - 2 * u)

    def put(self, mask, colour, win=None):
        s = win or (slice(None), slice(None))
        m = np.clip(mask, 0, 1)
        self.c[s] = self.c[s] * (1 - m[..., None]) + np.array(lin(colour)[:3], np.float32) * m[..., None]
        self.a[s] = self.a[s] * (1 - m) + m

    def dab(self, x, y, sx, sy, colour, k, hard=False):
        i0, i1 = (int((x + d + MAP_X) / (2 * MAP_X) * (self.W - 1)) for d in (-3 * sx, 3 * sx))
        j0, j1 = (int((y + d + MAP_Y) / (2 * MAP_Y) * (self.H - 1)) for d in (-3 * sy, 3 * sy))
        w = (slice(max(0, j0), max(0, j1 + 2)), slice(max(0, i0), max(0, i1 + 2)))
        d = ((self.x[:, w[1]] - x) / sx) ** 2 + ((self.y[w[0], :] - y) / sy) ** 2
        if d.size:
            self.put(k * (self.st(d, 1.3, 0.7) if hard else np.exp(-d)), colour, w)

    def lane(self, edge_moss=1.0):
        """Feet in the middle, green and dark towards the edges."""
        ay = np.abs(self.y)
        fine, big = self.fbm(30, 2.6), self.fbm(1.3, 1.3)  # fine: streaks along the grain
        self.put(self.st(ay + 0.35 * (big - 0.5), 0.80, 0.25) * (0.10 + 0.60 * self.st(fine, 0.35, 0.8)), "#C4B599")
        rim = self.st(ay + 0.5 * (big - 0.5), 0.95, 1.65)
        self.put(rim * (0.25 + 0.5 * self.st(fine, 0.3, 0.7)), "#3D362A")
        green = self.st(self.warp(self.fbm(2.4, 2.8, 6), 0.16) + 0.22 * (self.warp(self.fbm(24, 9, 4), 0.05) - 0.5), 0.50, 0.68)
        green = green * self.st(ay + 0.45 * (self.fbm(1.0, 1.0) - 0.5), 0.92, 1.5)
        self.put(0.85 * edge_moss * green * (0.35 + 0.65 * self.st(self.warp(self.fbm(30, 12, 4), 0.04), 0.3, 0.65)), "#4F5D2A")
        self.put(0.45 * edge_moss * green * self.st(self.warp(self.fbm(34, 30, 3), 0.04), 0.58, 0.8), "#7F8D45")
        for k in range(9):  # things were dragged along here
            y, x0, ln = self.r.normal(0, 0.35), self.r.uniform(-2.6, 1.6), self.r.uniform(0.3, 1.4)
            sl, ok = self.r.normal(0, 0.06), (self.x > x0) & (self.x < x0 + ln)
            d = np.abs(self.y - y - sl * (self.x - x0) - 0.01 * np.sin(3 * self.x))
            self.put(0.28 * self.st(d, 0.006, 0.001) * ok * self.st(fine, 0.3, 0.6), "#CDBFA4")

    def rust(self, nails):
        r = self.r
        for x, y, new in nails:
            if not new:
                self.dab(x, y, 0.013, 0.02, "#2E1C12", r.uniform(0.5, 0.85))
                self.dab(x + r.normal(0, 0.003), y + r.choice((-1, 1)) * 0.035, 0.008, r.uniform(0.03, 0.07), "#4B2C19", r.uniform(0.3, 0.65))

    def droppings(self, spots):
        r = self.r
        for x, y in spots:
            for k in range(r.integers(5, 10)):
                d, s, an = abs(r.normal(0, 0.035)), r.uniform(0.004, 0.016), r.uniform(0, 2 * PI)
                self.dab(x + d * math.cos(an), y + d * math.sin(an), s, s * r.uniform(0.8, 1.6), "#E4E0D4" if k % 4 else "#6B675A", 0.9, hard=True)

    def apply(self, mats):
        ims = []
        for nm, arr in (("paint_c", self.c / np.maximum(self.a, 1e-4)[..., None]), ("paint_a", np.repeat(self.a[..., None], 3, 2))):
            im = bpy.data.images.new(nm, self.W, self.H, float_buffer=True)
            im.colorspace_settings.name = "Non-Color"
            im.pixels.foreach_set(np.concatenate([arr, np.ones((self.H, self.W, 1), np.float32)], 2).astype(np.float32).ravel())
            im.update()
            ims.append(im)
        for mat in mats:
            L = Layers(mat)
            p = L.n("ShaderNodeVectorMath", {0: L.pos, 1: (0.5 / MAP_X, 0.5 / MAP_Y, 0)}, operation="MULTIPLY")
            p = L.n("ShaderNodeVectorMath", {0: p, 1: (0.5, 0.5, 0)}, operation="ADD")
            col, al = (L.n("ShaderNodeTexImage", {"Vector": p}, image=im, extension="EXTEND") for im in ims)
            k = L.m("MULTIPLY", al, L.ramp(L.up, 0.2, 0.7, 0.45 if mat == "deck_new" else 1.0))
            L.put(k, col)


# ---- parts -----------------------------------------------------------------------------------------------------------
class Pier(kitchen.Kit):
    def __init__(self, name, seed):
        super().__init__(name, seed)
        self.nails, self.planks = [], []

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None, tone=None):
        n0, v0 = len(self.bm.faces), len(self.bm.verts)
        super().add(tmp, mat, loc, rot, smooth, pc)
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[n0:]:  # texture where people look: the top of the deck
            f.normal_update()
            z, k = f.calc_center_median().z, self.density
            if z < -1.6:
                k = min(k, 0.2)
            elif f.normal.z < -0.6 or z < -0.06:
                k = min(k, 0.4)
            elif z < -0.004 and abs(f.normal.z) < 0.5:
                k = min(k, 0.5)  # in the gaps
            f[self.td] = k
        if tone is not None:
            self.bm.verts.ensure_lookup_table()
            for v in self.bm.verts[v0:]:
                v[self.pr] = tone

    def skin(self, rings, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, sink=(0.0, 0.0), pc=None, tone=None):
        """Closed skin through rings; each end closes on a middle point that lies `sink` metres inside."""
        t = bmesh.new()
        R = [[t.verts.new(p) for p in r] for r in rings]
        n = len(R[0])
        for A, B in zip(R, R[1:]):
            for k in range(n):
                t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k])).smooth = smooth
        for E, I, s in ((R[0], R[1], sink[0]), (R[-1], R[-2], sink[1])):
            c, i = (sum((v.co for v in r), Vector()) / n for r in (E, I))
            m = t.verts.new(c + (i - c).normalized() * s)
            for k in range(n):
                t.faces.new((E[k], E[(k + 1) % n], m))
        self.add(t, mat, loc, rot, pc=pc, tone=tone)

    def plank(self, L, R, y0, y1, zt, mat, extra=(), groove=None, t=PLANK_T, jag=0.010, chips=2, n=6):
        """Plank along y between the edge curves L(y), R(y), top at zt(y). groove(y): (half width, depth) of a split. Returns top(x, y)."""
        ys, bite = [y0 + (y1 - y0) * i / n for i in range(n)] + [y1] + list(extra), {}
        for _ in range(chips):
            y = self.u(y0 + 0.1, y1 - 0.1)
            bite[y] = (self.u(0.006, 0.014), self.rng.random() < 0.5)
            ys += [y - 0.05, y, y + 0.04]
        ys = sorted({round(y, 4): y for y in ys if y0 <= y <= y1}.values())
        xc, cup = (L((y0 + y1) / 2) + R((y0 + y1) / 2)) / 2, self.u(-0.0015, 0.0025)
        ends = [[self.u(-jag, jag) for _ in range(9)] for _ in range(2)]
        rings = []
        for i, y in enumerate(ys):
            l, r, z = L(y) - xc, R(y) - xc, zt(y)
            bl, br = (0.004 + 0.0015 * noise.noise((xc * 9 + s, y * 6, 1)) for s in (0, 7))
            d, left = bite.get(y, (0.0, True))
            bl, br = (bl + d, br) if left else (bl, br + d)
            m = (l + r) / 2 + 0.004 * math.sin(5 * y + xc)
            g, dp = groove(y) if groove else ((r - l) / 5, 0.0)
            row = [(l, -t), (r, -t), (r, -br), (r - br, 0), (m + g, cup), (m, cup - dp), (m - g, cup), (l + bl, 0), (l, -bl)]
            e = ends[0] if i == 0 else ends[1] if i == len(ys) - 1 else [0] * 9
            rings.append([(x, y + o, z + h) for (x, h), o in zip(row, e)])
        self.skin(rings, mat, (xc, 0, 0))
        return lambda x, y: zt(y) + cup * 0.5

    def timber(self, p0, p1, w, h, mat, up=(0, 0, 1), n=8, rough=0.004, jag=(0.0, 0.0), c=0.008, tone=None):
        """Hewn beam from point to point. jag: metres by which an end is torn. The section at a clean end is always the same."""
        p0, p1 = Vector(p0), Vector(p1)
        ln, x = (p1 - p0).length, (p1 - p0).normalized()
        y = Vector(up).cross(x).normalized()
        a, b, sd = w / 2, h / 2, self.u(0, 99)
        sec = [(-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)]
        rings = []
        for i in range(n + 1):
            f = i / n
            calm = min(1.0, 6 * f + (jag[0] > 0), 6 * (1 - f) + (jag[1] > 0))
            row = []
            for u, v in sec:
                dy, dz = (noise.noise((sd + u * 8, v * 8 + k, f * ln * 2.2)) * rough * 2 * calm for k in (0, 5))
                o = self.u(0, jag[0]) if i == 0 else -self.u(0, jag[1]) if i == n else 0.0
                row.append(((f - 0.5) * ln + o, u + dy, v + dz))
            rings.append(row)
        for e, i, s in ((0, 0, 1), (1, -1, -1)):  # inside a torn end: ragged fibres of different length
            for k in (0.72, 0.36) if jag[e] else ():
                row = [(s * (self.u(-0.2, 0.6) * jag[e] - ln / 2), u * k, v * k) for u, v in sec]
                rings.insert(0 if i == 0 else len(rings), row)
        M = kitchen.axes(x, y, x.cross(y))
        self.skin(rings, mat, (p0 + p1) / 2, M, tone=tone)
        for e, s in ((0, -1), (1, 1)):  # pale splinters on a torn end
            for _ in range(5 if jag[e] else 0):
                q = Vector((s * (ln / 2 - jag[e] * 0.7), self.u(-a, a) * 0.8, self.u(-b, b) * 0.7))
                r, l = self.u(0.004, 0.009), self.u(0.05, 0.10)
                t = bmesh.new()
                vs = [t.verts.new((q.x, q.y + r * math.cos(k), q.z + r * math.sin(k))) for k in (0.3, 2.4, 4.5)]
                vs.append(t.verts.new((q.x + s * l, q.y + self.u(-0.01, 0.01), q.z + self.u(-0.01, 0.01))))
                for k in range(3):
                    t.faces.new((vs[k], vs[(k + 1) % 3], vs[3]))
                t.faces.new(vs[:3])
                self.add(t, "splinter", (p0 + p1) / 2, M)

    def bolted(self, loc, normal, r=0.013, plate=0.03):
        """Square washer, nut and the end of the thread."""
        n = Vector(normal).normalized()
        q = Vector((0, 0, 1)).rotation_difference(n).to_matrix()
        t = bmesh.new()  # no undersides: nobody can see them
        for sides, a, z0, z1 in ((4, plate * 1.41, -0.002, 0.0045), (6, r * 1.35, 0.0045, 0.0165), (5, r * 0.7, 0.0165, 0.028)):
            if z0 > 0.01 and loc[2] < -0.25:
                continue
            lo, hi = ([t.verts.new((x, y, z)) for x, y, _ in kitchen.circle(a, sides, 0, PI / sides)] for z in (z0, z1))
            for k in range(sides):
                t.faces.new((lo[k], lo[(k + 1) % sides], hi[(k + 1) % sides], hi[k]))
            t.faces.new(hi)
        self.add(t, "iron", loc, q)

    def peg(self, x, y, z, new=False):
        """Nail in the deck; the paint map puts the rust round it."""
        self.nail((x, y, z + 0.0015), (self.u(-0.15, 0.15), self.u(-0.15, 0.15), 1), self.u(0.0065, 0.008), "nail_new" if new else "iron")
        self.nails.append((x, y, new))

    def top(self, x, y):
        """Height of the deck: the highest plank within 2 cm."""
        zs = [p["top"](x, y) for p in self.planks if p["L"](y) - 0.02 < x < p["R"](y) + 0.02 and p["y0"] < y < p["y1"]]
        return max(zs, default=0.0)

    # -- the round piles --
    def pile(self, x, y, top, r=PILE_R, deep=-4.2, segs=13):
        """A log in the sea bed, cracked by the sun. Returns surf(angle, z) -> (point, normal)."""
        sd, tilt, an0 = self.u(0, 99), (self.u(-0.006, 0.006), self.u(-0.006, 0.006)), self.u(0, 6)
        cut = (self.u(-0.18, 0.18), self.u(-0.18, 0.18))  # the saw was never straight
        checks = [an0 + self.u(-0.3, 0.3), an0 + self.u(1.7, 2.6)]
        foot = Vector((x, y, 0))

        def rad(a, z):
            k = 1 + 0.07 * noise.noise((sd + math.cos(a), math.sin(a), z * 0.9)) + 0.04 * noise.noise((sd + 2 * math.cos(a), 2 * math.sin(a), z * 3))
            return r * k * (1 - 0.05 * smooth(z, -1.7, -1.1) * (1 - smooth(z, -1.0, -0.5)))  # the waves have eaten a waist

        def at(a, rr, z):
            return Vector((x + tilt[0] * z + rr * math.cos(a), y + tilt[1] * z + rr * math.sin(a), z))

        def saw(p):
            return (p.x - x) * cut[0] + (p.y - y) * cut[1]

        angs = [(2 * PI * k / segs + an0, 0.0) for k in range(segs)]
        angs = [(a, d) for a, d in angs if all(abs((a - c + PI) % (2 * PI) - PI) > 0.2 for c in checks)]
        for c in checks:
            angs += [(c - 0.09, 0.0), (c, 1.0), (c + 0.09, 0.0)]
        angs.sort(key=lambda p: (p[0] - an0 + 1.0) % (2 * PI))
        zs = [deep, -2.6, -1.75, -1.4, -1.15, -0.9, -0.65, -0.35, -0.05, top * 0.5, top - 0.018]
        rings = [[at(a, rad(a, z) - d * 0.042 * smooth(z, -0.7, top), z) - foot for a, d in angs] for z in zs]
        for p in rings[-1]:
            p.z += saw(p + foot)
        self.skin(rings, "pile", foot, smooth=True, pc=lambda v: (v.co.z, v.co.x, v.co.y))
        # the cut end: rings of the tree, dished by the rain
        lid = []
        for k, dz in ((0.985, -0.03), (0.985, -0.016), (0.92, 0.0), (0.62, -0.003), (0.30, -0.008)):
            row = []
            for a, d in angs:
                p = at(a, rad(a, zs[-1]) * k - d * (0.06 if k > 0.6 else 0.0) * k, top)
                p.z += saw(p) + dz - (d * 0.028 if dz > -0.01 and k > 0.6 else 0.0)
                row.append(p - foot)
            lid.append(row)
        self.skin(lid, "endgrain", foot, sink=(0, 0.002), pc=lambda v: (math.atan2(v.co.y, v.co.x) * 0.02, v.co.xy.length * 1.6, 0.0))
        return lambda a, z: (at(a, rad(a, z), z), Vector((math.cos(a), math.sin(a), 0)))

    def sealife(self, surf, out, shells=42, mussels=10, weeds=7):
        """Barnacles, mussels and weed in clumps round the water line, most of them towards `out` (angle)."""
        tb, tm = bmesh.new(), bmesh.new()
        spots = [(out + self.rng.gauss(0, 0.9), SEA + self.u(-0.42, 0.22)) for _ in range(6)]
        for i in range(shells):
            c = self.rng.choice(spots)
            p, n = surf(c[0] + self.rng.gauss(0, 0.20), c[1] + self.rng.gauss(0, 0.045))
            r, q = self.u(0.007, 0.016), Vector((0, 0, 1)).rotation_difference(n + Vector([self.u(-0.2, 0.2) for _ in range(3)]))
            s0, p = self.u(0, 1), p - n * 0.003
            A, B = ([tb.verts.new(p + q @ Vector((k * r * math.cos(s0 + t * 1.2566), k * r * math.sin(s0 + t * 1.2566), h * r))) for t in range(5)] for k, h in ((1.0, 0), (0.55, 0.95)))
            mid = tb.verts.new(p + q @ Vector((0, 0, 0.4 * r)))
            for t in range(5):
                tb.faces.new((A[t], A[(t + 1) % 5], B[(t + 1) % 5], B[t]))
                tb.faces.new((B[t], B[(t + 1) % 5], mid))
        for i in range(mussels):
            c = spots[i % 2]
            p, n = surf(c[0] + self.rng.gauss(0, 0.18), min(SEA + 0.06, c[1] - 0.05) + self.rng.gauss(0, 0.04))
            ln, d = self.u(0.018, 0.028), (n * self.u(0.5, 1.2) + Vector((self.u(-1, 1), self.u(-1, 1), self.u(-1, 0.6)))).normalized()
            s = d.orthogonal().normalized()
            w, c0 = d.cross(s), p + d * ln * 0.6
            A, B = ([tm.verts.new(c0 + d * ln * f + (s * math.cos(k * PI / 3) * 0.5 + w * math.sin(k * PI / 3) * 0.32) * ln * g) for k in range(6)] for f, g in ((-0.6, 0.7), (0.45, 0.95)))
            e0, e1 = tm.verts.new(c0 - d * ln), tm.verts.new(c0 + d * ln * 0.95)
            for k in range(6):
                j = (k + 1) % 6
                for f in ((A[k], A[j], B[j], B[k]), (A[k], A[j], e0), (B[k], B[j], e1)):
                    tm.faces.new(f).smooth = True
        self.add(tb, "barnacle")
        self.add(tm, "mussel")
        for i in range(weeds):
            a, z, ln, w = out + self.rng.gauss(0, 1.1), SEA + self.u(-0.02, 0.16), self.u(0.10, 0.30), self.u(0.007, 0.014)
            ph = self.u(0, 6)

            def fn(u, v):
                p, n = surf(a + (2 * u - 1) * w / PILE_R * (0.35 + 0.9 * math.sin(PI * min(1.0, v + 0.12)) * (1 - 0.5 * v)) + 0.12 * math.sin(ph + 4 * v) * v, z - ln * v)
                return p + n * (0.003 + 0.012 * math.sin(PI * v) + 0.01 * v)
            self.shell(fn, 1, 3, 0.002, "weed")

    def wraps(self, x, y, z, turns, rr=0.010, tail=0.25, r=PILE_R * 1.05):
        """Rope wound round a pile, its end hanging down frayed."""
        n, a0, low = 11, self.u(0, 6), max(0.012, z - tail) - z
        pts = []
        for k in range(int(turns * n) + 1):
            a = a0 + 2 * PI * k / n
            pts.append(Vector((x + (r + rr * 0.7) * math.cos(a), y + (r + rr * 0.7) * math.sin(a), z + k / n * rr * 2.05 + 0.004 * math.sin(a * 0.7))))
        e, d = pts[0], Vector((math.cos(a0), math.sin(a0), 0))
        pts = [e + d * 0.012 + Vector((0.01, 0.02, low)), e + d * 0.016 + Vector((0.006, 0.0, low * 0.5)), e + d * 0.008 - Vector((0, 0, 0.012))] + pts
        self.tube(pts, rr, "old_rope", segs=5)
        for k in range(4):
            self.tube([pts[0] + Vector((0, 0, 0.004)), pts[0] + Vector((self.u(-0.02, 0.02), self.u(-0.02, 0.02), -self.u(0.0, 0.01))) + d * 0.01], rr * 0.35, "old_rope", segs=3)

    def band(self, x, y, z, r=PILE_R * 1.035, h=0.05):
        """Iron hoop with two ears and a bolt."""
        self.lathe([(r - 0.012, 0), (r + 0.004, 0), (r + 0.006, 0.003), (r + 0.006, h - 0.003), (r + 0.004, h), (r - 0.012, h), (r - 0.012, 0)], (x, y, z), "iron", segs=18)
        a = self.u(0, 6)
        c, d, t = Vector((x, y, z + h / 2)), Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        for s in (-1, 1):
            self.box((0.04, 0.006, h), c + d * (r + 0.022) + t * 0.009 * s, "iron", rot=(0, 0, a), bevel=0.001)
        self.cyl(0.006, 0.05, c + d * (r + 0.026), "iron", rot=kitchen.axes((0, 0, 1), d, Vector((0, 0, 1)).cross(d)), segs=6)

    # -- whole groups --
    def deck(self, x0, x1, n, piles, special=None, new=(), dark=0.22):
        """n planks from x0 to x1 (half a gap at both ends), notched round the piles. special(a, plank) may build one itself."""
        while True:
            w, g = [self.u(0.143, 0.217) for _ in range(n)], [0.010] + [self.u(0.006, 0.019) for _ in range(n - 1)] + [0.010]
            k = (x1 - x0 - sum(g) + 0.010) / sum(w)
            w = [v * k for v in w]
            if min(w) > 0.14 and max(w) < 0.22:
                break
        X = [x0]
        for i in range(n):
            X.append(X[-1] + g[i] / 2 + w[i] + g[i + 1] / 2)
        X[-1] = x1
        curve = []  # the middle of every gap
        for i, c in enumerate(X):
            s, a, k, p = self.u(-0.0025, 0.0025), self.u(0, 0.003), self.u(1, 2.4), self.u(0, 6)
            if i in (0, n):
                s = a = 0
            curve.append(lambda y, c=c, s=s, a=a, k=k, p=p: c + s * y + a * math.sin(k * y + p))
        for i in range(n):
            g0, g1, sd = g[i] / 2, g[i + 1] / 2, self.u(0, 99)
            l = lambda y, f=curve[i], g=g0, s=sd: f(y) + g + 0.0012 * noise.noise((s, y * 5, 0))
            r = lambda y, f=curve[i + 1], g=g1, s=sd: f(y) - g + 0.0012 * noise.noise((s, y * 5, 9))
            z0, wa, wp, curl = self.u(-0.005, 0.004), self.u(0, 0.003), self.u(0, 6), [self.u(-0.002, 0.0035) for _ in range(2)]
            zt = lambda y, z0=z0, wa=wa, wp=wp, curl=curl: z0 + wa * math.sin(1.5 * y + wp) + curl[y > 0] * (abs(y) / 1.75) ** 3 - 0.0025 * math.exp(-(y / 0.5) ** 2)
            p = dict(L=l, R=r, zt=zt, y0=-1.75 - self.u(-0.04, 0.04), y1=1.75 + self.u(-0.04, 0.04), extra=[], new=i in new)
            xl, xr = X[i], X[i + 1]
            for xp, pr in piles:
                c = pr + 0.022
                if xr <= xp - c or xl >= xp + c:
                    continue
                left, right = (xp - c) - xl, xr - (xp + c)
                if max(left, right) < 0.055:  # nothing left beside the pile: cut short
                    p["y0"], p["y1"] = -PILE_Y + pr + self.u(0.005, 0.03), PILE_Y - pr - self.u(0.005, 0.03)
                    continue
                yn = PILE_Y - pr - self.u(0.005, 0.02)
                if left > right:
                    p["R"] = lambda y, f=p["R"], lim=xp - c, yn=yn: min(f(y), lim) if abs(y) > yn else f(y)
                else:
                    p["L"] = lambda y, f=p["L"], lim=xp + c, yn=yn: max(f(y), lim) if abs(y) > yn else f(y)
                p["extra"] += [s * (yn + d) for s in (-1, 1) for d in (-0.0015, 0.0015)]
            q = self.rng.random()
            p["mat"] = "deck_new" if p["new"] else "deck_dark" if q < dark else "deck_brown" if q < dark + 0.3 else "deck_grey"
            self.planks.append(p)
        for p in self.planks:
            if not (special and special(self, p)):
                split = None
                if not p["new"] and self.rng.random() < 0.38:  # cracked from one end
                    s, ln = self.rng.choice((-1, 1)), self.u(0.25, 0.75)
                    e = p["y1"] if s > 0 else p["y0"]
                    split = lambda y, e=e, ln=ln: (0.0015 + 0.0045 * max(0.0, 1 - abs(y - e) / ln), 0.026 * smooth(abs(y - e), ln, ln * 0.6))
                    p["extra"] += [e - s * ln * f for f in (0.35, 0.7, 1.0)]
                p["top"] = self.plank(p["L"], p["R"], p["y0"], p["y1"], p["zt"], p["mat"], p["extra"], split, chips=self.rng.randrange(2) if p["new"] else self.rng.choice((1, 1, 2)), jag=0.004 if p["new"] else 0.012)
            for yb in BEAMS:
                for f in (0.24, 0.76):
                    y = yb + self.u(-0.03, 0.03)
                    x = p["L"](y) + (p["R"](y) - p["L"](y)) * (f + self.u(-0.05, 0.05))
                    if self.rng.random() < 0.06 and not p["new"]:
                        self.nails.append((x, y, False))  # gone: only its stain is left
                    else:
                        self.peg(x, y, p["top"](x, y), p["new"])

    def under(self, x0, x1, pairs):
        """Long beams, and at every pair of piles two cross beams and the bracing."""
        for y in BEAMS:
            self.timber((x0, y, -0.146), (x1, y, -0.146), 0.14, 0.20, "beam", n=14, tone=0.5)
        for xp in pairs:
            for s in (-1, 1):
                xc = xp + s * 0.172
                self.timber((xc, -self.u(1.86, 1.96), -0.335), (xc, self.u(1.86, 1.96), -0.335), 0.085, 0.175, "beam", n=4, rough=0.005)
                self.timber((xp + s * 0.152, -s * 1.76, -0.58), (xp + s * 0.152, s * 1.76, -1.80 + self.u(-0.06, 0.06)), 0.045, 0.15, "beam", n=4, jag=(0, 0.03))
                for sy in (-1, 1):
                    self.bolted((xp + s * 0.215, sy * PILE_Y, -0.335 + self.u(-0.02, 0.02)), (s, 0, 0))
                    self.bolted((xp + s * 0.1755, sy * PILE_Y, -0.58 - 1.22 * (0.5 + 0.5 * sy * s * PILE_Y / 1.76)), (s, 0, 0))
                for yb in BEAMS:  # iron angle between the cross beam and the long beam
                    xd = xp + s * 0.217
                    self.box((0.006, 0.045, 0.17), (xd, yb + 0.093, -0.30), "iron", bevel=0.0)
                    self.box((0.05, 0.006, 0.045), (xd + s * 0.022, yb + 0.0735, -0.232), "iron", bevel=0.0)

    def kerb(self, spans):
        """Low beams along the edges on small blocks: (side, x0, x1, torn at x0, torn at x1)."""
        for s, x0, x1, t0, t1 in spans:
            y = s * PILE_Y
            self.timber((x0, y, 0.083), (x1, y, 0.083), 0.115, 0.10, "kerb", n=max(3, int((x1 - x0) / 0.25)), rough=0.006, jag=(t0, t1), c=0.014, tone=0.5)
            m = max(2, round((x1 - x0) / 0.8))
            for k in range(m):
                x = x0 + 0.14 + (x1 - x0 - 0.28) * k / (m - 1)
                self.box((0.13, 0.105, 0.050), (x, y + self.u(-0.006, 0.006), 0.010), "kerb", rot=(0, 0, self.u(-0.06, 0.06)), bevel=0.0)
                if self.rng.random() < 0.8 and not (t0 and k == 0) and not (t1 and k == m - 1):
                    self.bolted((x + self.u(-0.02, 0.02), y, 0.133), (0, 0, 1), r=0.011, plate=0.024)

    def mosses(self, n, rim=1.5):
        """Cushions of moss in the gaps and beside the kerb."""
        for _ in range(n):
            p = self.rng.choice(self.planks[1:-1])
            y = self.rng.choice((-1, 1)) * (rim + self.rng.gauss(0, 0.10))
            x, r = p["R"](y) + 0.004, self.u(0.014, 0.034)
            if p["y0"] + 0.15 < y < p["y1"] - 0.15:
                self.lump(r, (x, y, self.top(x, y) - 0.001), "moss", (self.u(0.6, 0.9), self.u(1.2, 2.4), 0.24), sub=1, rough=0.45, smooth=True, rot=(0, 0, self.u(-0.2, 0.2)))

    def paint(self, seed, moss=1.0, fn=None, spots=()):
        """All colour layers; call it after the last part. fn(paint) adds its own stains."""
        for m in IN_SEA:
            if m in self.mats:
                sea_layers(m)
        if "old_rope" in self.mats:
            rope_layer("old_rope")
        p = Paint(seed)
        p.lane(moss)
        p.rust(self.nails)
        if fn:
            fn(p)
        p.droppings(spots)
        p.apply([m for m in (*DECK, "kerb") if m in self.mats])
        L = Layers("endgrain")  # gulls sit on the piles
        L.put(L.m("MULTIPLY", L.ramp(L.noise(13.0, 4.0), 0.57, 0.62, 0.85), L.ramp(L.up, 0.3, 0.8)), lin("#DEDACD"), 0.9)


def piles(a, spec, life=()):
    """spec: (x, side, height above the deck, what is on it[, radius])."""
    for x, s, top, deco, *r in spec:
        r = r[0] if r else PILE_R
        surf = a.pile(x, s * PILE_Y, top, r)
        a.sealife(surf, s * PI / 2, *life)
        if deco == "rope":
            a.wraps(x, s * PILE_Y, top - 0.16, 4, tail=top - 0.18, r=r * 1.05)
        elif deco == "band":
            a.band(x, s * PILE_Y, top - 0.10, r=r * 1.035)
        elif deco == "low":
            a.wraps(x, s * PILE_Y, 0.10, 3, tail=0.08, r=r * 1.05)


def MidA(tex):
    a = Pier("SM_Dorm_Pier_MidA", 21)
    piles(a, ((-1.5, -1, 0.40, "rope"), (-1.5, 1, 0.24, None), (1.5, -1, 0.22, "band"), (1.5, 1, 0.45, "low")))
    a.under(-3.0, 3.0, (-1.5, 1.5))
    mark = {}

    def special(a, p):
        xc = (p["L"](0) + p["R"](0)) / 2
        if "hole" not in mark and xc > 0.50:  # broken through: a strip along one edge is left
            mark["hole"] = p
            full = p["R"]
            tab = [(0.33, 0), (0.350, 0.35), (0.362, 0.18), (0.385, 0.8), (0.40, 1.0), (0.47, 0.93), (0.55, 1.0), (0.60, 0.9), (0.615, 0.55), (0.632, 0.75), (0.655, 0.2), (0.69, 0)]

            def r(y):
                for (u, f), (v, g) in zip(tab, tab[1:]):
                    if u <= y <= v:
                        return full(y) - 0.102 * (f + (g - f) * (y - u) / (v - u))
                return full(y)
            p["R"] = r
            p["top"] = a.plank(p["L"], r, p["y0"], p["y1"], p["zt"], "deck_grey", p["extra"] + [u for u, _ in tab], chips=1)
            for y0, d in ((0.342, 1), (0.356, 1), (0.665, -1), (0.645, -1), (0.65, -1)):  # splinters into the hole
                x, ln = full(y0) - a.u(0.02, 0.085), a.u(0.03, 0.07)
                a.tube([(x, y0, -0.018), (x + a.u(-0.006, 0.006), y0 + d * ln, -0.022 - a.u(0, 0.014))], 0.004, "splinter", segs=3)
            return True
        if "wire" not in mark and xc > -0.85:  # split from end to end, held together with wire
            mark["wire"] = p
            L, R = p["L"], p["R"]
            mid = lambda y: L(y) * 0.55 + R(y) * 0.45 + 0.009 * math.sin(3.1 * y) + 0.004 * math.sin(11 * y)
            gap = lambda y: 0.0012 + 0.0075 * smooth(-y, -0.5, 1.6)
            ex = p["extra"] + [-1.5 + 0.2 * k for k in range(16)]
            p["top"] = a.plank(L, lambda y: mid(y) - gap(y), p["y0"], p["y1"], p["zt"], "deck_brown", ex, chips=1)
            a.plank(lambda y: mid(y) + gap(y), R, p["y0"] + 0.03, p["y1"], lambda y: p["zt"](y) - 0.003 * smooth(-y, 0, 1.5), "deck_brown", ex, chips=1)
            for y in (-0.86, -0.52, -0.30):
                pts = []
                for k in range(3):
                    o, zt = y + k * 0.006, p["zt"](y)
                    l, r, h, lo = L(y) - 0.0015, R(y) + 0.0015, zt + 0.004, zt - PLANK_T - 0.004
                    pts += [(l, o, h - 0.002), ((l + r) / 2, o + 0.002, h), (r, o + 0.001, h - 0.002), (r, o + 0.003, lo), (l, o + 0.004, lo)]
                a.tube(pts, 0.0021, "wire", segs=4)
                x, h = mid(y) + 0.02, p["zt"](y) + 0.0075
                for s in (0, PI):  # the twisted ends, bent flat
                    a.tube([(x + 0.005 * k, y + 0.006 + 0.0025 * math.cos(1.6 * k + s) + 0.002 * k, h + 0.0022 * math.sin(1.6 * k + s)) for k in range(9)], 0.0019, "wire", segs=4)
            return True
        return False
    a.deck(-3.0, 3.0, 32, ((-1.5, PILE_R), (1.5, PILE_R)), special)
    a.kerb(((-1, -2.995, -1.645, 0, 0), (-1, -1.355, -0.42, 0, 0.10), (-1, 0.95, 1.355, 0.12, 0), (-1, 1.645, 2.995, 0, 0),
            (1, -2.995, -1.645, 0, 0), (1, -1.355, 1.355, 0, 0), (1, 1.645, 2.995, 0, 0)))
    a.box((0.13, 0.105, 0.046), (-0.1, -PILE_Y, 0.010), "kerb", rot=(0, 0, 0.12), bevel=0.004)  # where the kerb broke off: a block and two bolts
    for x in (0.45, 0.8):
        a.cyl(0.007, 0.06, (x, -PILE_Y, 0.028), "iron", rot=(a.u(-0.3, 0.3), a.u(-0.5, 0.5), 0), segs=6)
    a.mosses(26)

    def extra(p):
        h, w = mark["hole"], mark["wire"]
        for y in (0.33, 0.69):
            p.dab(h["R"](y) - 0.05, y, 0.045, 0.028, "#CDAE7C", 0.75)
        p.dab(h["L"](0.5) + 0.02, 0.5, 0.02, 0.13, "#B99B6E", 0.5)
        for y in (-0.86, -0.52, -0.30):
            p.dab((w["L"](y) + w["R"](y)) / 2, y, 0.10, 0.014, "#4A2E1C", 0.55)
    a.paint(5, 1.0, extra, ((-2.2, 1.35), (0.2, -1.5), (2.3, -1.2), (-1.2, -1.45)))
    a.finish(tex=tex, preview=False)


def MidB(tex):
    a = Pier("SM_Dorm_Pier_MidB", 34)
    piles(a, ((-1.5, -1, 0.21, None), (-1.5, 1, 0.43, "band"), (1.5, -1, 0.36, "low"), (1.5, 1, 0.28, "rope")))
    a.under(-3.0, 3.0, (-1.5, 1.5))
    a.deck(-3.0, 3.0, 32, ((-1.5, PILE_R), (1.5, PILE_R)), new=(5, 18, 19), dark=0.28)
    # a piece of roof metal over rotten planks
    cx, cy, w, l = 1.92, -0.50, 0.46, 0.56

    def metal(u, v):
        x, y = cx + (u - 0.5) * w + 0.02 * (v - 0.5), cy + (v - 0.5) * l - 0.03 * (u - 0.5)
        if u < 0.01 and v > 0.99:
            x, y = x + 0.05, y - 0.04  # one corner is cut off
        return x, y, a.top(x, y) + 0.0032 + 0.0012 * math.sin(16 * u + 7 * v) + 0.012 * max(0.0, (u + v - 1.72) / 0.28) ** 2
    a.shell(metal, 9, 10, 0.0022, "sheet_patch")
    for k in range(7):
        for u, v in ((0.07, 0.05 + 0.14 * k), (0.93, 0.05 + 0.13 * k), (0.07 + 0.145 * k, 0.04), (0.10 + 0.13 * k, 0.95)):
            if a.rng.random() < 0.62:
                x, y, z = metal(min(0.95, u), min(0.95, v))
                a.peg(x, y, z + 0.001)
    # and a board nailed across three planks
    bx, by, ang = -0.62, 0.98, 0.06
    z = max(a.top(bx + d, by + e) for d in (-0.28, -0.1, 0.1, 0.28) for e in (-0.06, 0.06))
    a.box((0.62, 0.15, 0.017), (bx, by, z + 0.0075), "deck_new", rot=(0, 0, ang), bevel=0.003, warp=0.001, cuts=4)
    for d in (-0.27, -0.10, 0.09, 0.26):
        for e in (-0.045, 0.045):
            a.peg(bx + d, by + e + d * ang, z + 0.0162, True)
    a.kerb(((-1, -2.995, -1.645, 0, 0), (-1, -1.355, 1.355, 0, 0), (-1, 1.645, 2.995, 0, 0),
            (1, -2.995, -1.645, 0, 0), (1, -1.355, 0.38, 0, 0.14), (1, 1.645, 2.995, 0, 0)))
    for x in (0.72, 1.16):
        a.cyl(0.007, 0.07, (x, PILE_Y, 0.03), "iron", rot=(a.u(-0.4, 0.4), a.u(-0.5, 0.5), 0), segs=6)
    a.mosses(28)

    def extra(p):
        for k in range(26):  # rust washes out from under the sheet
            p.dab(cx + p.r.uniform(-0.55, 0.55) * w, cy + p.r.choice((-0.53, 0.53)) * l, 0.02, p.r.uniform(0.04, 0.1), "#5E3419", 0.4)
    a.paint(11, 1.1, extra, ((2.5, 1.3), (-2.3, -1.4), (0.8, 1.55), (-0.2, -1.25)))
    a.finish(tex=tex, preview=False)


def End(tex):
    a = Pier("SM_Dorm_Pier_End", 47)
    ex, er, t0, t1 = 2.70, 0.15, 0.98, 0.86
    piles(a, ((-1.5, -1, 0.30, "low"), (-1.5, 1, 0.38, None), (1.5, -1, 0.27, None), (1.5, 1, 0.22, "band"), (ex, -1, t0, None, er), (ex, 1, t1, "band", er)), (20, 5, 4))
    a.under(-3.0, 2.85, (-1.5, 1.5))
    a.deck(-3.0, 2.852, 31, ((-1.5, PILE_R), (1.5, PILE_R), (ex, er)), new=(22,), dark=0.3)
    # the heavy beam across the end, bolted to the two tall piles, and a thinner one at the water line
    a.timber((2.928, -1.93, -0.135), (2.928, 1.90, -0.135), 0.142, 0.26, "beam", n=10, rough=0.005, c=0.016)
    a.timber((2.905, -1.80, -1.02), (2.905, 1.82, -1.06), 0.12, 0.15, "beam", n=6, rough=0.006, c=0.016)
    for s in (-1, 1):
        a.bolted((3.0, s * PILE_Y, -0.09), (1, 0, 0), 0.016, 0.038)
        a.bolted((3.0, s * PILE_Y + 0.02, -0.20), (1, 0, 0), 0.016, 0.038)
        a.bolted((2.966, s * PILE_Y, -1.04), (1, 0, 0), 0.016, 0.038)
    for y in (-0.9, 0.95):  # iron straps hold the end beam on the deck
        a.box((0.30, 0.05, 0.006), (2.855, y, 0.009), "iron", bevel=0.001)
        a.box((0.006, 0.05, 0.19), (3.004, y, -0.085), "iron", bevel=0.001)
        for x in (2.73, 2.80, 2.94):
            a.bolt((x, y, 0.012), "iron", r=0.011)
        a.bolt((3.007, y, -0.14), "iron", (1, 0, 0), r=0.011)
    # ladder
    lx = 3.042
    for s in (-1, 1):
        a.timber((lx, s * 0.25, -2.0), (lx + 0.004, s * 0.235, 0.34), 0.06, 0.08, "pile", up=(0, 1, 0), n=8, rough=0.005, c=0.012)
        a.bolted((lx + 0.032, s * 0.238, -0.13), (1, 0, 0), 0.012, 0.026)
        a.box((0.075, 0.05, 0.10), (2.985, s * 0.247, -1.04), "beam", bevel=0.006)
        a.bolted((lx + 0.034, s * 0.244, -1.04), (1, 0, 0), 0.012, 0.026)
    for k, tilt in enumerate((0.02, -0.03, 0.015, 0.06, -0.02, 0.03, -0.015)):
        z = -0.24 - 0.275 * k
        a.timber((lx + 0.048, -0.315, z - tilt * 0.3), (lx + 0.048, 0.315, z + tilt * 0.3), 0.035, 0.078, "deck_new" if k == 1 else "pile", n=3, c=0.007)
        for s in (-1, 1):
            if k in (2, 4) and s > 0:  # tied on again after the nails rusted away
                h = [(0.050, -0.04), (0.050, 0.05), (-0.052, 0.05), (-0.052, -0.04)]
                a.tube([(lx + 0.022 + h[j % 4][0], s * 0.243 + 0.015 * (j / 4 - 1.5) + (0.012 if j % 4 in (1, 2) else -0.012), z + h[j % 4][1]) for j in range(13)], 0.006, "old_rope", segs=5, smooth_path=2)
            else:
                for d in (-0.018, 0.018):
                    a.nail((lx + 0.0665, s * 0.243 + d, z + d * 0.6), (1, 0, 0), 0.007, "iron")
    # the rope between the two tall piles, taken across twice
    z0, z1 = t0 - 0.20, t1 - 0.24
    a.wraps(ex, -PILE_Y, z0, 4, 0.014, 0.42, er * 1.05)
    a.wraps(ex, PILE_Y, z1, 3, 0.014, 0.30, er * 1.05)
    y0, y1 = -PILE_Y + er + 0.012, PILE_Y - er - 0.012
    for sag, dx in ((0.40, 0.05), (0.58, -0.045)):
        pts = []
        for k in range(22):
            f = k / 21
            b = 4 * f * (1 - f)
            pts.append((ex + dx * b ** 0.5 + 0.012 * math.sin(9 * f), y0 + (y1 - y0) * f, z0 + 0.04 + (z1 - z0) * f - sag * b - 0.02 * math.sin(6 * f) * b))
        a.tube(pts, 0.014, "old_rope", segs=5)
    a.kerb(((-1, -2.995, -1.645, 0, 0), (-1, -1.355, 1.355, 0, 0), (-1, 1.645, 2.53, 0, 0),
            (1, -2.995, -1.645, 0, 0), (1, -1.355, 1.355, 0, 0), (1, 1.645, 1.98, 0, 0.12)))
    a.mosses(16)
    a.paint(17, 1.15, None, ((2.45, -1.2), (2.2, 1.35), (2.6, 0.7), (-0.6, 1.4), (0.9, -1.5)))
    a.finish(tex=tex, preview=False)


def Ramp(tex):
    """Boards thrown on the beach. Their tops rise from the deck (0) to +0.045, as the sand there does; the undersides reach -0.06."""
    a = Pier("SM_Dorm_Pier_Ramp", 58)
    rise = lambda x: 0.045 * smooth(-x, 0.0, 1.2)
    # x middle, width, skew, y0, y1, thickness, material, lift
    lay = ((-0.125, 0.205, 0.010, -1.50, 1.47, 0.055, "ramp_sleeper", 0.000), (-0.385, 0.200, -0.018, -1.44, 1.50, 0.040, "ramp_board", 0.002),
           (-0.645, 0.185, 0.022, -1.50, 1.40, 0.040, "ramp_board", 0.000), (-0.925, 0.215, -0.012, -1.38, 1.48, 0.085, "ramp_sleeper", 0.004),
           (-1.235, 0.190, 0.034, -1.47, 1.22, 0.040, "ramp_board", -0.002))
    for i, (x, w, sk, y0, y1, t, mat, lift) in enumerate(lay):
        p = [a.u(0, 6) for _ in range(3)]
        e = 0.006 if mat == "ramp_sleeper" else 0.002
        L = lambda y: x - w / 2 + sk * y + e * math.sin(2.1 * y + p[0])
        R = lambda y: x + w / 2 + sk * y + e * math.sin(1.7 * y + p[1])
        zt = lambda y: rise(x) + lift + 0.004 * math.sin(1.3 * y + p[2])
        s = 1 if i % 2 else -1
        end = y1 if s > 0 else y0
        split = (lambda y: (0.002 + 0.007 * max(0.0, 1 - abs(y - end) / 0.8), 0.028 * smooth(abs(y - end), 0.8, 0.5))) if i != 2 else None
        a.plank(L, R, y0, y1, zt, mat, [end - s * d for d in (0.2, 0.4, 0.6, 0.8)], split, t=t, jag=0.022, chips=4, n=12)
        for y in (-1.2, 0.05, 1.18):
            for f in (0.28, 0.72):
                if mat == "ramp_board" and a.rng.random() < 0.8:
                    yy = y + a.u(-0.03, 0.03)
                    a.nail((L(yy) + w * f, yy, zt(yy) + 0.002), (a.u(-0.2, 0.2), a.u(-0.2, 0.2), 1), 0.0075, "iron")

    # sand between the boards, blown into low heaps over their ends
    heaps = [(-0.30, -1.50, 0.34, 0.24, 0.070), (-1.05, -1.42, 0.30, 0.30, 0.060), (-0.62, 1.52, 0.42, 0.26, 0.075), (-1.22, 1.22, 0.26, 0.34, 0.060), (-1.32, -0.35, 0.16, 0.50, 0.034), (-0.52, 0.30, 0.10, 0.26, 0.026)]
    nx, ny = 30, 64

    def sand(x, y):
        z = rise(x) - 0.019 + 0.010 * noise.noise((x * 4, y * 3, 2)) + 0.005 * noise.noise((x * 13, y * 11, 5))
        for hx, hy, sx, sy, h in heaps:
            z += h * math.exp(-((x - hx) / sx) ** 2 - ((y - hy) / sy) ** 2) * (1 + 0.5 * noise.noise((x * 6, y * 6, 8)))
        rim = min(1.0, (1.72 + 0.06 * noise.noise((x * 3, 1, 1)) - abs(y)) / 0.22, (x + 1.44 + 0.05 * noise.noise((y * 2.5, 4, 1))) / 0.14)
        z = -0.06 + (z + 0.06) * smooth(rim, 0.0, 1.0)
        return min(z, -0.012 + 0.10 * smooth(-x, 0.03, 0.30))  # never over the first plank of the deck
    t = bmesh.new()
    g = [[t.verts.new((x, y, sand(x, y))) for x in (-1.44 * i / nx for i in range(nx + 1))] for y in (-1.72 + 3.44 * j / ny for j in range(ny + 1))]
    for j in range(ny):
        for i in range(nx):
            t.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])).smooth = True
    ring = [g[0][i] for i in range(nx)] + [g[j][nx] for j in range(ny)] + [g[ny][i] for i in range(nx, 0, -1)] + [g[j][0] for j in range(ny, 0, -1)]
    low = [t.verts.new((v.co.x, v.co.y, -0.062)) for v in ring]
    for k in range(len(ring)):
        t.faces.new((ring[k], ring[(k + 1) % len(ring)], low[(k + 1) % len(ring)], low[k]))
    t.faces.new(low)
    a.add(t, "beach", tone=0.1)
    a.faint()
    for _ in range(26):  # pebbles and broken shells
        x, y, r = a.u(-1.3, -0.1), a.rng.choice((-1, 1)) * a.u(0.5, 1.6), a.u(0.006, 0.016)
        z = max([sand(x, y)] + [rise(q[0]) + q[7] + 0.002 for q in lay if abs(x - q[0] - q[2] * y) < q[1] / 2 and q[3] < y < q[4]])
        a.lump(r, (x, y, z + r * 0.15), a.rng.choice(("shell_white", "stone", "stone")), (1.3, 0.9, 0.55), sub=0, rough=0.4)
    for m in ("ramp_board", "ramp_sleeper"):  # sand lies on the wood, more towards the ends
        L = Layers(m)
        y = L.m("ABSOLUTE", L.n("ShaderNodeSeparateXYZ", {0: L.pos}, 1))
        k = L.m("ADD", L.noise(4.0, 9.0), L.m("MULTIPLY", L.ramp(y, 0.7, 1.5), 0.22))
        L.put(L.m("MULTIPLY", L.ramp(k, 0.56, 0.66, 0.85), L.ramp(L.up, 0.3, 0.8)), lin("#D0B680"), 0.97)
    a.finish(tex=tex, preview=False)


# ---- pictures of the finished files -----------------------------------------------------------------------------------
def baked(name):
    """Material with the baked set of one asset; the DirectX green is turned back for Blender."""
    key = "baked_" + name
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    N, tx = Nodes(m.node_tree), {}
    for k in ("BC", "N", "ORM"):
        im = bpy.data.images.load(os.path.join(kit.TEX, "T_Dorm_Pier_%s_%s.png" % (name, k)))
        im.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
        tx[k] = N.n("ShaderNodeTexImage", image=im)
    orm, g = (N.n("ShaderNodeSeparateColor", {0: tx[k]}).node.outputs for k in ("ORM", "N"))
    inv = N.n("ShaderNodeMath", {0: 1.0, 1: g[1]}, operation="SUBTRACT")
    nrm = N.n("ShaderNodeNormalMap", {"Color": N.n("ShaderNodeCombineColor", {0: g[0], 1: inv, 2: g[2]})})
    for k, v in (("Base Color", tx["BC"]), ("Roughness", orm[1]), ("Metallic", orm[2]), ("Normal", nrm)):
        N.set(N.bs.inputs[k], v)
    return m


def load(name, x=0.0, turn=False):
    have = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(kit.OUT, "SM_Dorm_Pier_%s.fbx" % name))
    for ob in set(bpy.data.objects) - have:
        ob.matrix_world = Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(PI if turn else 0, 4, "Z") @ ob.matrix_world
        ob.data.materials.clear()
        ob.data.materials.append(baked(name))


def surface(name, rows, colour, rough, alpha=1.0):
    """Wide strip along y through (x, z) points: beach or sea."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x, y, z) for x, z in rows for y in (-60, 60)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(rows) - 1)])
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = Nodes(m.node_tree).bs
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Alpha"].default_value = lin(colour), rough, alpha
    me.materials.append(m)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, me))


VIEWS = dict(  # eye, target, lens. The ramp meets the deck at x = 0; the segments are centred on x = 3, 9, 15, 21
    Walk=((-2.6, 0.3, 1.72), (6.0, 0.0, 0.3), 22), Row=((-3.5, -11.5, 5.2), (10.5, 0.5, -0.3), 26), Ramp=((-2.5, -1.2, 1.65), (-0.5, 0.15, 0.0), 24),
    A_deck=((1.2, -0.2, 1.65), (3.9, 0.25, 0.0), 24), B_deck=((6.6, 0.4, 1.65), (9.9, -0.3, 0.0), 24), Joint=((4.6, 0.5, 1.65), (6.3, -0.1, 0.0), 24),
    Top=((3.0, -0.3, 8.0), (3.0, 0.0, 0.0), 30), Water=((8.2, -5.0, -0.55), (9.6, 0.0, -0.45), 26), Pile=((10.0, -2.9, -0.35), (10.5, -1.6, -0.75), 28), Kerb=((3.6, -0.2, 1.5), (2.5, -1.6, 0.1), 30),
    End_deck=((18.6, 0.2, 1.68), (23.6, 0.0, 0.2), 24), End_sea=((27.6, -2.6, -0.2), (23.7, 0.1, -0.5), 30), Turned=((12.6, -0.3, 1.65), (16.0, 0.2, 0.0), 24))


def row(names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    load("Ramp")
    for i, (n, turn) in enumerate((("MidA", False), ("MidB", False), ("MidA", True), ("End", False))):
        load(n, 3.0 + 6.0 * i, turn)
    surface("KitGround", ((-60, 0.6), (-4, 0.05), (-1.0, 0.02), (0.0, -0.015), (1, -0.1), (3, -0.6), (8, -2.2), (16, -4.0), (90, -6.0)), "#D3B880", 0.95)
    surface("Sea", ((2.0, SEA), (400, SEA)), "#1E6F7C", 0.08, 0.72)
    sc = bpy.context.scene  # shoot() leaves the light to us, because there is a KitGround already
    bpy.ops.object.light_add(type="SUN", rotation=(0.75, 0.15, 0.6))
    bpy.context.object.data.energy, bpy.context.object.data.angle = 3.2, 0.03
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.55, 0.68, 0.9, 1), 0.8
    nt.links.new(bg.outputs[0], nt.nodes.new("ShaderNodeOutputWorld").inputs[0])
    for n in names or VIEWS:
        eye, target, lens = VIEWS[n]
        d = Vector(eye) - Vector(target)
        r = d.length * 13.5 / lens / math.sqrt(3)
        shoot("SM_Dorm_Pier_" + n, ((-r, -r, -r), (r, r, r)), tuple(d), size=(1300, 800), lens=lens, target=target)


ASSETS = dict(MidA=(MidA, 4096), MidB=(MidB, 4096), End=(End, 4096), Ramp=(Ramp, 1024))

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    size = next((int(x[4:]) for x in args if x.startswith("tex=")), None)
    views = next((x[6:].split(",") for x in args if x.startswith("views=")), None)
    pictures = "row" in args or views
    for name in [x for x in args if "=" not in x and x != "row"] or ([] if pictures else list(ASSETS)):
        fn, tex = ASSETS[name]
        fn(size or tex)
    if pictures:
        row(views)
