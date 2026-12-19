"""
Timber, rails and small things of the mine (G-37), one texture set T_Mine_Timber: support arch, lantern post, rail, ore cart,
crate stack. Also writes the timber of the cave hall, the tunnel and the entrance for build_mine_g37_rock.py and all pieces
for build_mine_g37_silo.py (run those next, with the same DORM_PREVIEW folder).

  blender --background --factory-startup --python Tools/Blender/build_mine_g37_timber.py -- [q=0.5]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_mine_g37_common import *  # noqa: E402,F403
from build_mine_g37_common import OUT, WORK, road  # noqa: E402

T, R = Matrix.Translation, lambda a, ax="Z": Matrix.Rotation(a, 4, ax)
S = lambda x, y, z: Matrix.Diagonal((x, y, z, 1))
POST, LINTEL = 3.90, 7.10
style("crate_wood", like="wood_pale", a="#9C8058", b="#6B5338", under="#C4A679", wear=0.6, rough=0.85, dust=0.6, grime=0.7)
style("cart_iron", like="steel_rusty", a="#5A4A42", b="#71462C", under="#97908A", rust=0.62, wear=0.6, dust=0.5, edge=0.012)
style("mine_soil", kind="plain", a="#5B4736", b="#3E3026", under="#86705A", wear=0.3, rough=0.96, bump=0.6, dust=0.0)
style("drum_red", like="paint_red", a="#7E3026", b="#5C241C", under="#7C776F", wear=0.7, rough=0.65, rust=0.7, dust=0.5)
style("lantern_iron", like="steel_dark", a="#4A4744", b="#353230", under="#8A8279", rust=0.6, wear=0.6, dust=0.0)


def strap(s, z, w, d, h=0.07, mat="mine_iron", bolts=1):
    """A flat iron band round a post, with bolts on the two sides that face the way"""
    s.box((w + 0.022, d + 0.022, h), (0, 0, z), mat, bevel=0.004)
    for sx in (1, -1):
        for y in ((0.0,) if bolts == 1 else (-d * 0.3, d * 0.3)):
            s.rivet((sx * (w / 2 + 0.011), y, z), (sx, 0, 0), 0.020)


def frame_parts(s):
    s.begin("post")                                                                # 0.42 x 0.42 x 3.90, foot at the origin
    s.timber((0, 0, 0), (0, 0, POST), 0.42, 0.42, "mine_wood", up=(1, 0, 0), n=9, rough=0.013, c=0.035)
    strap(s, 0.34, 0.42, 0.42, 0.09, bolts=2)
    strap(s, 2.92, 0.42, 0.42, 0.06)
    for sy in (1, -1):                                                             # wedges driven under the foot
        s.box((0.20, 0.17, 0.07), (0.03 * sy, sy * 0.24, 0.035), "mine_cut", rot=(sy * -0.16, 0, 0.2), bevel=0.008)
    s.box((0.10, 0.014, 0.16), (0.12, -0.215, 1.62), "mine_iron_dark", rot=(0.0, 0.05, 0), bevel=0.003)          # number plate
    s.tube([(0.02, 0.22, 2.35), (0.02, 0.31, 2.33), (0.02, 0.315, 2.40)], 0.012, "mine_iron_dark", segs=5)    # a hook
    s.begin("lintel")                                                              # along Y, 0.48 x 0.44, centre at the origin
    s.density = 0.75
    s.timber((0, -LINTEL / 2, 0), (0, LINTEL / 2, 0), 0.48, 0.44, "mine_wood", n=13, rough=0.016, c=0.04)
    s.density = 1.0
    for y in (-2.1, 0.15, 2.2):
        s.box((0.505, 0.075, 0.465), (0, y, 0), "mine_iron", bevel=0.004)
        for sx in (1, -1):
            s.rivet((sx * 0.2525, y, 0.06 * (1 if y > 0 else -1)), (sx, 0, 0), 0.02)
    s.begin("brace")                                                               # local to a post at y = 0 (top at z = 3.90), leans to -Y
    s.timber((0, -0.10, 2.98), (0, -1.02, 3.74), 0.26, 0.24, "mine_wood_dark", up=(1, 0, 0), n=4, rough=0.010, c=0.02)
    for sx in (1, -1):
        for y, z in ((-0.27, 3.12), (-0.80, 3.56)):
            s.box((0.012, 0.15, 0.09), (sx * 0.126, y, z), "mine_iron", rot=(-0.69, 0, 0), bevel=0.002)
            s.rivet((sx * 0.132, y, z), (sx, 0, 0), 0.018)
    s.begin("plate")                                                               # T-shaped irons on both sides of the joint
    for sx in (1, -1):
        s.prism([(-0.30, 0.10), (-0.30, -0.06), (-0.09, -0.06), (-0.07, -0.42), (0.07, -0.42), (0.09, -0.06), (0.30, -0.06), (0.30, 0.10)], 0.014, "mine_iron",
                (sx * 0.2475, 0, POST + 0.0), rot=(PI / 2, 0, PI / 2), bevel=0.003)
        for y, z in ((-0.23, 0.02), (0.23, 0.02), (0.0, 0.02), (0.0, -0.20), (0.0, -0.35)):
            s.rivet((sx * 0.2545, y, POST + z), (sx, 0, 0), 0.024, high=0.75)


def lantern(s):
    s.begin("lantern")
    s.timber((0, 0, 0), (0, 0, 2.50), 0.18, 0.18, "mine_wood", up=(1, 0, 0), n=6, rough=0.008, c=0.02)
    strap(s, 0.20, 0.18, 0.18, 0.05)
    strap(s, 2.10, 0.18, 0.18, 0.04)
    s.timber((-0.05, 0, 2.36), (0.56, 0, 2.36), 0.11, 0.13, "mine_wood_dark", n=3, rough=0.005, c=0.012)
    s.beam((0.07, 0, 2.02), (0.38, 0, 2.31), 0.07, 0.06, "mine_wood_dark", up=(0, 1, 0), bevel=0.006)
    s.box((0.05, 0.13, 0.15), (0.44, 0, 2.36), "mine_iron", bevel=0.003)
    s.tube([(0.46, 0, 2.295), (0.46, 0, 2.262), (0.475, 0, 2.245), (0.46, 0, 2.232)], 0.007, "lantern_iron", segs=5)
    s.lathe([(0.0, 2.245), (0.018, 2.243), (0.022, 2.222), (0.050, 2.212), (0.112, 2.176), (0.116, 2.168), (0.070, 2.172)], (0.46, 0, 0), "lantern_iron", segs=12)
    s.lathe([(0.0, 1.895), (0.085, 1.895), (0.092, 1.905), (0.092, 1.928), (0.072, 1.936), (0.0, 1.936)], (0.46, 0, 0), "lantern_iron", segs=12)
    for k in range(4):
        a = PI / 4 + k * PI / 2
        c, n = math.cos(a), math.sin(a)
        s.tube([(0.46 + 0.080 * c, 0.080 * n, 1.92), (0.46 + 0.097 * c, 0.097 * n, 2.04), (0.46 + 0.082 * c, 0.082 * n, 2.185)], 0.0055, "lantern_iron", segs=4)
    s.lathe([(0.100, 2.034), (0.100, 2.046)], (0.46, 0, 0), "lantern_iron", segs=12)
    for k in range(4):
        a = 1.6 * k + 0.5
        s.lump(s.u(0.05, 0.08), (0.12 * math.cos(a), 0.12 * math.sin(a), 0.03), "concrete", (1, 1, 0.7), sub=1, rough=0.3)


def glass(bm, uv, first):
    def build(t):
        segs, rows = 10, []
        for r, z in ((0.050, 1.937), (0.066, 1.975), (0.068, 2.06), (0.052, 2.13), (0.040, 2.172)):
            rows.append([t.verts.new((0.46 + r * math.cos(2 * PI * k / segs), r * math.sin(2 * PI * k / segs), z)) for k in range(segs)])
        for a, b in zip(rows, rows[1:]):
            for k in range(segs):
                t.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    tint(bm, uv, build, first)
    return ["M_Dorm_LampGlow"]


RAIL = [(-0.062, 0.0), (0.062, 0.0), (0.060, 0.012), (0.014, 0.022), (0.011, 0.068), (0.030, 0.080), (0.032, 0.098), (0.024, 0.106), (-0.024, 0.106), (-0.032, 0.098), (-0.030, 0.080), (-0.011, 0.068), (-0.014, 0.022), (-0.060, 0.012)]


def rails(s):
    s.begin("rail")                                                                # 3 m of one rail on y = 0, foot at z = 0.114
    s.density = 1.1
    s.prism([(y, z) for y, z in RAIL], 3.0, "rail_worn", (0, 0, 0.114), rot=(PI / 2, 0, PI / 2))
    s.density = 1.0
    for sy in (1, -1):                                                             # fish plate at the end, half of the joint
        s.box((0.22, 0.010, 0.044), (1.39, sy * 0.017, 0.114 + 0.045), "mine_iron", bevel=0.002)
        s.rivet((1.36, sy * 0.022, 0.114 + 0.045), (0, sy, 0), 0.012)
        s.rivet((1.45, sy * 0.022, 0.114 + 0.045), (0, sy, 0), 0.012)
    for v, yaw in (("tie_a", 0.0), ("tie_b", 0.03)):
        s.begin(v)
        s.timber((0, -0.70, 0.045), (0, 0.70, 0.045), 0.235, 0.13, "mine_wood_dark", n=6, rough=0.010, c=0.02)
        for sy in (1, -1):
            s.box((0.17, 0.20, 0.010), (0, sy * 0.52, 0.112), "mine_iron", bevel=0.002)
            for sx in (1, -1):
                s.box((0.030, 0.034, 0.022), (sx * 0.045, sy * 0.52 + sx * 0.074, 0.124), "mine_iron_dark", bevel=0.005)


def cart(s):
    s.begin("cart")
    ring = lambda x, y, z: [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    s.density = 1.1
    t = bmesh.new()                                                                # the tub: outside, rim, inside, all in one skin
    rows = [[t.verts.new(p) for p in ring(*q)] for q in ((0.60, 0.36, 0.29), (0.64, 0.42, 0.31), (0.735, 0.492, 0.965), (0.715, 0.472, 0.965), (0.622, 0.40, 0.335))]
    for a, b in zip(rows, rows[1:]):
        for k in range(4):
            t.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    t.faces.new(rows[0])
    t.faces.new(rows[-1])
    s.add(t, "cart_iron")
    for a, b in (((-0.75, -0.492), (0.75, -0.492)), ((-0.75, 0.492), (0.75, 0.492))):
        s.bar((a[0], a[1], 0.965), (b[0], b[1], 0.965), (0.05, 0.05), "mine_iron", bevel=0.008)
    for sx in (1, -1):
        s.bar((sx * 0.735, -0.50, 0.965), (sx * 0.735, 0.50, 0.965), (0.05, 0.05), "mine_iron", bevel=0.008)
    lean = math.atan2(0.072, 0.655)
    for sy in (1, -1):
        for x in (-0.56, -0.19, 0.19, 0.56):                                       # ribs with rivets
            s.box((0.065, 0.014, 0.63), (x, sy * 0.465, 0.64), "mine_iron", rot=(-sy * lean, 0, 0), bevel=0.003)
            for z in (0.40, 0.64, 0.88):
                s.rivet((x, sy * (0.423 + (z - 0.31) * 0.110 + 0.016), z), (0, sy, 0), 0.015)
        s.box((1.44, 0.014, 0.055), (0, sy * 0.442, 0.40), "mine_iron", rot=(-sy * lean, 0, 0), bevel=0.003)
    for sx in (1, -1):
        for y in (-0.28, 0.28):
            s.box((0.014, 0.060, 0.63), (sx * 0.697, y, 0.64), "mine_iron", rot=(0, sx * 0.145, 0), bevel=0.003)
            for z in (0.42, 0.66, 0.88):
                s.rivet((sx * (0.655 + (z - 0.31) * 0.145 + 0.014), y, z), (sx, 0, 0), 0.015)
        s.timber((sx * 0.87, -0.43, 0.885), (sx * 0.87, 0.43, 0.885), 0.14, 0.14, "mine_wood_dark", n=3, rough=0.006, c=0.02)   # buffers
        for y in (-0.26, 0.26):
            s.box((0.13, 0.05, 0.05), (sx * 0.775, y, 0.885), "mine_iron", bevel=0.004)
            s.rivet((sx * 0.94, y, 0.885), (sx, 0, 0), 0.02)
        s.tube([(sx * 0.66, 0, 0.27), (sx * 0.84, 0, 0.27), (sx * 0.91, 0, 0.30), (sx * 0.90, 0, 0.36), (sx * 0.85, 0, 0.35)], 0.016, "mine_iron_dark", segs=6)
    for sy in (1, -1):
        s.box((1.44, 0.07, 0.11), (0, sy * 0.28, 0.245), "mine_iron_dark", bevel=0.006)
    for x in (-0.48, 0.48):
        s.cyl(0.026, 1.06, (x, 0, 0.16), "mine_iron_dark", rot=(PI / 2, 0, 0), segs=8)
        for sy in (1, -1):
            s.box((0.14, 0.09, 0.12), (x, sy * 0.36, 0.175), "mine_iron", bevel=0.010)
            s.lathe([(0.028, 0.045), (0.050, 0.045), (0.050, 0.020), (0.105, 0.016), (0.110, 0.030), (0.130, 0.030), (0.134, -0.012), (0.152, -0.014), (0.152, -0.028), (0.050, -0.028), (0.028, -0.028)],
                    (x, sy * 0.490, 0.16), "cart_iron", rot=(-sy * PI / 2, 0, 0), segs=16)
            s.rivet((x, sy * 0.532, 0.16), (0, sy, 0), 0.026)
    s.lump(0.5, (0.0, 0.0, 0.40), "mine_soil", (1.16, 0.72, 0.10), sub=2, rough=0.14, smooth=True)             # dirt left on the floor
    for x, y, r in ((0.30, 0.12, 0.07), (-0.34, -0.14, 0.09), (-0.22, 0.17, 0.05), (0.12, -0.2, 0.06)):
        s.lump(r, (x, y, 0.42), "mine_soil", (1, 0.8, 0.7), sub=1, rough=0.3)


def crate(s, tag, w, h, cross):
    o = s.begin(tag)
    b, g = 0.028, 0.006
    n = 4
    bw = (w - 0.02) / n
    for a in range(4):
        with s.at((0, 0, 0), (0, 0, a * PI / 2)):
            for k in range(n):                                                     # boards lie across, one over the other
                z = 0.03 + (h - 0.06) * (k + 0.5) / n
                s.plank((w - 0.06 - s.u(0, 0.01), (h - 0.06) / n - g, b), (0, -(w / 2 - 0.035), z), "crate_wood", rot=(PI / 2, 0, s.u(-0.004, 0.004)), bevel=0.006)
            for sx in (1, -1):
                s.box((0.085, 0.024, h - 0.01), (sx * (w / 2 - 0.045), -(w / 2 - 0.012), h / 2), "crate_wood", bevel=0.005)
                for z in (0.10, h / 2, h - 0.10):
                    s.nail((sx * (w / 2 - 0.045), -(w / 2 + 0.0015), z), (0, -1, 0), 0.010)
            if cross and a % 2 == 0:
                L = math.hypot(w - 0.2, h - 0.1)
                s.box((L, 0.020, 0.075), (0, -(w / 2 - 0.013), h / 2), "crate_wood", rot=(0, math.atan2(h - 0.1, w - 0.2), 0), bevel=0.004)
            if not cross and a == 1:                                               # a rope handle
                s.tube([(-0.11, -w / 2 - 0.002, h * 0.66), (-0.09, -w / 2 - 0.045, h * 0.58), (0.0, -w / 2 - 0.055, h * 0.54), (0.09, -w / 2 - 0.045, h * 0.58), (0.11, -w / 2 - 0.002, h * 0.66)],
                       0.013, "rope", segs=6, smooth_path=2)
    for k in range(n):
        s.plank((w - 0.012, bw - g, 0.026), (0, -w / 2 + 0.01 + bw * (k + 0.5), h - 0.012), "crate_wood", rot=(0, s.u(-0.004, 0.004), 0), bevel=0.006)
    for sx in (1, -1):
        s.box((0.085, w - 0.10, 0.022), (sx * (w / 2 - 0.10), 0, h + 0.006), "crate_wood", bevel=0.004)
        for y in (-0.3, 0.3):
            s.nail((sx * (w / 2 - 0.10), y * w, h + 0.0175), (0, 0, 1), 0.010)
    for sx in (1, -1):                                                             # corner irons
        for sy in (1, -1):
            for z in (0.045, h - 0.05):
                s.box((0.10, 0.10, 0.06), (sx * (w / 2 - 0.044), sy * (w / 2 - 0.044), z), "mine_iron", bevel=0.004)
    return o


def keg(s):
    s.begin("keg")                                                                 # a small steel drum of lamp oil
    s.lathe([(0.0, 0.015), (0.225, 0.015), (0.235, 0.0), (0.248, 0.01), (0.245, 0.03), (0.245, 0.27), (0.257, 0.285), (0.257, 0.30), (0.245, 0.315), (0.245, 0.56), (0.257, 0.575), (0.257, 0.59),
             (0.245, 0.605), (0.245, 0.845), (0.252, 0.862), (0.242, 0.872), (0.232, 0.862), (0.228, 0.845), (0.0, 0.845)], (0, 0, 0), "drum_red", segs=20)
    s.cyl(0.030, 0.022, (0.13, 0.06, 0.856), "mine_iron", segs=8)
    s.cyl(0.018, 0.018, (-0.15, -0.05, 0.854), "mine_iron", segs=8)


def islands(name):
    """The old timber boxes of a cave model -> (frame, width, depth, length), long side along the frame's Z"""
    import build_mine_g37_rock as rock
    out = []
    for vs, _ in rock.load(name).get("Wood", []):
        c = sum(vs, Vector()) / 8
        near = sorted(((v - vs[0]) for v in vs[1:]), key=lambda e: e.length)
        ax = [near[0]]
        for e in near[1:]:
            if all(abs(e.normalized().dot(a.normalized())) < 0.02 for a in ax) and len(ax) < 3:
                ax.append(e)
        ax.sort(key=lambda e: e.length)
        z = ax[2].normalized()
        if (z.z if abs(z.z) > 0.5 else z.y) < 0:
            z = -z
        out.append((c, z, ax[2].length, ax[0].length, ax[1].length))
    return out


