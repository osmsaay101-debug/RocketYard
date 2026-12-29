"""G-126: the smoking things: cigarette, butt, four open packs, petrol lighter, its flame, and the bar's picture.

Sizes in cm here, all origins as the hands hold them (hand_g55.py HOLDS). Front +X, up +Z.
  SM_Cigarette        origin at the middle of the filter's end, +Z to the tip. UV1 = (moves with the tip, cm above the tobacco / 1 as the ash
                      that sinks in while it is not lit): the shader pulls the tip down. Tip at 4.8 + 6.4 * left.
  SM_Cigarette_Butt   lies on the ground, origin at its lowest point
  SM_CigPack_<brand>  origin at the middle of the bottom; the pack of build_dorm_canteen_g115.py cut open, still in its atlas T_CanteenGoods
  SM_Lighter          origin at the middle of the case; the flame stands at WICK
  SM_Lighter_Flame    origin at its foot

Run: blender -b --factory-startup -P Tools/Blender/build_smoking_g126.py -- [cig] [packs] [lighter] [flame] [icon] [pics=<folder>] [q=0.5]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import build_roadside_g36_common as C  # noqa: E402
from build_roadside_g36_common import Paint, Parts, kit, style  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

TAU = 2 * math.pi
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Smoking")
TEX = os.path.join(OUT, "Textures")
CANTEEN = os.path.join(kit.ROOT, "SourceArt", "Art", "DormIsland", "Canteen")
C.OUT, C.TEX, kit.TEX = OUT, TEX, TEX
kit.OUT = os.path.join(kit.ROOT, "Saved", "SmokingPreview")
os.makedirs(kit.OUT, exist_ok=True)
os.makedirs(TEX, exist_ok=True)

L, R, FILTER, REST, FIXED = 11.2, .57, 3.2, 4.8, 4.4                                                # REST: where the tip is when nothing is left to smoke
WALL = .80                                                                                         # the wall takes this much of V; above it: ash, then the discs
WICK = (0.0, .30, 4.65)
BRANDS = ("Samsun", "Maltepe", "RoketGold", "Mentol")


# ---- meshes with two sets of UVs -------------------------------------------------------------------------------------
class Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.uv1, self.smooth = [], [], [], [], []

    def ring(self, r, z, n, wob=None):
        """One vertex more than corners: the seam of the texture"""
        i = len(self.v)
        for k in range(n):
            a = TAU * k / n
            w = wob(a) if wob else (0.0, 0.0)
            self.v.append((r * (1 + w[0]) * math.cos(a), r * (1 + w[0]) * math.sin(a), z + w[1]))
        return i, n

    def band(self, a, b, va, vb, m0=(0, 0), m1=(0, 0)):
        """Between two rings, a below b: V from va to vb, UV1 = m0 / m1"""
        (i, n), (j, _) = a, b
        for k in range(n):
            q = (k + 1) % n
            self.f.append((i + k, i + q, j + q, j + k))
            self.uv.append(((k / n, va), ((k + 1) / n, va), ((k + 1) / n, vb), (k / n, vb)))
            self.uv1.append((m0, m0, m1, m1))
            self.smooth.append(True)

    def disc(self, a, at, rad, m=(0, 0), up=True, mid=None):
        """Closes a ring; at, rad: the circle in the texture. mid: its middle is a point of its own"""
        i, n = a
        c = lambda k: (at[0] + rad * math.cos(TAU * k / n) * .5, at[1] + rad * math.sin(TAU * k / n))
        if mid is None:
            ks = list(range(n)) if up else list(range(n))[::-1]
            self.f.append(tuple(i + k for k in ks))
            self.uv.append(tuple(c(k) for k in ks))
            self.uv1.append((m,) * n)
            self.smooth.append(False)
            return
        p = len(self.v)
        self.v.append(mid)
        for k in range(n):
            q = (k + 1) % n
            t = (i + k, i + q, p) if up else (i + q, i + k, p)
            self.f.append(t)
            self.uv.append((c(k), c(k + 1), at) if up else (c(k + 1), c(k), at))
            self.uv1.append((m,) * 3)
            self.smooth.append(True)

    def write(self, name, slot, move=None):
        me = bpy.data.meshes.new(name)
        v = np.array(self.v, float)
        if move is not None:
            v = move(v)
        me.from_pydata((v * .01).tolist(), [], self.f)
        for layer, data in (("UVMap", self.uv), ("Burn", self.uv1)):
            u = me.uv_layers.new(name=layer)
            u.data.foreach_set("uv", np.array([c for f in data for p in f for c in p], np.float32))
        me.polygons.foreach_set("use_smooth", self.smooth)
        me.materials.append(C._flat(slot))
        return export(name, me)


def export(name, me):
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    co = np.array([v.co for v in me.vertices]) * 100
    print("[SMOKE] %s: %d tris, cm %s .. %s" % (name, sum(len(p.vertices) - 2 for p in me.polygons), co.min(0).round(2), co.max(0).round(2)))
    ob.hide_render = True
    return ob


V = lambda z: z / L * WALL
DISC = {"filter": (.10, .95), "tobacco": (.35, .95), "ash": (.60, .95)}                            # middles; the circles are .045 high and .09 wide


def cigarette():
    for lod, n in enumerate((26, 12, 6)):
        m = Mesh()
        one = lambda h: (1.0, 1.0 - h)                                                             # the engine turns V over
        still = (0.0, 1.0)
        tip = one(0)
        if lod == 0:
            foot = m.ring(R * .90, 0, n)
            m.disc(foot, DISC["filter"], .045 * .90, still, up=False, mid=(0, 0, .05))
            a = m.ring(R, .06, n)
            m.band(foot, a, V(0), V(.06), still, still)
            b = m.ring(R, FILTER - .02, n)
            m.band(a, b, V(.06), V(FILTER - .02), still, still)
            c = m.ring(R * .982, FILTER + .02, n)                                                  # the paper round the filter ends here
            m.band(b, c, V(FILTER - .02), V(FILTER + .02), still, still)
            d = m.ring(R * .982, FIXED, n)
            m.band(c, d, V(FILTER + .02), V(FIXED), still, still)
        else:
            foot = m.ring(R, 0, n)
            m.disc(foot, DISC["filter"], .045, still, up=False)
            d = m.ring(R, FIXED, n)
            m.band(foot, d, 0, V(FIXED), still, still)
        rim = R * (.982 if lod == 0 else 1)
        e = m.ring(rim, L - .35, n)
        m.band(d, e, V(FIXED), V(L - .35), still, tip)
        g = m.ring(rim, L, n)
        m.band(e, g, V(L - .35), V(L), tip, tip)
        if lod == 0:
            h = m.ring(R * .90, L, n)
            m.band(g, h, V(L) - .001, V(L), tip, tip)
            i = m.ring(R * .88, L - .10, n)
            m.band(h, i, V(L), V(L) - .008, tip, tip)
            m.disc(i, DISC["tobacco"], .045 * .9, tip, mid=(0, 0, L - .07))
        else:
            m.disc(g, DISC["tobacco"], .045, tip)
        if lod < 2:
            # the ash: a crooked grey cone; it stands from 0.10 below the paper's end and lies flat down there while the cigarette is not lit
            k = n if lod == 0 else 8
            lump = lambda s: lambda t: (.07 * math.sin(3 * t + s * 2.1) + .05 * math.sin(5 * t + s * 4.3), .035 * math.sin(2 * t + s) * s)
            rows = [(.93, -.10), (.93, .10), (.88, .34), (.74, .58), (.42, .74)] if lod == 0 else [(.93, -.10), (.85, .34), (.42, .72)]
            last = None
            for q, (rr, hh) in enumerate(rows):
                r_ = m.ring(R * rr, L + hh, k, lump(q * .8) if q else None)
                if last:
                    m.band(last[0], r_, .805 + .09 * last[1] / 4, .805 + .09 * q / 4, one(rows[q - 1][1] + .12), one(hh + .12))
                last = (r_, q)
            m.disc(last[0], DISC["ash"], .045 * .5, one(rows[-1][1] + .12), mid=(.02, -.03, L + rows[-1][1] + .05) if lod == 0 else None)
        m.write("SM_Cigarette" + ("" if lod == 0 else "_LOD%d" % lod), "M_Cigarette")


def butt():
    """Trodden on: bent in the middle of the filter, flattened, a rest of paper and ash; the lowest point is the origin"""
    n, m = 14, Mesh()
    one = (1.0, 1.0)
    # (z along it, radius, V of the texture): the paper part shows the last 0.9 cm of the full one, so that the shader's burnt edge fits
    rows = [(0, .90, 0), (.06, 1, .06), (.9, 1, .9), (1.7, 1, 1.7), (2.4, 1, 2.4), (FILTER, 1, FILTER), (FILTER + .001, .985, L - .95), (3.65, .98, L - .50), (4.0, .93, L - .15), (4.15, .84, L)]
    rings = []
    for q, (z, r, v) in enumerate(rows):
        jag = (lambda a: (.10 * math.sin(3 * a + 1) + .06 * math.sin(7 * a), .10 * math.sin(4 * a) + .06 * math.sin(9 * a + 2))) if q == len(rows) - 1 else (lambda a, s=q: (.03 * math.sin(2 * a + s * 1.3), 0))
        rings.append(m.ring(R * r, z, n, jag))
        if q:
            m.band(rings[q - 1], rings[q], V(rows[q - 1][2]), V(v), one, one)
    m.disc(rings[0], DISC["filter"], .045 * .9, one, up=False)
    a = m.ring(R * .70, 4.05, n, lambda t: (.12 * math.sin(3 * t), .05 * math.sin(5 * t)))
    m.band(rings[-1], a, .805, .84, one, (1.0, .70))                                             # as the ash of the cigarette: grey from a little above the edge
    m.disc(a, DISC["ash"], .045 * .7, (1.0, .55), mid=(.05, .02, 4.32))

    def lie(v):
        z, x, y = v[:, 2].copy(), v[:, 0].copy(), v[:, 1].copy()
        flat = np.interp(z, (0, 1.2, 2.0, 2.8, 4.2), (.86, .80, .66, .80, .72))                    # squeezed by the fingers
        y, x = y * flat, x * (1 + (1 - flat) * .7)
        bend = np.interp(z, (0, 1.4, 2.5, 4.3), (0, .06, .42, .52))                                # the angle there; the place is its integral
        s = np.linspace(0, 4.6, 200)
        an = np.interp(s, (0, 1.4, 2.5, 4.3), (0, .06, .42, .52))
        cz, cx = np.r_[0, np.cumsum(np.cos(an))[:-1] * (s[1])], np.r_[0, np.cumsum(np.sin(an))[:-1] * (s[1])]
        pz, px = np.interp(z, s, cz), np.interp(z, s, cx)
        out = np.stack([pz - x * np.sin(bend), px + x * np.cos(bend), y], 1)                       # along X on the ground, bent sideways
        out[:, :2] -= (out[:, :2].min(0) + out[:, :2].max(0)) / 2
        out[:, 2] -= out[:, 2].min()
        return out
    m.write("SM_Cigarette_Butt", "M_Cigarette_Butt", lie)


# ---- the painted textures --------------------------------------------------------------------------------------------
def noise(h, w, fy, fx, seed, octaves=4, gain=.5):
    """Smooth noise 0..1 that closes round U; fy, fx: cells"""
    rng, out, amp, tot = np.random.default_rng(seed), np.zeros((h, w)), 1.0, 0.0
    for o in range(octaves):
        cy, cx = max(1, int(fy * 2 ** o)), max(1, int(fx * 2 ** o))
        if cy > h // 2 or cx > w // 2:
            break
        g = rng.random((cy + 1, cx))
        g = np.c_[g, g[:, :1]]
        y, x = np.linspace(0, cy, h, endpoint=False), np.linspace(0, cx, w, endpoint=False)
        iy, ix = y.astype(int), x.astype(int)
        ty, tx = (y - iy)[:, None], (x - ix)[None]
        ty, tx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
        a = g[iy][:, ix] * (1 - tx) + g[iy][:, ix + 1] * tx
        b = g[iy + 1][:, ix] * (1 - tx) + g[iy + 1][:, ix + 1] * tx
        out += amp * (a * (1 - ty) + b * ty)
        tot += amp
        amp *= gain
    out /= tot
    return (out - out.min()) / (out.max() - out.min())


def hexc(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def save(name, a):
    """a: rows from the bottom up, 0..1, as the file's own numbers"""
    h, w = a.shape[:2]
    if a.shape[2] == 3:
        a = np.dstack([a, np.ones((h, w))])
    im = bpy.data.images.new(name, w, h, alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.clip(a, 0, 1).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = os.path.join(TEX, name + ".png"), "PNG"
    im.save()
    print("[SMOKE] texture", name, w, h)


def normal(height, px, py, wrap=True):
    """height in cm, px, py: pixels in a cm; the green channel as DirectX wants it (the file's rows run from the bottom up here)"""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * px / 2
    dy = np.gradient(height, axis=0) * py
    n = np.dstack([-dx, dy, np.ones_like(dx)])                                                     # +V is up here, DirectX's green looks down
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * .5 + .5


def cigarette_textures():
    w, h = 512, 1024
    z = ((np.arange(h) + .5) / h / WALL * L)[:, None] * np.ones((1, w))                            # cm from the filter's end
    u = ((np.arange(w) + .5) / w)[None] * np.ones((h, 1))
    col, hgt = np.zeros((h, w, 3)), np.zeros((h, w))
    rough, metal, ao = np.full((h, w), .8), np.zeros((h, w)), np.ones((h, w))
    mix = lambda m, c: col.__setitem__(slice(None), col * (1 - m[..., None]) + np.asarray(c) * m[..., None])
    band = lambda v, a, b, s=.015: np.clip((v - a) / s + .5, 0, 1) * np.clip((b - v) / s + .5, 0, 1)
    big, mid, fine = noise(h, w, 14, 4, 1), noise(h, w, 60, 16, 2), noise(h, w, 300, 120, 3, 2)
    # paper: warm white, the fine bands of the paper, soft wrinkles along it, the glued seam
    col[:] = hexc("#EFEAE0")
    mix(.55 * big, hexc("#E2DACB"))
    lines = .5 + .5 * np.sin(z * TAU / .115)
    mix(.10 * lines, hexc("#CFC6B6"))
    mix(.10 * fine, hexc("#C8BEAC"))
    wrinkle = noise(h, w, 7, 22, 4)
    hgt += .0016 * lines + .010 * wrinkle + .002 * fine
    seam = u - .30 - .004 * np.sin(z * 2.1)
    mix(.30 * np.exp(-(seam / .004) ** 2), hexc("#A79B86"))
    mix(.14 * np.clip(1 - np.abs(seam - .035) / .035, 0, 1), hexc("#D9D0BF"))
    hgt += .012 * (1 / (1 + np.exp(-seam / .0022))) * np.exp(-np.maximum(seam, 0) / .10)
    # two thin rings in blue-grey before the filter, as printed
    rings = band(z, 3.42, 3.50) + band(z, 3.56, 3.59)
    mix(.75 * rings * (.8 + .2 * mid), hexc("#6E7C86"))
    # filter: cork paper with its speckles, gold ring, a row of tiny holes, its end a little wet and dark
    f = np.clip((FILTER - z) / .012 + .5, 0, 1)
    cork = hexc("#C98B4A") * (1 - .35 * big[..., None]) + hexc("#A8692F") * .35 * big[..., None]
    mix(f, cork)
    cells = noise(h, w, 150, 38, 8, 2)
    mix(f * .55 * np.clip((cells - .66) / .10, 0, 1), hexc("#E3B877"))
    mix(f * .55 * np.clip((.33 - cells) / .09, 0, 1), hexc("#8A5426"))
    gold = f * band(z, 2.86, 3.00, .012)
    mix(gold, hexc("#D9B25A"))
    mix(f * band(z, 2.78, 2.81, .012) * .9, hexc("#8A5523"))
    metal[:] = gold * .75
    rough[:] = .82 - .12 * f - .40 * gold + .08 * fine
    hole = np.minimum.reduce([((((u * 26 + s) % 1) - .5) / 26 * TAU * R) ** 2 + (z - y0) ** 2 for s, y0 in ((0, 1.72), (.5, 1.84))]) ** .5
    holes = f * np.clip((.026 - hole) / .012 + .5, 0, 1)
    mix(holes, hexc("#3B2210"))
    hgt += .012 * f * np.clip((FILTER - z) / .03, 0, 1) - .02 * holes + .006 * f * cells
    wet = f * np.clip((.55 - z + .25 * (mid - .5)) / .5, 0, 1)
    mix(.30 * wet, hexc("#7E4F24"))
    rough -= .18 * wet
    ao -= .25 * band(z, FILTER, FILTER + .10, .05)
    # ash: flakes in layers, light on top of dark
    v = (np.arange(h) + .5)[:, None] / h * np.ones((1, w))
    a = (v > WALL + .001) & (v < .9)
    flake = noise(h, w, 90, 14, 12, 4, .6)
    crack = np.abs(noise(h, w, 60, 12, 13, 3) - .5)
    ash = hexc("#8F8B86") * (1 - flake[..., None]) + hexc("#D3D0CA") * flake[..., None]
    ash = ash * (1 - .75 * np.clip((.07 - crack) / .05, 0, 1)[..., None])
    col[a] = ash[a]
    hgt[a] = (.05 * flake - .05 * np.clip((.07 - crack) / .05, 0, 1))[a]
    rough[a], metal[a], ao[a] = .97, 0, (1 - .5 * np.clip((.07 - crack) / .05, 0, 1))[a]
    # the three discs; one height in V is as long as two in U
    pix = lambda c: np.hypot((u - c[0]) * 2 / .09 * .5 * 2, (v - c[1]) / .045 * 1.0)
    for name, c in DISC.items():
        d = pix((c[0], c[1]))
        on = (v >= .9) & (np.abs(u - c[0]) < .12)
        if name == "filter":
            fib = noise(h, w, 260, 130, 21, 2)
            t = hexc("#EDE6D6") * (1 - .30 * fib[..., None]) + hexc("#B8A98B") * .30 * fib[..., None]
            t = t * (1 - .35 * np.clip(1 - d, 0, 1)[..., None] ** 2 * np.array((.25, .55, 1.0)))   # yellowish in the middle
            t = np.where((d > .93)[..., None], hexc("#C98B4A"), t)
            k, rr = .02 * fib, .92
        elif name == "tobacco":
            sh = noise(h, w, 220, 60, 22, 3, .6)
            sv = noise(h, w, 110, 120, 23, 3, .6)
            t = hexc("#4A2B14") * (1 - sh[..., None]) + hexc("#B47B3A") * sh[..., None]
            t *= (.55 + .6 * sv)[..., None]
            k, rr = .06 * sh, .9
        else:
            t = hexc("#A8A49E") * (1 - .5 * flake[..., None]) + hexc("#5B5753") * .5 * flake[..., None]
            k, rr = .05 * flake, .97
        col[on], hgt[on], rough[on], metal[on] = t[on], k[on], rr, 0
        ao[on] = 1
    save("T_Cigarette_BC", col)
    save("T_Cigarette_N", normal(hgt, w / (TAU * R), h * WALL / L))
    save("T_Cigarette_ORM", np.dstack([np.clip(ao, 0, 1), np.clip(rough, .05, 1), metal]))
    # R: the ragged edge of the fire, G: glowing cells, B: slow large noise (all close round both ways)
    q = 256
    tile = lambda f, seed, o, g=.55: closed(q, f, seed, o, g)
    save("T_SmokeEdge", np.dstack([tile(8, 31, 4), np.clip(1 - np.abs(tile(14, 32, 3) - .5) * 3.2, 0, 1), tile(3, 33, 3)]))


def closed(q, f, seed, octaves, gain):
    """Noise that closes on all four sides"""
    rng, out, amp, tot = np.random.default_rng(seed), np.zeros((q, q)), 1.0, 0.0
    for o in range(octaves):
        c = f * 2 ** o
        g = rng.random((c, c))
        x = np.arange(q) * c / q
        i = x.astype(int)
        t = x - i
        t = t * t * (3 - 2 * t)
        j = (i + 1) % c
        i %= c
        ty, tx = t[:, None], t[None]
        out += amp * ((g[i][:, i] * (1 - tx) + g[i][:, j] * tx) * (1 - ty) + (g[j][:, i] * (1 - tx) + g[j][:, j] * tx) * ty)
        tot += amp
        amp *= gain
    out /= tot
    return (out - out.min()) / (out.max() - out.min())


# ---- the open packs --------------------------------------------------------------------------------------------------
def bring(path):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in old]
    ob = next(o for o in new if o.type == "MESH")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world)
    for o in new:
        bpy.data.objects.remove(o)
    return bm


