"""
Character kit for G-50: new prisoners, guard and traders on the existing V3 skeletons.

A character is a list of Parts. A Part is a sculpted volume given as a signed distance function (metres, < 0 inside)
plus a paint function. The kit meshes it, thins it to the triangle budget, takes the bone weights from the nearest V3
surface (or puts it on one bone), lays out ONE UV sheet, and paints every texel of that sheet directly in numpy:
position and normal come from the exact volume (so folds, creases and strands finer than the triangles survive in the
normal map), colour / roughness / metal come from paint(). No Cycles bake is needed.

  from character_kit_g50 import *
  ch = Character("Prisoner_G50_1", rig="prisoner")       # -> SK_/T_ Prisoner_G50_1
  ch.add(Part("head", head_sdf, box=((-.3, -.35, 1.2), (.3, .3, 1.8)), tris=5000, paint=paint_head, bone="Head"))
  ch.add_v3_arms(paint=paint_arm, sdf=arm_sdf)            # V3 hands + forearms, their UVs stay (first-person arm!)
  ch.build(tex=2048)                                      # clay=True: shape only, grey, seconds
  row = ch.look(card=(centre, normal, up), lamp=(0, .03, 1.64))   # numbers for looks_g50.json
  ch.preview(lamp=(0, .03, 1.64))                         # contact sheet -> Saved/G50/char/<name>.png

SCULPT SPACE (P in every function): metres, Z up, the body faces -Y, feet z=0, and x=0 is the skeleton's centre line
(V3's own centre is x=0.0325, the kit adds it back). +x is the character's LEFT.

sdf(P) -> (n,) distances. Build them from sphere, ell, cone, chain, box, torus and join with smin / smax (k = blend radius).
detail(P) -> (n,) relief in metres (+ = out). Goes only into the normal map and the painted cavities.
paint(c) -> dict(col=(n,3) sRGB 0..1, rough=, metal=). c is a Ctx: c.P, c.N (final normal), c.S (smooth normal), c.h (relief),
  c.ao (0 dark..1), c.edge (0..1 on convex edges), c.up. The helpers hexc, mix, step, vnoise, fbm, ridged, stitches are for it.
  The kit then multiplies warm shadow into the creases and adds a little brush variation (Part.shade / Part.brush).

Weights: bone=None takes V3's weights at the nearest V3 point (smoothed), or those of ch.carrier() when one is set: use it as
soon as clothes lie on top of each other. bone="Head" is all on that bone; bone="rigid" moves as one piece with the body under
it (buckles). bone_mix=fn(P, W, idx) edits the (n, bones) matrix. At most 4 influences, normalised.
"""
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RIGGED = os.path.join(ROOT, "SourceArt", "Art", "Characters", "Rigged")
OUT = os.path.join(ROOT, "SourceArt", "Art", "Characters", "G50")
TEX = os.path.join(OUT, "Textures")
PREV = os.environ.get("G50_PREVIEW", os.path.join(ROOT, "Saved", "G50", "char"))
LOCK = os.path.join(ROOT, "Saved", "G50", "heavy.lock")
PRE = "mixamorig:"
RIGS = {
    "prisoner": dict(fbx="SK_Prisoner_V3_Clean.fbx", cx=0.0325, clips="Anim_Prisoner_V3_",
                     poses=(("Run", .3), ("Sit_Boat", .5), ("Crouch_Walk", .4), ("Swim", .3), ("Carry", .5))),
    "guard": dict(fbx="SK_Guard_V3_Clean.fbx", cx=0.0035, clips="Anim_Guard_V3_",
                  poses=(("Run", .3), ("Walk", .3), ("Search", .5), ("Tase", .5), ("Point", .5))),
}
F = np.float32
FINE, DENSE = .80, 1.75     # G-54: finer sampling and more triangles than each Part asks for (the far versions take over soon)


# ------------------------------------------------------------------------------------------------ volumes
def A(*a):
    return np.array(a, F)


def rotm(rx=0, ry=0, rz=0):
    """Rotation in degrees (X, then Y, then Z)."""
    r = [math.radians(a) for a in (rx, ry, rz)]
    return np.array(Matrix.Rotation(r[2], 3, "Z") @ Matrix.Rotation(r[1], 3, "Y") @ Matrix.Rotation(r[0], 3, "X"), F)


def _loc(P, c, R):
    q = P - A(*c)
    return q if R is None else q @ R  # q @ R = R^T q, into the local frame


def norm(q):
    return np.sqrt(np.einsum("ij,ij->i", q, q))


def sphere(P, c, r):
    return norm(P - A(*c)) - F(r)


def ell(P, c, r, R=None):
    q = _loc(P, c, R) / A(*r)
    k0 = norm(q)
    k1 = norm(q / A(*r)) + F(1e-9)
    return k0 * (k0 - 1) / k1


def cone(P, a, b, ra, rb):
    """Round bar from a to b."""
    a, b = A(*a), A(*b)
    ba, pa = b - a, P - a
    h = np.clip(pa @ ba / F(ba @ ba), 0, 1)
    return norm(pa - h[:, None] * ba) - (F(ra) + F(rb - ra) * h)


def chain(P, pts, rad, k=0.0):
    d = None
    for i in range(len(pts) - 1):
        e = cone(P, pts[i], pts[i + 1], rad[i], rad[i + 1])
        d = e if d is None else (smin(d, e, k) if k else np.minimum(d, e))
    return d


