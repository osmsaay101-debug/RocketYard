"""
Things that belong to the secret rock door in the crystal chamber (G-49), one texture set T_Mine_SecretDoor (1024 px): the crooked lamp that opens it
from outside (wall bracket + arm), the lever that opens it from inside (box + handle) and the old sign to the rocket (G-51).
Mine timber and rusty iron, no writing on anything.

  SM_SecretDoor_LampBracket   origin = hinge (turns about Y), the wall is at X = -6; the wire of the arm runs through the notch at its top
  SM_SecretDoor_LampArm       origin = hinge, along +X; glass in M_Dorm_LampGlow; its wire ends 7 cm inside the wall so that it still does when the arm is pulled
  SM_SecretDoor_LeverBase     origin = floor middle; the slot runs along X over the top and down the front (+X); axle 28 cm up, along Y
  SM_SecretDoor_LeverHandle   origin = axle, upright; turns about Y, free from -35 to +35 degrees
  SM_SecretDoor_ClueBoard     origin = floor middle, the wall is at X = -12: a painted steel plate on a post, looks to +X; the arrow points to -Y

Built in metres with Z up; Unreal gets (x, -y, z). Collision boxes: boxes_g49.json (the format of boxes_g37.json).

  blender --background --factory-startup --python Tools/Blender/build_secret_door_props_g49.py -- [q=0.5]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_mine_g37_common import *  # noqa: E402,F403
from build_mine_g37_common import OUT, WORK, kit, road  # noqa: E402
import numpy as np  # noqa: E402

T, R = Matrix.Translation, lambda a, ax="Z": Matrix.Rotation(a, 4, ax)
HI = 1.0                                                                           # hanging pieces are baked a metre up: no dust from the ground on them
AXLE = 0.28
LAMP = T((0.385, 0.0, 0.004)) @ R(0.07, "X") @ R(-0.05, "Y") @ Matrix.Scale(0.80, 4)
style("lantern_iron", like="steel_dark", a="#4A4744", b="#353230", under="#8A8279", rust=0.6, wear=0.6, dust=0.0)
style("sign_paint", like="paint_yellow", a="#C8982C", b="#A87B22", under="#63503F", wear=0.50, rough=0.62, rust=0.42, grime=0.6, streaks=0.45, dust=0.1)
style("grip_cloth", like="cloth_canvas", a="#7D6A50", b="#54442F", under="#A08B6C", wear=0.5, bump=0.5, grime=0.9, dust=0.0)
style("wire", like="steel_rusty", a="#6A5A4C", b="#7A5030", rust=0.45, dust=0.0, edge=0.002)
style("door_iron", like="steel_rusty", a="#4C4039", b="#61412C", under="#958E86", rust=0.52, wear=0.8, dust=0.15, edge=0.006)
style("gear_iron", like="steel_rusty", a="#57493F", b="#6A4129", under="#A39C93", rust=0.42, wear=0.9, dust=0.15, edge=0.007)


# ---- the picture on the sign -----------------------------------------------------------------------------------------
SW, SH = 0.66, 0.46                                                                # the plate, metres
SIGN_BOLTS = [(sx * 0.292, sy * 0.192) for sx in (-1, 1) for sy in (-1, 1)]


def pictogram(px=1320):
    """Masks of the black stencil and of the rust that ran from the bolts. Origin: middle of the plate, x to the viewer's right, y up"""
    k, ny = px / SW, int(round(px * SH / SW))
    Y, X = np.mgrid[0:ny * 2, 0:px * 2]                                            # twice as fine, for smooth edges
    X, Y = (X + 0.5) / (2 * k) - SW / 2, (Y + 0.5) / (2 * k) - SH / 2
    ink = np.zeros(X.shape, bool)

    def poly(P):
        r = np.zeros(X.shape, bool)
        for (xa, ya), (xb, yb) in zip(P, P[1:] + P[:1]):
            if ya != yb:
                r ^= ((ya > Y) != (yb > Y)) & (X < xa + (Y - ya) / (yb - ya) * (xb - xa))
        return r

    frame = lambda d: (abs(X) < SW / 2 - d) & (abs(Y) < SH / 2 - d)
    ink |= frame(0.014) & ~frame(0.025)
    ink |= (abs(X) < 0.268) & (Y > -0.196) & (Y < -0.140) & ((X + Y) / 0.066 % 1.0 < 0.5)                      # hazard stripes along the foot
    cx, foot, high = -0.165, -0.036, 0.226                                         # the rocket: hull, fins, three flames
    half = lambda t: 0.036 + 0.009 * math.sin(min(1.0, t / 0.35) * PI / 2) if t < 0.35 else 0.045 * (1 - ((t - 0.35) / 0.65) ** 2) ** 0.85
    T_ = [i / 40 for i in range(41)]
    ink |= poly([(cx - half(t), foot + high * t) for t in T_] + [(cx + half(t), foot + high * t) for t in T_[::-1]])
    ink &= ~(np.hypot(X - cx, Y - foot - high * 0.60) < 0.0165)
    ink &= ~((abs(X - cx) < 0.06) & (abs(Y - foot - high * 0.20) < 0.0032))
    for q in (-1, 1):
        ink |= poly([(cx + q * a, foot + b) for a, b in ((0.051, 0.082), (0.090, 0.022), (0.090, -0.030), (0.066, -0.006), (0.043, -0.006), (0.047, 0.040))])
    for x, w, l in ((0.0, 0.012, 0.074), (-0.026, 0.0085, 0.046), (0.026, 0.0085, 0.046)):
        ink |= poly([(cx + x - w, foot - 0.012), (cx + x + w, foot - 0.012), (cx + x + w * 0.75, foot - 0.012 - l * 0.45), (cx + x, foot - 0.012 - l), (cx + x - w * 0.75, foot - 0.012 - l * 0.45)])
    ink |= poly([(-0.030, 0.028), (0.135, 0.028), (0.135, -0.020), (0.262, 0.058), (0.135, 0.136), (0.135, 0.088), (-0.030, 0.088)])     # the arrow
    a = ink.reshape(ny, 2, px, 2).mean(axis=(1, 3)).astype(np.float32)
    X, Y = X[::2, ::2], Y[::2, ::2]
    r = np.zeros_like(a)
    for i, (x, y) in enumerate(SIGN_BOLTS):
        d = y - Y
        for dx, w, l in ((0.0, 0.0085, 0.050), (0.007 - 0.004 * i, 0.0030, 0.105)):
            r = np.maximum(r, np.where(d > 0, np.exp(-d / l), 0) * np.exp(-((X - x - dx) / w) ** 2))
        r = np.maximum(r, np.exp(-(np.hypot(X - x, d) / 0.021) ** 4))
    out = []
    for name, v in (("txt_g51_sign", a), ("txt_g51_rust", r)):
        im = bpy.data.images.new(name, px, ny)
        im.colorspace_settings.name = "Non-Color"
        c = np.ones((ny, px, 4), np.float32)
        c[:, :, :3] = np.clip(v, 0, 1)[:, :, None]
        im.pixels.foreach_set(c.ravel())
        im.filepath_raw, im.file_format = os.path.join(WORK, name + ".png"), "PNG"
        im.save()
        out.append(im.filepath_raw)
    return out