def uv_box(bm, want, shrink=.25):
    """The part of the atlas that these faces take, without its borders: (u0, v0, u1, v1)"""
    uv = bm.loops.layers.uv.active
    f = max((f for f in bm.faces if want(f)), key=lambda f: f.calc_area())
    p = np.array([l[uv].uv for l in f.loops])
    lo, hi = p.min(0), p.max(0)
    mid, half = (lo + hi) / 2, (hi - lo) / 2 * (1 - shrink)
    return (*(mid - half), *(mid + half))


def packs():
    S, PW, PD, PH, LID = .95, .084, .032, .120, .0785
    cig = bring(os.path.join(CANTEEN, "SM_Canteen_Cigarette.fbx"))
    tan = uv_box(cig, lambda f: f.calc_center_median().z < .029 and abs(f.normal.z) < .3)
    white = uv_box(cig, lambda f: .035 < f.calc_center_median().z < .100 and abs(f.normal.z) < .3)
    cig.free()
    kola = bring(os.path.join(CANTEEN, "SM_Canteen_Kola.fbx"))
    top = max(f.calc_center_median().z for f in kola.faces)
    foil = uv_box(kola, lambda f: f.calc_center_median().z > top - .008 and abs(f.normal.z) > .8, .5)
    kola.free()
    print("[SMOKE] atlas: filter", np.round(tan, 4), "white", np.round(white, 4), "foil", np.round(foil, 4))
    for brand in BRANDS:
        src = bring(os.path.join(CANTEEN, "SM_Canteen_%s.fbx" % brand))
        suv = src.loops.layers.uv.active
        out = bmesh.new()
        uv = out.loops.layers.uv.new("UVMap")
        hinge = Matrix.Translation((-PD / 2, 0, LID)) @ Matrix.Rotation(math.radians(-118), 4, "Y") @ Matrix.Translation((PD / 2, 0, -LID - .0004))

        def face(pts, uvs, mx=None, smooth=False):
            f = out.faces.new([out.verts.new((mx or Matrix()) @ Vector(p)) for p in pts])
            f.smooth = smooth
            for l, q in zip(f.loops, uvs):
                l[uv].uv = q
            return f

        def flat(pts, box, mx=None):
            """A face in one plain colour of the atlas"""
            u0, v0, u1, v1 = box
            face(pts, [((u0, v0), (u1, v0), (u1, v1), (u0, v1))[k % 4] for k in range(len(pts))], mx)

        for f in src.faces:
            c, body = f.calc_center_median(), max(v.co.z for v in f.verts) < LID + .0004
            if body and f.normal.z > .99 or not body and f.normal.z < -.99:
                continue                                                                           # open here
            face([v.co for v in f.verts], [l[suv].uv for l in f.loops], None if body else hinge)
        src.free()
        # the lid from inside: a white box in a box, with the rim between
        x, y, t = PD / 2 - .0002, PW / 2 - .0002, .0014
        zo, zi = LID + .0020, PH - t
        O, I = [(x, -y), (x, y), (-x, y), (-x, -y)], [(x - t, -y + t), (x - t, y - t), (-x + t, y - t), (-x + t, -y + t)]
        for k in range(4):
            a, b = I[k], I[(k + 1) % 4]
            flat([(*b, zo), (*a, zo), (*a, zi), (*b, zi)], white, hinge)
            oa, ob = O[k], O[(k + 1) % 4]
            flat([(*ob, zo), (*b, zo), (*a, zo), (*oa, zo)], white, hinge)
        flat([(*p, zi) for p in I][::-1], white, hinge)
        # the inner frame: higher than the pack, cut out in front
        x, y, t, hi, lo = PD / 2 - .0008, PW / 2 - .0008, .0010, .1010, .0865
        wall = lambda p, q, z0, z1: flat([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], white)
        z0 = LID - .002
        for sgn in (1, -1):
            r = 0 if sgn > 0 else t
            X, Y = x - r, y - r
            P = [(X, -Y), (X, Y), (-X, Y), (-X, -Y)]
            order = lambda p, q: (p, q) if sgn > 0 else (q, p)
            wall(*order(P[1], P[2]), z0, hi)
            wall(*order(P[2], P[3]), z0, hi)
            wall(*order(P[3], P[0]), z0, hi)
            c = .020                                                                               # the cut goes down in a bow
            cut = [(-Y, hi), (-c - .012, hi), (-c - .006, hi - .004), (-c, lo + .003), (-c + .005, lo), (c - .005, lo), (c, lo + .003), (c + .006, hi - .004), (c + .012, hi), (Y, hi)]
            for (y0, h0), (y1, h1) in zip(cut, cut[1:]):
                p = [(X, y0, z0), (X, y1, z0), (X, y1, h1), (X, y0, h0)]
                flat(p if sgn > 0 else p[::-1], white)
        rim = [(-y, hi), *cut[1:-1], (y, hi)]
        for (y0, h0), (y1, h1) in zip(rim, rim[1:]):                                               # the edge of the paper, along the cut too
            flat([(x, y0, h0), (x, y1, h1), (x - t, y1, h1), (x - t, y0, h0)], white)
        flat([(-x, -y, hi), (-x + t, -y, hi), (-x + t, y, hi), (-x, y, hi)], white)
        for s in (1, -1):
            q = [(-x, s * y, hi), (-x, s * (y - t), hi), (x, s * (y - t), hi), (x, s * y, hi)]
            flat(q if s > 0 else q[::-1], white)
        X, Y = x - t, y - t
        flat([(X, -Y, z0 + .004), (X, Y, z0 + .004), (-X, Y, z0 + .004), (-X, -Y, z0 + .004)], foil)
        # the filters: three rows; one is missing in front
        r, n = .00525, 10
        for row, xr in enumerate((.0086, 0.0, -.0086)):
            for k in range(7 if row != 1 else 6):
                yk = (k - (3 if row != 1 else 2.5)) * .01135
                if row == 0 and k == 3:
                    continue
                rise = .1168 + .0011 * math.sin(k * 2.7 + row * 1.9)
                foot = .082 if row == 0 or k in (2, 3) else .100                               # the gap in front shows those behind it down to the foot
                ring = lambda rr, zz: [(xr + rr * math.cos(TAU * j / n), yk + rr * math.sin(TAU * j / n), zz) for j in range(n)]
                A, B, Cc = ring(r, foot), ring(r, rise - .0005), ring(r * .90, rise)
                for j in range(n):
                    q = (j + 1) % n
                    u = lambda j_, z_: (tan[0] + (tan[2] - tan[0]) * j_ / n, tan[1] + (tan[3] - tan[1]) * z_)
                    face([A[j], A[q], B[q], B[j]], [u(j, 0), u(j + 1, 0), u(j + 1, .9), u(j, .9)], smooth=True)
                    face([B[j], B[q], Cc[q], Cc[j]], [u(j, .9), u(j + 1, .9), u(j + 1, 1), u(j, 1)], smooth=True)
                mu, mv = (white[0] + white[2]) / 2, (white[1] + white[3]) / 2
                face(Cc, [(mu + (white[2] - white[0]) * .4 * math.cos(TAU * j / n), mv + (white[3] - white[1]) * .4 * math.sin(TAU * j / n)) for j in range(n)])
        bmesh.ops.remove_doubles(out, verts=out.verts, dist=1e-6)
        bmesh.ops.scale(out, vec=(S,) * 3, verts=out.verts)
        me = bpy.data.meshes.new("SM_CigPack_" + brand)
        out.to_mesh(me)
        out.free()
        me.materials.append(goods())
        export("SM_CigPack_" + brand, me)