def curve(pts, n=8):
    """Catmull-Rom points through pts (any dimension; use it for the radii too)."""
    p = np.array(pts, F)
    q = [p[0]]
    for i in range(len(p) - 1):
        a, b, c, d = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, len(p) - 1)]
        for u in np.linspace(0, 1, n + 1)[1:]:
            q.append(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return np.array(q, F)


def box(P, c, half, r=0.004, R=None):
    q = np.abs(_loc(P, c, R)) - (A(*half) - F(r))
    return norm(np.maximum(q, 0)) + np.minimum(q.max(1), 0) - F(r)


def torus(P, c, R0, r, R=None, sq=(1, 1)):
    """Ring round local Z; sq stretches it in local x, y."""
    q = _loc(P, c, R)
    a = np.sqrt((q[:, 0] / sq[0]) ** 2 + (q[:, 1] / sq[1]) ** 2) - F(R0)
    return np.sqrt(a * a + q[:, 2] ** 2) - F(r)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / F(k)
    return np.minimum(a, b) - h * h * F(k * .25)


def smax(a, b, k):
    return -smin(-a, -b, k)


def loft(P, Z, RX, RY, CY, CX=None):
    """Upright oval tube through heights Z (rising): half widths RX (x), RY (y), middle CY. Endless: cut it with smax."""
    z = P[:, 2]
    rx, ry, cy = (np.interp(z, Z, R).astype(F) for R in (RX, RY, CY))
    x, y = P[:, 0] - (0 if CX is None else np.interp(z, Z, CX).astype(F)), P[:, 1] - cy
    k0 = np.sqrt((x / rx) ** 2 + (y / ry) ** 2)
    return k0 * (k0 - 1) / (np.sqrt((x / rx ** 2) ** 2 + (y / ry ** 2) ** 2) + F(1e-6))


def front_hit(sdf, x, z, y0=-.6, y1=.10):
    """First point of a volume seen from the front at (x, z)."""
    q = np.stack([np.full(700, x), np.linspace(y0, y1, 700), np.full(700, z)], 1).astype(F)
    return q[np.where(sdf(q) < 0)[0][0]]


def mx(P):
    """Mirrored copy: x -> |x| (model one side, get both)."""
    q = P.copy()
    q[:, 0] = np.abs(q[:, 0])
    return q


# ------------------------------------------------------------------------------------------------ noise and paint helpers
_RND = np.random.default_rng(7).random(1 << 16).astype(F)


def vnoise(P, f=1.0, seed=0):
    """Smooth value noise 0..1. f: features per metre (scalar or per axis)."""
    q = P * (A(*f) if hasattr(f, "__len__") else F(f)) + F(seed * 17.31 + 100)
    i = np.floor(q)
    u = q - i
    u = u * u * (3 - 2 * u)
    i = i.astype(np.int64)
    hx = i[:, 0] * 73856093
    hy = i[:, 1] * 19349663
    hz = i[:, 2] * 83492791
    g = lambda a, b, c: _RND[(((hx + a * 73856093) ^ (hy + b * 19349663) ^ (hz + c * 83492791)) >> 3) & 0xffff]
    x, y, z = u[:, 0], u[:, 1], u[:, 2]
    l = lambda a, b, t: a + (b - a) * t
    return l(l(l(g(0, 0, 0), g(1, 0, 0), x), l(g(0, 1, 0), g(1, 1, 0), x), y),
             l(l(g(0, 0, 1), g(1, 0, 1), x), l(g(0, 1, 1), g(1, 1, 1), x), y), z)


_TURN = rotm(37, 29, 51)


def fbm(P, f=1.0, n=3, seed=0):
    q = P * np.array(f, F)
    s, a, t = 0, .5, 0
    for i in range(n):
        q = q @ _TURN  # turned each time, so the noise grid never shows
        s = s + a * vnoise(q, 2 ** i, seed + i * 3)
        t += a
        a *= .5
    return s / F(t)


def ridged(P, f=1.0, seed=0):
    """0..1 with sharp crests. The crests are closed loops: stretch f (7, 7, 40) or mask it, or it looks like marble."""
    return 1 - np.abs(2 * vnoise(P, f, seed) - 1)


def pores(P):
    """Relief of bare skin, metres: small pits and a net of fine lines."""
    return F(.00016) * vnoise(P, 620, 41) + F(.00012) * vnoise(P, 1150, 42) - F(.00016) * step(.80, .97, ridged(P, 210, 43))


def hexc(h):
    h = h.lstrip("#")
    return A(*[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def step(a, b, x):
    """Smoothstep from a (0) to b (1); a > b runs the other way."""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    if hasattr(t, "ndim") and t.ndim == 1 and any(np.ndim(x) and np.shape(x)[-1] == 3 for x in (a, b)):
        t = t[:, None]
    return a + (b - a) * t


def bell(x, c, w):
    return np.exp(-((x - c) / w) ** 2)


def stitches(d, along, pitch=.011, w=.0014, fill=.62):
    """Mask 0..1 of a dashed thread at distance d from a seam line, `along` metres down the line."""
    t = np.abs((along / pitch) % 1 - .5) * 2
    return step(w * 1.5, w * .7, np.abs(d)) * step(fill + .12, fill - .08, t)


def polyline(U, pts, closed=False):
    """Distance from 2D points U to a polyline and the length along it."""
    pts = [A(*p) for p in pts] + ([A(*pts[0])] if closed else [])
    best, al, run = np.full(len(U), 9, F), np.zeros(len(U), F), 0.
    for a, b in zip(pts, pts[1:]):
        ba, pa = b - a, U - a
        L2 = float(ba @ ba)
        h = np.clip(pa @ ba / F(L2), 0, 1)
        d = norm(pa - h[:, None] * ba)
        m = d < best
        best[m], al[m] = d[m], (run + h * math.sqrt(L2))[m]
        run += math.sqrt(L2)
    return best, al


def polygon(U, pts):
    """Signed distance of 2D points to a polygon (< 0 inside)."""
    d, _ = polyline(U, pts, True)
    ins = np.zeros(len(U), bool)
    for a, b in zip(pts, list(pts[1:]) + [pts[0]]):
        c = (a[1] > U[:, 1]) != (b[1] > U[:, 1])
        x = (b[0] - a[0]) * (U[:, 1] - a[1]) / ((b[1] - a[1]) or 1e-9) + a[0]
        ins ^= c & (U[:, 0] < x)
    return np.where(ins, -d, d)


# ready-made garment, skin and hair pieces used by more than one character
def ring_folds(P, z, amp, wave, zone, seed=0, tilt=0.0, sharp=1.6):
    """Cloth pushed together along z: rings around a limb. zone(z) 0..1 says where."""
    a = z / wave + .55 * vnoise(P, (9, 9, 5), seed) + tilt
    w = (.5 + .5 * np.sin(2 * math.pi * a)) ** sharp
    return amp * zone * w * (.45 + .8 * vnoise(P, 12, seed + 5))


def strands(u, v, seed=0, f=300., stretch=.12):
    """Hair relief 0..1. u: metres across the flow, v: metres along it. f: hairs per metre; at 2048 the sheet
    has about 550 texels per metre, so keep f under 220 (uv=1) or the hairs turn into dots."""
    return .55 * locks(u, v * stretch * 6, 2.2 / f, seed, .9) + .45 * locks(u, v * stretch * 6, 1. / f, seed + 2, 1.2)


def locks(u, v, width=.03, seed=0, wav=.6):
    """Hair locks 0..1: rounded ridges with sharp grooves, each lock wandering a little on its way down."""
    q = np.stack([u / F(width), v / F(width) * .12, np.zeros_like(u)], 1)
    a = u / F(width) + wav * 2 * (vnoise(q, .8, seed) - .5) + .5 * (vnoise(q * A(1, 3, 1), 1.3, seed + 4) - .5)
    return np.sqrt(np.abs(np.sin(math.pi * a)) + 1e-4)


def patch(base, P, region, thick, k=.006):
    """A pad lying on another volume: brows, badges, plasters. region: 2D signed distance."""
    return smax(base(P) - thick, region, k)


def cloth_weave(P, f=900.):
    return .5 + .25 * np.sin(P[:, 0] * f) * np.sin(P[:, 2] * f) + .25 * np.sin(P[:, 1] * f) * np.sin(P[:, 2] * f)


def laces(q, l=.175):
    """< 0 on the laces of boot(); q: foot space (P minus the middle of the foot). Use it to paint them."""
    s = .72 * q[:, 1] + .69 * q[:, 2] - .30 * np.abs(q[:, 0])
    band = np.abs((s / .0215) % 1 - .5) * .0215 - .0048
    return np.maximum(np.maximum(band, np.abs(q[:, 0]) - .036), np.maximum(np.abs(s - .064) - .043, np.maximum(q[:, 1] - .05, .085 - q[:, 2])))


def boot(P, side, c=(0.158, 0.0), w=.074, l=.175, shaft=.098, top=.175, toe=1.0):
    """Chunky lace-up boot, sole on z=0. Returns (distance, sole distance). c: middle of the foot (x, y); side: +1 / -1."""
    q = P * A(side, 1, 1) - A(c[0], c[1], 0)
    wy = (w + .008) * (1 - .16 * bell(q[:, 1], .02, .06) - .10 * step(.02, l, q[:, 1]))
    ry = np.clip(np.abs(q[:, 1]) - (l + .006 - wy), 0, None)
    out = np.sqrt(q[:, 0] ** 2 + ry * ry) - wy                       # stadium outline: round toe and heel
    sole = smax(out, np.abs(q[:, 2] - .021) - .021, .008)
    tread = np.maximum(sole, -(np.maximum(np.abs((q[:, 1] / .036) % 1 - .5) * .036 - .007, q[:, 2] - .011)))
    up = ell(q, (0, -l * .52, .045), (w * 1.03, l * .52, .070 * toe))
    up = smin(up, cone(q, (0, -l * .35, .055), (0, l * .52, .062), w * .80, w * .92), .04)
    up = smin(up, cone(q, (0, l * .50, .06), (0, l * .55, top), w * .92, shaft * .86), .05)
    up = np.maximum(up, .02 - q[:, 2])
    cuff = torus(q, (0, l * .55, top - .008), shaft * .80, .013)
    up = smin(up, cuff, .008)
    up = np.minimum(up, smax(up - .0060, laces(q, l), .003))
    return np.minimum(up, tread), sole


# ------------------------------------------------------------------------------------------------ pictures
class heavy:
    """with heavy(): only one agent renders at a time."""
    def __enter__(self):
        while True:
            try:
                os.mkdir(LOCK)
                return
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(LOCK) > 600:                                      # left behind by a run that was stopped
                        os.rmdir(LOCK)
                except OSError:
                    pass
                time.sleep(2)

    def __exit__(self, *a):
        try:
            os.rmdir(LOCK)
        except OSError:
            pass


def save_png(a, path):
    """a: (h, w, 3 or 4) 0..1, row 0 at the bottom."""
    h, w = a.shape[:2]
    im = bpy.data.images.new("out", w, h, alpha=a.shape[2] == 4)
    im.alpha_mode = "CHANNEL_PACKED"
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set((np.clip(a, 0, 1) if a.shape[2] == 4 else np.concatenate([np.clip(a, 0, 1), np.ones((h, w, 1), F)], 2)).astype(F).ravel())
    im.filepath_raw, im.file_format = path, "PNG"
    im.save()
    bpy.data.images.remove(im)


def load_png(path):
    im = bpy.data.images.load(path, check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    a = np.empty(w * h * im.channels, F)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, -1)[:, :, :3]
    bpy.data.images.remove(im)
    return a


def _nb(a):
    o = np.zeros_like(a)
    o[1:] += a[:-1]
    o[:-1] += a[1:]
    o[:, 1:] += a[:, :-1]
    o[:, :-1] += a[:, 1:]
    return o


def pad(img, known, grow=12):
    """Grows the islands outward, then fills the rest from coarser levels (clean mips)."""
    img, k = img * known[..., None], known.copy()
    for _ in range(grow):
        w = _nb(k.astype(F))
        ring = ~k & (w > 0)
        img[ring] = (_nb(img)[ring]) / w[ring][:, None]
        k |= ring

    def pull(a, kn):
        if kn.all() or min(a.shape[:2]) <= 1:
            return a
        h, w = a.shape[:2]
        m = kn.astype(F)
        sw = m.reshape(h // 2, 2, w // 2, 2).sum((1, 3))
        s = (a * m[..., None]).reshape(h // 2, 2, w // 2, 2, -1).sum((1, 3)) / np.maximum(sw, 1e-6)[..., None]
        s = np.repeat(np.repeat(pull(s, sw > 0), 2, 0), 2, 1)
        o = a.copy()
        o[~kn] = s[~kn]
        return o
    return pull(img, k)


def gpu(sc):
    pr = bpy.context.preferences.addons["cycles"].preferences
    for t in ("OPTIX", "CUDA"):
        try:
            pr.compute_device_type = t
            pr.get_devices()
        except TypeError:
            continue
        if any(d.type == t for d in pr.devices):
            for d in pr.devices:
                d.use = d.type == t
            sc.cycles.device = "GPU"
            return


# ------------------------------------------------------------------------------------------------ parts
class Part:
    def __init__(self, name, sdf, box, paint, tris=2000, detail=None, bone=None, vox=.005, uv=1.0, shade=1.0, brush=1.0,
                 smooth=3, hide=True, cast=True, bone_mix=None, keep=None, carry=True):
        """uv: texel density relative to the rest. hide: drop faces lying inside other parts. cast: darkens others (AO).
        keep(P) -> bool: vertices never dropped as hidden. carry=False: weights from V3 even when there is a carrier (boots)."""
        self.name, self.sdf, self.box, self.paint, self.tris, self.detail = name, sdf, box, paint, tris, detail
        self.bone, self.vox, self.uv, self.shade, self.brush = bone, vox, uv, shade, brush
        self.carry = carry
        self.smooth, self.hide, self.cast, self.bone_mix, self.keep = smooth, hide, cast, bone_mix, keep


class Ctx:
    pass


POOL = ThreadPoolExecutor(8)  # numpy frees the GIL, so chunks run side by side


def _batched(fn, P, n=60000):
    return np.concatenate(list(POOL.map(lambda i: np.asarray(fn(P[i:i + n]), F), range(0, len(P), n)))) if len(P) else np.zeros(0, F)


_TET = np.array([(1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)], F)


def grad(fn, P, e=.0008):
    g = sum(t * fn(P + t * F(e))[:, None] for t in _TET)
    return g / (norm(g)[:, None] + F(1e-12))


def snap(fn, P, it=3, lim=.012):
    P0 = P
    for _ in range(it):
        P = P - np.clip(fn(P), -lim, lim)[:, None] * grad(fn, P)
    bad = norm(P - P0) > lim * 2
    if bad.any():
        P[bad] = P0[bad]
    return P


class Character:
    def __init__(self, name, rig="prisoner"):
        self.name, self.rig, self.parts, self.arms = name, RIGS[rig], [], None
        self.ghosts, self.masks = [], ()    # G-161: volumes that only cast shade (the body under a garment); extra sheets from paint(): {"M": 3 or 4 channels}
        self.cx, self._car = self.rig["cx"], None
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.unit_settings.system, sc.unit_settings.scale_length = "METRIC", 1.0
        bpy.ops.import_scene.fbx(filepath=os.path.join(RIGGED, self.rig["fbx"]))
        self.arm = next(o for o in sc.objects if o.type == "ARMATURE")
        self.v3 = next(o for o in sc.objects if o.type == "MESH")
        self.arm.animation_data_clear()
        me = self.v3.data
        self.v3_co = np.empty(len(me.vertices) * 3, F)
        me.vertices.foreach_get("co", self.v3_co)
        self.v3_co = self.v3_co.reshape(-1, 3) - A(self.cx, 0, 0)
        self.bones = [b.name for b in self.arm.data.bones]
        gi = {g.index: self.bones.index(g.name) for g in self.v3.vertex_groups if g.name in self.bones}
        self.v3_w = np.zeros((len(me.vertices), len(self.bones)), F)
        for v in me.vertices:
            for g in v.groups:
                if g.group in gi:
                    self.v3_w[v.index, gi[g.group]] = g.weight
        self.J = {b.name[len(PRE):]: np.array(b.head_local, F) - A(self.cx, 0, 0) for b in self.arm.data.bones}
        self.J_tail = {b.name[len(PRE):]: np.array(b.tail_local, F) - A(self.cx, 0, 0) for b in self.arm.data.bones}

    # -- describing the character
    def add(self, part):
        self.parts.append(part)
        return part

    def add_v3_arms(self, paint, sdf=None, detail=None, root=.225, wrist=(.53, .62), puff=.0, tris=5200):
        """V3's arms from |x| > root to the finger tips with V3's UVs. sdf reshapes them up to the wrist (blend zone `wrist`);
        puff: metres added to the hands' thickness."""
        self.arms = dict(paint=paint, sdf=sdf, detail=detail, root=root, wrist=wrist, puff=puff, tris=tris)

    # -- meshing
    def _mesh_part(self, p):
        import openvdb
        lo, hi = A(*p.box[0]), A(*p.box[1])
        p.vox, p.tris = p.vox * FINE, int(p.tris * DENSE)
        n = np.ceil((hi - lo) / p.vox).astype(int) + 1
        # coarse blocks first, fine samples only where the surface can be
        B = 4
        m = -(-n // B)
        ax = [lo[i] + (np.arange(m[i], dtype=F) * B + (B - 1) / 2) * F(p.vox) for i in range(3)]
        G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
        cd = _batched(p.sdf, G)
        d = np.repeat(np.repeat(np.repeat(cd.reshape(m), B, 0), B, 1), B, 2)
        o = np.arange(B)
        bi = np.stack(np.unravel_index(np.where(np.abs(cd) < p.vox * B * 1.9)[0], m), 1) * B
        ix = (bi[:, None] + np.stack(np.meshgrid(o, o, o, indexing="ij"), -1).reshape(1, -1, 3)).reshape(-1, 3)
        d[ix[:, 0], ix[:, 1], ix[:, 2]] = _batched(p.sdf, lo + ix.astype(F) * F(p.vox))
        d[[0, -1]] = np.maximum(d[[0, -1]], p.vox)
        d[:, [0, -1]] = np.maximum(d[:, [0, -1]], p.vox)
        d[:, :, [0, -1]] = np.maximum(d[:, :, [0, -1]], p.vox)
        g = openvdb.FloatGrid(1.0)
        g.copyFromArray(d.astype(np.float64))
        v, q = g.convertToQuads(isovalue=0.0)
        v = np.asarray(v, F) * F(p.vox) + lo
        me = bpy.data.meshes.new(p.name)
        me.from_pydata(v.tolist(), [], np.asarray(q)[:, ::-1].tolist())
        ob = bpy.data.objects.new(p.name, me)
        bpy.context.scene.collection.objects.link(ob)
        m = ob.modifiers.new("d", "DECIMATE")
        m.ratio = min(1.0, p.tris / max(len(q) * 2, 1))
        m.use_collapse_triangulate = True
        dg = bpy.context.evaluated_depsgraph_get()
        lp = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob)
        lp.calc_loop_triangles()
        V = np.empty(len(lp.vertices) * 3, F)
        lp.vertices.foreach_get("co", V)
        T = np.empty(len(lp.loop_triangles) * 3, np.int32)
        lp.loop_triangles.foreach_get("vertices", T)
        V, T = V.reshape(-1, 3), T.reshape(-1, 3)
        V = snap(p.sdf, V, 2, p.vox * 1.5)
        N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        S = grad(p.sdf, V[T].mean(1))
        if (np.einsum("ij,ij->i", N, S) < 0).mean() > .5:
            T = T[:, ::-1]
        return V, T

    def _arm_mesh(self):
        a, me, co = self.arms, self.v3.data, self.v3_co
        ref = self.J["LeftArm"]
        near = (np.abs(co[:, 0]) > a["root"]) & (np.hypot(co[:, 1] - .10, co[:, 2] - 1.055) < .14 + 9 * (np.abs(co[:, 0]) > .33)) \
            if ref[2] > 1.03 else None
        if near is None:  # guard: arms hang down, take what the arm bones own
            ids = [i for i, b in enumerate(self.bones) if any(k in b for k in ("ForeArm", "Hand"))]
            near = self.v3_w[:, ids].sum(1) > .5
        me.calc_loop_triangles()
        T = np.array([t.vertices[:] for t in me.loop_triangles], np.int32)
        L = np.array([t.loops[:] for t in me.loop_triangles], np.int32)
        uv = np.empty(len(me.loops) * 2, F)
        me.uv_layers[0].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        k = near[T].all(1)
        T, U = T[k], uv[L[k]]
        # keep only the big connected pieces
        used = np.unique(T)
        remap = np.full(len(co), -1)
        remap[used] = np.arange(len(used))
        T = remap[T]
        V, W = co[used].copy(), self.v3_w[used].copy()
        lab = np.arange(len(V))
        for _ in range(400):
            m = lab[T].min(1)
            new = lab.copy()
            for c in range(3):
                np.minimum.at(new, T[:, c], m)
            if (new == lab).all():
                break
            lab = new
        big = [l for l in np.unique(lab) if (lab == l).sum() > 300]
        ok = np.isin(lab[T[:, 0]], big)
        T, U = T[ok], U[ok]
        V, T, U = self._thin(V, T, U, int(a["tris"] * DENSE))
        W = self._weights(Part("a", None, None, None, smooth=0), V, T)
        nrm = self._vnormals(V, T)
        t = step(a["wrist"][0], a["wrist"][1], np.abs(V[:, 0]))
        V = V + nrm * F(a["puff"]) * t[:, None]
        if a["sdf"] is not None:
            E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
            deg = np.zeros(len(V), F)
            np.add.at(deg, E[:, 0], 1)
            np.add.at(deg, E[:, 1], 1)
            free = (1 - t)[:, None]
            edge = np.zeros(len(V), bool)  # open rim: stays put
            key = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
            u, cnt = np.unique(key, axis=0, return_counts=True)
            edge[u[cnt == 1].ravel()] = True
            V0 = V.copy()
            for i in range(60):
                s = np.zeros_like(V)
                np.add.at(s, E[:, 0], V[E[:, 1]])
                np.add.at(s, E[:, 1], V[E[:, 0]])
                s /= np.maximum(deg, 1)[:, None]
                w = free * .6 * np.where(edge, 0, 1)[:, None]
                V = V + (s - V) * w
                # hold the length along the arm so the UVs keep their proportions
                V[:, 0] += (V0[:, 0] - V[:, 0]) * .35 * free[:, 0]
                if i % 6 == 5 or i > 50:
                    P = snap(a["sdf"], V, 3, .05)
                    V = V + (P - V) * free
        return V, T, U, W

    @staticmethod
    def _thin(V, T, U, tris):
        """Fewer triangles, UVs carried along."""
        me = bpy.data.meshes.new("a")
        me.from_pydata(V.tolist(), [], T.tolist())
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", U.astype(F).ravel())
        ob = bpy.data.objects.new("a", me)
        bpy.context.scene.collection.objects.link(ob)
        m = ob.modifiers.new("d", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = min(1, tris / len(T)), True
        lp = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(ob)
        n = len(lp.polygons)
        V, T, U = np.empty(len(lp.vertices) * 3, F), np.empty(n * 3, np.int32), np.empty(n * 6, F)
        lp.vertices.foreach_get("co", V)
        lp.loops.foreach_get("vertex_index", T)
        lp.uv_layers[0].data.foreach_get("uv", U)
        return V.reshape(-1, 3), T.reshape(-1, 3), U.reshape(-1, 3, 2)

    @staticmethod
    def _vnormals(V, T):
        n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        o = np.zeros_like(V)
        for c in range(3):
            np.add.at(o, T[:, c], n)
        return o / (norm(o)[:, None] + F(1e-12))

    # -- weights
    def carrier(self, sdf, box, smooth=20, vox=.012, tris=7000, bone_mix=None):
        """One closed body under all the clothes. Every bone=None part then takes its weights from this body, so vest,
        overall and belt bend together and never poke through each other. smooth: how softly a fat belly bends."""
        p = Part("carrier", sdf, box, None, tris, None, None, vox, smooth=smooth, bone_mix=bone_mix)
        V, T = self._mesh_part(p)
        W = self._weights(p, V, T)
        self._car = (BVHTree.FromPolygons(V.tolist(), T.tolist()), V, T, W)

    def _weights(self, p, V, T):
        nb = len(self.bones)
        if p.bone == "rigid" or (p.bone is None and self._car and p.name not in ("a", "carrier") and p.carry):
            bvh, cv, ct, cw = self._car
            W = np.zeros((len(V), nb), F)
            for i, v in enumerate(V if p.bone is None else V.mean(0)[None]):
                hit, _, f, _ = bvh.find_nearest(Vector(v))
                t = ct[f]
                a, b, c = cv[t]
                n = np.cross(b - a, c - a)
                h = np.array(hit, F)
                k = np.array([np.cross(b - h, c - h) @ n, np.cross(c - h, a - h) @ n, np.cross(a - h, b - h) @ n], F) / F(n @ n + 1e-20)
                k = np.clip(k, 0, 1)
                W[i] = (cw[t] * (k / k.sum())[:, None]).sum(0)
            if p.bone == "rigid":
                W[:] = W[0]
            return W
        if isinstance(p.bone, str):
            W = np.zeros((len(V), nb), F)
            W[:, self.bones.index(PRE + p.bone)] = 1
            return W
        if not hasattr(self, "_bvh"):
            me = self.v3.data
            me.calc_loop_triangles()
            self._t3 = np.array([t.vertices[:] for t in me.loop_triangles], np.int32)
            self._bvh = BVHTree.FromPolygons(self.v3_co.tolist(), self._t3.tolist())
        W = np.zeros((len(V), nb), F)
        for i, v in enumerate(V):
            hit, _, f, _ = self._bvh.find_nearest(Vector(v))
            tri = self._t3[f]
            c = self.v3_co[tri]
            d = 1 / (norm(c - np.array(hit, F)) + 1e-5)
            W[i] = (self.v3_w[tri] * (d / d.sum())[:, None]).sum(0)
        E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
        deg = np.bincount(E.ravel(), minlength=len(V)).astype(F)
        for _ in range(p.smooth):
            s = np.zeros_like(W)
            np.add.at(s, E[:, 0], W[E[:, 1]])
            np.add.at(s, E[:, 1], W[E[:, 0]])
            W = W * .4 + .6 * s / np.maximum(deg, 1)[:, None]
        if p.bone_mix:
            W = p.bone_mix(V, W, {b[len(PRE):]: i for i, b in enumerate(self.bones)})
        return W

    @staticmethod
    def _limit(W):
        k = np.argsort(W, 1)[:, :-4]
        np.put_along_axis(W, k, 0, 1)
        W[W < .01] = 0
        return W / W.sum(1, keepdims=True)

    # -- build
    def build(self, tex=4096, clay=False, only=None, export=True, reuse=False):
        """reuse: takes shape, weights and UVs from the last build and only paints again."""
        t0 = time.time()
        log = lambda *a: print("[G50] %5.1fs" % (time.time() - t0), *a, flush=True)
        geo = []  # (V, T, W, part)
        cache = os.path.join(PREV, "_%s.npz" % self.name)
        reuse = reuse and os.path.exists(cache) and not (clay or only)
        for p in self.parts:
            if (only and p.name not in only) or reuse:
                continue
            V, T = self._mesh_part(p)
            geo.append([V, T, None, p])
        for g in geo:  # faces buried in another part
            V, T, _, p = g
            if p.hide:
                hid = np.zeros(len(V), bool)
                Q = V + self._vnormals(V, T) * F(.006)  # a skin whose outside touches another volume is hidden too
                for _, _, _, o in geo:
                    if o is not p and o.cast:
                        b0, b1 = A(*o.box[0]), A(*o.box[1])
                        i = np.where(((V > b0) & (V < b1)).all(1))[0]
                        if len(i):
                            hid[i[(_batched(o.sdf, V[i]) < -.007) | (_batched(o.sdf, Q[i]) < -.003)]] = True
                if p.keep is not None:
                    hid &= ~p.keep(V)
                T = T[~hid[T].all(1)]
                if len(T) == 0:
                    raise SystemExit("[G50] %s is completely hidden" % p.name)
            used = np.unique(T)
            r = np.full(len(V), -1)
            r[used] = np.arange(len(used))
            g[0], g[1] = V[used], r[T]
            g[2] = self._weights(p, g[0], g[1])
            log("%-10s %5d tris" % (p.name, len(g[1])))
        arm_uv = None
        if self.arms:
            ap = Part("v3arms", self.arms["sdf"], None, self.arms["paint"], detail=self.arms["detail"])
        if self.arms and not only and not reuse:
            V, T, U, W = self._arm_mesh()
            geo.append([V, T, W, ap])
            arm_uv = U
            log("v3arms     %5d tris" % len(T))
        off, Vs, Ts, Ws, pid = 0, [], [], [], []
        for i, (V, T, W, p) in enumerate(geo):
            Vs.append(V)
            Ts.append(T + off)
            Ws.append(W)
            pid.append(np.full(len(T), i))
            off += len(V)
        if reuse:
            z = np.load(cache)
            V, T, W, pid = z["V"], z["T"], z["W"], z["pid"]
            geo = [[None, None, None, p] for p in self.parts + ([ap] if self.arms else [])]
        else:
            V, T, W, pid = np.concatenate(Vs), np.concatenate(Ts), self._limit(np.concatenate(Ws)), np.concatenate(pid)
        self.tris = len(T)
        self.geo = geo
        short = self.name
        me = bpy.data.meshes.new("SK_" + short)
        me.from_pydata((V + A(self.cx, 0, 0)).tolist(), [], T.tolist())
        me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
        ob = bpy.data.objects.new("SK_" + short, me)
        bpy.context.scene.collection.objects.link(ob)
        self.ob = ob
        mat = bpy.data.materials.new("M_" + short)
        mat.use_nodes = True
        me.materials.append(mat)
        log("total %d tris, %d verts" % (len(T), len(V)))
        if not clay:
            if reuse:
                me.uv_layers.new(name="UVMap").data.foreach_set("uv", z["U"])
            else:
                self._uv(ob, geo, pid, arm_uv, tex)
                U = np.empty(len(T) * 6, F)
                me.uv_layers["UVMap"].data.foreach_get("uv", U)
                os.makedirs(PREV, exist_ok=True)
                if not only:
                    np.savez(cache, V=V, T=T, W=W, pid=pid, U=U)
            log("uv")
            if tex > 2048:
                with heavy():                       # one big sheet at a time: several builds may run side by side
                    self._paint(ob, geo, pid, tex, log)
            else:
                self._paint(ob, geo, pid, tex, log)
        for i, b in enumerate(self.bones):
            vg = ob.vertex_groups.new(name=b)
            idx = np.where(W[:, i] > 0)[0]
            for w in np.unique(np.round(W[idx, i], 3)):
                vg.add(idx[np.round(W[idx, i], 3) == w].tolist(), float(w), "REPLACE")
        ob.parent = self.arm
        m = ob.modifiers.new("Armature", "ARMATURE")
        m.object = self.arm
        self.v3.hide_render = self.v3.hide_viewport = True
        if export:
            os.makedirs(OUT, exist_ok=True)
            self.fbx = os.path.join(PREV if clay else OUT, "SK_%s.fbx" % short)
            os.makedirs(PREV, exist_ok=True)
            bpy.ops.object.select_all(action="DESELECT")
            self.arm.select_set(True)
            ob.select_set(True)
            bpy.context.view_layer.objects.active = self.arm
            # same settings as SK_Prisoner_V3_Clean.fbx, so bones, axes and scale match the skeleton in Unreal
            bpy.ops.export_scene.fbx(filepath=self.fbx, use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=True,
                                     add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z",
                                     apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", path_mode="STRIP")
            log("fbx", self.fbx)
        return ob

    # -- uv: V3's arm islands stay where the first-person arm expects them, the rest is packed around them
    def _uv(self, ob, geo, pid, arm_uv, tex):
        me = ob.data
        uv = me.uv_layers.new(name="UVMap")
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        na = 0 if arm_uv is None else len(arm_uv)
        nf = len(pid)
        sel = np.arange(nf) < nf - na
        me.polygons.foreach_set("select", sel)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.object.mode_set(mode="OBJECT")
        self._seams(me, nf - na, pid, np.array([getattr(g[3], "flat", False) for g in geo]))
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = me.uv_layers["UVMap"]
        U = np.empty(len(me.loops) * 2, F)
        uv.data.foreach_get("uv", U)
        U = U.reshape(-1, 3, 2)
        # islands of the new parts
        lab = np.arange(nf - na)
        fv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", fv)
        fv = fv.reshape(-1, 3)[:nf - na]
        k = np.concatenate([fv[..., None], np.round(U[:nf - na] * 2e5).astype(np.int64)], 2).reshape(-1, 3)
        _, inv = np.unique(k, axis=0, return_inverse=True)
        inv = inv.reshape(-1, 3)
        for _ in range(500):
            m = np.full(inv.max() + 1, 1 << 30)
            for c in range(3):
                np.minimum.at(m, inv[:, c], lab)
            new = m[inv].min(1)
            if (new == lab).all():
                break
            lab = new
        isl = []
        for l in np.unique(lab):
            f = np.where(lab == l)[0]
            q = U[f] * geo[pid[f[0]]][3].uv
            isl.append((f, q))
        # true size: same texels per metre everywhere
        co = np.empty(len(me.vertices) * 3, F)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        a3 = norm(np.cross(co[fv[:, 1]] - co[fv[:, 0]], co[fv[:, 2]] - co[fv[:, 0]])) / 2
        out = []
        for f, q in isl:
            a2 = np.abs(np.cross(np.append(q[:, 1] - q[:, 0], np.zeros((len(q), 1)), 1), np.append(q[:, 2] - q[:, 0], np.zeros((len(q), 1)), 1))[:, 2]).sum() / 2
            s = math.sqrt(max(a3[f].sum(), 1e-9) / max(a2, 1e-12)) * geo[pid[f[0]]][3].uv
            out.append((f, q * s))
        if na:
            U[nf - na:] = arm_uv
        g, place, scale = self._pack(out, arm_uv)
        for (f, q), pl in zip(out, place):
            U[f] = pl(q)
        if na:
            U[nf - na:] = arm_uv
        uv.data.foreach_set("uv", U.ravel())
        print("[G50] %d islands, %.0f px/m" % (len(out), scale * tex))

    @staticmethod
    def _seams(me, nf, pid, flat=None):
        """Cuts the new parts into a few large, nearly flat charts: faces looking the same way, small scraps merged.
        flat: parts (Part.flat = True) whose scraps never join a chart that looks another way: thin things like fingers would fold over in the texture."""
        fv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", fv)
        T = fv.reshape(-1, 3)
        co = np.empty(len(me.vertices) * 3, F)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1).astype(np.int64)
        key = E[:, 0] * len(co) + E[:, 1]
        fo = np.tile(np.arange(len(T)), 3)
        o = np.argsort(key, kind="stable")
        k, f = key[o], fo[o]
        i = np.where(k[1:] == k[:-1])[0]
        pa = np.stack([f[i], f[i + 1]], 1)               # neighbouring faces
        pl = norm(co[E[o][i][:, 0]] - co[E[o][i][:, 1]])  # length of the shared edge
        ok = (pa < nf).all(1)
        pa, pl = pa[ok], pl[ok]
        n = np.cross(co[T[:, 1]] - co[T[:, 0]], co[T[:, 2]] - co[T[:, 0]])[:nf]
        ar = norm(n) / 2
        s = n.copy()
        for _ in range(8):
            t = np.zeros_like(s)
            np.add.at(t, pa[:, 0], s[pa[:, 1]])
            np.add.at(t, pa[:, 1], s[pa[:, 0]])
            s = s * .5 + t / 6
        s /= norm(s)[:, None] + F(1e-12)
        D = np.concatenate([np.eye(3), -np.eye(3)]).astype(F) @ rotm(8, 6, 38)
        lab = np.argmax(s @ D.T, 1)

        def comps(lab):
            c = np.arange(nf)
            e = pa[lab[pa[:, 0]] == lab[pa[:, 1]]]
            while True:
                m = np.minimum(c[e[:, 0]], c[e[:, 1]])
                w = c.copy()
                np.minimum.at(w, e[:, 0], m)
                np.minimum.at(w, e[:, 1], m)
                w = w[w]
                if (w == c).all():
                    return np.unique(c, return_inverse=True)[1]
                c = w
        c = comps(lab)
        for _ in range(60):
            area = np.bincount(c, ar)
            part = np.bincount(pid[:nf], ar)
            small = area < np.maximum(.045 * part[pid[:nf]][np.unique(c, return_index=True)[1]], 6e-5)
            x = pa[c[pa[:, 0]] != c[pa[:, 1]]]
            xl = pl[c[pa[:, 0]] != c[pa[:, 1]]]
            best = {}
            cn = np.zeros((len(area), 3), F)
            np.add.at(cn, c, n)
            cn /= norm(cn)[:, None] + F(1e-12)
            own = (flat[pid[:nf]] if flat is not None else np.zeros(nf, bool))[np.unique(c, return_index=True)[1]]
            for (p, q), l in zip(c[x], xl):
                for u, v in ((p, q), (q, p)):
                    if small[u] and not (own[u] and area[u] > 1.5e-5 and cn[u] @ cn[v] < .4):
                        best.setdefault(u, {}).setdefault(v, 0)
                        best[u][v] += l
            if not best:
                break
            to = np.arange(len(area))
            for u in sorted(best, key=lambda u: area[u]):
                v = max(best[u], key=best[u].get)
                if to[v] == v and to[u] == u:
                    to[u] = v
            c = np.unique(to[c], return_inverse=True)[1]
        cen = (co[T[:nf, 0]] + co[T[:nf, 1]] + co[T[:nf, 2]]) / 3
        for _ in range(4):  # big charts are cut again: small ones find a place between V3's islands
            for l in range(c.max() + 1):
                f = np.where(c == l)[0]
                e = np.ptp(cen[f], 0)
                x = int(np.argmax(e))
                if e[x] > .27:
                    h = f[cen[f, x] > (cen[f, x].min() + cen[f, x].max()) / 2]
                    c[h] = c.max() + 1
        c = comps(c)
        cut = pa[c[pa[:, 0]] != c[pa[:, 1]]]
        bad = {tuple(sorted(set(T[a]) & set(T[b]))) for a, b in cut}
        ev = np.empty(len(me.edges) * 2, np.int32)
        me.edges.foreach_get("vertices", ev)
        me.edges.foreach_set("use_seam", [tuple(sorted(e)) in bad for e in ev.reshape(-1, 2).tolist()])
        print("[G50] %d charts" % (c.max() + 1))

    @staticmethod
    def _raster(tris, n, grow=-.75):
        m = np.zeros((n, n), bool)
        for t in tris:
            lo = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0)
            hi = np.minimum(np.ceil(t.max(0)).astype(int) + 1, n)
            if (hi <= lo).any():
                continue
            X, Y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
            ar = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
            sg = 1 if ar >= 0 else -1
            ins = np.ones(X.shape, bool)
            for i in range(3):
                a, b = t[i], t[(i + 1) % 3]
                L = math.hypot(*(b - a)) + 1e-9
                ins &= sg * ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / L > grow
            m[lo[1]:hi[1], lo[0]:hi[0]] |= ins
        return m

    @staticmethod
    def _pack(isl, fixed, G=512, gap=1):
        """Greedy bitmap packing round the fixed islands (FFT search for a free spot)."""
        raster = Character._raster
        base = raster(fixed * G, G) if fixed is not None else np.zeros((G, G), bool)
        base[0] = base[-1] = True
        base[:, 0] = base[:, -1] = True
        order = sorted(range(len(isl)), key=lambda i: -np.prod(np.ptp(isl[i][1].reshape(-1, 2), 0)))
        area = sum(np.abs(np.linalg.det(np.stack([q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]], 1).astype(np.float64))).sum() / 2 for _, q in isl)
        free = 1 - base.mean()
        s = math.sqrt(free * .80 / area)
        while True:
            occ, place = base.copy(), [None] * len(isl)
            Fo = np.fft.rfft2(occ.astype(F))
            fail = False
            for i in order:
                q = isl[i][1]
                best = None
                for rot in (0, 90):
                    c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
                    R = np.array([[c, sn], [-sn, c]], F)
                    r = q @ R
                    lo = r.reshape(-1, 2).min(0)
                    r = (r - lo) * s * G + 1
                    sz = np.ceil(r.reshape(-1, 2).max(0)).astype(int) + 2
                    if sz.max() >= G:
                        continue
                    m = raster(r, G)
                    hit = np.fft.irfft2(Fo * np.conj(np.fft.rfft2(m.astype(F))), (G, G))[:G - sz[1], :G - sz[0]]
                    ys, xs = np.where(hit < .5)
                    if len(ys):
                        j = np.argmin(np.maximum(ys + sz[1], xs + sz[0]) + .3 * np.minimum(ys, xs))
                        sc = max(ys[j] + sz[1], xs[j] + sz[0])
                        if best is None or sc < best[0]:
                            best = (sc, xs[j], ys[j], R, lo, m)
                if best is None:
                    fail = True
                    break
                _, x, y, R, lo, m = best
                occ |= np.roll(np.roll(m, y, 0), x, 1)
                Fo = np.fft.rfft2(occ.astype(F))
                place[i] = (lambda q, R=R, lo=lo, x=x, y=y, s=s: (q @ R - lo) * F(s) + A((x + 1) / G, (y + 1) / G))
            if not fail:
                return G, place, s
            s *= .955

    # -- texels
    def _paint(self, ob, geo, pid, S, log):
        me = ob.data
        me.calc_tangents(uvmap="UVMap")
        n = len(me.loops)
        co = np.empty(len(me.vertices) * 3, F)
        me.vertices.foreach_get("co", co)
        lv = np.empty(n, np.int32)
        me.loops.foreach_get("vertex_index", lv)
        co = co.reshape(-1, 3)[lv].reshape(-1, 3, 3) - A(self.cx, 0, 0)
        get = lambda k, c: (lambda a: (me.loops.foreach_get(k, a), a.reshape((-1, 3, c) if c > 1 else (-1, 3)))[1])(np.empty(n * c, F))
        nr, tg, sg = get("normal", 3), get("tangent", 3), get("bitangent_sign", 1)
        U = np.empty(n * 2, F)
        me.uv_layers["UVMap"].data.foreach_get("uv", U)
        U = U.reshape(-1, 3, 2) * S
        fid = np.full((S, S), -1, np.int32)
        bar = np.zeros((S, S, 3), F)
        near = np.full((S, S), 9., F)
        for f in range(len(U)):  # a texel counts when its centre is within ~0.7 px of the triangle
            t = U[f]
            x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0)
            x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, S)
            d = (t[1, 1] - t[2, 1]) * (t[0, 0] - t[2, 0]) + (t[2, 0] - t[1, 0]) * (t[0, 1] - t[2, 1])
            if abs(d) < 1e-7 or x1 <= x0 or y1 <= y0:
                continue
            X, Y = np.arange(x0, x1) + .5 - t[2, 0], (np.arange(y0, y1) + .5 - t[2, 1])[:, None]
            a = ((t[1, 1] - t[2, 1]) * X + (t[2, 0] - t[1, 0]) * Y) / d
            b = ((t[2, 1] - t[0, 1]) * X + (t[0, 0] - t[2, 0]) * Y) / d
            B = np.stack([a, b, 1 - a - b], -1)
            L = np.array([math.hypot(*(t[(i + 1) % 3] - t[(i + 2) % 3])) for i in range(3)], F)
            out = np.maximum(-(B * (abs(d) / (L + 1e-6))).min(-1), 0)
            w = near[y0:y1, x0:x1]
            m = (out < .75) & (out < w)
            if m.any():
                w[m] = out[m]
                fid[y0:y1, x0:x1][m] = f
                B = np.maximum(B, 0)
                bar[y0:y1, x0:x1][m] = (B / B.sum(-1, keepdims=True))[m]
        log("raster, %.0f%% of the sheet used" % ((fid >= 0).mean() * 100))
        # occlusion: distance field of the whole body on a coarse grid
        lo, hi = A(-.75, -.6, -.05), A(.75, .45, 2.05)
        h = .010
        gn = np.ceil((hi - lo) / h).astype(int) + 1
        ax = [lo[i] + np.arange(gn[i], dtype=F) * F(h) for i in range(3)]
        Gd = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
        D = np.full(len(Gd), .25, F)
        for p in [g[3] for g in geo] + self.ghosts:
            if p.sdf is None or not p.cast:
                continue
            if p.box:
                i = np.where(((Gd > A(*p.box[0]) - .12) & (Gd < A(*p.box[1]) + .12)).all(1))[0]
            else:
                i = np.where(np.abs(Gd[:, 0]) > .2)[0]
            D[i] = np.minimum(D[i], _batched(p.sdf, Gd[i]))
        D = D.reshape(gn)

        def dist(P):
            q = np.clip((P - lo) / F(h), 0, gn - 1.001)
            i = q.astype(np.int32)
            u = q - i
            r = 0
            for a in (0, 1):
                for b in (0, 1):
                    for c in (0, 1):
                        r = r + D[i[:, 0] + a, i[:, 1] + b, i[:, 2] + c] * np.abs(1 - a - u[:, 0]) * np.abs(1 - b - u[:, 1]) * np.abs(1 - c - u[:, 2])
            return r
        BC, NM, ORM = np.zeros((S, S, 3), F), np.zeros((S, S, 3), F), np.zeros((S, S, 4), F)
        more = {k: np.zeros((S, S, 3), F) for k in self.masks}
        ys, xs = np.where(fid >= 0)
        fa = fid[ys, xs]
        part = pid[fa]
        for i, (_, _, _, p) in enumerate(geo):
            K = np.where(part == i)[0]
            def chunk(k, p=p):
                f, b = fa[k], bar[ys[k], xs[k]]
                it = lambda a: np.einsum("nij,ni->nj", a[f], b)
                P, Nl, Tl = it(co), it(nr), it(tg)
                Nl = np.where(norm(Nl)[:, None] > 1e-4, Nl, A(0, 0, 1))
                Nl /= norm(Nl)[:, None]
                Bl = np.cross(Nl, Tl) * sg[f][:, :1]
                c = Ctx()
                if p.box is not None:
                    for _ in range(2):  # onto the exact volume, along the triangle's own normal
                        P = P - Nl * np.clip(p.sdf(P), -.006, .006)[:, None]
                    c.S = grad(p.sdf, P)
                    like = np.einsum("ij,ij->i", c.S, Nl)
                    flip = like < .1
                    c.S[flip] = Nl[flip]
                    if getattr(p, "trust", 0):          # a point beside a thin fold (an eyelid) lands on the fold's other side: there the mesh knows better
                        w = np.clip((like - (p.trust - .3)) / .3, 0, 1)[:, None]
                        c.S = Nl * (1 - w) + c.S * w
                        c.S /= norm(c.S)[:, None]
                    fn = p.sdf
                else:
                    c.S, fn = Nl, None
                c.h = np.zeros(len(P), F)
                c.N = c.S
                if p.detail:
                    e = F(.0007)
                    t1 = np.cross(c.S, np.where(np.abs(c.S[:, 2:]) < .9, A(0, 0, 1), A(1, 0, 0)))
                    t1 /= norm(t1)[:, None]
                    t2 = np.cross(c.S, t1)
                    h1, h2 = p.detail(P + t1 * e), p.detail(P + t2 * e)
                    h3, h4 = p.detail(P - t1 * e), p.detail(P - t2 * e)
                    c.h = (h1 + h2 + h3 + h4) / 4
                    N = c.S - t1 * ((h1 - h3) / (2 * e))[:, None] - t2 * ((h2 - h4) / (2 * e))[:, None]
                    c.N = N / norm(N)[:, None]
                occ, wt = 0, 0
                for r, w in ((.012, 1.), (.03, 1.), (.07, .8), (.14, .5)):
                    occ = occ + w * np.clip((dist(P + c.S * F(r + .004)) + .002) / r, 0, 1)
                    wt += w
                c.ao = np.clip(occ / wt * 1.12, 0, 1)
                c.edge = step(.10, .5, 1 + fn(P - c.S * F(.007)) / F(.007)) if fn is not None else np.zeros(len(P), F)
                c.P, c.up = P, c.S[:, 2]
                r = p.paint(c)
                sk = getattr(c, "skin", None)       # set by skin(): light goes a little way in (ORM alpha), pores in the normal
                sk = np.zeros(len(P), F) if sk is None else np.broadcast_to(np.asarray(sk, F), (len(P),))
                m = sk > .02
                if m.any():
                    Pm, Sm, e = P[m], c.S[m], F(.00035)
                    t1 = np.cross(Sm, np.where(np.abs(Sm[:, 2:]) < .9, A(0, 0, 1), A(1, 0, 0)))
                    t1 /= norm(t1)[:, None]
                    t2 = np.cross(Sm, t1)
                    g1, g2 = pores(Pm + t1 * e) - pores(Pm - t1 * e), pores(Pm + t2 * e) - pores(Pm - t2 * e)
                    N = c.N[m] - (t1 * (g1 / (2 * e))[:, None] + t2 * (g2 / (2 * e))[:, None]) * sk[m, None]
                    c.N = c.N.copy()
                    c.N[m] = N / norm(N)[:, None]
                col = np.broadcast_to(np.asarray(r["col"], F), (len(P), 3)).copy()
                rough = np.broadcast_to(np.asarray(r.get("rough", .75), F), (len(P),)).copy()
                metal = np.broadcast_to(np.asarray(r.get("metal", 0.), F), (len(P),))
                # painter's finish: warm creases, soft light from above, uneven brush
                q = P + (vnoise(P, 14, 3)[:, None] - .5) * F(.05)
                br = (fbm(q, (22, 22, 9), 3, 11) - .5) * p.brush
                col = col * (1 + .20 * br)[:, None] * (1 + A(.03, 0, -.05) * (br * 1.2)[:, None])
                ao = c.ao
                dark = np.clip(1 - ao, 0, 1) * p.shade
                col = col * (1 - dark[:, None] * A(.55, .70, .76)) * (1 + .05 * c.up * p.shade)[:, None]
                rough = np.clip(rough + br * .12, .05, 1)
                x, y = xs[k], ys[k]
                BC[y, x] = np.clip(col, 0, 1)
                NM[y, x] = np.stack([np.einsum("ij,ij->i", c.N, Tl), -np.einsum("ij,ij->i", c.N, Bl), np.einsum("ij,ij->i", c.N, Nl)], 1)
                ORM[y, x] = np.stack([.25 + .75 * (ao if p.shade > 0 else np.maximum(ao, .45)), rough, metal, sk], 1)      # shade 0: inside something that opens (teeth)
                for w, a in more.items():
                    if w in r:
                        a[y, x] = np.clip(np.broadcast_to(np.asarray(r[w], F), (len(P), 3)), 0, 1)
            list(POOL.map(chunk, [K[s:s + 50000] for s in range(0, len(K), 50000)]))
        kn = fid >= 0
        l = np.sqrt((NM ** 2).sum(-1, keepdims=True)) + 1e-9
        NM = np.where(kn[..., None], NM / l, 0)
        NM[..., 2] = np.maximum(NM[..., 2], .05) * kn
        log("painted")
        os.makedirs(TEX, exist_ok=True)
        self.tex = {}
        for k, a in [("BC", BC), ("N", NM * .5 + .5), ("ORM", ORM)] + list(more.items()):
            self.tex[k] = os.path.join(TEX, "T_%s_%s.png" % (self.name, k))
            a = pad(a.astype(F), kn)
            if (k == "ORM" and S > 2048) or k in more:  # half size is enough for these
                a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
            save_png(a, self.tex[k])
        log("saved")

    # -- Unreal numbers
    def ue(self, p):
        """Sculpt point -> Unreal mesh space, cm."""
        return [round(float(v) * 100, 3) for v in (p[0] + self.cx, -p[1], p[2])]

    def look(self, card=None, lamp=None, **more):
        """Row for looks_g50.json (FRYCharacterLookRow). card: (centre, normal, up) on the card's surface, sculpt space.
        lamp: where the middle of the headlamp's strap goes; the lamp keeps the tilt it has on the V3 head."""
        r = dict(body=self.name, **more)
        f = lambda v: [round(float(v[0]), 4), round(-float(v[1]), 4), round(float(v[2]), 4)]
        if card is not None:
            n = Vector(card[1]).normalized()
            r.update(card_at=self.ue(card[0]), card_normal=f(n), card_up=f((Vector(card[2]) - n * n.dot(Vector(card[2]))).normalized()))
        if lamp is not None:
            d = Vector(lamp) - self.v3_lamp()[0]
            r["headlamp_shift"] = [round(v * 100, 2) for v in (d.x, -d.y, d.z)]
        return r

    def v3_lamp(self):
        """(strap middle, forward, up) of SM_Tool_Headlamp on the V3 head, from ACH_Prisoner's relative transform on bone Head.
        Unreal's axes are Blender's with y mirrored; the strap is about 0.36 m wide (x) and 0.38 m deep inside."""
        loc, (pt, yw, rl) = (-0.033091, -0.400387, 0.078605), [math.radians(a) for a in (-19.294441, -20.706321, -81.428885)]
        sp, cp, sy, cy, sr, cr = math.sin(pt), math.cos(pt), math.sin(yw), math.cos(yw), math.sin(rl), math.cos(rl)
        M = Matrix(((cp * cy, cp * sy, sp), (sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp),
                    (-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp))).transposed().to_4x4()
        M.translation = Vector(loc)
        fl = Matrix.Diagonal((1, -1, 1, 1))
        M = self.arm.data.bones[PRE + "Head"].matrix_local @ (fl @ M @ fl)
        return M.translation - Vector((self.cx, 0, 0)), M.col[0].to_3d().normalized(), M.col[2].to_3d().normalized()

    # -- pictures
    def preview(self, face=(0, -.05, 1.47), lamp=None, tile=620, samples=40, poses=True, path=None, extra=(), clay=False, fp=True, compare=True):
        """Contact sheet: front 3/4, back 3/4, face, profile, today's V3 body (compare), extra shots, the rig's test poses, V3's first-person arm, read back from the exported FBX.
        extra: ((camera direction, target, frame height in m), ...). lamp: strap middle, one picture with SM_Tool_Headlamp there."""
        os.makedirs(PREV, exist_ok=True)
        path = path or os.path.join(PREV, self.name + ".png")
        fbx, cx = self.fbx, self.cx
        if lamp is not None:
            lamp = (lamp,) + tuple(v.copy() for v in self.v3_lamp()[1:])
            print("[G50] lamp", lamp, "V3", self.v3_lamp()[0])
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        bpy.ops.import_scene.fbx(filepath=fbx)
        arm = next(o for o in sc.objects if o.type == "ARMATURE")
        ob = next(o for o in sc.objects if o.type == "MESH")
        mat = ob.data.materials[0]
        textured(mat, None if clay else self.tex)
        lamps = _lamp(arm, lamp, cx) if lamp else []
        for o in lamps:
            o.hide_render = True
        studio(sc)
        sc.cycles.samples = samples
        sc.render.resolution_x = sc.render.resolution_y = tile
        shots, k = [], 0
        cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        cam.data.lens = 70

        def shot(d, tg, h):
            nonlocal k
            d = Vector(d).normalized()
            cam.location = Vector(tg) + Vector((cx, 0, 0)) + d * h * 70 / 36
            cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(PREV, "_%s_%d.png" % (self.name, k))
            bpy.ops.render.render(write_still=True)
            shots.append(load_png(sc.render.filepath))
            os.remove(sc.render.filepath)
            k += 1
        with heavy():
            shot((.45, -1, .12), (0, 0, .90), 1.95)
            shot((-.6, 1, .22), (0, 0, .90), 1.95)
            shot((.42, -1, .02), face, .62)
            shot((-1, -.25, .05), face, .62)
            if compare:  # today's V3 body in the same light
                old = set(sc.objects)
                bpy.ops.import_scene.fbx(filepath=os.path.join(RIGGED, self.rig["fbx"]))
                new = [o for o in sc.objects if o not in old]
                m3 = bpy.data.materials.new("v3")
                t3 = os.path.join(ROOT, "SourceArt", "Art", "Characters", "Textures", "T_" + self.rig["fbx"].replace("_Clean.fbx", "_%s.png"))
                textured(m3, dict(BC=t3 % "BaseColor", N=t3 % "Normal", ORM=t3 % "ORM"))
                for o in new:
                    if o.type == "MESH":
                        o.data.materials[0] = m3
                hid = [o for o in old if o.type == "MESH" and not o.hide_render]
                for o in hid:
                    o.hide_render = True
                shot((.45, -1, .12), (0, 0, .90), 1.95)
                shot((.42, -1, .02), (0, -.05, 1.47), .62)
                for o in new:
                    bpy.data.objects.remove(o, do_unlink=True)
                for o in hid:
                    o.hide_render = False
            for e in extra:
                shot(*e)
            if lamps:
                for o in lamps:
                    o.hide_render = False
                shot((.42, -1, .10), face, .72)
                for o in lamps:
                    o.hide_render = True
            if poses:
                for clip, at in self.rig["poses"]:
                    use_clip(arm, os.path.join(RIGGED, self.rig["clips"] + clip + ".fbx"), at)
                    hp = arm.pose.bones[PRE + "Hips"].head
                    shot((.75, -1, .18), (hp.x - cx, hp.y, max(hp.z + .10, .55)), 2.05)
            if fp and not clay:  # V3's first-person arm wearing this texture
                before = set(sc.objects)
                bpy.ops.import_scene.fbx(filepath=os.path.join(RIGGED, "SM_Prisoner_V3_FPArm.fbx"))
                for o in sc.objects:
                    if o not in before:
                        o.data.materials.clear()
                        o.data.materials.append(mat)
                        c0 = sum((o.matrix_world @ v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
                    elif o.type == "MESH":
                        o.hide_render = True
                for d in ((.1, -1, .9), (-.6, .8, .5)):
                    shot(d, c0 - Vector((cx, 0, 0)), .55)
        cols = 4 if len(shots) <= 8 else 6
        while len(shots) % cols:
            shots.append(np.full((tile, tile, 3), .3, F))
        rows = [np.concatenate(shots[i:i + cols], 1) for i in range(0, len(shots), cols)]
        save_png(np.concatenate(rows[::-1], 0), path)
        print("[G50] sheet", path)
        return path


def textured(mat, tex, col=(.55, .52, .5, 1)):
    """Shows a baked set (DirectX normals) in Blender. tex=None: grey clay."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    o, b = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], o.inputs[0])
    if not tex:
        b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = col, .6
        return
    t = {}
    for k in ("BC", "N", "ORM"):
        t[k] = nt.nodes.new("ShaderNodeTexImage")
        t[k].image = bpy.data.images.load(tex[k])
        t[k].image.alpha_mode = "CHANNEL_PACKED"
        t[k].image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
    sep, g = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeSeparateColor")
    inv, cb, nm = nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeNormalMap")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    for a, c in ((t["BC"].outputs[0], b.inputs["Base Color"]), (t["ORM"].outputs[0], sep.inputs[0]), (sep.outputs[1], b.inputs["Roughness"]),
                 (sep.outputs[2], b.inputs["Metallic"]), (t["N"].outputs[0], g.inputs[0]), (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]),
                 (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]), (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], b.inputs["Normal"])):
        nt.links.new(a, c)


def studio(sc):
    """Neutral grey, key / fill / rim."""
    sc.render.engine = "CYCLES"
    gpu(sc)
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"
    sc.render.image_settings.file_format = "PNG"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    bg, o, lp = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld"), nt.nodes.new("ShaderNodeLightPath")
    mxn = nt.nodes.new("ShaderNodeMix")
    mxn.data_type = "RGBA"
    c = [s for s in mxn.inputs if s.type == "RGBA"]
    c[0].default_value, c[1].default_value = (.30, .32, .36, 1), (.13, .13, .135, 1)
    nt.links.new(lp.outputs["Is Camera Ray"], mxn.inputs[0])
    nt.links.new([s for s in mxn.outputs if s.type == "RGBA"][0], bg.inputs[0])
    nt.links.new(bg.outputs[0], o.inputs[0])
    for loc, e, size, col in (((1.8, -3.0, 3.0), 95, 1.2, (1, .95, .88)), ((-3.0, -2.2, 1.4), 32, 2.5, (.85, .92, 1)), ((-1.2, 3.0, 2.8), 110, 1.0, (.95, .97, 1)),
                              ((2.6, 2.4, 1.6), 40, 1.5, (1, .95, .9))):
        l = bpy.data.lights.new("l", "AREA")
        l.energy, l.size, l.color = e, size, col
        ob = bpy.data.objects.new("l", l)
        sc.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def use_clip(arm, fbx, at=.5):
    """Poses arm like the clip's frame at `at` (0..1)."""
    sc = bpy.context.scene
    before = set(sc.objects)
    bpy.ops.import_scene.fbx(filepath=fbx)
    new = [o for o in sc.objects if o not in before]
    src = next(o for o in new if o.type == "ARMATURE")
    a, b = src.animation_data.action.frame_range
    sc.frame_set(int(round(a + (b - a) * at)))
    bpy.context.view_layer.update()
    want = {pb.name: src.matrix_world @ pb.matrix for pb in src.pose.bones}
    for pb in arm.pose.bones:  # parents first; the clips carry another rest pose, so copy where each bone points
        pb.rotation_mode = "QUATERNION"
        if pb.name in want:
            pb.matrix = want[pb.name]
            pb.scale = (1, 1, 1)
            if pb.parent:
                pb.location = (0, 0, 0)
            bpy.context.view_layer.update()
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()


LAMP_FBX = os.environ.get("G50_LAMP", r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\headlamp_v2\SM_Tool_Headlamp.fbx")


def _lamp(arm, lamp, cx):
    """SM_Tool_Headlamp on the head, for the pictures only."""
    if not os.path.exists(LAMP_FBX):
        print("[G50] no lamp mesh")
        return []
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=LAMP_FBX)
    x = Vector(lamp[1]).normalized()
    y = Vector(lamp[2]).cross(x).normalized()
    M = Matrix((x, y, x.cross(y))).transposed().to_4x4()
    M.translation = Vector(lamp[0]) + Vector((cx, 0, 0))
    new = [o for o in bpy.context.scene.objects if o not in before]
    for o in [o for o in new if o.parent is None]:
        w = M @ o.matrix_world
        o.parent, o.parent_type, o.parent_bone = arm, "BONE", PRE + "Head"
        bpy.context.view_layer.update()
        o.matrix_world = w
    return new