# ---- parts -----------------------------------------------------------------------------------------------------------
def slab(s, outline, th, mat, loc=(0, 0, 0), rot=(0, 0, 0), b=0.0025, back=0.3):
    """A forged plate or split board: outline (x, y) counter-clockwise, front at +z with broken edges, back at z = 0"""
    n = len(outline)
    inset = []
    for i in range(n):
        p, a, c = Vector(outline[i]), Vector(outline[i - 1]), Vector(outline[(i + 1) % n])
        e, f = (p - a).normalized(), (c - p).normalized()
        m = Vector((-e.y - f.y, e.x + f.x))
        inset.append(p + m.normalized() * b * min(1.8, 1 / max(0.45, m.length / 2)))
    t = bmesh.new()
    V = [[t.verts.new((x, y, z)) for x, y in o] for o, z in ((outline, 0.0), (outline, th - b), (inset, th))]
    for A, B in zip(V, V[1:]):
        for k in range(n):
            t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]))
    t.faces.new(V[0][::-1])
    t.faces.new(V[2])
    n0, keep = len(s.bm.faces), s.density
    s.add(t, mat, loc, rot)
    s.bm.faces.ensure_lookup_table()
    s.bm.faces[n0 + 2 * n][s.td] = keep * back                                     # the back is hardly seen


def bolt(s, loc, normal, r=0.010, washer=True):
    """Washer and forged hexagonal head, each turned a little differently"""
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix().to_4x4()
    n = Vector(normal)
    if washer:
        s.cyl(r * 1.8, 0.004, Vector(loc) + n * 0.0008, "mine_iron_dark", rot=q @ R(s.u(0, 1)), segs=8)
    with s.at(Vector(loc) + n * (0.0024 if washer else 0.0), q @ R(s.u(0, 1))):                          # flat faces: a forged head, not a pea
        s.rivet((0, 0, 0), (0, 0, 1), r * 1.05, "bolt", segs=6, high=0.85)


def strip(s, L, w, t, loc, normal, along, mat, warp=0.0, bevel=0.0012, turn=0.0):
    """A board or iron lying on something: only the edges one sees are broken (20 triangles). loc = middle of its back"""
    z = Vector(normal).normalized()
    x = Vector(along).normalized()
    s.plank((L, w, t), Vector(loc) + z * t / 2, mat, rot=Matrix((x, z.cross(x), z)).transposed().to_4x4() @ R(turn), bevel=bevel, warp=warp)


def coil(s, c, axis, r, wire, turns, pitch, mat="wire", segs=3, steps=6):
    """Wire wound round something"""
    d = Vector(axis).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    n = int(turns * steps)
    s.tube([Vector(c) + d * pitch * (i / steps - turns / 2) + (u * math.cos(2 * PI * i / steps) + v * math.sin(2 * PI * i / steps)) * r * (1 + 0.04 * s.u(-1, 1)) for i in range(n + 1)], wire, mat, segs=segs)