def pbr(name, folder, tex):
    """A preview material from a baked set"""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = {}
    for k in ("BC", "N", "ORM"):
        t[k] = nt.nodes.new("ShaderNodeTexImage")
        t[k].image = bpy.data.images.load(os.path.join(folder, "T_%s_%s.png" % (tex, k)), check_existing=True)
        t[k].image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
    s, g, cb, inv, nm = (nt.nodes.new("ShaderNode" + x) for x in ("SeparateColor", "SeparateColor", "CombineColor", "Math", "NormalMap"))
    inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
    for a, b in ((t["BC"].outputs[0], bs.inputs["Base Color"]), (t["ORM"].outputs[0], s.inputs[0]), (s.outputs[1], bs.inputs["Roughness"]), (s.outputs[2], bs.inputs["Metallic"]),
                 (t["N"].outputs[0], g.inputs[0]), (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]), (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]),
                 (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
        nt.links.new(a, b)
    return m


def goods():
    return pbr("M_CanteenGoods", os.path.join(CANTEEN, "Textures"), "CanteenGoods")


# ---- the lighter: ten times as big while it is made and baked, the wear of the kit is made for such sizes ----------------
K = .1
_c = dict(dust=0.0, streaks=0.0)
style("z_brass", kind="bare", a="#B98C3E", b="#94692A", under="#DDB868", wear=.42, rough=.30, metal=.92, rust=0.0, bump=.05, grime=.85, edge=.010, **_c)
style("z_inner", kind="bare", a="#7E7A70", b="#5E5A52", under="#A9A599", wear=.5, rough=.45, metal=.85, rust=0.0, bump=.05, grime=.9, edge=.006, **_c)
style("z_steel", kind="bare", a="#A3A8AB", b="#7E8488", under="#E2E6E8", wear=.8, rough=.30, metal=.92, rust=0.0, bump=.05, grime=.9, edge=.006, **_c)
style("z_wheel", kind="bare", a="#5D5F61", b="#3C3E40", under="#C2C6C8", wear=.9, rough=.42, metal=.9, rust=0.0, bump=.06, grime=.7, edge=.008, **_c)
style("z_wick", kind="plain", a="#D8CDB4", b="#A89A7C", under="#EFE7D4", wear=.2, rough=.95, bump=.3, grime=.4, **_c)
CASE = (1.73, 5.05, 4.90)
LID_H = 2.60


def shell(s, size, t, mat, inner, open_top, bevel=.32, segs=3, z0=0.0, tone=.05):
    """An open box: outside, inside and the rim between; stands on z0"""
    x, y, z = size
    d = 1 if open_top else -1
    made = []
    for k, (sx, sy, sz, b) in enumerate(((x, y, z, bevel), (x - 2 * t, y - 2 * t, z - t, bevel - t * .7))):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=(sx * K, sy * K, sz * K), verts=bm.verts)
        mid = z0 + z / 2 if k == 0 else (z0 + z - sz / 2 if open_top else z0 + sz / 2)
        bmesh.ops.translate(bm, vec=(0, 0, mid * K), verts=bm.verts)
        rim = (z0 + z if open_top else z0) * K
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z * d > .9], context="FACES")
        ed = [e for e in bm.edges if not all(abs(v.co.z - rim) < 1e-5 for v in e.verts)]
        bmesh.ops.bevel(bm, geom=ed, offset=b * K, segments=segs, profile=.5, affect="EDGES", clamp_overlap=True)
        made.append((bm, rim))
    for (bm, _), mat_ in zip(made, (mat, inner)):
        s.bm.faces.ensure_lookup_table()
        first = len(s.bm.faces)
        s.add(bm.copy(), mat_, smooth=True, tone=tone)
        if bm is made[1][0]:                                                                       # the kit turns every part outwards, the inside has to look in
            s.bm.faces.ensure_lookup_table()
            bmesh.ops.reverse_faces(s.bm, faces=s.bm.faces[first:])
    loop = lambda bm, rim: sorted((v.co.copy() for v in bm.verts if abs(v.co.z - rim) < 1e-5), key=lambda p: math.atan2(p.y / y, p.x / x))
    a, b = loop(*made[0]), loop(*made[1])
    r = bmesh.new()
    va, vb = [r.verts.new(p) for p in a], [r.verts.new(p) for p in b]
    n = len(va)
    assert n == len(vb), (n, len(vb))
    for i in range(n):
        q = (va[i], va[(i + 1) % n], vb[(i + 1) % n], vb[i])
        r.faces.new(q if open_top else q[::-1])
    s.add(r, mat, tone=tone)


