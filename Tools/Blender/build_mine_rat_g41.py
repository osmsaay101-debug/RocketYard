"""G-41: the tunnel rat of the mine (SK_MineRat) - model, texture bake, rig and five clips, all procedural.

Run:   blender -b --factory-startup -P Tools/Blender/build_mine_rat_g41.py -- [mesh] [anim] [look] [preview]
         mesh     sculpts the rat as a distance field, lays fur strands on it, bakes them to a ~6.5k triangle mesh,
                  paints the small parts, writes T_MineRat_BC/_N/_ORM.png and the working file rat_model.blend
         anim     poses the rig (leg IK, sprung tail and ears) and writes SK_MineRat.fbx, two LOD files and Anim_MineRat_*.fbx
         look     contact sheet of the mesh;  preview = contact sheets of the clips too
       (no words = everything). It all lands in Tools/Blender/Work/g41/, which is not committed.

Units: the rat is built in centimetres facing +X, Z up, and scaled to metres for Blender.
ORM texture: R occlusion, G roughness, B glow mask (eyes) - there is no metal on a rat.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Work", "g41")
os.makedirs(OUT, exist_ok=True)
BLEND = os.path.join(OUT, "rat_model.blend")
RNG = np.random.default_rng(41)
TEX = 1024
STRIP = 232 / 1024          # bottom part of the texture that is painted, not baked (tail, eyes, teeth, claws, tufts)
VOXEL = 0.27
BODY_TRIS = 4560
RICH_PART = 0.58            # share of the body's triangles that goes to head, hands and feet
FPS = 30

# =====================================================================================================================
# 1. Small maths
# =====================================================================================================================


def A(*v):
    return np.array(v, float)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def step(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t)
    if t.ndim and t.ndim < max(np.ndim(a), np.ndim(b)) or (t.ndim and np.ndim(a) == 1 and np.ndim(b) == 1 and np.shape(a) == (3,)):
        t = t[..., None]
    return a + (b - a) * t


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def cone(x, a, b, ra, rb):
    """Tapered capsule"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab, ap = b - a, x - a
    t = np.clip(ap @ ab / max(float(ab @ ab), 1e-9), 0, 1)
    q = ap - t[:, None] * ab
    return np.sqrt((q * q).sum(1)) - (ra + (rb - ra) * t)


def ell(x, c, r, rot=None):
    """Ellipsoid, turned by the columns of `rot`"""
    q = x - np.asarray(c, float)
    if rot is not None:
        q = q @ rot
    r = np.asarray(r, float)
    k0 = np.sqrt(((q / r) ** 2).sum(1))
    k1 = np.sqrt(((q / (r * r)) ** 2).sum(1))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def polyline(x, pts):
    return np.min([cone(x, a, b, 0, 0) for a, b in zip(pts, pts[1:])], axis=0)


_K = unit(np.random.default_rng(7).normal(size=(60, 3)))
_P = np.random.default_rng(8).uniform(0, 6.28, 60)


def noise(x, size, seed=0):
    """Smooth noise around 0, about -1..1; `size` is the width of a blob in cm"""
    out, amp = 0.0, 1.0
    for o in range(2):
        k = (seed * 5 + o * 11) % 50
        s = slice(k, k + 7)
        out = out + amp * np.sin(x @ (_K[s].T * (math.pi / size * 2 ** o)) + _P[s] + seed).sum(1) / 3.2
        amp *= 0.5
    return out


def rgb(h):
    """#RRGGBB as linear colour"""
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def axis_rot(axis, deg):
    axis = unit(np.asarray(axis, float))
    a = math.radians(deg)
    K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def turn(pitch=0.0, yaw=0.0, roll=0.0):
    """Degrees. pitch + lifts the nose, yaw + turns to the rat's left (+Y), roll + leans to its right (-Y)"""
    return axis_rot((0, 0, 1), yaw) @ axis_rot((0, 1, 0), -pitch) @ axis_rot((1, 0, 0), roll)


# =====================================================================================================================
# 2. Joints (cm)
# =====================================================================================================================

TAIL = np.array([(-31, 0, 21.5), (-39, 0, 17.2), (-48, 0, 12.2), (-57.5, 0, 8.6), (-67, 0, 6.6), (-76, 0, 6.2), (-84.5, 0, 7.8), (-92, 0, 11.0)], float)
SHO, ELB, WRI, PALM, FTIP = A(11.5, 6.3, 18.5), A(6.2, 8.4, 11.2), A(12.6, 7.9, 3.9), A(15.2, 7.9, 1.5), A(19.4, 7.9, 0.9)
HIP, KNE, ANK, BALL, TTIP = A(-19, 6.6, 20), A(-9.8, 10.2, 13), A(-21.3, 9.3, 4.4), A(-11.8, 9.7, 1.6), A(-5.6, 9.9, 0.9)
EYE, EYE_R = A(30.4, 3.85, 23.1), 1.85
EARC = A(24.0, 6.9, 30.2)
EARX = unit(A(0.80, 0.50, 0.22))                       # the way the bowl of the ear looks
EARZ = unit(A(-0.30, 0.50, 1.0) - EARX * (A(-0.30, 0.50, 1.0) @ EARX))
EARY = np.cross(EARZ, EARX)
M = A(1, -1, 1)


def MOUTH(x):
    """Height of the mouth line"""
    return 15.9 - 0.10 * (x - 29)


# name: (parent, head, tail, radius at the head, radius at the tail) - the radii are the flesh the bone carries
BONES = {
    "root": (None, A(0, 0, 0), A(0, 10, 0), 0, 0),
    "Pelvis": ("root", A(-19, 0, 23.5), A(-10, 0, 26), 11.5, 11.5),
    "Spine1": ("Pelvis", A(-10, 0, 26), A(-1, 0, 25.5), 11.5, 11),
    "Spine2": ("Spine1", A(-1, 0, 25.5), A(8, 0, 23.5), 11, 9.5),
    "Chest": ("Spine2", A(8, 0, 23.5), A(16.5, 0, 22), 9.5, 7.5),
    "Neck": ("Chest", A(16.5, 0, 22), A(22.5, 0, 22), 7.5, 6),
    "Head": ("Neck", A(22.5, 0, 22), A(35, 0, 19.5), 6, 3),
    "Nose": ("Head", A(35, 0, 19), A(39.3, 0, 18.5), 1.5, 1.2),
    "Jaw": ("Head", A(27, 0, 15.6), A(35, 0, 13.2), 2.6, 1.5),
    "Ear_L": ("Head", A(23.6, 4.6, 26), EARC + EARZ * 4.6, 0.9, 1.0),
    "Whisk_L": ("Nose", A(35.3, 1.8, 17.4), A(35.3, 4.6, 17.6), 0.1, 0.1),
    "UpperArm_L": ("Chest", SHO, ELB, 4.4, 2.8),
    "ForeArm_L": ("UpperArm_L", ELB, WRI, 2.5, 1.3),
    "Hand_L": ("ForeArm_L", WRI, PALM, 1.3, 1.5),
    "Fingers_L": ("Hand_L", PALM, FTIP, 1.6, 1.6),
    "Thigh_L": ("Pelvis", HIP, KNE, 7.2, 4.2),
    "Shin_L": ("Thigh_L", KNE, ANK, 3.5, 1.7),
    "Foot_L": ("Shin_L", ANK, BALL, 1.6, 1.8),
    "Toes_L": ("Foot_L", BALL, TTIP, 1.9, 1.9),
}
for _n, _b in list(BONES.items()):
    if _n.endswith("_L"):
        BONES[_n[:-2] + "_R"] = (_b[0][:-2] + "_R" if _b[0].endswith("_L") else _b[0], _b[1] * M, _b[2] * M, _b[3], _b[4])
for _i in range(7):
    BONES[f"Tail{_i + 1}"] = (f"Tail{_i}" if _i else "Pelvis", TAIL[_i], TAIL[_i + 1], 0, 0)
NAMES = list(BONES)

# =====================================================================================================================
# 3. The sculpt: a distance field
# =====================================================================================================================


def digits(palm, tip, n, spread, r0, r1, out):
    """Every finger or toe: base, knuckle, tip, two radii"""
    for i in range(n):
        f = (i - (n - 1) / 2) / ((n - 1) / 2)
        long = 1 - 0.20 * f * f
        base = palm + A(0.2, f * spread * 0.45, 0.1)
        kn = palm + A((tip[0] - palm[0]) * 0.52 * long, f * spread * 0.85, 0.75)
        end = palm + A((tip[0] - palm[0]) * long, f * spread * 1.15 + out * 0.2, -0.65)
        yield base, kn, end, r0, r1


DIGITS = [list(digits(PALM, FTIP, 4, 1.9, 0.66, 0.50, 0.3)), list(digits(BALL, TTIP, 5, 2.35, 0.74, 0.56, 0.4))]


def bald(x):
    """0 furry .. 1 bare, scabby skin"""
    spots = ((A(-3, -9.5, 25.5), 6.2), (A(-23, 8.5, 28), 4.8), (A(13, 7.5, 25.5), 3.4), (A(-29, -3, 27), 3.0), (A(5, 4, 34.5), 2.6), (A(-14, -10.5, 17), 2.8))
    d = np.min([np.linalg.norm((x - c) * A(0.85, 1, 1.1), axis=1) - r for c, r in spots], axis=0)
    return 1 - step(d + noise(x, 2.4, 1) * 0.9, -0.5, 0.5)


SCARS = [  # across the left eye, over the snout, claw marks on the flank, an old cut on the haunch
    ([A(28.2, 2.8, 28.2), A(30.4, 4.4, 25.2), A(32.2, 4.9, 21.0), A(32.6, 4.8, 18.4)], 0.30),
    ([A(33.6, -2.8, 21.2), A(34.6, 0.2, 21.8), A(35.4, 2.6, 20.0)], 0.24),
    ([A(-7.5, -9.6, 30.5), A(-4.5, -11.2, 25.5), A(-3.5, -10.6, 20.5)], 0.34),
    ([A(-4.2, -9.6, 31), A(-1.4, -11.0, 26), A(-0.4, -10.4, 21.5)], 0.34),
    ([A(-1.0, -9.5, 30.6), A(1.6, -10.4, 26.4), A(2.6, -9.6, 22.8)], 0.30),
    ([A(-26.5, 7.0, 31), A(-22, 9.6, 27.5), A(-18.6, 10.8, 24)], 0.32),
]


def scar(x):
    """Ridge of the scar tissue 0..1, with stitch-like puckers"""
    out = np.zeros(len(x))
    for pts, w in SCARS:
        d = polyline(x, pts)
        near = d < 2
        if near.any():
            pucker = 0.75 + 0.25 * np.sin(x[near] @ A(1.3, 0.9, 4.2))
            out[near] = np.maximum(out[near], np.exp(-(d[near] / w) ** 2) * pucker)
    return out


def ear_field(x, left):
    s = A(1, 1, 1) if left else M
    q = np.stack([(x - EARC * s) @ (EARX * s), (x - EARC * s) @ (EARY * s), (x - EARC * s) @ (EARZ * s)], 1)
    wave = 0.35 * np.sin(q[:, 1] * 1.1 + (1 if left else 2.4)) * step(q[:, 2], -1, 4)
    q[:, 0] += 0.085 * np.minimum(q[:, 1] ** 2, 40) + 0.045 * np.minimum(q[:, 2] ** 2, 40) - 0.9 + wave   # bowl
    q[:, 1] *= 1 + 0.10 * np.clip(-q[:, 2], 0, 5)                                                         # narrower at the root
    d = ell(q, (0, 0, 0), (0.62, 4.3, 5.2))
    if left:   # torn: three bites out of the rim
        for cy, cz, r in ((2.9, 4.6, 1.75), (4.6, 1.2, 1.05), (-1.6, 5.6, 0.8)):
            d = smax(d, r - np.hypot(q[:, 1] - cy, q[:, 2] - cz), 0.25)
    else:
        d = smax(d, 0.75 - np.hypot(q[:, 1] + 2.6, q[:, 2] - 2.0), 0.2)
        d = smax(d, 0.95 - np.hypot(q[:, 1] - 1.2, q[:, 2] - 5.5), 0.25)
    return d


def head_field(q):
    h = ell(q, (25.6, 0, 22.4), (7.2, 5.5, 5.6))
    h = smin(h, cone(q, (28, 0, 21.2), (37.2, 0, 18.8), 4.7, 2.15), 2.0)
    h = smin(h, ell(q, (27.0, 3.7, 18.6), (4.8, 2.7, 3.3)), 1.6)                              # cheeks
    h = smin(h, ell(q, (35.2, 1.55, 17.6), (2.0, 1.55, 1.75)), 0.8)                           # whisker pads
    h = smin(h, ell(q, (38.4, 0, 19.0), (1.15, 1.35, 1.05)), 0.5)                             # nose
    h = smin(h, ell(q, (30.6, 3.3, 25.4), (3.1, 1.5, 1.0), axis_rot((0, 1, 0), 22)), 1.0)     # angry brows
    ball = np.linalg.norm(q - EYE, axis=1) - EYE_R
    h = smax(h, 0.12 - ball, 0.5)                                                             # eye sockets
    h = smin(h, np.hypot(ball - 0.1, (q - EYE) @ unit(A(0.45, 0.85, 0.12)) - 0.45) - 0.48, 0.5)   # lids
    h = smax(h, 0.36 - cone(q, (39.2, 0.62, 18.75), (38.0, 1.5, 18.9), 0, 0), 0.25)           # nostrils
    h = smax(h, 0.22 - cone(q, (39.9, 0, 18.6), (38.2, 0, 16.6), 0, 0), 0.25)                 # split lip
    gap = 0.17 * (q[:, 0] - 28.4)
    up = smax(h, MOUTH(q[:, 0]) + gap - q[:, 2], 0.5)
    jaw = cone(q, (26.8, 0, 15.8), (34.0, 0, 13.0), 3.3, 1.55)
    jaw = smax(jaw, q[:, 2] - (MOUTH(q[:, 0]) - gap), 0.5)
    jaw = smax(jaw, -ell(q, (32.2, 0, 14.9), (3.2, 1.15, 1.0)), 0.3)                          # hollow under the tongue
    jaw = smin(jaw, ell(q, (30.8, 0, 14.4), (3.4, 0.85, 0.75), axis_rot((0, 1, 0), 16)), 0.25)  # tongue
    return np.where(q[:, 0] > 28.4, np.minimum(up, jaw), smin(h, jaw, 1.2))