def bracket(s):
    s.begin("bracket")
    with s.at((0, 0, HI)):
        F = (PI / 2, 0, PI / 2)                                                    # outline x -> Y, y -> Z, thickness -> +X
        side = [(0.022, -0.232), (0.034, -0.205), (0.021, -0.172), (0.026, -0.150), (0.043, -0.128), (0.047, -0.040), (0.045, 0.020), (0.052, 0.052), (0.050, 0.088), (0.036, 0.106), (0.022, 0.094), (0.013, 0.070), (0.010, 0.036)]
        out = [(0.0, -0.243)] + side + [(-y, z + 0.004 * math.sin(9 * z * 10)) for y, z in side[::-1]]
        s.density = 1.2
        slab(s, out, 0.009, "door_iron", (-0.060, 0, 0), F, b=0.003, back=0.1)
        for y, z in ((0.032, 0.078), (-0.033, 0.080), (0.030, -0.108), (-0.029, -0.112)):
            bolt(s, (-0.051, y, z), (1, 0, 0), 0.0095)
        bolt(s, (-0.051, 0.001, -0.202), (1, 0, 0), 0.0085)
        for sy in (1, -1):                                                         # the fork: two cheeks with a round eye, forged down into a foot
            eye = [(0.019 * math.cos(a), 0.019 * math.sin(a)) for a in [-1.9 + k * 0.62 for k in range(8)]]
            pts = [(-0.053, -0.050), (-0.040, -0.044), (-0.022, -0.026)] + eye + [(-0.034, 0.022), (-0.053, 0.026)]
            y = 0.0165 if sy > 0 else -0.0165 - 0.007
            slab(s, [(x, z) for x, z in pts][::1], 0.007, "door_iron", (0, y + (0.007 if sy > 0 else 0.0), 0) if False else (0, y + 0.007, 0), (PI / 2, 0, 0), b=0.0016, back=1.0)
            strip(s, 0.070, 0.020, 0.006, (-0.0515, sy * 0.0315, -0.010), (1, 0, 0), (0, 0, 1), "door_iron")     # the bent foot of the cheek
            s.rivet((-0.0455, sy * 0.0335, 0.013), (1, 0, 0), 0.0065)
            s.rivet((-0.0455, sy * 0.0335, -0.033), (1, 0, 0), 0.0065)
        s.cyl(0.0085, 0.062, (0, 0.002, 0), "gear_iron", rot=(PI / 2, 0, 0), segs=7)                          # hinge pin with a head ...
        s.lathe([(0.0, 0.006), (0.009, 0.0052), (0.0135, 0.001), (0.0135, -0.003)], (0, -0.0275, 0), "bolt", rot=(PI / 2, 0, 0), segs=10)
        s.tube([(0.012, 0.030, 0.012), (0.0, 0.030, 0.001), (-0.010, 0.030, -0.013), (-0.013, 0.034, -0.020)], 0.0017, "wire", segs=4)     # ... and a bent nail as split pin
        s.density = 1.0
        s.tube([(-0.052, 0, -0.142), (-0.028, 0.001, -0.128), (-0.020, 0.0, -0.096), (-0.024, 0, -0.068), (-0.050, 0, -0.046)], 0.0062, "mine_iron_dark", segs=5, smooth_path=2)     # a stay under the hinge
        for z in (0.0, 0.0):
            pass


def square_bar(s, pts, w, mat, twist=0.0, tw=(0.25, 0.75), w1=None):
    """Forged square bar through points, twisted between the parts tw of its length"""
    P = [Vector(p) for p in pts]
    L = [0.0]
    for a, b in zip(P, P[1:]):
        L.append(L[-1] + (b - a).length)
    rings = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        y = Vector((0, 1, 0))
        z = d.cross(y).normalized() * -1
        f = L[i] / L[-1]
        a = PI / 4 + twist * min(1.0, max(0.0, (f - tw[0]) / (tw[1] - tw[0])))
        r = (w + ((w1 or w) - w) * f) * 0.7071
        rings.append([p + (y * math.cos(a + k * PI / 2) + z * math.sin(a + k * PI / 2)) * r for k in range(4)])
    s.loft(rings, mat, smooth=False)


def arm_path(f):
    """The arm was bent once and beaten straight again, not very well"""
    x = 0.012 + 0.432 * f
    return Vector((x, 0.007 * math.sin(5.6 * f) * f, 0.016 * math.sin(3.6 * f) - 0.018 * max(0.0, f - 0.45) + 0.020 * max(0.0, f - 0.80) * 5 * f))


def lamp_iron(s):
    """The lantern of SM_Cave_LanternPost, hanging from z = 0"""
    s.lathe([(0.0, -0.050), (0.018, -0.052), (0.022, -0.073), (0.050, -0.083), (0.112, -0.119), (0.117, -0.128), (0.037, -0.121)], (0, 0, 0), "lantern_iron", segs=12)
    s.lathe([(0.0, -0.400), (0.085, -0.400), (0.092, -0.390), (0.092, -0.367), (0.072, -0.359), (0.0, -0.359)], (0, 0, 0), "lantern_iron", segs=12)
    for k in range(4):
        a = PI / 4 + k * PI / 2
        c, n = math.cos(a), math.sin(a)
        s.tube([(0.080 * c, 0.080 * n, -0.375), (0.097 * c, 0.097 * n, -0.255), (0.082 * c, 0.082 * n, -0.110)], 0.0055, "lantern_iron", segs=4)
    for z in (-0.255, -0.180):
        s.tube([(0.098 * math.cos(k * PI / 5), 0.098 * math.sin(k * PI / 5), z) for k in range(10)], 0.0035, "lantern_iron", segs=3, closed=True)
    s.cyl(0.016, 0.020, (0.074, 0.050, -0.379), "lantern_iron", rot=(0, PI / 2, 0.6), segs=8)                 # filler cap
    s.tube([(-0.115, 0, -0.120), (-0.100, 0, -0.060), (-0.030, 0.004, -0.016), (0.0, 0.006, -0.005), (0.032, 0.004, -0.017), (0.100, 0, -0.062), (0.115, 0, -0.120)], 0.0045, "wire", segs=5)   # bail
    for sx in (1, -1):
        s.rivet((sx * 0.113, 0, -0.122), (sx, 0, 0.2), 0.011)