def lighter(q=1.0):
    s = Parts("Lighter", seed=126)
    x, y, z = CASE
    s.begin("case")
    s.density = 1.0
    shell(s, CASE, .10, "z_brass", "z_inner", True, z0=-z / 2)
    # the works that sit in it
    top = z / 2
    c = lambda *p: tuple(v * K for v in p)
    s.box(c(x - .22, y - .22, .9), c(0, 0, top - .33), "z_inner", bevel=.02 * 1, segs=2)
    # chimney with its holes: round in plan, open at the top
    bm = bmesh.new()
    n, hx, hy, zc = 28, .56, .98, .45
    ring = lambda k, zz: [bm.verts.new(c(hx * k * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), zc + (hy - (1 - k) * .5) * math.copysign(abs(math.sin(a)) ** .62, math.sin(a)), zz))
                          for a in (TAU * (i + .5) / n for i in range(n))]
    rows = [ring(1.0, top + .10), ring(1.0, top + 1.86), ring(.97, top + 1.92), ring(.86, top + 1.90), ring(.84, top + .3)]
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    s.add(bm, "z_steel", smooth=True, tone=.1)
    # wick
    s.tube([c(WICK[0], WICK[1], top + .2), c(WICK[0] + .02, WICK[1], top + 1.2), c(WICK[0], WICK[1], WICK[2] - .16), c(WICK[0], WICK[1] + .02, WICK[2] + .02)], .15 * K, "z_wick", segs=8)
    # wheel between two cheeks, and the lever behind it
    wy, wz, wr = -1.25, top + 1.02, .74
    t = bmesh.new()
    N, W = 28, .30
    prof = [(-W, .70), (-W * .82, 1.0), (W * .82, 1.0), (W, .70)]
    rr = [[t.verts.new(c(px, wy + wr * k * (1 if i % 2 else .915) * math.cos(TAU * i / N), wz + wr * k * (1 if i % 2 else .915) * math.sin(TAU * i / N))) for i in range(N)] for px, k in prof]
    for a, b in zip(rr, rr[1:]):
        for i in range(N):
            t.faces.new((a[(i + 1) % N], a[i], b[i], b[(i + 1) % N])[::-1])
    t.faces.new(rr[0][::-1])
    t.faces.new(rr[-1])
    bmesh.ops.recalc_face_normals(t, faces=t.faces[:])
    s.add(t, "z_wheel", tone=0)
    for d in (1, -1):
        s.box(c(.10, .92, 1.06), c(d * .41, wy + .05, top + .56), "z_steel", bevel=.012, segs=1)
        s.rivet(c(d * .455, wy, wz), (d, 0, 0), r=.19 * K, mat="z_brass", segs=10, high=.45)
    s.box(c(.42, .30, 1.30), c(0, 1.72, top + .62), "z_steel", rot=(-.10, 0, 0), bevel=.012, segs=1)
    # hinge
    for hx_, ln in ((-.50, .44), (0, .50), (.50, .44)):
        s.cyl(.155 * K, ln * K, c(hx_, y / 2 + .035, top - .02), "z_brass", rot=(0, math.pi / 2, 0), segs=10)
    s.begin("lid")
    shell(s, (x, y, LID_H), .10, "z_brass", "z_inner", False)
    # engraved: a double line round both broad sides, brushed scratches, the holes of the chimney, soot at the wick
    for mat in ("z_brass", "z_steel", "z_wick", "z_inner"):
        kit._material(mat)
    case_o, lid_o = s.tags["case"][2], s.tags["lid"][2]
    p = Paint("z_brass", case_o)
    for turn, seed_, lo_ in ((.35, 3.1, .715), (-.75, 7.7, .725), (1.35, 12.3, .735)):             # years in a pocket: fine bright scratches, each family its own way
        v_ = p.n("ShaderNodeVectorRotate", {"Vector": p.world, "Angle": turn}, rotation_type="X_AXIS")
        v_ = p.n("ShaderNodeVectorMath", {0: v_, 1: (3.0, 5.0, 330.0)}, operation="MULTIPLY")
        v_ = p.n("ShaderNodeVectorMath", {0: v_, 1: (seed_, seed_, seed_)}, operation="ADD")
        lines = p.n("ShaderNodeTexNoise", {"Vector": v_, "Scale": 1.0, "Detail": 1.0, "Roughness": .4})
        cut = p.ramp(lines, lo_, lo_ + .03)
        p.put(p.mul(cut, .55), kit.lin("#E9CD8A"), .24)
        p.relief(cut, .0004)
    far = p.m("LESS_THAN", p.absv(p.x), .5)
    frame = lambda p_, z_lo, z_hi, on, k, wd: p_.m("MAXIMUM", p_.mul(p_.m("LESS_THAN", p_.absv(p_.m("SUBTRACT", p_.absv(p_.y), k * K)), wd * K), p_.m("GREATER_THAN", p_.z, z_lo * K), p_.m("LESS_THAN", p_.z, z_hi * K), on),
                                                   p_.mul(p_.m("LESS_THAN", p_.absv(p_.y), k * K), on, p_.m("MAXIMUM", p_.m("LESS_THAN", p_.absv(p_.m("SUBTRACT", p_.z, z_lo * K)), wd * K), p_.m("LESS_THAN", p_.absv(p_.m("SUBTRACT", p_.z, z_hi * K)), wd * K))))
    broad = p.m("GREATER_THAN", p.absv(p.x), .84 * K)
    for k, wd in ((2.04, .035), (1.88, .016)):
        g = frame(p, -z / 2 + (y / 2 - k), z / 2 - .30 - (2.04 - k), p.mul(broad, far), k, wd)
        p.put(g, kit.lin("#4A3214"), .6)
        p.relief(g, .0045)
    lid_y = p.n("ShaderNodeSeparateXYZ", {0: p.n("ShaderNodeVectorMath", {0: p.world, 1: tuple(lid_o)}, operation="SUBTRACT")}).node
    p.x, p.y, p.z = lid_y.outputs
    near = p.m("LESS_THAN", p.absv(p.x), .5)
    broad = p.m("GREATER_THAN", p.absv(p.x), .84 * K)
    for k, wd in ((2.04, .035), (1.88, .016)):
        g = frame(p, .30 + (2.04 - k), LID_H - (y / 2 - k), p.mul(broad, near), k, wd)
        p.put(g, kit.lin("#4A3214"), .6)
        p.relief(g, .0045)
    p = Paint("z_steel", case_o)
    hole = None
    for hz in (.62, 1.12, 1.60):
        for hy_ in (-.52, -.17, .18, .53):
            if hz == 1.12:
                hy_ += .17
            if hy_ > .60:
                continue
            d2 = p.m("ADD", p.m("POWER", p.absv(p.m("SUBTRACT", p.y, (zc + hy_) * K)), 2.0), p.m("POWER", p.absv(p.m("SUBTRACT", p.z, (top + hz) * K)), 2.0))
            h_ = p.m("LESS_THAN", d2, (.105 * K) ** 2)
            hole = h_ if hole is None else p.m("MAXIMUM", hole, h_)
    hole = p.mul(hole, p.m("GREATER_THAN", p.absv(p.x), .30 * K), p.m("LESS_THAN", p.absv(p.x), .6 * K), p.m("GREATER_THAN", p.y, -.6 * K), p.m("LESS_THAN", p.y, 1.45 * K))
    p.put(hole, kit.lin("#0B0908"), .95)
    p.metal(hole, 0.0)
    p.relief(hole, .010)
    p.put(p.mul(p.ramp(p.z, (top + 1.35) * K, (top + 2.0) * K), p.ramp(p.absv(p.x), .62 * K, .50 * K), p.m("GREATER_THAN", p.y, -.62 * K), p.ramp(p.noise(26.0, 6.0), .35, .62)), kit.lin("#1B1613"), .85)
    p = Paint("z_wick", case_o)
    p.put(p.ramp(p.z, (WICK[2] - .34) * K, (WICK[2] - .08) * K), kit.lin("#17120E"), .98)
    s.bake(int(1024 * q))
    back = Matrix.Translation(c(0, y / 2 + .02, top)) @ Matrix.Rotation(math.radians(-128), 4, "X") @ Matrix.Translation(c(0, -y / 2 - .02, .02))
    s.export("SM_Lighter", [("case", None), ("lid", back)], scale=(.1, .1, .1), show=False)