def field(x, fine=False):
    x = np.asarray(x, float)
    q = x.copy()
    q[:, 1] = np.abs(q[:, 1])
    # torso: arched back, hollow belly, narrow chest
    d = ell(q, (-19.5, 0, 23), (13, 8.8, 12.4))
    d = smin(d, ell(q, (-7, 0, 25.6), (13, 8.2, 12.0)), 5)
    d = smin(d, ell(q, (-4, 0, 18.6), (15, 7.6, 7.2)), 5)
    d = smin(d, ell(q, (9, 0, 21.6), (11, 7.2, 10.0)), 5)
    d = smin(d, cone(q, (10, 0, 23), (24, 0, 22.4), 8.0, 5.6), 4)
    d = smin(d, ell(q, (8.0, 3.6, 28.6), (5.0, 2.2, 3.4), axis_rot((0, 1, 0), 20)), 2.5)      # shoulder blades
    d = smin(d, ell(q, (-18, 6.2, 18.8), (9.6, 5.0, 9.8), axis_rot((0, 1, 0), 25)), 2.6)      # haunch
    d = smin(d, ell(q, (11, 5.6, 18.6), (5.0, 3.4, 7.0), axis_rot((0, 1, 0), -20)), 2.2)      # shoulder
    d = smin(d, cone(q, (-28, 0, 22), (-34, 0, 19.8), 5.0, 2.2), 4)                           # root of the tail
    # legs
    d = smin(d, cone(q, SHO, ELB, 4.0, 2.5), 2.0)
    d = smin(d, cone(q, ELB, WRI, 2.35, 1.15), 1.2)
    d = smin(d, ell(q, ELB + A(-0.9, 0.1, 0.2), (1.4, 1.2, 1.5)), 1.0)
    d = smin(d, cone(q, HIP, KNE, 6.6, 3.6), 2.4)
    d = smin(d, cone(q, KNE, ANK, 3.2, 1.35), 1.6)
    d = smin(d, ell(q, ANK + A(-1.0, 0, 0.1), (1.5, 1.15, 1.5)), 1.0)                         # heel
    # hands and feet
    d = smin(d, cone(q, WRI, PALM + A(0.2, 0, 0.1), 1.15, 1.25), 0.8)
    d = smin(d, ell(q, PALM, (1.6, 2.0, 1.1)), 0.8)
    d = smin(d, cone(q, ANK, BALL, 1.35, 1.35), 0.9)
    d = smin(d, ell(q, BALL, (2.1, 2.5, 1.15)), 0.9)
    low = q[:, 2] < 7
    if low.any():
        ql, dl = q[low], d[low]
        for hand in DIGITS:
            for base, kn, end, r0, r1 in hand:
                f = np.minimum(cone(ql, base, kn, r0, r0 * 0.92), cone(ql, kn, end, r0 * 0.92, r1))
                f = smin(f, np.linalg.norm(ql - kn, axis=1) - r0 * 1.22, 0.3)
                f = smin(f, np.linalg.norm(ql - end, axis=1) - r1 * 1.22, 0.3)                # finger pads
                dl = smin(dl, f, 0.35)
        d[low] = dl
    front = q[:, 0] > 12
    if front.any():
        d[front] = smin(d[front], head_field(q[front]), 3.0)
        for left in (True, False):
            near = front & ((x[:, 1] > 0) == left)
            if near.any():
                d[near] = smin(d[near], ear_field(x[near], left), 0.9)
    if fine:
        b = bald(x)
        ribs = (np.abs(np.sin((x[:, 0] + 0.016 * (x[:, 2] - 20) ** 2 + 0.25 * noise(x, 5, 2)) * 1.15)) ** 0.6 * 1.6 - 1.0) * step(x[:, 2], 14, 18) * step(-x[:, 2], -31, -27) * step(-x[:, 0], -14, -8) * step(x[:, 0], -14, -8)
        d = d - 0.22 * b * ribs - 0.24 * scar(x) + 0.10 * b - 0.07 * b * noise(x, 0.9, 3)
        paw = step(-x[:, 2], -5, -2.5)
        d = d + 0.05 * paw * np.sin(x[:, 0] * 8.5 + 0.7 * np.sin(x[:, 1] * 3))                # creases over the knuckles
    return d


def gradient(x, eps=0.08):
    return np.stack([field(x + e) - field(x - e) for e in np.eye(3) * eps], 1) / (2 * eps)


def compact(v, tri):
    used = np.unique(tri)
    back = np.full(len(v), -1)
    back[used] = np.arange(len(used))
    return v[used], back[tri]


def components(n, pairs):
    """Smallest index reachable from every node"""
    comp = np.arange(n)
    while True:
        new = comp.copy()
        np.minimum.at(new, pairs[:, 0], comp[pairs[:, 1]])
        np.minimum.at(new, pairs[:, 1], comp[pairs[:, 0]])
        new = new[new]
        if (new == comp).all():
            return comp
        comp = new


def surface(f, lo, hi, voxel):
    """Iso-surface: (vertices, triangles); only the blocks near the skin are evaluated at full resolution"""
    import openvdb
    lo, hi = np.array(lo, float), np.array(hi, float)
    c = voxel * 4
    n = np.ceil((hi - lo) / c).astype(int) + 1
    ijk = np.stack(np.meshgrid(*[np.arange(v) for v in n], indexing="ij"), -1).reshape(-1, 3)
    val = f(lo + ijk * c)
    near = np.abs(val) < c * 2.2
    m = n * 4
    grid = np.repeat(np.repeat(np.repeat(np.sign(val.reshape(n)) * voxel * 3, 4, 0), 4, 1), 4, 2).astype(np.float32)
    grid = np.roll(grid, (-2, -2, -2), (0, 1, 2))
    off = np.stack(np.meshgrid(*[np.arange(-2, 2)] * 3, indexing="ij"), -1).reshape(-1, 3)
    fine = (ijk[near][:, None] * 4 + off[None]).reshape(-1, 3)
    fine = fine[((fine >= 0) & (fine < m)).all(1)]
    vals = np.concatenate([f(lo + part * voxel) for part in np.array_split(fine, max(1, len(fine) // 200000))])
    grid[fine[:, 0], fine[:, 1], fine[:, 2]] = np.clip(vals, -voxel * 3, voxel * 3)
    g = openvdb.FloatGrid(voxel * 3)
    g.copyFromArray(grid)
    v, t, q = g.convertToPolygons(0.0, 0.0)
    tri = np.concatenate([t.reshape(-1, 3), q[:, [0, 1, 2]], q[:, [0, 2, 3]]]).astype(int)
    comp = components(len(v), np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]]]))
    keep = np.bincount(comp[tri[:, 0]]).argmax()                    # biggest part only
    return compact(lo + v * voxel, tri[comp[tri[:, 0]] == keep])


def outward(v, tri):
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    return tri if (np.cross(a, b) * c).sum() > 0 else tri[:, ::-1]


# =====================================================================================================================
# 4. Weights, colours, fur
# =====================================================================================================================

SKINNED = [n for n in NAMES if BONES[n][3] > 0.5]


def bone_weights(x, k=1.3):
    d = np.stack([cone(x, *BONES[n][1:]) for n in SKINNED], 1)
    col = {n: i for i, n in enumerate(SKINNED)}
    y = x[:, 1]
    for n, i in col.items():
        if n.endswith("_L"):
            d[:, i] += np.clip(-y, 0, None) * 4
        if n.endswith("_R"):
            d[:, i] += np.clip(y, 0, None) * 4
    low = (x[:, 0] > 27.4) & (x[:, 2] < MOUTH(x[:, 0]))
    d[:, col["Jaw"]] += np.where(low, -3, 4 + np.clip(27.4 - x[:, 0], 0, 9))
    d[:, col["Nose"]] += np.clip(36.4 - x[:, 0], -0.8, 9) * 2 + np.where(low, 6, 0)
    for side, n in ((True, "Ear_L"), (False, "Ear_R")):
        s = A(1, 1, 1) if side else M
        d[:, col[n]] = np.where((y > 0) == side, ear_field(x, side) + np.clip(-3.4 - (x - EARC * s) @ (EARZ * s), 0, 9) * 2 - 1.0, 30)
    for hand, fore in (("Hand", "Fingers"), ("Foot", "Toes")):
        for s in "LR":
            d[:, col[f"{hand}_{s}"]] += np.clip(x[:, 2] - (5.5 if hand == "Hand" else 6.5), 0, 20) * 2
            d[:, col[f"{fore}_{s}"]] += np.clip(x[:, 2] - 3, 0, 20) * 3
    w = np.exp(-(d - d.min(1, keepdims=True)) / k)
    w[w < 0.02] = 0
    return w / w.sum(1, keepdims=True)


def by_bone(x, table, k=1.3):
    """Weighted blend of a value per bone"""
    return bone_weights(x, k) @ np.array([table[b.split("_")[0]] for b in SKINNED], float)


def ears(x):
    return np.minimum(ear_field(x, True), ear_field(x, False))


def eye_dist(x):
    return np.linalg.norm(np.stack([x[:, 0], np.abs(x[:, 1]), x[:, 2]], 1) - EYE, axis=1)


def fur_mask(x):
    """How much fur grows here, 0..1"""
    ay = np.abs(x[:, 1])
    m = 1 - bald(x)
    m *= np.maximum(step(x[:, 2], 3.6, 6.2), (ay < 4.5) * 1.0)                                # hands and feet stay bare
    m *= 1 - step(x[:, 0], 35.8, 37.6)
    up = np.maximum((x - EARC) @ EARZ, (x - EARC * M) @ (EARZ * M))
    m *= 1 - step(-ears(x), -0.5, -0.1) * step(up, -4.2, -2.6)
    m *= step(eye_dist(x), EYE_R + 0.5, EYE_R + 1.1)
    m *= 1 - step(x[:, 0], 29, 30) * step(1.1 - np.abs(x[:, 2] - MOUTH(x[:, 0])), -0.4, 0.2)  # lips
    m *= 1 - step(-x[:, 0], 32.5, 34)
    return m * (1 - 0.95 * step(scar(x), 0.25, 0.6))


def fur_colour(x):
    """Coat colour in linear space: sooty back, rusty flanks, dirty pale belly and muzzle, greasy dark blotches"""
    c = mix(rgb("#3A302B"), rgb("#6E5642"), step(37 - x[:, 2] + 2.5 * noise(x, 7, 2), 2.0, 13))
    c = mix(c, rgb("#9A8468"), 0.8 * step(17 - x[:, 2] + 1.5 * noise(x, 4, 4), 0, 6))
    c = mix(c, rgb("#8B7358"), 0.7 * step(x[:, 0], 29, 35) * step(23 - x[:, 2], 0, 4))
    return mix(c, rgb("#2B2320"), 0.55 * step(noise(x, 5.5, 5), 0.35, 1.0))


def skin_colour(x):
    c = mix(rgb("#AA7464"), rgb("#7D4B43"), 0.6 * step(noise(x, 1.6, 6), -0.2, 1.0))
    c = mix(c, rgb("#C9938A"), step(x[:, 0], 37, 38.2))
    c = mix(c, rgb("#6A4A40"), 0.55 * step(2.2 - x[:, 2] + 0.5 * noise(x, 1.2, 7), 0, 2.0) + 0.22 * step(noise(x, 3.2, 3), -0.3, 0.9) + 0.10)                    # mine dirt on the soles
    c = mix(c, rgb("#D7A79C"), 0.85 * step(scar(x), 0.2, 0.7))
    c = mix(c, rgb("#6B2A22"), 0.75 * step(noise(x, 1.1, 9), 0.75, 1.15) * bald(x))                                  # scabs
    veins = step(np.abs(noise(x, 1.5, 4)), 0.0, 0.12)
    c = mix(c, mix(rgb("#6A3230"), rgb("#9C6058"), veins), 0.75 * step(-ears(x), -0.4, 0.0) * (x[:, 2] > 25.5))
    mouth = (x[:, 0] > 28) * step(1.6 + 0.17 * (x[:, 0] - 28.4) - np.abs(x[:, 2] - MOUTH(x[:, 0])), 0.9, 1.5) * step(2.6 - np.abs(x[:, 1]), 0, 0.8)
    c = mix(c, rgb("#5A1F20"), 0.9 * mouth)
    return mix(c, rgb("#7C2F2C"), 1 - step(eye_dist(x), EYE_R + 0.1, EYE_R + 0.8))                                   # sore eyelids


FLOW = {"Pelvis": (-1, 0, -0.35), "Spine1": (-1, 0, -0.30), "Spine2": (-1, 0, -0.32), "Chest": (-1, 0, -0.40), "Neck": (-1, 0, -0.18), "Head": (-1, 0, 0.10),
        "Nose": (-1, 0, 0.2), "Jaw": (-1, 0, -0.1), "Ear": (0.1, 0, 1), "UpperArm": (-0.8, 0, -0.9), "ForeArm": (0.1, 0, -1), "Hand": (0.6, 0, -0.7), "Fingers": (1, 0, 0),
        "Thigh": (-0.45, 0, -1), "Shin": (-0.75, 0, -0.75), "Foot": (0.6, 0, -0.6), "Toes": (1, 0, 0)}