def arm(s):
    s.begin("arm")
    with s.at((0, 0, HI)):
        s.density = 1.2
        s.lathe([(0.0092, -0.0155), (0.0185, -0.0145), (0.0195, -0.010), (0.0195, 0.010), (0.0185, 0.0145), (0.0092, 0.0155)], (0, 0, 0), "door_iron", rot=(PI / 2, 0, 0), segs=11)     # the eye
        n = 17
        square_bar(s, [arm_path(i / n) for i in range(n + 1)], 0.0185, "door_iron", twist=PI * 2.0, tw=(0.27, 0.60), w1=0.0135)
        e = arm_path(1.0)                                                          # its end is beaten thin and curled up
        s.tube([e - Vector((0.004, 0, 0)), e + Vector((0.016, 0, 0.004)), e + Vector((0.026, 0.001, 0.018)), e + Vector((0.020, 0.002, 0.033)), e + Vector((0.004, 0.002, 0.034)), e + Vector((-0.002, 0.001, 0.022))],
               0.0060, "door_iron", segs=5, smooth_path=2)
        a, b = arm_path(0.13), arm_path(0.24)                                      # mended: a splint, a bolt and wire
        s.beam(a + Vector((-0.012, 0, 0.0125)), b + Vector((0.016, 0, 0.0125)), 0.020, 0.006, "mine_iron_dark", up=(0, 0, 1), bevel=0)
        coil(s, a + Vector((0, 0, 0.002)), b - a, 0.0160, 0.0021, 2.2, 0.0048)
        coil(s, arm_path(0.255) + Vector((0, 0, 0.002)), b - a, 0.0158, 0.0021, 2.2, 0.0048)
        m = arm_path(0.185)
        bolt(s, m + Vector((0, 0, 0.0155)), (0, 0, 1), 0.0065, washer=False)
        lug = Vector((0.0, 0.0, 0.0))
        s.tube([lug + Vector((0.004, -0.010, 0.014)), lug + Vector((0.003, -0.009, 0.040)), lug + Vector((0.002, 0.0, 0.0535)), lug + Vector((0.003, 0.009, 0.040)), lug + Vector((0.004, 0.010, 0.014))], 0.0030,
               "mine_iron_dark", segs=5)                                           # a staple on the eye guides the wire
        w0 = arm_path(0.66)
        s.tube([(-0.130, 0.002, 0.052), (-0.050, 0.001, 0.0495), (0.002, 0.0, 0.0485), (0.090, -0.001, 0.0445), (0.190, 0.0, 0.0365), w0 + Vector((-0.012, 0, 0.0145)), w0 + Vector((0.006, 0.0, 0.0120))], 0.0024, "wire", segs=5)
        coil(s, w0 + Vector((0.006, 0, 0)), (1, 0, 0), 0.0130, 0.0022, 3.3, 0.0052)
        s.tube([w0 + Vector((0.014, 0.010, 0.008)), w0 + Vector((0.020, 0.020, 0.018)), w0 + Vector((0.032, 0.024, 0.020))], 0.0018, "wire", segs=4)      # the loose end
        h = Vector((0.385, 0, 0))                                                  # shackle from which the lantern hangs
        z = arm_path((0.385 - 0.012) / 0.432).z
        s.tube([(h.x, math.cos(t) * 0.0155, z - 0.006 + math.sin(t) * 0.0185) for t in [k * PI / 4 for k in range(8)]], 0.0036, "lantern_iron", segs=4, closed=True)
        s.density = 1.1
        old = s.frame
        s.frame = old @ T((0, 0, z - 0.022)) @ LAMP
        lamp_iron(s)
        s.frame = old
        s.density = 1.0
    return z - 0.022


def glass(drop):
    def extra(bm, uv, first):
        def build(t):
            segs, rows = 10, []
            for r, z in ((0.052, -0.358), (0.070, -0.300), (0.066, -0.205), (0.040, -0.122)):
                rows.append([t.verts.new(T((0, 0, drop)) @ LAMP @ Vector((r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), z))) for k in range(segs)])
            for a, b in zip(rows, rows[1:]):
                for k in range(segs):
                    t.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
        tint(bm, uv, build, first)
        return ["M_Dorm_LampGlow"]
    return extra


def gear(s, y, r, teeth, th, hole=True):
    """Ratchet wheel standing on the axle"""
    pts = []
    for k in range(teeth):
        a = 2 * PI * k / teeth
        d = 2 * PI / teeth
        pts += [(r * 0.875 * math.cos(a), r * 0.875 * math.sin(a)), (r * math.cos(a + d * 0.62), r * math.sin(a + d * 0.62)), (r * math.cos(a + d * 0.84), r * math.sin(a + d * 0.84))]
    s.prism(pts, th, "gear_iron", (0, y, AXLE), rot=(PI / 2, 0, 0))
    for sy in (1, -1):
        s.lathe([(r * 0.80, 0.0), (r * 0.79, 0.003), (r * 0.70, 0.003), (r * 0.69, 0.0)], (0, y + sy * th / 2, AXLE), "gear_iron", rot=(-sy * PI / 2, 0, 0), segs=15)
        s.lathe([(0.034, 0.0), (0.032, 0.007), (0.017, 0.007)], (0, y + sy * th / 2, AXLE), "gear_iron", rot=(-sy * PI / 2, 0, 0), segs=9)


