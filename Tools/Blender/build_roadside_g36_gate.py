"""
The iron gate at the dorm end of the bridge (G-36): SM_DormBridgeGate_Frame, _DoorL, _DoorR, _Chains. See build_roadside_g36_common.py.

  blender.exe --background --factory-startup --python build_roadside_g36_gate.py -- [q=0.5]

Metres, Z up, the bridge runs along X. ADormBridgeGate hangs the doors at y = -+2.62 (Unreal), swings them by 92 degrees and
shows the chains while it is locked. Closed doors fill the opening: DoorL reaches from its hinge towards +Y (Unreal), DoorR towards -Y.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_roadside_g36_common import *  # noqa: E402,F403

style("gate_iron", like="paint_blue", a="#3F4644", b="#2E3432", under="#6E675F", wear=0.8, rough=0.6, rust=0.5, dust=0.5)
style("gate_rust", like="steel_rusty", a="#54443A", b="#694C3A", rust=0.5, dust=0.4)
style("gate_sign", like="paint_yellow", a="#C79A35", b="#A37B28", wear=0.6, rust=0.5, dust=0.0)
style("chain", like="steel", a="#7C7F7E", b="#5C5F5F", under="#B3B6B5", rough=0.45, rust=0.55, dust=0.0, edge=0.004)
style("lock_brass", like="steel", a="#A07F3C", b="#7A5E2A", under="#CDAA62", rough=0.4, rust=0.12, dust=0.0, edge=0.005)
style("footing", like="concrete", a="#8B867B", b="#69645A", wear=0.6, dust=0.8)
W = 2.62
SIGN = {1: 3.23, -1: 2.68}                                                         # on the bridge side it hangs lower, the roof of the cage hides the beam


def links(s, pts, mat="chain", pitch=0.072, r=0.0085, rx=0.023, ry=0.042, segs=8, tseg=5):
    """Oval links along a path, every second one turned by a right angle"""
    P = [Vector(p) for p in pts]
    run = [0.0]
    for a, b in zip(P, P[1:]):
        run.append(run[-1] + (b - a).length)
    n, up = int(run[-1] / pitch), None
    for i in range(n):
        d0 = (i + 0.5) * pitch
        k = max(j for j in range(len(run) - 1) if run[j] <= d0)
        u = (d0 - run[k]) / (run[k + 1] - run[k])
        c, d = P[k].lerp(P[k + 1], u), (P[k + 1] - P[k]).normalized()
        up = d.orthogonal().normalized() if up is None else (up - d * up.dot(d)).normalized()
        a, b = (up, d.cross(up)) if i % 2 else (d.cross(up), up)
        del b
        ring = [c + d * (ry * math.sin(2 * PI * q / segs)) + a * (rx * math.cos(2 * PI * q / segs)) for q in range(segs)]
        s.tube(ring, r, mat, segs=tseg, closed=True)


def rounded(hx, hy, z, rr, n=3):
    """Corner points of a rounded rectangle, for a chain round the two door posts"""
    out = []
    for cx, cy, a0 in ((hx - rr, hy - rr, 0), (-hx + rr, hy - rr, 90), (-hx + rr, -hy + rr, 180), (hx - rr, -hy + rr, 270)):
        for k in range(n):
            a = math.radians(a0 + 90 * k / (n - 1))
            out.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z))
    return out


def gate(q):
    txt = text_png("gate", [("KOĞUŞLAR", 0.62, 0.48)], (1024, 150), 1.25)
    s = Parts("Road_Gate", 38)

    o = s.begin("frame")
    for sy in (1, -1):
        y = sy * 2.76
        s.hbeam((0, y, 0.0), (0, y, 3.10), 0.26, 0.24, "gate_iron", t=0.022, up=(0, 1, 0))
        s.box((0.42, 0.36, 0.16), (0, y, 0.08), "footing", bevel=0.02)
        s.box((0.36, 0.31, 0.02), (0, y, 0.17), "gate_rust", bevel=0.003)
        for dx in (-0.145, 0.145):
            for dy in (-0.12, 0.12):
                s.cyl(0.013, 0.05, (dx, y + dy, 0.20), "bolt", segs=6)
        for f in (1, -1):                                                          # gusset plates between post and beam
            s.prism([(-0.16, 0.0), (0.50, 0.0), (0.50, -0.07), (0.10, -0.52), (-0.16, -0.52)], 0.012, "gate_rust", (f * 0.139, y, 3.07),
                    rot=(PI / 2, 0, -PI / 2 * sy))
            for u, v in ((-0.06, -0.10), (-0.06, -0.42), (0.10, -0.08), (0.28, -0.06), (0.43, -0.04)):
                s.rivet((f * 0.145, y - sy * u, 3.07 + v), (f, 0, 0), 0.02)
        for z in (0.36, 1.55, 2.78):                                               # hinge barrels the doors hang on
            s.box((0.10, 0.075, 0.12), (0, sy * 2.675, z), "gate_rust", bevel=0.006)
        s.box((0.05, 0.02, 0.10), (-0.145, y, 1.35), "galv", bevel=0.004)
    s.hbeam((0, -2.92, 3.22), (0, 2.92, 3.22), 0.30, 0.28, "gate_iron", t=0.024)
    for y in (-2.1, -1.4, 1.4, 2.1):
        for f in (1, -1):
            s.box((0.12, 0.016, 0.23), (f * 0.075, y, 3.22), "gate_iron", bevel=0)
    for f in (1, -1):
        z0 = SIGN[f]
        s.box((0.014, 2.16, 0.30), (f * 0.165, 0, z0), "gate_sign", rot=(0.008 * f, 0, 0), bevel=0.003)
        for y in (-1.02, 1.02):
            for z in (-0.11, 0.11):
                s.rivet((f * 0.172, y, z0 + z), (f, 0, 0), 0.012)
            s.box((0.010, 0.05, 3.44 - z0), (f * 0.154, y, (3.24 + z0) / 2), "gate_rust", bevel=0)
    s.box((0.07, 5.60, 0.012), (0, 0, 3.368), "gate_rust", bevel=0)
    for i in range(-13, 14):                                                       # forged spikes, some bent
        b = 0.10 if i % 9 == 4 else 0.0
        s.cyl(0.013, 0.15, (0, i * 0.205, 3.44), "gate_rust", segs=6, cap=False, rot=(b, 0, 0))
        s.lathe([(0.0, -0.012), (0.026, 0.0), (0.028, 0.02), (0.012, 0.09), (0.0, 0.13)], (0, i * 0.205 - b * 0.08, 3.515), "gate_rust", segs=6, rot=(b, 0, 0))
    p = Paint("gate_sign", o)
    for f in (1, -1):
        p.decal(txt, (f * 0.172, 0, SIGN[f]), (0, f, 0), (0, 0, 1), (2.0, 0.28), (f, 0, 0), "#1F1B17", 0.7, 0.6, 0.02)

    s.begin("door")                                                                # hinge on the Z axis, reaches to y = -W
    t = 0.07
    at = lambda u: -u
    for u in (0.055, W - 0.045):
        s.box((t, 0.07, 3.0), (0, at(u), 1.54), "gate_iron", bevel=0.008)
    for z in (0.085, 0.88, 1.55, 3.01):
        s.box((t * 0.9, W - 0.17, 0.07), (0, at(W / 2 + 0.005), z), "gate_iron", bevel=0.006)
    s.density = 0.8
    for i in range(1, 13):
        s.tube([(0, at(0.055 + (W - 0.1) * i / 13), 0.9), (0, at(0.055 + (W - 0.1) * i / 13), 3.0)], 0.017, "gate_iron", segs=7)
    s.density = 1.0
    for k in range(3):                                                             # kick plate from three sheets, riveted, kicked in
        w = (W - 0.17) / 3
        c = 0.09 + w * (k + 0.5)
        s.box((0.016, w + 0.03, 0.77), (0.016 * (k % 2), at(c), 0.48), "gate_rust" if k != 1 else "gate_iron", bevel=0.003)
        for dz in (-0.33, 0.33):
            for dy in (-0.36, 0.0, 0.36):
                for f in (1, -1):
                    s.rivet((0.016 * (k % 2) + f * 0.008, at(c + dy), 0.48 + dz), (f, 0, 0), 0.014)
    s.beam((0.0, at(0.10), 0.95), (0.0, at(W - 0.10), 1.50), 0.016, 0.05, "gate_rust", bevel=0)
    s.beam((0.0, at(0.10), 2.97), (0.0, at(W - 0.10), 1.60), 0.016, 0.05, "gate_rust", bevel=0)
    s.box((0.11, 0.20, 0.26), (0, at(W - 0.14), 1.20), "gate_iron", bevel=0.008)   # lock case
    s.box((0.03, 0.05, 0.64), (0, at(W - 0.36), 1.215), "gate_iron", bevel=0.004)
    for f in (1, -1):
        s.box((0.012, 0.09, 0.15), (f * 0.06, at(W - 0.14), 1.20), "lock_brass", bevel=0.004)
        s.cyl(0.013, 0.008, (f * 0.068, at(W - 0.14), 1.225), "soot", rot=(0, PI / 2, 0), segs=8)
        s.tube([(f * 0.01, at(W - 0.36), 1.02), (f * 0.10, at(W - 0.36), 1.05), (f * 0.10, at(W - 0.36), 1.42), (f * 0.01, at(W - 0.36), 1.45)], 0.013, "chain", segs=6, smooth_path=2)
    for z in (0.36, 1.55, 2.78):                                                   # hinge straps
        s.box((0.085, 0.42, 0.07), (0, at(0.20), z), "gate_rust", bevel=0.006)
        s.cyl(0.032, 0.16, (0, at(0.0), z), "gate_rust", segs=10, bevel=0.004)
        for y in (0.14, 0.32):
            for f in (1, -1):
                s.rivet((f * 0.0425, at(y), z), (f, 0, 0), 0.014)

    s.begin("chains")
    path = []
    for k in range(3):                                                             # three times round both door posts
        for x, y, _ in rounded(0.105, 0.235, 0, 0.05):
            path.append((x, y, 1.40 - 0.095 * k - 0.095 * len(path[12 * k:]) / 12 + 0.02 * math.sin(7 * y + 3 * k)))
    links(s, path)
    links(s, [(0.12, -0.20, 1.30), (0.15, -0.10, 1.20), (0.16, 0.0, 1.16), (0.15, 0.10, 1.20), (0.12, 0.20, 1.32)])
    links(s, [(0.135, 0.17, 1.24), (0.15, 0.18, 1.12), (0.145, 0.175, 0.92)])
    links(s, [(-0.12, -0.20, 1.34), (-0.15, -0.08, 1.21), (-0.16, 0.0, 1.17), (-0.15, 0.08, 1.21), (-0.12, 0.20, 1.30)])
    for f in (1, -1):                                                              # a padlock on both faces
        with s.at((f * 0.175, 0.0, 1.04), (0.05 * f, 0.10 * f, 0)):
            s.box((0.055, 0.125, 0.13), (0, 0, 0), "lock_brass", bevel=0.012, segs=2)
            s.box((0.058, 0.128, 0.012), (0, 0, -0.035), "lock_brass", bevel=0.003)
            s.tube([(0, -0.038, 0.06), (0, -0.038, 0.12), (0, -0.02, 0.152), (0, 0.02, 0.152), (0, 0.038, 0.12), (0, 0.038, 0.06)], 0.0105, "chain", segs=7, smooth_path=2)
            s.cyl(0.017, 0.006, (f * 0.029, 0, -0.005), "chain", rot=(0, PI / 2, 0), segs=10)
            s.cyl(0.007, 0.003, (f * 0.033, 0, -0.005), "soot", rot=(0, PI / 2, 0), segs=6)
    s.bake(int(2048 * q))

    F = "SM_DormBridgeGate_Frame"
    for sy in (1, -1):
        s.solid(F, (0, sy * 2.76, 1.6), (0.27, 0.26, 3.2))
        s.solid(F, (0, sy * 2.76, 0.09), (0.42, 0.36, 0.18))
    s.solid(F, (0, 0, 3.25), (0.32, 5.84, 0.30))
    s.solid("SM_DormBridgeGate_DoorL", (0, -W / 2, 1.54), (0.11, W, 3.04))
    s.solid("SM_DormBridgeGate_DoorR", (0, W / 2, 1.54), (0.11, W, 3.04))
    turn = Matrix.Rotation(PI, 4, "Z")
    s.export(F, [("frame", None)], cam=(-1.0, -0.6, 0.15), shots=[("near", (-1, -0.5, -0.1), (0, 2.5, 3.0), 0.7)])
    s.export("SM_DormBridgeGate_DoorL", [("door", None)], cam=(-1.0, -0.5, 0.15), shots=[("near", (-1, -0.5, 0.1), (0, -2.2, 1.1), 0.5)])
    s.export("SM_DormBridgeGate_DoorR", [("door", turn)], show=False)
    s.export("SM_DormBridgeGate_Chains", [("chains", None)], cam=(-1.0, -0.4, 0.15))


if __name__ == "__main__":
    gate(args()[1])