LONG = {"Pelvis": 3.3, "Spine1": 3.2, "Spine2": 3.2, "Chest": 3.4, "Neck": 3.4, "Head": 1.7, "Nose": 0.6, "Jaw": 1.1, "Ear": 0.9, "UpperArm": 2.5, "ForeArm": 1.5,
        "Hand": 0.7, "Fingers": 0.5, "Thigh": 3.2, "Shin": 1.7, "Foot": 0.7, "Toes": 0.5}


def flow_at(x, n):
    """Direction the hair lies in, and its length"""
    f = by_bone(x, FLOW, 2.5)
    f[:, 1] += 0.35 * np.sign(x[:, 1]) * step(x[:, 0], 14, 24)                    # the ruff fans out
    f += 0.42 * np.stack([noise(x, 6, 3), noise(x, 6, 6), noise(x, 6, 8)], 1)
    f += 0.30 * np.stack([noise(x, 1.6, 2), noise(x, 1.6, 5), noise(x, 1.6, 7)], 1)
    f -= (f * n).sum(1, keepdims=True) * n
    return unit(f), by_bone(x, LONG, 2.5) * (1 - 0.55 * step(x[:, 0], 29, 35))


def strands(v, tri, count):
    """Greasy locks lying on the skin, drawn as little roofs: vertices, quads, colours"""
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    mid = (a + b + c) / 3
    dens = area * (1 + 1.3 * step(mid[:, 0], 18, 27)) * fur_mask(mid)
    pick = RNG.choice(len(tri), count, p=dens / dens.sum())
    r1, r2 = np.sqrt(RNG.random((count, 1))), RNG.random((count, 1))
    p = a[pick] * (1 - r1) + b[pick] * r1 * (1 - r2) + c[pick] * r1 * r2
    n = unit(gradient(p, 0.5))
    flow, long = flow_at(p, n)
    flow = unit(flow + RNG.normal(size=(count, 3)) * 0.13)
    L = long * RNG.uniform(0.65, 1.25, count) * (0.55 + 0.45 * fur_mask(p))
    W = (0.17 + 0.115 * long) * RNG.uniform(0.6, 1.35, count)
    lift = (0.10 + 0.085 * long) * RNG.uniform(0.6, 1.5, count)
    curl = RNG.normal(size=count) * 0.20
    base = fur_colour(p) * RNG.uniform(0.72, 1.25, (count, 1)) * np.exp(0.16 * noise(p, 1.5, 8))[:, None]
    V, C = [], []
    for t, wide, high, tone in ((0.0, 0.55, 0.15, 0.50), (0.33, 1.0, 0.85, 0.85), (0.70, 0.72, 1.0, 1.12), (1.0, 0.06, 0.65, 1.45)):
        side = unit(np.cross(n, flow))
        q = p + flow * (L * t)[:, None] + side * (curl * L * t * t)[:, None]
        g = unit(gradient(q, 0.5))
        q = q - g * field(q)[:, None]
        for s, up in ((-1, -0.30), (0, 0.16), (1, -0.30)):
            V.append(q + side * (s * W * wide * 0.5)[:, None] + g * (lift * high + up * W * wide)[:, None])
            C.append(base * tone * (1.12 if s == 0 else 0.80))
    V, C = np.stack(V, 1).reshape(-1, 3), np.stack(C, 1).reshape(-1, 3)
    quads = np.array([(k, k + 3, k + 4, k + 1) for i in range(3) for k in (i * 3, i * 3 + 1)])
    return V, (np.arange(count)[:, None, None] * 12 + quads[None]).reshape(-1, 4), C


def make_mesh(name, v, faces):
    """v in cm -> smooth Blender object in metres"""
    me = bpy.data.meshes.new(name)
    faces = np.asarray(faces)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", (np.asarray(v) / 100).astype(np.float32).reshape(-1))
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.reshape(-1).astype(np.int32))
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, faces.shape[1], dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def point_colours(ob, name, rgb3):
    a = ob.data.attributes.new(name, "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.concatenate([rgb3, np.ones((len(rgb3), 1))], 1).astype(np.float32).reshape(-1))


# =====================================================================================================================
# 5. Game mesh: body from the field, small parts by hand
# =====================================================================================================================

RICH = {"Head": 1.0, "Nose": 1.0, "Jaw": 1.0, "Ear": 0.75, "Hand": 1.0, "Fingers": 1.0, "Foot": 0.8, "Toes": 1.0, "ForeArm": 0.35, "Shin": 0.3,
        "Pelvis": 0, "Spine1": 0, "Spine2": 0, "Chest": 0, "Neck": 0.1, "UpperArm": 0.1, "Thigh": 0}


def low_body(hv, ht):
    """Decimates the sculpt; head, hands and feet keep more triangles"""
    rich = by_bone(hv, RICH).round(1)
    ob = make_mesh("low", hv, ht)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio, m.vertex_group = BODY_TRIS / len(ht), "keep"
    m.vertex_group_factor = 1.0
    lo, hi = -0.5, 0.5
    for _ in range(7):                                    # search the weighting that gives RICH_PART of the triangles to them
        tilt = (lo + hi) / 2
        ob.vertex_groups.clear()
        g = ob.vertex_groups.new(name="keep")
        for val in np.unique(rich):
            g.add(np.nonzero(rich == val)[0].tolist(), float(0.5 + tilt * (val - 0.5)), "REPLACE")
        ob.data.update()
        ob.update_tag()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        v = np.array([p.co for p in me.vertices], float) * 100
        t = np.array([p.vertices for p in me.polygons if len(p.vertices) == 3])
        part = (by_bone(v[t].mean(1), RICH) > 0.5).mean()
        if abs(part - RICH_PART) < 0.02:
            break
        lo, hi = (tilt, hi) if part > RICH_PART else (lo, tilt)
    bpy.data.objects.remove(ob)
    for _ in range(3):                                    # back to the sculpt, half sunk into the fur
        g = gradient(v)
        v = v - ((field(v) - 0.22 * fur_mask(v)) / np.maximum((g * g).sum(1), 0.3))[:, None] * g * 0.8
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    v, t = compact(v, t[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-5])
    r = by_bone(v[t].mean(1), RICH)
    print(f"[RAT] body {len(t)} triangles, {(r > 0.5).sum()} of them in head, hands and feet")
    return v, outward(v, t)


def smooth_weights(w, tri, rounds):
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    many = np.maximum(np.bincount(e[:, 0], minlength=len(w)), 1)[:, None]
    for _ in range(rounds):
        s = np.zeros_like(w)
        np.add.at(s, e[:, 0], w[e[:, 1]])
        w = 0.5 * w + 0.5 * s / many
    return w


def limit4(w):
    cut = np.sort(w, 1)[:, -4][:, None]
    w = np.where((w >= cut) & (w > 0.015), w, 0)
    return w / w.sum(1, keepdims=True)


def charts(v, t, w):
    """Chart number per face: head / body / legs / paws / ears, each cut into two open shells"""
    mid, n = v[t].mean(1), unit(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]))
    part = {"Pelvis": 0, "Spine1": 0, "Spine2": 0, "Chest": 0, "Neck": 0, "Head": 1, "Nose": 1, "Jaw": 2, "Ear_L": 3, "Ear_R": 4}
    for k, b in enumerate(("UpperArm", "ForeArm", "Hand", "Fingers")):
        part[b + "_L"], part[b + "_R"] = (5, 6) if k < 2 else (7, 8)
    for k, b in enumerate(("Thigh", "Shin", "Foot", "Toes")):
        part[b + "_L"], part[b + "_R"] = (9, 10) if k < 2 else (11, 12)
    lab = np.array([part[SKINNED[i]] for i in w[t].mean(1).argmax(1)])
    s = np.sign(mid[:, 1])
    side = np.where(lab <= 1, mid[:, 1] > 0, n[:, 2] > 0.1)                        # halves of body and head; top and bottom of jaw and paws
    side = np.where(lab == 3, n @ EARX > 0, np.where(lab == 4, n @ (EARX * M) > 0, side))
    side = np.where(np.isin(lab, (5, 6, 9, 10)), n[:, 1] * s > 0, side)            # outer and inner half of the legs
    key = lab * 2 + side.astype(int)
    # face neighbours
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
    f = np.tile(np.arange(len(t)), 3)
    order = np.lexsort((e[:, 1], e[:, 0]))
    e, f = e[order], f[order]
    same = (e[1:] == e[:-1]).all(1)
    pairs = np.stack([f[:-1][same], f[1:][same]], 1)
    both = np.concatenate([pairs, pairs[:, ::-1]])
    for _ in range(6):
        votes = np.zeros((len(t), 26))
        np.add.at(votes, (both[:, 0], key[both[:, 1]]), 1)
        votes[np.arange(len(t)), key] += 0.6
        key = votes.argmax(1)
    for _ in range(40):                                   # swallow crumbs
        comp = components(len(t), pairs[key[pairs[:, 0]] == key[pairs[:, 1]]])
        small = np.bincount(comp, minlength=len(t))[comp] < 30
        votes = np.zeros((len(t), 26))
        ok = small[both[:, 0]] & ~small[both[:, 1]]
        np.add.at(votes, (both[ok, 0], key[both[ok, 1]]), 1)
        move = votes.sum(1) > 0
        if not move.any():
            break
        key[move] = votes[move].argmax(1)
    return comp


class Bits:
    """Collects the small parts: vertices, triangles, uv per corner, weights per vertex"""

    def __init__(self):
        self.v, self.t, self.uv, self.w, self.n = [], [], [], [], 0

    def add(self, v, t, uv, bone):
        v, t = np.asarray(v, float), np.asarray(t, int)
        self.v.append(v)
        self.t.append(t + self.n)
        self.uv.append(np.asarray(uv, float)[t])
        w = np.zeros((len(v), len(NAMES)))
        if isinstance(bone, str):
            w[:, NAMES.index(bone)] = 1
        else:
            w[:] = bone
        self.w.append(w)
        self.n += len(v)

    def all(self):
        return [np.concatenate(q) for q in (self.v, self.t, self.uv, self.w)]


# texture strip, in pixels from the bottom left: x0, y0, x1, y1
BOX = {"tail": (2, 118, 1022, 230), "eye_l": (2, 2, 112, 112), "eye_r": (116, 2, 226, 112), "teeth": (232, 4, 360, 112), "claw": (368, 4, 432, 112),
       "whisk": (440, 4, 472, 112), "tuft": (480, 4, 1020, 112)}


def in_box(name, u, v):
    x0, y0, x1, y1 = BOX[name]
    return np.stack([(x0 + 1 + np.asarray(u) * (x1 - x0 - 2)) / TEX, (y0 + 1 + np.asarray(v) * (y1 - y0 - 2)) / TEX], -1)


def tail_curve(n):
    """Points and bone parameter along the rest tail"""
    seg, out = np.linspace(0, 7, n), []
    for s in seg:
        i = min(int(s), 6)
        f = s - i
        p0, p1, p2, p3 = TAIL[max(i - 1, 0)], TAIL[i], TAIL[i + 1], TAIL[min(i + 2, 7)]
        out.append(0.5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (3 * p1 - p0 - 3 * p2 + p3) * f ** 3))
    return np.array(out), seg