def base(s):
    s.begin("base")
    X, Y, H, t = 0.200, 0.150, 0.335, 0.021
    for sy in (1, -1):                                                             # two skids, posts in the corners
        s.timber((-0.225, sy * 0.105, 0.021), (0.225, sy * 0.105, 0.021), 0.062, 0.042, "mine_wood_dark", n=2, rough=0.004, c=0.007)
        for sx in (1, -1):
            s.box((0.034, 0.034, 0.270), (sx * 0.158, sy * 0.108, 0.177), "mine_wood_dark", bevel=0)
        for k, h in enumerate((0.092, 0.096, 0.089)):                              # three boards on each side
            z = 0.044 + sum((0.092, 0.096, 0.089)[:k]) + 0.004 * k + h / 2
            strip(s, 0.392 + s.u(-0.012, 0.012), h, t, (s.u(-0.004, 0.004), sy * (Y - t - 0.012), z), (0, sy, 0), (1, 0, 0), "mine_wood", warp=0.0012, bevel=0.005, turn=s.u(-0.010, 0.010))
            for sx in (1, -1):
                s.nail((sx * 0.158 + s.u(-0.006, 0.006), sy * (Y - 0.0115), z + s.u(-0.018, 0.018)), (0, sy, 0), 0.0055)
    for k, h in enumerate((0.110, 0.074, 0.088)):                                  # the back
        z = 0.044 + sum((0.110, 0.074, 0.088)[:k]) + 0.004 * k + h / 2
        strip(s, 0.226, h, t, (-X + 0.022 + t / 2, s.u(-0.003, 0.003), z), (-1, 0, 0), (0, 1, 0), "mine_wood", warp=0.0012, bevel=0.005, turn=s.u(-0.010, 0.010))
    F = (PI / 2, 0, PI / 2)
    for y0, y1, top, jag in ((-0.122, -0.062, 0.325, 0), (0.064, 0.121, 0.322, 0)):                           # the front: a board on each side of the slot ...
        slab(s, [(y0, 0.046), (y1, 0.043), (y1 - 0.002, 0.18), (y1 + 0.001, top), (y0 + 0.001, top - 0.003), (y0 - 0.001, 0.2)], t, "mine_wood", (0.166, 0, 0), F, b=0.003, back=0.5)
        for z in (0.075, 0.295):
            s.nail((0.1875, (y0 + y1) / 2 + s.u(-0.012, 0.012), z), (1, 0, 0), 0.0055)
    slab(s, [(-0.058, 0.044), (0.060, 0.044), (0.060, 0.121), (0.053, 0.128), (0.047, 0.096), (0.030, 0.101), (0.024, 0.088), (0.004, 0.083), (-0.004, 0.104), (-0.010, 0.080), (-0.044, 0.073), (-0.058, 0.077)],
         0.018, "mine_cut", (0.164, 0, 0), F, b=0.003, back=0.6)                   # ... and the stump of the one that was broken out
    top = lambda L, w, x, y, along, mat, turn: strip(s, L, w, t, (x, y, H - t / 2), (0, 0, 1), along, mat, warp=0.0014, bevel=0.005, turn=turn)
    top(0.404, 0.088, 0.0, -0.106, (1, 0, 0), "mine_wood", 0.006)                  # the lid, open in the middle
    top(0.410, 0.079, 0.003, 0.1105, (1, 0, 0), "mine_wood", -0.008)
    top(0.136, 0.058, -0.172, 0.004, (0, 1, 0), "mine_wood_dark", 0.02)
    for x in (-0.166, 0.150):
        for y in (-0.128, 0.128):
            s.nail((x, y, H + 0.0125), (0, 0, 1), 0.006)
    for sy in (1, -1):                                                             # iron: slot edges, two straps over each side, bearing plates
        s.bar((-0.140, 0.0 + (-0.0605 if sy < 0 else 0.0705), H + 0.0125), (0.196, (-0.0605 if sy < 0 else 0.0705), H + 0.0125), (0.016, 0.005), "door_iron", bevel=0)
        for x in (-0.118, 0.112):
            strip(s, 0.285, 0.030, 0.0045, (x, sy * (Y - 0.0118), 0.195), (0, sy, 0), (0, 0, 1), "door_iron", turn=s.u(-0.02, 0.02))
            strip(s, 0.062, 0.030, 0.0045, (x, sy * (Y - 0.038), H + 0.0110), (0, 0, 1), (0, 1, 0), "door_iron")
            for z in (0.090, 0.200):
                s.rivet((x, sy * (Y - 0.0072), z), (0, sy, 0), 0.0075)
            s.rivet((x, sy * (Y - 0.052), H + 0.0157), (0, 0, 1), 0.0075)
        out = [(0.052, -0.030), (0.052, 0.030), (0.030, 0.043), (-0.030, 0.043), (-0.052, 0.030), (-0.052, -0.030), (-0.030, -0.043), (0.030, -0.043)]
        s.prism(out, 0.007, "door_iron", (0, sy * (Y - 0.0085), AXLE - 0.004), rot=(PI / 2, 0, 0))
        for sx in (1, -1):
            bolt(s, (sx * 0.037, sy * (Y - 0.005), AXLE - 0.004), (0, sy, 0), 0.0070, washer=False)
        s.lathe([(0.0, 0.016), (0.012, 0.015), (0.0155, 0.011), (0.0155, 0.0)], (0, sy * (Y - 0.005), AXLE), "gear_iron", rot=(-sy * PI / 2, 0, 0), segs=10)
    strip(s, 0.258, 0.026, 0.004, (0.1870, 0.0, 0.0600), (1, 0, 0), (0, 1, 0), "door_iron")  # a strap across the front holds it together
    for y in (-0.092, 0.092):
        s.rivet((0.1925, y, 0.0600), (1, 0, 0), 0.0075)
    s.cyl(0.0125, 0.270, (0, 0, AXLE), "gear_iron", rot=(PI / 2, 0, 0), segs=10)
    gear(s, 0.040, 0.118, 20, 0.013)
    s.lathe([(0.0125, -0.022), (0.052, -0.022), (0.052, -0.017), (0.036, -0.015), (0.036, 0.015), (0.052, 0.017), (0.052, 0.022), (0.0125, 0.022)], (0, -0.050, AXLE), "mine_wood_dark", rot=(PI / 2, 0, 0), segs=9)     # drum ...
    coil(s, (0, -0.050, AXLE), (0, 1, 0), 0.0385, 0.0032, 3.2, 0.0074, steps=8)
    s.tube([(-0.020, -0.050, AXLE - 0.034), (-0.120, -0.052, 0.170), (-0.196, -0.055, 0.128), (-0.222, -0.056, 0.080), (-0.232, -0.058, -0.010)], 0.0032, "wire", segs=4)        # ... and its cable, out at the back into the ground
    strip(s, 0.040, 0.040, 0.004, (-0.1885, -0.055, 0.130), (-1, 0, 0), (0, 1, 0), "door_iron")
    for x, y, r in ((0.215, 0.060, 0.030), (-0.10, 0.165, 0.034)):                 # stones that keep it from sliding
        s.lump(r, (x, y, r * 0.35), "concrete", (1.1, 0.8, 0.7), sub=0, rough=0.35)