def flame():
    """A soft drop; V = height, the shader sways it. UV1 as the others, so that one kind of import fits all"""
    for lod, (n, rows) in enumerate(((14, (0, .06, .16, .30, .46, .62, .78, .91)), (7, (0, .16, .46, .80)))):
        H = 2.5
        prof = lambda t: .46 * (math.sin(math.pi * min(1, t ** .62)) ** .85) * (1 - .25 * t) + (.09 * (1 - t / .06) if t < .06 else 0)
        m = Mesh()
        last = None
        for t in rows:
            r = m.ring(max(prof(t), .07), t * H, n)
            if last:
                m.band(last[0], r, last[1], t)
            else:
                m.disc(r, (.5, 0), .001, up=False)
            last = (r, t)
        m.disc(last[0], (.5, 1), .001, mid=(0, 0, H))
        for q in range(len(m.uv)):                                                                 # the discs take the V of their height
            if len(m.f[q]) != 4:
                m.uv[q] = tuple((.5, m.v[i][2] / H) for i in m.f[q])
        m.write("SM_Lighter_Flame" + ("" if lod == 0 else "_LOD1"), "M_Lighter_Flame")


def show(names, places):
    """The finished FBX files with their textures, alone in the picture; p_goods, since the files bring an M_CanteenGoods with an old path"""
    for o in list(bpy.data.objects):
        if o.type == "MESH":
            o.hide_render = True
    obs = []
    for i, n in enumerate(names):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, n + ".fbx"))
        ob = next(o for o in bpy.data.objects if o not in old and o.type == "MESH")
        ob.data.materials.clear()
        ob.data.materials.append(pbr("p_goods", os.path.join(CANTEEN, "Textures"), "CanteenGoods") if "Pack" in n else pbr("p_lighter", TEX, "Lighter") if n == "SM_Lighter" else pbr("p_cig", TEX, "Cigarette"))
        for p in ob.data.polygons:
            p.material_index = 0
        ob.matrix_world = places[i] @ ob.matrix_world
        obs.append(ob)
    bpy.context.view_layer.update()
    return obs