def add_tail(bits, rings=21, sides=8):
    p, seg = tail_curve(rings)
    tan = unit(np.gradient(p, axis=0))
    V, UV, W = [], [], []
    for i in range(rings):
        f = seg[i] / 7
        radius = 2.15 * (1 - f) ** 1.25 + 0.42 + 0.25 * np.exp(-f * 14)
        side = A(0, 1, 0)
        up = np.cross(tan[i], side)
        up = up if up[2] > 0 else -up
        w = np.zeros(len(NAMES))
        c = np.clip(seg[i] - 0.5, 0, 6)
        k = min(int(c), 5)
        g = float(step(c - k, 0.0, 1.0))
        w[NAMES.index(f"Tail{k + 1}")] += 1 - g
        w[NAMES.index(f"Tail{k + 2}")] += g
        if seg[i] < 0.6:
            w *= seg[i] / 0.6
            w[NAMES.index("Pelvis")] += 1 - seg[i] / 0.6
        for j in range(sides + 1):
            a = 2 * math.pi * j / sides + math.pi          # the seam runs along the underside
            V.append(p[i] + radius * (up * math.cos(a) + side * math.sin(a)))
            UV.append((f, j / sides))
            W.append(w)
    T = []
    for i in range(rings - 1):
        for j in range(sides):
            a = i * (sides + 1) + j
            b = a + sides + 1
            T += [(a, b, b + 1), (a, b + 1, a + 1)]
    V.append(p[-1] + tan[-1] * 0.8)
    UV.append((1, 0.5))
    W.append(W[-1])
    T += [((rings - 1) * (sides + 1) + j, len(V) - 1, (rings - 1) * (sides + 1) + j + 1) for j in range(sides)]
    V, T, UV = np.array(V), np.array(T), np.array(UV)
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    if (n * (V[T].mean(1) - p[T[:, 0] // (sides + 1)])).sum() < 0:
        T = T[:, ::-1]
    bits.add(V, T, in_box("tail", UV[:, 0], UV[:, 1]), np.array(W))


def add_eye(bits, left, segs=12, rings=4):
    m = A(1, 1, 1) if left else M
    c, out = EYE * m, unit(A(0.55, 0.80, 0.16)) * m
    s = unit(np.cross(A(0, 0, 1), out))
    u = np.cross(out, s)
    V, UV = [c + out * EYE_R], [(0.5, 0.5)]
    for i in range(1, rings + 1):
        a, r = math.radians(100) * i / rings, 0.5 * i / rings
        for j in range(segs):
            b = 2 * math.pi * j / segs
            V.append(c + EYE_R * (math.cos(a) * out + math.sin(a) * (math.cos(b) * s + math.sin(b) * u)))
            UV.append((0.5 + r * math.cos(b), 0.5 + r * math.sin(b)))
    T = [(0, 1 + j, 1 + (j + 1) % segs) for j in range(segs)]
    for i in range(rings - 1):
        for j in range(segs):
            a, b = 1 + i * segs + j, 1 + i * segs + (j + 1) % segs
            T += [(a, a + segs, b + segs), (a, b + segs, b)]
    UV = np.array(UV)
    bits.add(V, T, in_box("eye_l" if left else "eye_r", UV[:, 0], UV[:, 1]), "Head")


def tube(points, radii, sides, flat=1.0, across=(0, 1, 0), cap=False):
    """Little solid tube: vertices, triangles, uv (u round, v along)"""
    points, across = np.asarray(points, float), np.asarray(across, float)
    tan = unit(np.gradient(points, axis=0))
    V, UV, T = [], [], []
    for i, p in enumerate(points):
        s = unit(across - tan[i] * (across @ tan[i]))
        u = np.cross(tan[i], s)
        for j in range(sides):
            a = 2 * math.pi * (j + 0.5) / sides
            V.append(p + radii[i] * (math.cos(a) * s + flat * math.sin(a) * u))
            UV.append((0.5 + 0.5 * math.cos(a), i / (len(points) - 1)))
    for i in range(len(points) - 1):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            T += [(a, b, b + sides), (a, b + sides, a + sides)]
    if cap:
        a = len(V) - sides
        T += [(a, a + k, a + k + 1) for k in range(1, sides - 1)]
    return V, T, np.array(UV)


def add_teeth(bits):
    for y in (0.72, -0.72):
        for which, pts, radii, flat in (
                ("Head", [A(34.9, y * 0.95, 17.4), A(36.6, y, 15.9), A(37.0, y * 0.95, 13.9), A(36.2, y * 0.85, 11.9 + 0.35 * (y > 0))], [0.72, 0.74, 0.70, 0.60], 0.62),
                ("Jaw", [A(32.6, y * 0.8, 12.9), A(34.4, y * 0.8, 14.0), A(35.1, y * 0.72, 15.7)], [0.55, 0.56, 0.46], 0.6)):
            V, T, UV = tube(pts, radii, 6, flat, cap=True)
            UV[:, 0] = UV[:, 0] * 0.47 + (0.02 if (y > 0) == (which == "Head") else 0.51)
            bits.add(V, T, in_box("teeth", UV[:, 0], UV[:, 1]), which)


def add_claws(bits):
    for hand, bone, size in ((DIGITS[0], "Fingers", 1.45), (DIGITS[1], "Toes", 1.75)):
        for m, s in ((A(1, 1, 1), "L"), (M, "R")):
            for base, kn, end, r0, r1 in hand:
                f = unit((end - kn) * A(1, 1, 0))
                pts = [end + A(0, 0, 0.28) + f * 0.1, end + f * (0.55 * size) + A(0, 0, 0.30), end + f * size + A(0, 0, -0.55)]
                V, T, UV = tube(np.array(pts) * m, [0.34, 0.26, 0.03], 4)
                bits.add(V, T[:8] + T[8::2], in_box("claw", UV[:, 0], UV[:, 1]), f"{bone}_{s}")


def add_whiskers(bits):
    r = np.random.default_rng(3)
    for m, s in ((A(1, 1, 1), "L"), (M, "R")):
        for k in range(7):
            base = A(35.6 - 0.45 * (k % 3), 2.55, 18.3 - 0.42 * k + 0.2 * (k % 2))
            d = unit(A(0.10 - 0.16 * (k % 3) + r.uniform(-0.1, 0.1), 1, 0.42 - 0.15 * k + r.uniform(-0.06, 0.06)))
            L = r.uniform(7.5, 11.0)
            pts = [base - d * 0.6, base + d * L * 0.36 + A(0, 0, 0.25), base + d * L * 0.70 + A(-0.5, 0, 0.15), base + d * L + A(-1.7, 0, -0.75)]
            V, T, UV = tube(np.array(pts) * m, [0.085, 0.072, 0.05, 0.015], 3, across=(1, 0, 0.1))
            bits.add(V, T, in_box("whisk", UV[:, 0], UV[:, 1]), f"Whisk_{s}")


def add_tufts(bits, v, t, w):
    """Solid little locks that break the outline"""
    n = np.zeros_like(v)
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    for k in range(3):
        np.add.at(n, t[:, k], fn)
    n = unit(n)
    X, Y, Z = v[:, 0], np.abs(v[:, 1]), v[:, 2]
    want = (  # where, how many, length, how far they stand off
        ((np.abs(X - 18) < 5) & (Z > 20), 26, 4.8, 0.36),                                    # ruff
        ((np.abs(X - 23.5) < 3) & (Z < 21) & (Y > 3), 14, 3.4, 0.28),                        # cheeks
        ((Y < 2.2) & (Z > 31) & (X > -27) & (X < 14), 24, 4.2, 0.55),                        # crest along the back
        ((np.abs(X + 1) < 14) & (Z < 14.5) & (Y < 5), 22, 3.6, 0.5),                         # belly
        ((X < 8.2) & (X > 3) & (Z < 15) & (Z > 8.5) & (Y > 6), 10, 2.8, 0.5),                # elbows
        ((X < -20) & (Z > 8) & (Z < 24) & (Y > 5), 24, 4.0, 0.36),                            # haunches
        ((X < -28) & (Z > 15), 14, 3.6, 0.35),                                               # tail root
        ((Y > 8.5) & (Z > 16), 12, 3.4, 0.26),                                               # flanks
    )
    furry = fur_mask(v) > 0.75
    used = []
    for test, count, size, rise in want:
        idx = np.nonzero(test & furry)[0]
        RNG.shuffle(idx)
        got = 0
        for i in idx:
            if got == count:
                break
            if used and np.linalg.norm(v[used] - v[i], axis=1).min() < 1.6:
                continue
            used.append(i)
            got += 1
            p, nn = v[i], n[i]
            f = unit(flow_at(v[i:i + 1], n[i:i + 1])[0][0] + RNG.normal(size=3) * 0.15)
            s = unit(np.cross(nn, f))
            L = size * RNG.uniform(0.75, 1.25)
            wd = L * RNG.uniform(0.10, 0.17)
            mid = p + f * L * 0.5 + nn * L * rise * 0.36
            tip = p + f * L + nn * L * rise * 0.30 + s * RNG.uniform(-0.2, 0.2) * L - A(0, 0, 0.10 * L)
            root = p - f * L * 0.16 - nn * 0.45                                          # the root sinks into the coat
            V = np.array([root - s * wd * 0.45, root + nn * wd * 0.25, root + s * wd * 0.45, mid - s * wd - nn * 0.15, mid + nn * wd * 0.5, mid + s * wd - nn * 0.1, tip])
            T = np.array([(0, 4, 1), (0, 3, 4), (1, 5, 2), (1, 4, 5), (3, 6, 4), (4, 6, 5), (5, 6, 3), (2, 3, 0), (2, 5, 3)])
            if (np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]) * (V[T].mean(1) - V.mean(0))).sum() < 0:
                T = T[:, ::-1]
            tone = float(np.clip(fur_colour(p[None])[0].mean() / 0.20, 0, 1))                # the strip runs from dark to pale
            u0 = np.clip(tone * 0.86 + RNG.uniform(-0.06, 0.06), 0, 0.86)
            u = np.array([0, 0.5, 1, 0.12, 0.5, 0.88, 0.5]) * 0.13 + u0
            bits.add(V, T, in_box("tuft", u, [0, 0, 0, 0.5, 0.5, 0.5, 1]), w[i])
    print("[RAT] tufts", len(used))


# =====================================================================================================================
# 6. Texture: bake + painted strip
# =====================================================================================================================


def nodes(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    return nt.nodes.new, nt.links.new


def high_material():
    """Emits the colour, or occlusion + roughness; the diffuse half carries pores and folds for the normal bake"""
    m = bpy.data.materials.new("high")
    new, L = nodes(m)
    out, emit, mode, bsdf = new("ShaderNodeOutputMaterial"), new("ShaderNodeEmission"), new("ShaderNodeMixShader"), new("ShaderNodeBsdfDiffuse")
    col, mask = new("ShaderNodeAttribute"), new("ShaderNodeAttribute")
    col.attribute_name, mask.attribute_name = "Col", "Mask"
    sep, comb, ao = new("ShaderNodeSeparateColor"), new("ShaderNodeCombineColor"), new("ShaderNodeAmbientOcclusion")
    ao.samples = 12
    ao.inputs["Distance"].default_value = 0.035
    pick = new("ShaderNodeMix")
    pick.data_type, pick.name, mode.name = "RGBA", "pick", "mode"
    geo, pores, folds = new("ShaderNodeNewGeometry"), new("ShaderNodeTexVoronoi"), new("ShaderNodeTexNoise")
    pores.inputs["Scale"].default_value = 420
    folds.inputs["Scale"].default_value = 160
    add, mul = new("ShaderNodeMath"), new("ShaderNodeMath")
    add.operation, mul.operation = "ADD", "MULTIPLY"
    bump = new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.0012
    two = [s for s in pick.inputs if s.type == "RGBA"]
    L(mask.outputs["Color"], sep.inputs[0])
    L(ao.outputs["AO"], comb.inputs[0])
    L(sep.outputs[0], comb.inputs[1])
    L(col.outputs["Color"], two[0])
    L(comb.outputs[0], two[1])
    L(next(s for s in pick.outputs if s.type == "RGBA"), emit.inputs[0])
    L(geo.outputs["Position"], pores.inputs["Vector"])
    L(geo.outputs["Position"], folds.inputs["Vector"])
    L(pores.outputs["Distance"], add.inputs[0])
    L(folds.outputs[0], add.inputs[1])
    L(add.outputs[0], mul.inputs[0])
    L(sep.outputs[1], mul.inputs[1])
    L(mul.outputs[0], bump.inputs["Height"])
    L(bump.outputs[0], bsdf.inputs["Normal"])
    L(emit.outputs[0], mode.inputs[1])
    L(bsdf.outputs[0], mode.inputs[2])
    L(mode.outputs[0], out.inputs[0])
    return m


def gpu(sc):
    sc.render.engine = "CYCLES"
    pr = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            pr.compute_device_type = kind
            pr.get_devices()
        except Exception:  # noqa: BLE001  a kind this build does not know
            continue
        if any(d.type == kind for d in pr.devices):
            for d in pr.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            return kind
    return "CPU"


def bake(low, highs):
    sc = bpy.context.scene
    print("[RAT] baking on", gpu(sc))
    mat = bpy.data.materials.new("bake_low")
    node = nodes(mat)[0]("ShaderNodeTexImage")
    mat.node_tree.nodes.active = node
    low.data.materials.append(mat)
    hm = high_material()
    bpy.ops.object.select_all(action="DESELECT")
    for h in highs:
        h.data.materials.append(hm)
        h.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    got = {}
    for what, samples in (("col", 16), ("orm", 24), ("nrm", 16)):
        img = bpy.data.images.new("b_" + what, TEX, TEX, float_buffer=True, alpha=True)
        img.colorspace_settings.name = "Non-Color"
        node.image = img
        sc.cycles.samples = samples
        hm.node_tree.nodes["mode"].inputs[0].default_value = 1.0 if what == "nrm" else 0.0
        hm.node_tree.nodes["pick"].inputs[0].default_value = 1.0 if what == "orm" else 0.0
        bpy.ops.object.bake(type="NORMAL" if what == "nrm" else "EMIT", use_selected_to_active=True, cage_extrusion=0.010, max_ray_distance=0.022,
                            margin=10, margin_type="EXTEND", normal_space="TANGENT", normal_g="NEG_Y", use_clear=True)
        a = np.empty(TEX * TEX * 4, np.float32)
        img.pixels.foreach_get(a)
        got[what] = a.reshape(TEX, TEX, 4).astype(float)
    return got


def fill_holes(col, *more):
    """Rays that found nothing (mouth corners) take the colour of their neighbours"""
    bad = (col[..., 3] < 0.5) | (col[..., :3].sum(2) < 0.004)
    for _ in range(24):
        near, many = np.zeros(bad.shape), [0.0 * q for q in (col, *more)]
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            ok = np.roll(~bad, s, ax)
            near += ok
            for m, q in zip(many, (col, *more)):
                m += np.roll(q, s, ax) * ok[..., None]
        new = bad & (near > 0)
        for m, q in zip(many, (col, *more)):
            q[new] = m[new] / near[new][:, None]
        bad &= ~new


def flat_noise(h, w, cx, cy, seed):
    """Tile of smooth noise, cx by cy blobs"""
    r = np.random.default_rng(seed).normal(size=(cy + 2, cx + 2))
    y, x = np.meshgrid(np.linspace(0, cy, h), np.linspace(0, cx, w), indexing="ij")
    i, j = y.astype(int), x.astype(int)
    f, g = y - i, x - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    return (r[i, j] * (1 - f) + r[i + 1, j] * f) * (1 - g) + (r[i, j + 1] * (1 - f) + r[i + 1, j + 1] * f) * g


def paint_strip(col, orm, nrm):
    """Small parts straight into the arrays (row 0 is the bottom of the texture)"""
    def grid(name):
        x0, y0, x1, y1 = BOX[name]
        v, u = np.meshgrid(np.linspace(0, 1, y1 - y0), np.linspace(0, 1, x1 - x0), indexing="ij")
        return u, v, y1 - y0, x1 - x0

    def put(name, c, rough, height=None, occ=1.0, glow=0.0):
        x0, y0, x1, y1 = BOX[name]
        one = np.ones((y1 - y0, x1 - x0))
        n = np.stack([0 * one, 0 * one, one], -1)
        if height is not None:
            dy, dx = np.gradient(height)
            n[..., 0], n[..., 1] = -dx, dy                        # DirectX green
        sl = (slice(y0 - 2, y1 + 2), slice(x0 - 2, x1 + 2), slice(0, 3))
        for into, q in ((col, c), (orm, np.stack([one * occ, one * rough, one * glow], -1)), (nrm, unit(n) * 0.5 + 0.5)):
            into[sl] = np.pad(q, ((2, 2), (2, 2), (0, 0)), "edge")

    for a, flat in ((col, (0.03, 0.02, 0.02)), (orm, (1, 0.7, 0)), (nrm, (0.5, 0.5, 1))):
        a[:232, :, :3] = flat

    # tail: overlapping scale rings, flaky, dirty, a scarred ring and stray bristles
    u, v, h, w = grid("tail")
    rings = (u + flat_noise(h, w, 40, 4, 1) * 0.0028) * (78 - 16 * u)
    saw = rings % 1
    plate = (v * 14 + 0.5 * (np.floor(rings) % 2)) % 1
    crack = np.minimum(step(saw, 0.0, 0.22), step(np.minimum(plate, 1 - plate), 0.0, 0.10) * 0.45 + 0.55)
    height = 2.6 * crack * (1 - 0.55 * saw) + 0.2 * flat_noise(h, w, 260, 26, 2)
    c = mix(rgb("#B07A6C"), rgb("#7B5048"), np.clip(0.45 + 0.35 * flat_noise(h, w, 46, 5, 3) - 0.3 * u, 0, 1))
    c = c * (0.42 + 0.58 * crack)[..., None] * (1.12 - 0.35 * saw)[..., None]
    c = mix(c, rgb("#4A342C"), np.clip(0.75 * np.exp(-u * 11) + 0.25 * step(flat_noise(h, w, 24, 4, 4), 0.4, 1.4), 0, 1))
    hair, r = np.zeros((h, w)), np.random.default_rng(5)
    for _ in range(520):
        y, x, n, s = r.integers(1, h - 2), r.integers(0, w - 24), r.integers(8, 20), r.uniform(-0.15, 0.15)
        for k in range(n):
            hair[int(np.clip(y + s * k, 0, h - 1)), x + k] = 1 - 0.6 * k / n
    c = mix(c, rgb("#2E231E"), 0.6 * hair)
    c = mix(c, rgb("#6B2A22"), 0.7 * np.exp(-((u - 0.43 - 0.01 * np.sin(v * 6)) / 0.010) ** 2))
    put("tail", c, 0.52 + 0.25 * (1 - crack), height + hair, 0.5 + 0.5 * crack)

    # eyes: cataract-milky with a ghost of a pupil, yellowed and bloodshot rim
    for name, seed in (("eye_l", 6), ("eye_r", 7)):
        u, v, h, w = grid(name)
        x, y = (u - 0.5) * 2, (v - 0.5) * 2
        rad, ang = np.hypot(x, y), np.arctan2(y, x)
        n = flat_noise(h, w, 9, 9, seed)
        c = mix(rgb("#B4C2AC"), rgb("#8CA18A"), step(rad + 0.06 * n, 0.15, 0.55))
        iris = np.sin(ang * 23 + 3 * n) * 0.5 + 0.5
        c = mix(c, mix(rgb("#566F60"), rgb("#86A084"), iris), 0.8 * step(rad, 0.30, 0.42) * (1 - step(rad, 0.50, 0.60)))
        pupil = 1 - step(np.hypot(x / 0.75, y / 1.25) + 0.03 * n, 0.10, 0.22)
        c = mix(c, rgb("#37453F"), (0.85 if seed == 7 else 0.5) * pupil)
        c = mix(c, rgb("#B5A47C"), step(rad, 0.55, 0.68))
        red = step(np.sin(ang * 11 + 5 * flat_noise(h, w, 7, 7, seed + 9) + 4 * rad), 0.80, 0.98) * step(rad, 0.48, 0.75)
        c = mix(c, rgb("#8E1D16"), np.clip(0.8 * red + 0.75 * step(rad, 0.70, 0.95), 0, 1))
        put(name, c, 0.12 + 0.25 * step(rad, 0.6, 0.9), None, 1 - 0.5 * step(rad, 0.72, 1.0), (1 - step(rad, 0.42, 0.66)) * (1 - 0.5 * pupil))

    # teeth: orange-yellow enamel, brown at the gum, long cracks, chipped pale edge
    u, v, h, w = grid("teeth")
    n = flat_noise(h, w, 22, 5, 8)
    crack = step(np.abs(flat_noise(h, w, 16, 2, 9)), 0.0, 0.10)
    c = mix(rgb("#B5761F"), rgb("#E9C25E"), step(v + 0.10 * n, 0.15, 0.85))
    c = mix(c, rgb("#5A2E16"), 0.85 * (1 - step(v + 0.05 * n, 0.05, 0.28)))
    c = mix(c, rgb("#F0DFA8"), step(v, 0.88, 0.97)) * (0.55 + 0.45 * crack)[..., None]
    put("teeth", c, 0.28 + 0.2 * (1 - crack), 1.4 * crack + 0.4 * n, 0.45 + 0.55 * step(v, 0.0, 0.3))

    u, v, h, w = grid("claw")
    put("claw", mix(rgb("#6B5140"), rgb("#CDB48C"), step(v + 0.08 * flat_noise(h, w, 12, 3, 10), 0.1, 1.0)), 0.35, 0.8 * flat_noise(h, w, 14, 2, 11))
    u, v, h, w = grid("whisk")
    put("whisk", mix(rgb("#17120F"), rgb("#B8A88C"), step(v, 0.1, 1.0)), 0.45)

    # tufts: fine hairs running to the tip; left dark (back) to right pale (belly)
    u, v, h, w = grid("tuft")
    lanes = flat_noise(h, w, 150, 2, 12) + 0.6 * flat_noise(h, w, 300, 3, 13)
    c = mix(rgb("#3A302A"), rgb("#8E775C"), np.clip(u * 1.15 - 0.05, 0, 1)) * (np.exp(0.30 * lanes) * (0.88 + 0.22 * v))[..., None]
    put("tuft", c, np.clip(0.62 - 0.06 * lanes, 0.4, 0.9), 1.5 * lanes, 0.8 + 0.2 * step(v, 0.0, 0.5))


def save_png(path, a, srgb=False):
    """a: rows from the bottom, linear colour when srgb is set"""
    img = bpy.data.images.new("save", a.shape[1], a.shape[0], alpha=False)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    px = np.ones(a.shape[:2] + (4,), np.float32)
    px[..., :3] = to_srgb(a[..., :3]) if srgb else np.clip(a[..., :3], 0, 1)
    img.pixels.foreach_set(px.reshape(-1))
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)


def game_material():
    m = bpy.data.materials.new("M_MineRat")
    new, L = nodes(m)
    out, b = new("ShaderNodeOutputMaterial"), new("ShaderNodeBsdfPrincipled")
    tex = {}
    for s in ("BC", "N", "ORM"):
        tex[s] = new("ShaderNodeTexImage")
        tex[s].image = bpy.data.images.load(os.path.join(OUT, f"T_MineRat_{s}.png"))
        tex[s].image.colorspace_settings.name = "sRGB" if s == "BC" else "Non-Color"
    sep, nm, flip, com, inv = (new("ShaderNode" + k) for k in ("SeparateColor", "NormalMap", "SeparateColor", "CombineColor", "Math"))
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1
    L(tex["BC"].outputs[0], b.inputs["Base Color"])
    L(tex["BC"].outputs[0], b.inputs["Emission Color"])
    L(tex["ORM"].outputs[0], sep.inputs[0])
    L(sep.outputs[1], b.inputs["Roughness"])
    L(sep.outputs[2], b.inputs["Emission Strength"])
    L(tex["N"].outputs[0], flip.inputs[0])
    L(flip.outputs[0], com.inputs[0])
    L(flip.outputs[1], inv.inputs[1])
    L(inv.outputs[0], com.inputs[1])
    L(flip.outputs[2], com.inputs[2])
    L(com.outputs[0], nm.inputs["Color"])
    L(nm.outputs[0], b.inputs["Normal"])
    L(b.outputs[0], out.inputs[0])
    return m


def get_uv(me):
    q = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", q)
    return q.reshape(-1, 3, 2).astype(float)


def set_uv(me, uv):
    me.uv_layers[0].data.foreach_set("uv", uv.astype(np.float32).reshape(-1))


def unwrap(ob, comp):
    """Seams where the chart number changes, then pack above the painted strip"""
    import bmesh
    me = ob.data
    me.uv_layers.new(name="UVMap")
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:
        e.seam = bool(len(e.link_faces) != 2 or comp[e.link_faces[0].index] != comp[e.link_faces[1].index])
    bm.to_mesh(me)
    bm.free()
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.004)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.minimize_stretch(iterations=60)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = get_uv(me)
    face = np.array([p.center[0] for p in me.polygons]) * 100 > 23
    for k in np.unique(comp):                                        # the face gets more pixels than the rump
        s = comp == k
        c = uv[s].reshape(-1, 2).mean(0)
        uv[s] = c + (uv[s] - c) * (1.45 if face[s].mean() > 0.5 else 1.0)
    uv[..., 1] /= 1 - STRIP                                          # packed as a square, squeezed afterwards
    set_uv(me, uv)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=False, margin_method="FRACTION", margin=0.006, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = get_uv(me)
    uv[..., 1] = STRIP + 0.004 + uv[..., 1] * (1 - STRIP - 0.006)
    set_uv(me, uv)
    a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    used = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2
    print(f"[RAT] {len(np.unique(comp))} charts, {100 * used / (1 - STRIP):.0f}% of their part of the texture used")
    return uv