def handle(s):
    s.begin("handle")
    with s.at((0, 0, HI)):
        s.density = 1.2
        s.lathe([(0.0130, -0.019), (0.0300, -0.018), (0.0330, -0.012), (0.0330, 0.012), (0.0300, 0.018), (0.0130, 0.019)], (0, 0, 0), "gear_iron", rot=(PI / 2, 0, 0), segs=11)
        C = lambda z: 0.010 * math.sin(max(0.0, z) * 7.0) * min(1.0, max(0.0, z) * 6)                          # slightly bent
        rings = []
        for z, a, b in ((-0.200, 0.009, 0.006), (-0.120, 0.010, 0.007), (-0.020, 0.018, 0.009), (0.030, 0.019, 0.009), (0.10, 0.0165, 0.008), (0.20, 0.0150, 0.0075), (0.30, 0.0140, 0.007), (0.40, 0.0130, 0.007), (0.50, 0.0125, 0.007), (0.630, 0.0120, 0.007)):
            x, c = C(z), min(a, b) * 0.35
            rings.append([(x + u, v, z) for u, v in ((-a, -b + c), (-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c))])
        s.loft(rings, "door_iron", smooth=False)
        # grip: strips of cloth wound on, thick in the middle, tied with wire
        x0 = C(0.55)
        s.density = 1.3
        g, k, N = [], 0, 9
        for i in range(N):
            z = 0.462 + 0.021 * i
            fat = 0.0205 + 0.0045 * math.sin(PI * (i + 0.5) / N) + s.u(-0.0010, 0.0012)
            for dz, r in ((0.0, fat - 0.0034), (0.0050, fat)):
                tilt = 0.34 * (1 if i % 2 else 0.85)
                g.append([(C(z) + r * 1.06 * math.cos(a), r * 0.90 * math.sin(a), z + dz + r * math.cos(a) * math.tan(tilt)) for a in [2 * PI * j / 8 for j in range(8)]])
        s.loft([[(C(0.455) + 0.012 * math.cos(2 * PI * j / 8), 0.010 * math.sin(2 * PI * j / 8), 0.455 + 0.004 * math.cos(2 * PI * j / 8)) for j in range(8)]] + g
               + [[(x0 + 0.011 * math.cos(2 * PI * j / 8), 0.010 * math.sin(2 * PI * j / 8), 0.655 + 0.004 * math.cos(2 * PI * j / 8)) for j in range(8)]], "grip_cloth", smooth=False)
        coil(s, (C(0.475), 0, 0.476), (0.30, 0, 1), 0.0222, 0.0016, 2.3, 0.0038)
        coil(s, (C(0.632), 0, 0.634), (0.30, 0, 1), 0.0218, 0.0016, 2.3, 0.0038)
        s.shell(lambda u, v: (C(0.47) - 0.018 - 0.020 * v - 0.010 * v * v + 0.004 * u, -0.012 + 0.020 * u - 0.006 * v + 0.004 * math.sin(4 * v), 0.476 - 0.062 * v + 0.006 * math.sin(5 * u + 3 * v)), 2, 3, 0.0016, "grip_cloth")  # a loose end
        s.lathe([(0.0, 0.670), (0.010, 0.668), (0.0165, 0.660), (0.0165, 0.650), (0.009, 0.642)], (x0 - 0.001, 0, 0), "gear_iron", segs=10)
        # catch: a small lever under the grip pulls the pawl out of the wheel
        s.density = 1.1
        s.tube([(C(0.40) + 0.014, 0, 0.402), (C(0.42) + 0.040, 0, 0.428), (C(0.46) + 0.047, 0.0, 0.480), (C(0.50) + 0.040, 0.0, 0.540)], 0.0048, "mine_iron_dark", segs=5, smooth_path=2)
        s.box((0.028, 0.022, 0.020), (C(0.40) + 0.004, 0, 0.402), "mine_iron_dark", bevel=0.002)
        s.rivet((C(0.40) + 0.008, -0.012, 0.402), (0, -1, 0), 0.0065)
        s.rivet((C(0.40) + 0.008, 0.012, 0.402), (0, 1, 0), 0.0065)
        s.tube([(C(0.42) + 0.030, 0, 0.418), (C(0.30) + 0.026, 0.008, 0.300), (C(0.18) + 0.022, 0.018, 0.170), (0.020, 0.030, 0.150)], 0.0030, "wire", segs=5)
        for z in (0.240,):
            coil(s, (C(z) + 0.006, 0.003, z), (0, 0, 1), 0.0205, 0.0018, 1.6, 0.0045)
        s.prism([(0.030, 0.152), (0.006, 0.156), (0.001, 0.130), (0.010, 0.106), (0.018, 0.110), (0.031, 0.130)], 0.013, "gear_iron", (0, 0.040, 0), rot=(PI / 2, 0, 0), bevel=0.0012)            # the pawl
        s.box((0.030, 0.042, 0.016), (0.014, 0.022, 0.143), "mine_iron_dark", bevel=0)
        # the counterweight: the head of an old sledge hammer, wired on
        s.density = 1.0
        a, b = 0.030, 0.029
        sec = lambda k: [(u * a * k, v * b * k) for u, v in ((-1, -0.55), (-0.55, -1), (0.55, -1), (1, -0.55), (1, 0.55), (0.55, 1), (-0.55, 1), (-1, 0.55))]
        s.loft([[(u, y, v - 0.158) for u, v in sec(k)] for y, k in ((-0.066, 0.84), (-0.060, 1.0), (-0.030, 0.98), (-0.022, 0.86), (0.022, 0.86), (0.030, 0.98), (0.060, 1.0), (0.066, 0.86))], "door_iron", smooth=False)
        coil(s, (0.0, 0.0, -0.158), (0, 1, 0), 0.0295, 0.0022, 3.3, 0.0060)
        s.tube([(0.012, 0.0, -0.194), (-0.013, 0.006, -0.196), (-0.016, 0.0, -0.188)], 0.0030, "wire", segs=4)