def pics(folder):
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 48, True
    sc.view_settings.view_transform = "Standard"
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.35, .37, .40, 1), .9
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera, cam.data.type, cam.data.clip_start = cam, "ORTHO", .001
    for e, p, size in (((.35, -.35, .5), 5, .3), ((.4, .5, .2), 2.2, .3), ((-.5, .1, .4), 3, .3)):
        li = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        li.data.energy, li.data.size = p, size
        sc.collection.objects.link(li)
        li.matrix_world = Matrix.Translation(e) @ Vector(e).to_track_quat("Z", "Y").to_matrix().to_4x4()
    T_ = Matrix.Translation
    Rx = lambda a, k="X": Matrix.Rotation(math.radians(a), 4, k)
    sets = {
        "cig": (["SM_Cigarette", "SM_Cigarette_Butt"], [T_((0, -.02, -.055)), T_((0, .03, -.02)) @ Rx(90, "Z")], (1, -.35, .35), .135),
        "packs": (["SM_CigPack_" + b for b in BRANDS], [T_((0, (i - 1.5) * .10, -.07)) for i in range(4)], (1, -.35, .55), .44),
        "pack": (["SM_CigPack_Samsun"], [T_((0, 0, -.075))], (1, -.55, .8), .19),
        "lighter": (["SM_Lighter", "SM_Lighter"], [T_((0, -.055, -.02)) @ Rx(25, "Z"), T_((0, .055, -.02)) @ Rx(160, "Z")], (1, -.1, .5), .22),
    }
    for name, (names, places, d, tall) in sets.items():
        if len(WORDS) and name.rstrip("s") not in [w_.rstrip("s") for w_ in WORDS]:
            continue
        obs = show(names, places)
        d = Vector(d).normalized()
        cam.location, cam.rotation_euler = d * 2, d.to_track_quat("Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = 1400, 850
        cam.data.ortho_scale = tall
        sc.render.filepath = os.path.join(folder, "bl_%s.png" % name)
        bpy.ops.render.render(write_still=True)
        for o in obs:
            bpy.data.objects.remove(o)
        print("[SMOKE] picture", sc.render.filepath)


def icon():
    """A cigarette sticking out of an open pack, slanted, with the dark line of its neighbours"""
    import tool_kit_g91 as tk
    T_, Rx = Matrix.Translation, lambda a, k: Matrix.Rotation(math.radians(a), 4, k)
    pack = Rx(-20, "X")
    obs = show(["SM_CigPack_Samsun", "SM_Cigarette"], [pack, pack @ T_((.0086, 0, .172)) @ Rx(180, "X")])
    tk.icon("Cigarette", obs, (1, -.42, .36), 0, None, 1.0, 4)


if __name__ == "__main__":
    WORDS, Q = C.args()
    opt = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--") + 1:] if "=" in a) if "--" in sys.argv else {}
    for w_ in WORDS or ["cig", "packs", "lighter", "flame", "icon"]:
        if w_ == "cig":
            cigarette_textures()
            cigarette()
            butt()
        else:
            {"packs": packs, "lighter": lambda: lighter(Q), "flame": flame, "icon": icon, "none": lambda: None}[w_]()
    if "pics" in opt:
        pics(opt["pics"])