# =====================================================================================================================
# 7. Assembly
# =====================================================================================================================


def set_weights(ob, W):
    for k, n in enumerate(NAMES):
        q = W[:, k].round(3)
        if (q > 0.004).any():
            g = ob.vertex_groups.new(name=n)
            for val in np.unique(q[q > 0.004]):
                g.add(np.nonzero(q == val)[0].tolist(), float(val), "REPLACE")


def get_weights(ob, me):
    names = [g.name for g in ob.vertex_groups]
    W = np.zeros((len(me.vertices), len(NAMES)))
    for p in me.vertices:
        for g in p.groups:
            W[p.index, NAMES.index(names[g.group])] = g.weight
    return W


def make_rig():
    arm = bpy.data.armatures.new("Armature")
    rig = bpy.data.objects.new("Armature", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for n in NAMES:
        parent, a, b = BONES[n][:3]
        eb = arm.edit_bones.new(n)
        eb.head, eb.tail = Vector(a / 100), Vector(b / 100)
        eb.align_roll(Vector((0, 0, 1)) if abs(unit(b - a)[2]) < 0.9 else Vector((1, 0, 0)))
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def full_mesh(name, v, t, uv, w, bits, mat, rig):
    parts = [(v, t, uv, w)]
    if bits and bits.n:
        bv, bt, buv, bw = bits.all()
        parts.append((bv, bt + len(v), buv, bw))
    V, T, UV, W = (np.concatenate(q) for q in zip(*parts))
    ob = make_mesh(name, V, T)
    ob.data.uv_layers.new(name="UVMap")
    set_uv(ob.data, UV)
    set_weights(ob, W)
    ob.data.materials.append(mat)
    ob.parent = rig
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    lo, hi = V.min(0), V.max(0)
    print(f"[RAT] {name}: {len(T)} triangles, x {lo[0]:.1f}..{hi[0]:.1f} y {lo[1]:.1f}..{hi[1]:.1f} z {lo[2]:.1f}..{hi[2]:.1f}")
    return ob


def small_parts(v, t, w, lod):
    bits = Bits()
    add_tail(bits, *((21, 8), (11, 6), (8, 4))[lod])
    for left in (True, False):
        add_eye(bits, left, *((12, 4), (8, 2), (6, 1))[lod])
    if lod < 2:
        add_teeth(bits)
    if lod == 0:
        add_claws(bits)
        add_whiskers(bits)
        add_tufts(bits, v, t, w)
    return bits


def build_mesh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    hv, ht = surface(lambda x: field(x, True), (-38, -16, -2), (43, 16, 41), VOXEL)
    ht = outward(hv, ht)
    print("[RAT] sculpt", len(ht), "triangles")
    v, t = low_body(hv, ht)
    w = bone_weights(v)
    jaw = SKINNED.index("Jaw")
    hard = w[:, jaw].copy()
    w = smooth_weights(w, t, 5)
    front = v[:, 0] > 30                                   # the lips must not stick together
    w[front] = np.where((hard[front] > 0.5)[:, None], np.eye(len(SKINNED))[jaw], w[front] * (1 - np.eye(len(SKINNED))[jaw]))
    w = limit4(w)
    low = make_mesh("low", v, t)
    uv = unwrap(low, charts(v, t, w))
    # the detailed version: bare skin plus the coat
    fm = fur_mask(hv)
    skin = make_mesh("h_skin", hv, ht)
    point_colours(skin, "Col", mix(skin_colour(hv), fur_colour(hv) * 0.40, step(fm, 0.15, 0.6)))
    wet = np.maximum(step(hv[:, 0], 37.2, 38), (hv[:, 0] > 28.5) * step(1.4 - np.abs(hv[:, 2] - MOUTH(hv[:, 0])), 0.2, 0.8))
    point_colours(skin, "Mask", np.stack([np.where(fm > 0.4, 0.80, 0.58) - 0.33 * wet, np.clip(1 - fm, 0, 1), 0 * fm], 1))
    sv, sq, sc = strands(hv, ht, 46000)
    fur = make_mesh("h_fur", sv, sq)
    point_colours(fur, "Col", sc)
    greasy = np.repeat(0.70 - 0.16 * step(noise(sv[::12], 5.5, 5), 0.2, 1.0) + RNG.uniform(-0.05, 0.05, len(sv) // 12), 12)
    point_colours(fur, "Mask", np.stack([greasy, 0 * greasy, 0 * greasy], 1))
    got = bake(low, [skin, fur])
    c, orm, nrm = got["col"], got["orm"], got["nrm"]
    c[..., :3] *= 0.45 + 0.55 * np.clip(orm[..., :1] * 1.25, 0, 1)       # some shade in the colour: the mine has few lights
    orm[..., 2] = 0
    fill_holes(c, orm, nrm)
    paint_strip(c, orm, nrm)
    save_png(os.path.join(OUT, "T_MineRat_BC.png"), c, True)
    save_png(os.path.join(OUT, "T_MineRat_N.png"), nrm)
    save_png(os.path.join(OUT, "T_MineRat_ORM.png"), orm)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.data.orphans_purge()
    mat, rig = game_material(), make_rig()
    W = np.zeros((len(v), len(NAMES)))
    for i, n in enumerate(SKINNED):
        W[:, NAMES.index(n)] = w[:, i]
    full_mesh("SK_MineRat", v, t, uv, W, small_parts(v, t, W, 0), mat, rig)
    # cheaper far versions: the same body, decimated with its uv and weights, without whiskers, claws and tufts
    for lod, ratio in ((1, 0.56), (2, 0.215)):
        tmp = full_mesh("tmp", v, t, uv, W, None, mat, rig)
        tmp.modifiers.clear()
        tmp.modifiers.new("d", "DECIMATE").ratio = ratio
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        lv, lt = np.array([p.co for p in me.vertices], float) * 100, np.array([p.vertices for p in me.polygons])
        lw, luv = limit4(get_weights(tmp, me)), get_uv(me)
        bpy.data.objects.remove(tmp)
        full_mesh(f"SK_MineRat_LOD{lod}", lv, lt, luv, lw, small_parts(lv, lt, lw, lod), mat, rig)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


# =====================================================================================================================
# 8. Clips
# =====================================================================================================================

SPEED = 420.0                # cm/s the run cycle fits
STRIDE = 9                   # frames per bound (0.3 s = 126 cm)
LEGS = {"FL": ("UpperArm_L", "ForeArm_L", "Hand_L", "Fingers_L", "Chest"), "FR": ("UpperArm_R", "ForeArm_R", "Hand_R", "Fingers_R", "Chest"),
        "HL": ("Thigh_L", "Shin_L", "Foot_L", "Toes_L", "Pelvis"), "HR": ("Thigh_R", "Shin_R", "Foot_R", "Toes_R", "Pelvis")}


def head_of(n):
    return BONES[n][1]


def track(f, keys, loop=None):
    """Smooth curve through (frame, value) keys without overshoot (monotone cubic); `loop` = period in frames"""
    k = sorted(keys)
    x, y = [float(a) for a, _ in k], [float(b) for _, b in k]
    if loop:
        f = f % loop
        n = len(x)
        if x[-1] >= loop:
            x, y, n = x[:-1], y[:-1], n - 1
        x = [a - loop for a in x] + x + [a + loop for a in x]
        y = y * 3
    if f <= x[0]:
        return y[0]
    if f >= x[-1]:
        return y[-1]
    d = [(y[i + 1] - y[i]) / (x[i + 1] - x[i]) for i in range(len(x) - 1)]
    m = [d[0] if loop else 0.0] + [0.0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, len(d))] + [0.0]
    i = max(j for j in range(len(x) - 1) if x[j] <= f)
    h = x[i + 1] - x[i]
    t = (f - x[i]) / h
    return (2 * t ** 3 - 3 * t * t + 1) * y[i] + (t ** 3 - 2 * t * t + t) * h * m[i] + (3 * t * t - 2 * t ** 3) * y[i + 1] + (t ** 3 - t * t) * h * m[i + 1]


def frame3(a, n):
    a, n = unit(a), unit(n)
    return np.stack([a, n, np.cross(a, n)], 1)


def slerp(a, b, t):
    return np.array(Matrix(a).to_quaternion().slerp(Matrix(b).to_quaternion(), float(t)).to_matrix())


def between(a, b):
    """Shortest rotation from direction a to b"""
    return np.array(Vector(a).rotation_difference(Vector(b)).to_matrix())


def solve(c):
    """Controls -> for every bone its turn D away from the rest pose (world axes) and the place of its head.
    Spine controls are degrees relative to the parent. A foot is {x, y, z: offset of the ball from rest, lift: heel lift in degrees,
    toe: bend of the toes, body: 0 stands in the world .. 1 hangs on the body, bx, by, bz: offset on the body, bl: lift on the body}."""
    g = lambda k: c.get(k, 0.0)  # noqa: E731
    D, P = {"root": np.eye(3)}, {"root": A(0, 0, 0)}

    def child(n, rot, shift=A(0, 0, 0)):
        p = BONES[n][0]
        P[n] = P[p] + D[p] @ (head_of(n) - head_of(p) + shift)
        D[n] = D[p] @ rot
    child("Pelvis", turn(g("pitch"), g("yaw"), g("roll")), A(g("x"), g("y"), g("z")))
    child("Spine1", turn(g("s1"), g("sy"), g("sr")))
    child("Spine2", turn(g("s2"), g("sy"), g("sr")))
    child("Chest", turn(g("ch"), g("sy"), g("sr")))
    child("Neck", turn(g("neck_p"), g("neck_y"), g("neck_r")))
    child("Head", turn(g("head_p"), g("head_y"), g("head_r")))
    child("Nose", turn(g("nose_p"), g("nose_y")))
    child("Jaw", turn(-g("jaw")))
    for s, sg in (("L", 1), ("R", -1)):
        child("Ear_" + s, turn(g("ear_" + s), -sg * g("eary_" + s), 0))
        child("Whisk_" + s, turn(g("whisk") * 0.4, -sg * g("whisk")))
    miss = {}
    for leg, (up, lo, end, toe, par) in LEGS.items():
        ft = c.get(leg, {})
        q = lambda k: ft.get(k, 0.0)  # noqa: E731
        ball0, end0, up0, lo0 = head_of(toe), head_of(end), head_of(up), head_of(lo)
        T = ball0 + A(q("x"), q("y"), q("z"))
        B, lift, k = np.eye(3), q("lift"), q("body")
        if k > 0:
            Tb = P[par] + D[par] @ (ball0 - head_of(par) + A(q("bx"), q("by"), q("bz")))
            T, B, lift = mix(T, Tb, k), slerp(B, D[par], k), mix(lift, q("bl"), k)
        hip = P[par] + D[par] @ (up0 - head_of(par) + A(q("reach"), 0, 0))
        l1, l2 = np.linalg.norm(lo0 - up0), np.linalg.norm(end0 - lo0)
        most = (l1 + l2) * 0.985
        for _ in range(40):                               # the heel comes up when the leg gets too short
            F = B @ turn(-lift)
            e = T + F @ (end0 - ball0)
            if np.linalg.norm(e - hip) <= most or lift > 88:
                break
            lift += 2.5
        dist = np.linalg.norm(e - hip)
        miss[leg] = max(0.0, dist - most)
        if dist > most:
            e = hip + (e - hip) * most / dist
        short = abs(l1 - l2) * 1.15 + 0.5
        if dist < short:
            e = hip + (e - hip) * short / dist
        u = unit(e - hip)
        dist = np.linalg.norm(e - hip)
        pole0 = lo0 - up0 - unit(end0 - up0) * ((lo0 - up0) @ unit(end0 - up0))
        pole = D[par] @ pole0
        pole = unit(pole - u * (pole @ u))
        ca = np.clip((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1)
        kn = hip + l1 * (u * ca + pole * math.sqrt(1 - ca * ca))
        n0, n1 = np.cross(lo0 - up0, end0 - up0), np.cross(kn - hip, e - hip)
        P[up], P[lo], P[end] = hip, kn, e
        D[up] = frame3(kn - hip, n1) @ frame3(lo0 - up0, n0).T
        D[lo] = frame3(e - kn, n1) @ frame3(end0 - lo0, n0).T
        D[end] = F
        P[toe] = e + F @ (ball0 - end0)
        flat = B @ turn(-q("toe"))
        D[toe] = slerp(F, flat, 0.8 if lift < 60 else 0.45)
    c["miss"] = miss
    return D, P


def foot_run(ph, touch, duty, mid, height, curl):
    """Ball of the foot during one bound: on the ground it moves back at exactly SPEED"""
    trip = SPEED * STRIDE / FPS * duty
    s = (ph - touch) % 1.0
    if s < duty:
        f = s / duty
        return {"x": mid + trip * (0.5 - f), "z": 0.0, "lift": 34 * step(f, 0.45, 1.0) - 8 * (1 - step(f, 0.0, 0.25)), "toe": 0}
    u = (s - duty) / (1 - duty)
    e = u * u * (3 - 2 * u)
    x = mid - trip * 0.5 + trip * (0.72 * e + 0.28 * u) + trip * 0.13 * math.sin(math.pi * u) * (u - 0.45)
    z = height * math.sin(math.pi * min(1, u * 1.06) ** 0.85)
    lift = track(u, [(0, 34), (0.25, curl), (0.6, curl * 0.45), (0.85, -14), (1, -8)])
    return {"x": x, "z": max(z, 0), "lift": lift, "toe": curl * 0.5 * math.sin(math.pi * u)}


def clip_run(f):
    ph = f / STRIDE
    two = f / STRIDE / 2                                                       # every second bound differs a little
    T = lambda *k: track(ph % 1, k, 1.0)  # noqa: E731
    body = T((0.0, -3), (0.14, 3), (0.30, 9), (0.45, 3), (0.62, -8), (0.82, -9))
    bend = T((0.05, -11), (0.38, 7), (0.60, 0), (0.92, -14))                   # gathered under the belly .. stretched in the air
    sway = math.sin(2 * math.pi * two)
    chest = body + 0.75 * -bend + 3 * bend
    c = {"x": T((0.0, 3), (0.38, -3), (0.92, 4)), "z": T((0.0, -1.0), (0.14, -4.0), (0.33, 0.5), (0.48, 0.8), (0.64, 1.0), (0.80, 2.6), (0.92, 1.0)),
         "y": 0.5 * sway, "pitch": body - 0.75 * bend, "s1": bend, "s2": bend, "ch": bend * 1.0,
         "roll": 2.5 * math.sin(2 * math.pi * (ph - 0.1)) + 1.5 * sway, "yaw": 2.0 * math.sin(2 * math.pi * ph), "sy": -1.6 * math.sin(2 * math.pi * ph) + 0.8 * sway,
         "neck_p": -0.55 * chest + 7, "head_p": -0.42 * chest - 3, "head_y": 2.5 * math.sin(2 * math.pi * (two + 0.2)), "head_r": 4 * math.sin(2 * math.pi * (two + 0.1)),
         "jaw": T((0.1, 3), (0.4, 15), (0.65, 4), (0.8, 10)), "earT_L": 42, "earT_R": 34, "eary_L": 14, "eary_R": 10, "whisk": -22 + 4 * sway, "nose_p": 3,
         "tail_p": 12 - 0.8 * (body - 0.75 * bend), "tail_y": 5 * math.sin(2 * math.pi * two), "wind": 1500, "wave": 4, "wave_f": two}
    c["HL"] = foot_run(ph, 0.00, 0.26, -1.5, 6.0, 62)
    c["HR"] = foot_run(ph, 0.06, 0.26, -0.5, 6.5, 62)
    c["FL"] = foot_run(ph, 0.45, 0.20, -1.5, 7.0, 70)
    c["FR"] = foot_run(ph, 0.55, 0.20, -1.5, 6.5, 70)
    for leg, r in (("FL", 4.0), ("FR", 4.0), ("HL", 1.5), ("HR", 1.5)):       # the shoulder blade slides along the ribs
        c[leg]["reach"] = float(np.clip((c[leg]["x"]) / 17, -1, 1)) * r
    return c


def clip_idle(f):
    N = 80
    T = lambda *k: track(f, k, N)  # noqa: E731
    w = 2 * math.pi * f / N
    breath = math.sin(4 * w)
    sniff = T((0, 0), (9, 0), (12, 1), (23, 1), (26, 0), (39, 0), (42, 1), (57, 1), (60, 0))
    fast = math.sin(2 * math.pi * f / 5)
    c = {"z": 0.30 * breath + T((0, 0), (30, 0.3), (48, -1.3), (62, -0.2)), "y": T((0, 0), (18, 1.0), (30, -0.6), (42, -1.5), (60, -0.5)), "x": T((0, 0), (16, -0.8), (46, 1.2), (66, 0)),
         "roll": T((0, 0), (18, -1.5), (42, 2.2), (60, 0.5)), "pitch": T((0, 0), (16, 2.0), (46, -2.5), (66, 0)), "s1": 0.7 * breath, "s2": -1.3 * breath + T((0, 0), (16, 2), (47, -4), (66, 0)),
         "ch": 0.8 * breath + T((0, 0), (16, 3), (47, -4), (66, 0)), "sy": T((0, 0), (15, 3), (28, 3), (38, -3.5), (53, -3), (64, 0)),
         "neck_p": T((0, 0), (11, 11), (25, 13), (33, -2), (45, -15), (55, -13), (64, 3), (72, 0)) + 1.2 * sniff * fast,
         "neck_y": T((0, 0), (7, -3), (14, 15), (28, 17), (32, 2), (37, -17), (53, -13), (63, 0)),
         "head_p": T((0, 0), (10, 8), (25, 6), (33, -4), (45, 5), (55, 3), (64, 2), (72, 0)) + 1.8 * sniff * fast,
         "head_y": T((0, 0), (5, -3), (12, 14), (27, 12), (31, -6), (35, -15), (52, -9), (62, 2), (70, 0)),
         "head_r": T((0, 0), (14, -9), (26, -5), (36, 8), (52, 11), (64, 0)), "nose_p": 11 * sniff * fast, "nose_y": 5 * sniff * math.sin(2 * math.pi * f / 8),
         "jaw": T((0, -2), (26, -2), (28, 7), (30, -2), (32, 6), (34, -2), (60, -2), (66, 3), (74, -2)), "whisk": 6 * math.sin(w) + 15 * sniff * math.sin(2 * math.pi * f / 5 + 0.9),
         "earT_L": T((0, 0), (12, -8), (17, -6), (19, 26), (21, -6), (22, 18), (24, -5), (36, 12), (56, 6), (68, 0)),
         "earT_R": T((0, 0), (12, -6), (34, -8), (52, -6), (55, 28), (58, -4), (69, 0), (71, 16), (74, 0)),
         "eary_L": T((0, 0), (14, -8), (36, 16), (56, 8), (68, 0)), "eary_R": T((0, 0), (14, 14), (36, -8), (56, 0)),
         "tail_p": 2 + 2 * math.sin(w + 1), "tail_y": 9 * math.sin(w), "wave": 9, "wave_f": f / N}
    c["FL"] = {"z": T((0, 0), (30, 0), (35, 4.6), (45, 4.0), (51, 0)), "x": T((0, 0), (30, 0), (35, -0.6), (45, 0.4), (51, 0)), "y": T((0, 0), (30, 0), (36, -1.0), (45, -0.8), (51, 0)),
               "lift": T((0, 0), (30, 0), (35, 46), (40, 34), (45, 40), (51, 0)), "toe": T((0, 0), (30, 0), (35, 35), (45, 28), (51, 0))}
    return c


def clip_attack(f):
    T = lambda *k: track(f, k)  # noqa: E731
    bend = T((0, 0), (5, -8), (7, -6), (9.5, 6), (11, 1), (13, -4), (21, 0))
    c = {"x": T((0, 0), (5, -7.5), (6.5, -7), (10, 15), (11.2, 18), (13, 16), (17, 4), (21, 0)), "z": T((0, 0), (5, -5.5), (6.5, -4.8), (9.2, 3.0), (11, 1.0), (13, -2.0), (17, -0.6), (21, 0)),
         "pitch": T((0, 0), (5, 2), (6.5, 5), (8.7, 14), (11, 4), (13, -1), (17, 0), (21, 0)), "s1": bend, "s2": bend, "ch": bend,
         "neck_p": T((0, 0), (5, 25), (7, 20), (9.5, 0), (11, -5), (13, -1), (17, 5), (21, 0)), "head_p": T((0, 0), (5, 12), (8, 14), (10, 12), (11, -15), (12.5, -5), (17, 3), (21, 0)),
         "head_y": T((0, 0), (11, 0), (12.5, 15), (14.2, -15), (15.8, 8), (17.5, 0), (21, 0)), "neck_y": T((0, 0), (11.5, 0), (13, 9), (14.8, -9), (16.5, 3), (18, 0)),
         "head_r": T((0, 0), (5, 5), (10, -8), (12.5, 16), (14.2, -16), (16, 6), (18, 0)), "jaw": T((0, 0), (4, 9), (6, 8), (8.5, 34), (10, 46), (11, -9), (13.5, -9), (15, 12), (16.5, -7), (19, 2), (21, 0)),
         "earT_L": T((0, 0), (4, 48), (11, 60), (15, 40), (21, 0)), "earT_R": T((0, 0), (4, 44), (11, 56), (15, 38), (21, 0)), "eary_L": T((0, 0), (5, 18), (15, 14), (21, 0)), "eary_R": T((0, 0), (5, 18), (15, 14), (21, 0)),
         "whisk": T((0, 0), (5, -18), (10, 24), (13, -10), (21, 0)), "nose_p": T((0, 0), (6, 10), (10, 14), (11, -4), (21, 0)), "roll": T((0, 0), (9, 3), (13, -4), (17, 1), (21, 0)),
         "tail_p": T((0, 0), (5, 18), (10, -6), (14, 10), (21, 0)), "tail_y": T((0, 0), (5, 10), (11, -12), (16, 6), (21, 0))}
    for leg, d in (("FL", 0.0), ("FR", 0.8)):
        g = f - d
        t = lambda *k: track(g, k)  # noqa: E731
        c[leg] = {"x": t((0, 0), (5.2, 0), (8.6, 17), (10.5, 19), (12.2, 15), (15.4, 15), (17.6, 5), (19.6, 0)), "z": t((0, 0), (5.2, 0), (8.2, 10), (10, 8), (12.2, 0), (15.4, 0), (17.4, 3.4), (19.6, 0)),
                  "y": (1 if leg == "FL" else -1) * t((0, 0), (5, 0), (8.5, 2.5), (12, 0.8), (15.4, 0.8), (19.6, 0)), "lift": t((0, 0), (5.2, 8), (7, 50), (9.4, -32), (12.2, 0), (15.4, 8), (17, 44), (19.6, 0)),
                  "toe": t((0, 0), (5.2, 0), (7, 30), (9.4, -22), (12.2, 0), (15.4, 0), (17, 25), (19.6, 0)), "reach": t((0, 0), (5, -1), (9.5, 4), (12.2, 2), (16, 1), (19.6, 0))}
    for leg, d in (("HL", 0.0), ("HR", 0.5)):
        g = f - d
        t = lambda *k: track(g, k)  # noqa: E731
        c[leg] = {"lift": t((0, 0), (5, 4), (9, 46), (11, 52), (14, 22), (18, 0)), "x": t((0, 0), (16, 0), (21, 0))}
    return c


def clip_hit(f):
    T = lambda *k: track(f, k)  # noqa: E731
    bend = T((0, 0), (2, -8), (5, 2), (11, 0))
    c = {"x": T((0, 0), (2.2, -7.5), (4.5, -6), (11, 0)), "z": T((0, 0), (1.2, 1.2), (3, -3.6), (6, -1.2), (11, 0)), "y": T((0, 0), (2.2, -2.2), (6, -0.6), (11, 0)),
         "pitch": T((0, 0), (2, 7), (5, -2), (11, 0)), "roll": T((0, 0), (2, 8), (5, -2), (11, 0)), "s1": bend, "s2": bend, "ch": bend, "sy": T((0, 0), (2, -5), (5, 2), (11, 0)),
         "neck_p": T((0, 0), (1.8, 17), (5, -4), (8, 2), (11, 0)), "neck_y": T((0, 0), (1.8, -18), (5, 6), (8, -2), (11, 0)), "head_p": T((0, 0), (1.6, 18), (4.5, -8), (8, 2), (11, 0)),
         "head_y": T((0, 0), (1.6, -20), (4.5, 9), (7.5, -3), (11, 0)), "head_r": T((0, 0), (1.8, 24), (4.8, -9), (8, 2), (11, 0)), "jaw": T((0, 0), (1.8, 30), (4.5, 12), (6, -6), (11, 0)),
         "earT_L": T((0, 0), (2, 55), (6, 35), (11, 0)), "earT_R": T((0, 0), (2, 50), (6, 35), (11, 0)), "whisk": T((0, 0), (2, -26), (5, 10), (11, 0)), "nose_p": T((0, 0), (2, 12), (11, 0)),
         "tail_p": T((0, 0), (2.5, 24), (7, 4), (11, 0)), "tail_y": T((0, 0), (2.5, 16), (7, -6), (11, 0))}
    c["FL"] = {"z": T((0, 0), (2.4, 6.5), (5.5, 0)), "x": T((0, 0), (2.4, 2), (5.5, -2.5), (7, -2.5), (9, -1), (11, 0)), "lift": T((0, 0), (2, 45), (5.5, 0)), "toe": T((0, 0), (2, 30), (5.5, 0))}
    c["FR"] = {"x": T((0, 0), (2.5, -4), (6, -4), (8, -1.5), (10, 0)), "z": T((0, 0), (6, 0), (8, 2), (10, 0)), "lift": T((0, 0), (2, -6), (6, 4), (8, 25), (10, 0))}
    return c


def clip_death(f):
    T = lambda *k: track(f, k)  # noqa: E731
    k = float(step(f, 2.5, 9.0))
    jerk = track(f, [(0, 0), (15, 0), (17, 1), (22, 0.75), (28, 0.25), (30.5, 0)])
    kick = jerk * math.sin(2 * math.pi * f / 4.0)
    late = jerk * math.sin(2 * math.pi * f / 5.0 + 1.3)
    stiff = track(f, [(0, 0), (4, 1), (11, 1), (16, 0.25), (33, 0)])
    bend = T((0, 0), (3.5, 9), (9, 5), (14, -7), (18, -5), (33, -6)) + 1.5 * kick
    c = {"x": T((0, 0), (3, -5), (8, -8), (14, -9)), "y": T((0, 0), (3, -1), (8, 4), (14, 7)), "z": T((0, 0), (1.5, -2), (5, 7.5), (8, 6), (12, 0)), "pitch": T((0, 0), (4, 12), (9, 4), (14, 0)),
         "yaw": T((0, 0), (8, 6), (14, 11), (33, 12)), "roll": T((0, 0), (2, -5), (5, 14), (9, 62), (12.5, 92), (14.5, 84), (17, 88), (33, 88)) + 1.2 * kick, "s1": bend, "s2": bend, "ch": bend,
         "sr": T((0, 0), (8, 8), (13, -2), (17, 1), (33, 1)), "sy": T((0, 0), (8, 3), (14, -3), (33, -3.5)),
         "neck_p": T((0, 0), (3, 16), (9, 12), (14, -8), (17, 5), (33, 2)) + 5 * late, "head_p": T((0, 0), (3, 15), (9, 10), (14, -10), (17, 6), (33, 3)) + 5 * kick,
         "neck_y": T((0, 0), (9, 10), (13, -9), (15, 1), (18, -9), (33, -10)), "head_y": T((0, 0), (9, 12), (13, -12), (15, 2), (18, -7), (33, -8)),
         "head_r": T((0, 0), (3, 12), (9, -14), (14, 2), (33, 4)), "jaw": T((0, 0), (3, 40), (9, 30), (13, 6), (15, 22), (20, 14), (33, 17)) + 6 * abs(late),
         "earT_L": T((0, 0), (3, 50), (12, 10), (33, 22)) + 10 * kick, "earT_R": T((0, 0), (3, 48), (12, 20), (33, 30)), "whisk": T((0, 0), (4, 20), (14, -14), (33, -10)),
         "nose_p": 6 * late, "tail_p": T((0, 0), (4, 30), (12, 0), (33, 0)) + 8 * kick, "tail_y": T((0, 0), (5, -18), (12, 6), (33, 4)), "limp": float(step(f, 9, 16)),
         "grounded": float(step(f, 11.0, 12.6)), "bounce": T((0, 0), (12.6, 0), (14.3, 1.7), (16, 0), (33, 0))}
    up, down = {"body": k}, {"body": k}                                        # left legs end on top, right legs on the floor
    c["FL"] = dict(up, bx=7 * stiff + 1.5 + 3.5 * kick, by=-5.0 * (1 - stiff) * k, bz=-1.5 * stiff + 5.0 * (1 - stiff) + 2 * late, bl=30 + 25 * kick, toe=-25 * stiff + 25 * (1 - stiff), reach=2 * stiff)
    c["FR"] = dict(down, bx=4 * stiff - 2.0 + 2.5 * late, by=2.2, bz=-1.0 * stiff + 3.5 * (1 - stiff) + 1.5 * kick, bl=38 + 16 * late, toe=-20 * stiff + 22 * (1 - stiff))
    c["HL"] = dict(up, bx=-9 * stiff - 1.0 + 5.0 * late, by=-5.5 * (1 - stiff) * k, bz=-2.5 * stiff + 1.0 * (1 - stiff) + 3.0 * kick, bl=40 + 28 * late, toe=-20 * stiff + 15)
    c["HR"] = dict(down, bx=-7 * stiff - 5.0 + 3.5 * kick, by=2.6, bz=-2.0 * stiff + 1.5 * (1 - stiff) + 2.0 * late, bl=42 + 20 * kick, toe=-20 * stiff + 15)
    for leg in ("FL", "FR", "HL", "HR"):
        c[leg]["z"] = T((0, 0), (2, 0), (5, 5))
    return c


CLIPS = {  # name: (pose function, last frame, loop)
    "Idle": (clip_idle, 80, True), "Run": (clip_run, 2 * STRIDE, True), "Attack": (clip_attack, 21, False), "Hit": (clip_hit, 11, False), "Death": (clip_death, 33, False)}


class Skin:
    """The game mesh in numpy, to see where the floor is"""

    def __init__(self, ob):
        self.v = np.array([p.co for p in ob.data.vertices], float)
        self.w = get_weights(ob, ob.data)
        self.w /= self.w.sum(1, keepdims=True)
        self.rest = np.array([head_of(n) for n in NAMES])
        g = lambda *names: self.w[:, [NAMES.index(n) for n in names]].sum(1) > 0.5  # noqa: E731
        self.torso = g("Pelvis", "Spine1", "Spine2", "Chest", "Neck")
        self.main = self.w.argmax(1)

    def __call__(self, D, P, pick=None):
        v, w = (self.v, self.w) if pick is None else (self.v[pick], self.w[pick])
        out = np.zeros_like(v)
        for k, n in enumerate(NAMES):
            s = w[:, k] > 0
            if n in D and s.any():
                out[s] += w[s, k:k + 1] * ((v[s] - self.rest[k]) @ D[n].T + P[n])
        return out


TAIL_R = [2.3, 2.1, 1.75, 1.4, 1.1, 0.85, 0.65, 0.5]


def simulate(frames, ctrl, loop):
    """Sprung tail and ears on top of the posed body; fills Tail1..7 and the ears"""
    n = len(frames)
    N, V = None, np.zeros((8, 3))
    ear = {"L": None, "R": None}
    sub, dt = 5, 1 / FPS / 5
    seg = np.diff(TAIL, axis=0)
    long = np.linalg.norm(seg, axis=1)
    rounds = 7 if loop else 1
    result = [None] * n
    first = None

    def base(D, P, c):
        b = D["Pelvis"] @ turn(c.get("tail_p", 0), c.get("tail_y", 0))
        return P["Pelvis"] + D["Pelvis"] @ (TAIL[0] - head_of("Pelvis")), b

    def wanted(c, i):
        return turn(0, c.get("wave", 0) * math.sin(2 * math.pi * (c.get("wave_f", 0) - 0.11 * i)))

    def settle(p0, b0, c):
        q, d = [p0], b0
        for i in range(7):
            d = d @ wanted(c, i)
            q.append(q[-1] + d @ seg[i])
        return np.array(q)
    for r in range(rounds):
        for k in range(n):
            D, P = frames[k]
            c = ctrl[k]
            D0, P0 = frames[k - 1] if (k or loop) else frames[0]
            c0 = ctrl[k - 1] if (k or loop) else ctrl[0]
            p1, b1 = base(D, P, c)
            p0, b0 = base(D0, P0, c0)
            if N is None:
                N = settle(p0, b0, c0)
            limp = c.get("limp", 0.0)
            for s in range(sub):
                t = (s + 1) / sub
                N[0], d = mix(p0, p1, t), slerp(b0, b1, t)
                for i in range(7):
                    d = d @ wanted(c, i)
                    aim = N[i] + d @ seg[i]
                    stiff = (900 - 85 * i) * (1 - 0.93 * limp) if i else 4000
                    acc = stiff * (aim - N[i + 1]) + A(-c.get("wind", 0) * (0.3 + 0.1 * i), 0, -260 - 900 * limp)
                    V[i + 1] = (V[i + 1] + acc * dt) * math.exp(-(19 + 8 * limp) * dt)
                    new = N[i + 1] + V[i + 1] * dt
                    new = N[i] + unit(new - N[i]) * long[i]
                    way, want = unit(new - N[i]), unit(aim - N[i])
                    ang = math.degrees(math.acos(np.clip(way @ want, -1, 1)))
                    if ang > 24:                          # vertebrae only bend so far
                        new = N[i] + unit(np.sin(math.radians(24)) * unit(way - want * (way @ want)) + np.cos(math.radians(24)) * want) * long[i]
                    floor = TAIL_R[i + 1] * 0.95 + 0.1
                    if new[2] < floor:
                        new[2] = floor
                        flat = new - N[i]
                        left = math.sqrt(max(long[i] ** 2 - flat[2] ** 2, 0.01))
                        new[:2] = N[i][:2] + unit(flat[:2]) * left
                        V[i + 1][:2] *= 0.9
                    V[i + 1] = mix(V[i + 1], (new - N[i + 1]) / dt, 0.5)
                    N[i + 1] = new
                    d = between(d @ seg[i], N[i + 1] - N[i]) @ d
            d = b1
            for i in range(7):
                d = d @ wanted(c, i)
                d = between(d @ seg[i], N[i + 1] - N[i]) @ d
                D[f"Tail{i + 1}"], P[f"Tail{i + 1}"] = d, N[i].copy()
            # ears lag behind the nodding head
            nod = math.degrees(math.asin(np.clip((D["Head"] @ A(1, 0, 0))[2], -1, 1)))
            for side in "LR":
                aim = nod + c.get("earT_" + side, 0)
                if ear[side] is None:
                    ear[side] = [aim, 0.0]
                for _ in range(sub):
                    ear[side][1] = (ear[side][1] + 2600 * (aim - ear[side][0]) * dt) * math.exp(-34 * dt)
                    ear[side][0] += ear[side][1] * dt
                sg = 1 if side == "L" else -1
                D["Ear_" + side] = D["Head"] @ turn(np.clip(ear[side][0] - nod, -35, 70), -sg * c.get("eary_" + side, 0), 0)
            if r == rounds - 2 and k == 0:
                first = N.copy()
            if r == rounds - 1:
                if k == 0 and first is not None:
                    print(f"[RAT]   tail repeats within {np.abs(N - first).max():.2f} cm")
                result[k] = (dict(D), dict(P))
    return result


def bake_clip(name, skin):
    fn, last, loop = CLIPS[name]
    ctrl = [fn(f) for f in range(last if loop else last + 1)]
    for c in ctrl:
        if "grounded" in c:                                                    # lying down: the flank rests on the floor, whatever the pose
            D, P = solve(c)
            low = skin(D, P, skin.torso)[:, 2].min()
            c["z"] += max(0.0, 0.25 - low) * (1 - c["grounded"]) + (0.25 - low + c["bounce"]) * c["grounded"]
    frames = simulate([solve(c) for c in ctrl], ctrl, loop)
    short = [(round(m, 1), leg, f) for f, c in enumerate(ctrl) for leg, m in c["miss"].items() if m > 0.3 and c.get(leg, {}).get("z", 0) < 0.01]
    print("[RAT]   grounded legs that do not reach:", short)
    if loop:
        frames.append(frames[0])
    low, whisker = [], np.array([NAMES[k].startswith("Whisk") for k in skin.main])
    for D, P in frames:
        z = skin(D, P)[:, 2] + 99 * whisker
        low.append((round(float(z.min()), 1), NAMES[skin.main[z.argmin()]]))
    print(f"[RAT] {name}: {last / FPS:.3f} s, deepest point {min(low)}, leg short by at most "
          f"{max([0] + [m for c in ctrl for leg, m in c['miss'].items() if c.get(leg, {}).get('z', 0) < 0.01]):.1f} cm on the ground; per frame " + " ".join(f"{a}" for a, _ in low[:: max(1, last // 16)]))
    return frames


def key_clip(rig, name, frames):
    if rig.animation_data is None:
        rig.animation_data_create()
    act = bpy.data.actions.new("Anim_MineRat_" + name)
    rig.animation_data.action = act
    rest = {n: np.array(rig.data.bones[n].matrix_local)[:3, :3] for n in NAMES}
    old = {}
    for f, (D, P) in enumerate(frames):
        world = {}
        for n in NAMES:
            m = np.eye(4)
            m[:3, :3] = D[n] @ rest[n]
            m[:3, 3] = P[n]
            world[n] = m
        for n in NAMES:
            pb, par = rig.pose.bones[n], BONES[n][0]
            r = np.eye(4)
            r[:3, :3], r[:3, 3] = rest[n], head_of(n)
            if par:
                rp = np.eye(4)
                rp[:3, :3], rp[:3, 3] = rest[par], head_of(par)
                b = np.linalg.inv(np.linalg.inv(rp) @ r) @ np.linalg.inv(world[par]) @ world[n]
            else:
                b = np.linalg.inv(r) @ world[n]
            b = Matrix(b.tolist())
            q = b.to_quaternion()
            if n in old and old[n].dot(q) < 0:
                q.negate()
            old[n] = q
            pb.rotation_mode = "QUATERNION"
            pb.location, pb.rotation_quaternion = b.to_translation(), q
            pb.keyframe_insert("rotation_quaternion", frame=f)
            pb.keyframe_insert("location", frame=f)
    act.use_fake_user = True
    return act


def export_fbx(rig, obs, name, anim=False):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"ARMATURE", "MESH"} if obs else {"ARMATURE"}, add_leaf_bones=False,
        bake_anim=anim, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_simplify_factor=0.0,
        mesh_smooth_type="FACE", use_tspace=False, axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_NONE", path_mode="STRIP")


def build_clips():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    sc, rig = bpy.context.scene, bpy.data.objects["Armature"]
    sc.render.fps = FPS
    if rig.animation_data:
        rig.animation_data_clear()
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix()
    obs = [o for o in bpy.data.objects if o.name.startswith("SK_MineRat")]
    if not sc.get("cm"):                                   # from here on one unit is a centimetre: the root bone gets scale 1 in Unreal
        for data in [rig.data] + [o.data for o in obs]:
            data.transform(Matrix.Scale(100, 4))
        sc.unit_settings.scale_length, sc["cm"] = 0.01, True
    for o in obs:                                          # one mesh per file, always called the same inside
        export_fbx(rig, [o], o.name)
    skin = Skin(bpy.data.objects["SK_MineRat"])
    for name in CLIPS:
        key_clip(rig, name, bake_clip(name, skin))
        sc.frame_start, sc.frame_end = 0, CLIPS[name][1]
        export_fbx(rig, [], "Anim_MineRat_" + name, True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


BACK = (60, 125, 60)          # second camera of the death clip: the belly side
SHOTS = {"Idle": ((0, 14, 22, 36, 46, 56), (70, -120, 42), (-4, 0, 17), 40), "Run": ((0, 2, 3, 4, 6, 8), (0, -165, 30), (-14, 0, 18), 42), "Attack": ((0, 5, 8, 10, 11, 14), (45, -140, 34), (6, 0, 18), 42),
         "Hit": ((0, 1, 2, 4, 6, 9), (75, -115, 40), (-4, 0, 17), 40), "Death": ((2, 5, 9, 13, 17, 33), (70, -120, 75), (-8, 0, 10), 38)}


def preview_clips(only=None):
    open_stage()
    sc, rig = bpy.context.scene, bpy.data.objects["Armature"]
    sc.cycles.samples = 12
    rows = []
    for name, (at, eye, look, lens) in SHOTS.items():
        rig.animation_data.action = bpy.data.actions["Anim_MineRat_" + name]
        if getattr(rig.animation_data, "action_suitable_slots", None):
            rig.animation_data.action_slot = rig.animation_data.action_suitable_slots[0]
        row = []
        for f in at:
            sc.frame_set(f)
            row.append(shot(BACK if name == "Death" and f > 9 else eye, look, lens, (420, 290)))
        rows.append(row)
    save_sheet("rat_sheet_clips_a", [r[i:i + 3] for r in rows[:3] for i in (0, 3)])
    save_sheet("rat_sheet_clips_b", [r[i:i + 3] for r in rows[3:] for i in (0, 3)])

# =====================================================================================================================
# 9. Previews
# =====================================================================================================================


def stage_lights():
    sc = bpy.context.scene
    print("[RAT] rendering on", gpu(sc))
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.10, 0.11, 0.14, 1)
    for loc, power, size, c in (((1.3, -1.1, 1.5), 42, 0.5, (1, 0.82, 0.6)), ((0.6, 1.6, 1.0), 16, 0.7, (0.7, 0.8, 1)), ((-1.5, 0.6, 1.3), 34, 0.4, (1, 0.9, 0.75))):
        li = bpy.data.lights.new("l", "AREA")
        li.energy, li.size, li.color = power, size, c
        o = bpy.data.objects.new("l", li)
        sc.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (Vector((0, 0, 0.15)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    f = make_mesh("floor", np.array([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], float), [(0, 1, 2, 3)])
    m = bpy.data.materials.new("floor")
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.16, 0.14, 0.12, 1)
    f.data.materials.append(m)


def shot(eye, at, lens, size):
    """One picture as an array (rows from the top)"""
    sc = bpy.context.scene
    if not sc.camera:
        sc.camera = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(sc.camera)
    cam = sc.camera
    cam.data.lens, cam.data.clip_start = lens, 0.01
    cam.location = Vector(eye) / 100
    cam.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = os.path.join(OUT, "_rat_tmp.png")
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(sc.render.filepath, check_existing=False)
    a = np.empty(size[0] * size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    a = a.reshape(size[1], size[0], 4)[::-1].copy()
    a[:, -2:] = 1
    a[-2:] = 1
    return a


def save_sheet(name, rows):
    save_png(os.path.join(OUT, name + ".png"), np.concatenate([np.concatenate(r, 1) for r in rows], 0)[::-1])


def open_stage():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    for o in bpy.data.objects:
        if "LOD" in o.name:
            o.hide_render = True
    if bpy.context.scene.get("cm"):
        bpy.data.objects["Armature"].scale = (0.01,) * 3
    stage_lights()


def preview_mesh():
    open_stage()
    s = (760, 500)
    save_sheet("rat_sheet_mesh", [[shot((-10, -175, 45), (-24, 0, 17), 42, s), shot((95, -85, 45), (6, 0, 18), 50, s)],
                                  [shot((110, 12, 34), (20, 0, 18), 62, s), shot((75, 46, 40), (27, 0, 21), 62, s)],
                                  [shot((-95, 95, 70), (-22, 0, 15), 45, s), shot((50, -32, 12), (27, 0, 17), 45, s)]])


def main():
    words = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    words = words or ["mesh", "anim", "look", "preview"]
    if "mesh" in words:
        build_mesh()
    if "anim" in words:
        build_clips()
    if "look" in words:
        preview_mesh()
    if "preview" in words:
        preview_clips()


if __name__ == "__main__":
    main()