def set_timber(name):
    """Posts, lintels, irons and braces where the old plain boxes were"""
    items = []
    for c, z, L, a, b in islands(name):
        if abs(z.z) > 0.5:
            x = (Vector((1, 0, 0)) - z * z.x).normalized()
            F = Matrix((x, z.cross(x), z)).transposed().to_4x4()
            side = 1 if c.y > 0 else -1
            foot = c - z * L / 2
            flip = S(1, side, 1)
            w = min(a, b) / 0.42
            n = 2 if L > 5 else 1                                                  # a long post is spliced from two
            for k in range(n):
                items.append(("post", T(foot + z * L * k / n) @ F @ flip @ (R(PI) if k else Matrix()) @ S(w, w, L / n / POST)))
            if n == 2:
                items.append(("plate", T(foot + z * (L / 2 - POST * w)) @ F @ flip @ S(w * 0.9, w, w)))
            up = T(foot + z * (L - 0.06 - POST)) @ F @ flip
            items += [("plate", up), ("brace", up)]
        else:
            n = 2 if L > 9 else 1
            up = Vector((0, 0, 1))
            if n == 1:                                                             # the tunnel slopes: the lintel lies square on its posts
                q = next((q for q in islands(name) if abs(q[1].z) > 0.5 and abs(q[0].x - c.x) < 0.5), None)
                up = q[1]
                top = q[0] + up * (q[2] / 2 + min(a, b) * 0.40)
                c = Vector((top.x, c.y, top.z))
            x = z.cross(up).normalized()
            F = Matrix((x, z, x.cross(z))).transposed().to_4x4()
            for k in range(n):
                items.append(("lintel", T(c + z * L * ((k + 0.5) / n - 0.5)) @ F @ (R(PI) if k else Matrix()) @ S(b / 0.48 if n == 1 else 1, L / n / LINTEL, min(a, b) / 0.44)))
    return items