def clue(s, ink, rust):
    """A steel plate from the days when the silo was built, on a post of mine timber beside the hidden door"""
    o = s.begin("clue")
    px, top = 0.0, 1.80
    s.density = 0.6
    s.timber((px, 0.0, -0.06), (px + 0.004, -0.016, top), 0.108, 0.100, "mine_wood", up=(1, 0, 0), n=6, rough=0.006, c=0.011)
    s.density = 1.0
    for z in (0.10, 1.215):                                                        # hoops keep the split wood together
        s.box((0.112, 0.120, 0.034), (px + 0.001, -0.016 * z / top, z), "door_iron", bevel=0.003)
        s.rivet((px + 0.057, 0.020 - 0.016 * z / top, z), (1, 0, 0), 0.0075)
    for x, y, r in ((0.105, -0.060, 0.062), (0.060, 0.105, 0.075), (-0.015, -0.115, 0.066), (0.120, 0.045, 0.040)):     # stones hold its foot
        s.lump(r, (x, y, r * 0.30), "concrete", (1.0, 1.15, 0.75), sub=1, rough=0.34)
    F = T((px + 0.076, -0.012, 1.495)) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))) @ R(-0.038)                 # picture x -> +y (Unreal -Y), y -> up, z -> out of the wall
    with s.at((0, 0, 0), F):
        for y in (-0.150, 0.150):                                                  # two flat irons behind it, bolted to the post
            s.box((0.640, 0.040, 0.007), (0.0, y, -0.0075), "door_iron", bevel=0.001)
        s.density = 1.7

        def plate(u, v):
            x, y = (u - 0.5) * SW, (v - 0.5) * SH
            z = 0.0035 * math.sin(5.2 * u + 0.6) * math.sin(3.4 * v)
            z += 0.115 * max(0.0, x / SW * 2 + y / SH * 2 - 1.62) ** 1.3           # one corner was bent forward ...
            z -= 0.020 * max(0.0, -x / SW * 2 - y / SH * 2 - 1.60)                 # ... and another one back
            return x, y, z + 0.004
        s.shell(plate, 16, 12, 0.0032, "sign_paint", smooth=False)
        s.density = 1.2
        for i, (x, y) in enumerate(SIGN_BOLTS):
            bolt(s, (x, y, plate(x / SW + 0.5, y / SH + 0.5)[2] + 0.0016), (0, 0, 1), 0.0085)
        s.density = 1.0
    p = Paint("sign_paint", o)
    u, v, n = (F.to_3x3() @ Vector(q) for q in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    p.decal(ink, F.translation, u, v, (SW, SH), n, "#17150F", rough=0.7, worn=0.6, depth=0.09)
    p.decal(rust, F.translation, u, v, (SW, SH), n, "#5E2F18", rough=0.92, worn=0.15, depth=0.09)
    for m in ("mine_wood", "mine_wood_dark"):                                      # damp creeps up the box as on the posts of the mine
        q = Paint(m)
        q.put(q.mul(q.ramp(q.m("ADD", q.z, q.m("MULTIPLY", q.noise(6.0, 4.0), 0.12)), 0.19, 0.05), 0.6), lin("#2B231B"), 0.65)


def thrift(s, tag, fn):
    """Less texture where nobody looks: fn(centre, normal) -> factor"""
    s._end()
    a, b, off = s.tags[tag]
    s.bm.faces.ensure_lookup_table()
    for f in s.bm.faces[a:b]:
        f.normal_update()
        f[s.td] *= fn(f.calc_center_median() - off, f.normal)


def unseen(c, n):
    """The box of the lever: undersides, the inside, faces towards each other"""
    if n.z < -0.6:
        return 0.15
    if c.z < 0.325 and abs(c.x) < 0.163 and abs(c.y) < 0.118 and abs(n.y if abs(c.y) > 0.09 else n.x) > 0.6 and c.x * n.x + c.y * n.y < 0:
        return 0.35
    return 1.0


# ---- pictures --------------------------------------------------------------------------------------------------------
def pictures(ob):
    """The pieces as they stand in the game: lamp and lever at a wall, the board against it"""
    for o in ob.values():
        o.hide_render = True
    made = []

    def put(name, m):
        o = ob[name].copy()
        bpy.context.scene.collection.objects.link(o)
        o.matrix_world, o.hide_render = m, False
        made.append(o)

    def pic(name, target, r, cam, size=(1100, 760)):
        t = Vector(target)
        shoot("g49_props_" + name, (t - Vector((r,) * 3), t + Vector((r,) * 3)), cam, size=size)

    w = bpy.data.meshes.new("wall")
    w.from_pydata([(-0.0605, -4, -0.1), (-0.0605, 4, -0.1), (-0.0605, 4, 4), (-0.0605, -4, 4)], [], [(0, 1, 2, 3)])
    wall = bpy.data.objects.new("wall", w)
    m = bpy.data.materials.new("wall")
    m.use_nodes = True
    b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.10, 0.09, 0.085, 1), 0.95
    w.materials.append(m)
    bpy.context.scene.collection.objects.link(wall)
    put("LampBracket", T((0, 0, 1.55)))
    put("LampArm", T((0, 0, 1.55)))
    put("LeverBase", T((0.30, -0.95, 0)))
    put("LeverHandle", T((0.30, -0.95, AXLE)) @ R(-0.45, "Y"))
    put("ClueBoard", T((0.0600, 0.80, 0)))
    pic("all", (0.1, 0.0, 0.85), 0.80, (1.0, -0.42, 0.18), (1200, 900))
    pic("lamp", (0.17, 0.0, 1.45), 0.19, (0.55, -1.0, 0.25))
    pic("lamp_eye", (0.20, 0.0, 1.45), 0.21, (1.0, 0.65, 0.10))
    pic("hinge", (0.03, 0.0, 1.53), 0.085, (0.8, -1.0, 0.55))
    pic("lever", (0.33, -0.95, 0.42), 0.37, (1.0, -0.75, 0.45), (900, 1000))
    wall.hide_render = True
    pic("lever_back", (0.28, -0.95, 0.38), 0.34, (-0.55, 1.0, 0.7), (900, 900))
    pic("board_back", (0.02, 0.80, 1.45), 0.36, (-1.0, 0.5, 0.35), (900, 900))
    wall.hide_render = False
    pic("box", (0.32, -0.95, 0.22), 0.18, (1.0, -0.6, 0.55))
    pic("box_front", (0.34, -0.95, 0.22), 0.17, (1.0, 0.18, 0.22))
    pic("grip", (0.13, -0.95, 0.80), 0.11, (0.8, -1.0, 0.2))
    pic("board", (0.02, 0.80, 1.49), 0.30, (1.0, 0.0, 0.05), (1100, 900))
    pic("board_side", (0.02, 0.80, 0.95), 0.75, (1.0, -0.8, 0.15), (900, 1100))
    wall.location.x = 0.0
    made[1].matrix_world = T((0, 0, 1.55)) @ R(0.61, "Y")                          # pulled down 35 degrees
    made[3].matrix_world = T((0.30, -0.95, AXLE)) @ R(0.60, "Y")
    pic("pulled", (0.17, 0.0, 1.42), 0.21, (0.45, -1.0, 0.25))
    pic("lever_on", (0.36, -0.95, 0.40), 0.36, (0.5, -1.0, 0.45), (900, 900))