def main():
    _, q = road.args()
    txt = text_png("crate", [("PATLAYICI", 0.46, 0.66), ("MADEN DEPOSU 3", 0.20, 0.22)], (1024, 512))
    s = Parts("Mine_Timber", 4)
    frame_parts(s)
    lantern(s)
    rails(s)
    cart(s)
    a = crate(s, "crate_a", 0.82, 0.83, False)
    crate(s, "crate_b", 0.70, 0.71, True)
    keg(s)
    p = Paint("crate_wood", a)
    p.decal(txt, (0, -0.40, 0.42), (1, 0, 0), (0, 0, 1), (0.62, 0.31), (0, -1, 0), "#2A211B", worn=0.25, depth=0.06)
    p.decal(txt, (0, 0.40, 0.42), (-1, 0, 0), (0, 0, 1), (0.62, 0.31), (0, 1, 0), "#2A211B", worn=0.25, depth=0.06)
    for m in ("mine_wood", "mine_wood_dark"):                                      # damp creeps up from the ground
        p = Paint(m, (0, 0, 0))
        p.put(p.mul(p.ramp(p.m("ADD", p.z, p.m("MULTIPLY", p.noise(3.0, 4.0), 0.9)), 1.15, 0.35), 0.72), lin("#2B231B"), 0.6)
    s.bake(int(2048 * q), 24 if q == 1 else 8)
    arch = [("lintel", T((0, 0, 3.92)))]
    for sy in (1, -1):
        m = T((0, sy * 3.2, 0)) @ S(1, sy, 1)
        arch += [("post", m @ S(1, 1, 3.70 / POST)), ("plate", m @ T((0, 0, -0.06))), ("brace", m @ T((0, 0, -0.04)))]
    s.export("SM_Cave_TimberArch", arch)
    s.export("SM_Cave_LanternPost", [("lantern", None)], extra=glass, shots=[("close", (0.8, -1, 0.1), (0.4, 0, 2.1), 0.30)])
    rail = []
    for sy in (1, -1):
        rail += [("rail", T((1.5, sy * 0.52, 0))), ("rail", T((-1.5, sy * 0.52, 0)) @ R(PI))]
    for k in range(6):
        rail.append(("tie_a" if k % 2 else "tie_b", T((-2.5 + k, 0.02 * (rnd(k) - 0.5), 0)) @ R((PI if k in (2, 3) else 0) + 0.05 * (rnd(k, 3) - 0.5))))
    s.export("SM_Cave_RailStraight", rail, shots=[("close", (0.6, -1, 0.6), (1.4, -0.5, 0.15), 0.45)])
    s.export("SM_Cave_Minecart", [("cart", None)])
    s.export("SM_Cave_CrateStack", [("crate_a", T((-0.35, 0.22, 0))), ("crate_b", T((0.55, -0.28, 0))), ("crate_b", T((-0.20, 0.10, 0.845)) @ R(PI / 2 + 0.12) @ S(0.83, 0.83, 0.83)), ("keg", T((0.55, 0.48, 0)))])
    json.dump(s.freeze(), open(os.path.join(WORK, "Mine_Timber.json"), "w"))       # build_mine_g37_silo.py uses the same pieces
    road.OUT = WORK                                                                # joined into the rock models by the next script
    for n in ("SM_Cave_CentralHall", "SM_Cave_TunnelWide", "SM_Cave_EntrancePortal"):
        s.export(n + "_Timber", set_timber(n))
    road.OUT = OUT


if __name__ == "__main__":
    main()