def main():
    _, q = road.args()
    ink, rust = pictogram()
    s = Parts("Mine_SecretDoor", 11)
    bracket(s)
    drop = arm(s)
    base(s)
    handle(s)
    clue(s, ink, rust)
    thrift(s, "base", unseen)
    thrift(s, "clue", lambda c, n: 0.35 if abs(n.x) < 0.5 or n.x < 0 else 1.0)
    for m in ("bracket", "arm", "handle"):
        thrift(s, m, lambda c, n: 1.35)
    up = T((0, 0, -HI))
    s.bake(int(1024 * q), 32 if q == 1 else 8)
    # collision in cm, Unreal axes: centre, size, yaw, pitch, roll
    boxes = {
        "SM_SecretDoor_LampBracket": [[-3, 0, -7, 6, 10, 34, 0, 0, 0]],
        "SM_SecretDoor_LampArm": [[22, 0, 1, 44, 5, 5, 0, 0, 0], [38.5, 0, -18, 19, 19, 30, 0, 0, 0]],
        "SM_SecretDoor_LeverBase": [[0, 0, 17.5, 41, 30, 35, 0, 0, 0]],
        "SM_SecretDoor_LeverHandle": [[1, 0, 33.5, 5, 5, 66, 0, 0, 0]],
        "SM_SecretDoor_ClueBoard": [[0, 0, 90, 11, 12, 180, 0, 0, 0], [8, 1, 149.5, 4, 66, 47, 0, 0, 0]],
    }
    ob = {}
    for n, items, extra in (("LampBracket", [("bracket", up)], None), ("LampArm", [("arm", up)], glass(drop)), ("LeverBase", [("base", None)], None),
                            ("LeverHandle", [("handle", up)], None), ("ClueBoard", [("clue", None)], None)):
        ob[n] = s.export("SM_SecretDoor_" + n, items, extra=extra, show=False)
    json.dump(boxes, open(os.path.join(OUT, "boxes_g49.json"), "w"), indent=0)
    print("[G49] together %d triangles" % sum(len(p.vertices) - 2 for o in ob.values() for p in o.data.polygons))
    pictures(ob)


if __name__ == "__main__":
    main()
