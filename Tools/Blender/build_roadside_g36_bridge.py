"""
The bridge between the two islands (G-36): SM_WoodenBridge (deck, beams, piles, hand rail) and SM_BridgeCageSection (steel frame,
roof and wire mesh, eight of them along the deck). See build_roadside_g36_common.py.

  blender.exe --background --factory-startup --python build_roadside_g36_bridge.py -- [deck cage link] [q=0.5]

Metres, Z up, along X. The deck mesh is drawn stretched by 0.79 on the map (actor IslandBridge), so it is exported 1 / 0.79 longer.
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_roadside_g36_common import *  # noqa: E402,F403

MAP_SCALE = 0.79
HALF = 3110 * MAP_SCALE / 100          # half length in metres on the map
FLAT = 21.72                           # the level part, then it slopes down to the gate and to the checkpoint
TOP, END = 0.25, 0.145                 # walking height of the middle and of the two ends
SEA = -3.22
PITCH = 0.242                          # one plank and its gap
POSTS = [-23.25 + 3.1 * k for k in range(16)]   # beside the columns of the cage

style("deck_a", like="deck_grey", a="#8F8574", b="#5E564B", under="#B5AB98", wear=0.55)
style("deck_b", like="deck_brown", a="#7D6C57", b="#4E4236", under="#A59480", wear=0.55)
style("deck_c", like="deck_dark", a="#63594B", b="#3A332B", under="#908573", wear=0.55)
style("deck_d", like="deck_new", a="#A08C6C", b="#776450", under="#C2B08F", wear=0.45)
style("under_beam", like="beam", a="#6A5743", b="#40342A", dust=0.0)
style("bridge_pile", like="pile", dust=0.0)
style("rail_wood", like="kerb", a="#8F7B60", b="#59493A", under="#C2B294", dust=0.0)
style("patch", like="steel_dark", a="#54504B", b="#3E3B37", under="#8B8680", wear=0.8, rust=0.55, dust=0.35)
style("band", like="steel_rusty", rust=0.85, dust=0.0)


def z_top(x):
    a = abs(x)
    return TOP if a <= FLAT else TOP + (END - TOP) * (a - FLAT) / (HALF - FLAT)


def deck(q):
    s = Parts("Road_BridgeDeck", 36)
    WOODS = ("deck_a", "deck_b", "deck_c", "deck_a", "deck_d", "deck_b", "deck_a", "deck_c", "deck_a", "deck_b", "deck_a", "deck_c", "deck_a", "deck_b")
    tags = []
    for i, w in enumerate(WOODS):                                                  # boards lie across the bridge: long side = Y
        s.begin("plank%d" % i)
        t = "plank%d" % i
        tags.append(t)
        s.plank((PITCH - s.u(0.014, 0.030), 5.36 + s.u(-0.05, 0.05), 0.048), (0, 0, -0.024), w, bevel=0.007, warp=0.0015)
    for i in range(2):
        s.begin("beam%d" % i)
        s.density = 0.3
        s.box((0.20, 5.44, 0.26), (0, 0, 0), "under_beam", bevel=0)
        s.begin("stringer%d" % i)
        s.box((3.12, 0.14, 0.24), (0, 0, 0), "under_beam", bevel=0)
        s.begin("fascia%d" % i)
        s.density = 0.55
        s.plank((3.095, 0.20, 0.055), (0, 0, 0.0), "rail_wood", rot=(-PI / 2, 0, 0), bevel=0.008)
        s.plank((3.095, 0.16, 0.05), (0, 0.006, -0.19), "under_beam", rot=(-PI / 2, 0, 0), bevel=0.008)
        s.begin("pile%d" % i)
        s.density = 0.4
        s.limb((0, 0, 0.0), (0, 0, -5.5), 0.335, 0.36, "bridge_pile", wob=0.01, n=5, segs=13)
        for z in (-0.55, -2.2):
            s.lathe([(0.345, -0.05), (0.362, -0.045), (0.362, 0.045), (0.345, 0.05)], (0, 0, z), "band", segs=13)
        s.begin("post%d" % i)
        s.density = 1.2
        s.box((0.115, 0.115, 1.12), (0, 0, 0.56), "rail_wood", bevel=0.009)
        s.plank((0.13, 0.10, 0.010), (0, 0.060, 0.12), "band", rot=(-PI / 2, 0, 0), bevel=0.003)
        s.rivet((0, 0.065, 0.12), (0, 1, 0), 0.015)
        s.begin("rail%d" % i)
        s.density = 1.3
        s.box((3.10, 0.17, 0.085), (0, 0, 0), "rail_wood", bevel=0.012)
        s.begin("mid%d" % i)
        s.density = 0.9
        s.plank((3.10, 0.14, 0.035), (0, 0, 0), "rail_wood", rot=(-PI / 2, 0, 0), bevel=0.006)
    s.begin("brace")
    s.density = 0.4
    s.density = 0.3
    s.beam((0, -2.25, 0), (0, 2.25, 2.1), 0.07, 0.15, "under_beam", up=(1, 0, 0), bevel=0)
    s.begin("patch")                                                               # a steel plate over a rotten spot
    s.density = 1.0
    s.box((0.95, 1.25, 0.006), (0, 0, 0.003), "patch", bevel=0.002)
    for x in (-0.41, 0.41):
        for y in (-0.56, 0.0, 0.56):
            s.rivet((x, y, 0.006), (0, 0, 1), 0.012, high=0.35)

    # feet wear a pale lane, nails bleed rust, the sides collect green dirt (planks stand STEP apart, so x is taken modulo STEP)
    for w in sorted(set(WOODS)):
        p = Paint(w)
        x = p.m("SUBTRACT", p.m("MODULO", p.m("ADD", p.x, STEP / 2), STEP), STEP / 2)
        y = p.m("SUBTRACT", p.m("MODULO", p.m("ADD", p.y, STEP / 2), STEP), STEP / 2)
        ay, up = p.absv(y), p.ramp(p.up, 0.3, 0.8)
        wob = p.mul(p.m("SUBTRACT", p.noise(2.3), 0.5), 0.9)
        p.put(p.mul(p.ramp(p.m("ADD", ay, wob), 1.25, 0.55), p.ramp(p.noise(26.0, 8.0, (1.0, 0.12, 1.0)), 0.35, 0.7, 0.55), up), lin("#A79D8C"), 0.8)
        p.put(p.mul(p.ramp(p.m("ADD", ay, wob), 1.7, 2.6, 0.75), p.ramp(p.noise(9.0, 9.0), 0.35, 0.6)), lin("#39362A"), 0.9)
        p.put(p.mul(p.ramp(p.m("ADD", ay, wob), 2.0, 2.6, 0.8), p.ramp(p.noise(16.0, 9.0), 0.5, 0.62)), lin("#57632F"), 0.95)
        dx = p.m("SUBTRACT", p.absv(x), 0.062)
        dy = None
        for c in (0.02, 1.28, 2.52):
            d = p.absv(p.m("SUBTRACT", ay, c))
            dy = d if dy is None else p.m("MINIMUM", dy, d)
        r = p.n("ShaderNodeMath", {0: p.m("ADD", p.mul(dx, dx), p.mul(dy, dy))}, operation="SQRT")
        run = p.n("ShaderNodeMath", {0: p.m("ADD", p.mul(dx, dx), p.mul(dy, dy, 0.12))}, operation="SQRT")
        p.put(p.mul(p.ramp(run, 0.030, 0.006, 0.8), p.ramp(p.noise(14.0), 0.35, 0.6), up), lin("#3A2418"), 0.9)
        p.put(p.mul(p.ramp(r, 0.0105, 0.009), up), lin("#4B3426"), 0.6)
        p.relief(p.mul(p.ramp(r, 0.014, 0.011), up), 0.002)
        p.relief(p.mul(p.ramp(r, 0.0105, 0.006), up), -0.0025)
    p = Paint("bridge_pile")                                                       # wet and green where the sea reaches
    z = p.m("ADD", p.z, p.mul(p.m("SUBTRACT", p.noise(3.0, 8.0, (1, 1, 0.5)), 0.5), 0.7))
    p.put(p.mul(p.band(z, SEA + 0.45, SEA + 0.75, 0.1), p.ramp(p.noise(12.0, 8.0), 0.4, 0.6, 0.7)), lin("#C9C2B2"), 0.9)
    p.put(p.ramp(z, SEA + 0.55, SEA + 0.4, 0.88), lin("#262019"), 0.4)
    p.put(p.mul(p.band(z, SEA - 1.0, SEA + 0.32, 0.12), p.ramp(p.noise(9.0, 8.0, (1, 1, 0.4)), 0.36, 0.56, 0.9)), lin("#4C5F22"), 0.5)
    p.put(p.mul(p.band(z, SEA - 1.0, SEA + 0.2, 0.1), p.ramp(p.n("ShaderNodeTexVoronoi", {"Vector": p.pos, "Scale": 34.0}, "Distance"), 0.3, 0.22), p.ramp(p.noise(4.0), 0.5, 0.58)), lin("#B9B29D"), 0.85)
    s.bake(int(2048 * q))

    rnd = random.Random(7)
    T, R = Matrix.Translation, lambda a, ax="Z": Matrix.Rotation(a, 4, ax)
    it, n = [], int(2 * HALF / PITCH)
    step, last = 2 * HALF / n, []
    for i in range(n):                                                             # the boards, never the same two near each other
        x = -HALF + step * (i + 0.5)
        t = rnd.choice([k for k in tags if k not in last])
        last = (last + [t])[-4:]
        slope = 0.0 if abs(x) < FLAT else math.atan((TOP - END) / (HALF - FLAT)) * (1 if x > 0 else -1)
        it.append((t, T((x, rnd.uniform(-0.03, 0.03), z_top(x) + rnd.uniform(-0.004, 0.003))) @ R(slope, "Y") @ R(rnd.uniform(-0.004, 0.004)) @ R(PI * rnd.randrange(2))))
    for k, x in enumerate(POSTS):
        for y in (-1.28, 0.0, 1.28):                                               # long beams under the boards
            if k < 15:
                it.append(("stringer%d" % ((k + (y > 0)) % 2), T((x + 1.55, y, TOP - 0.048 - 0.12)) @ R(PI * (k % 2))))
        it.append(("beam%d" % (k % 2), T((x, 0, TOP - 0.048 - 0.24 - 0.10)) @ R(PI * (k % 3 == 0))))
        for sy in (1, -1):
            it.append(("post%d" % ((k + (sy > 0)) % 2), T((x, sy * 2.56, z_top(x) - 0.04)) @ R(PI if sy > 0 else 0)))
            if k < 15:
                m = x + 1.55
                it.append(("rail%d" % ((k + (sy > 0)) % 2), T((m, sy * 2.55, 1.135 + TOP)) @ R(PI * (k % 2))))
                it.append(("mid%d" % ((k + (sy < 0)) % 2), T((m, sy * 2.485, 0.62 + TOP)) @ R(0 if sy < 0 else PI)))
                it.append(("fascia%d" % ((k + (sy > 0)) % 2), T((m, sy * 2.735, TOP - 0.15)) @ R(0 if sy > 0 else PI)))
    for sx in (1, -1):                                                             # the beams under the two sloping ends
        for y in (-1.28, 0.0, 1.28):
            it.append(("stringer0", T((sx * 23.02, y, 0.0)) @ R(math.atan(0.037) * sx, "Y")))
        for sy in (1, -1):
            it.append(("fascia1", T((sx * 23.02, sy * 2.735, 0.06)) @ R(math.atan(0.037) * sx, "Y") @ R(0 if sy > 0 else PI)))
    for k, x in enumerate((-17.38, -8.69, 0.0, 8.69, 17.38)):
        it.append(("beam%d" % (k % 2), T((x, 0, -0.33)) @ R(PI * (k % 2))))
        for sy in (1, -1):
            it.append(("pile%d" % ((k + (sy > 0)) % 2), T((x, sy * 2.3, -0.02)) @ R(rnd.uniform(0, 6.28))))
            it.append(("brace", T((x + sy * 0.12, 0, -2.75)) @ R(PI if sy < 0 else 0)))
    for x, y in ((-13.2, 0.7), (4.6, -0.95), (15.9, 0.45)):
        it.append(("patch", T((x, y, TOP + 0.002)) @ R(0.04 * x)))
    m = "SM_WoodenBridge"
    s.solid(m, (0, 0, 0.0), (2 * FLAT, 5.6, 0.5))
    for sx in (1, -1):
        for i in range(6):                                                         # the slope as steps of two centimetres
            w = (HALF - FLAT) / 6
            x = FLAT + w * (i + 0.5)
            s.solid(m, (sx * x, 0, z_top(x) - 0.25), (w, 5.6, 0.5))
    for sy in (1, -1):
        s.solid(m, (0, sy * 2.55, 1.135 + TOP), (2 * 23.3, 0.2, 0.1))
        s.solid(m, (0, sy * 2.49, 0.62 + TOP), (2 * 23.3, 0.06, 0.16))
        for x in POSTS:
            s.solid(m, (x, sy * 2.56, 0.8), (0.14, 0.14, 1.15))
        for x in (-17.38, -8.69, 0.0, 8.69, 17.38):
            s.solid(m, (x, sy * 2.3, -2.75), (0.62, 0.62, 5.5))
    s.export(m, it, scale=(1 / MAP_SCALE, 1, 1), show=False)
    # pictures at the true length
    bpy.data.objects[m].scale.x = MAP_SCALE
    bpy.data.objects[m].hide_render = False
    look("deck_eye", (-6, 0.4, 1.95), (0, -0.2, 0.3), 24)
    look("deck_near", (-1.0, 0.0, 1.3), (0.2, 0.6, 0.25), 30)
    look("deck_under", (-6, -9, -1.6), (1, 0, -1.2), 26)
    look("deck_far", (-26, -34, 9), (0, 0, -1), 32)


def look(name, eye, target, lens):
    d = Vector(eye) - Vector(target)
    r = d.length * 13.5 / lens / math.sqrt(3)
    shoot(name, ((-r, -r, -r), (r, r, r)), tuple(d), size=(1100, 620), lens=lens, target=target)


# ---- the cage ----------------------------------------------------------------------------------------------------------
L, HW, H_SIDE, H_TOP, HW_TOP = 6.2, 2.74, 2.45, 3.10, 2.05
style("cage", like="steel_paint", a="#6F7B77", b="#55615E", under="#7F6A58", wear=0.75, rust=0.50, dust=0.12)
style("cage_rust", like="steel_rusty", a="#57453A", b="#6E4E3A", under="#8D8A85", rust=0.5, dust=0.0)
style("cage_roof", like="sheet_teal", rust=0.6, wear=0.7)


def cage(q):
    s = Parts("Road_BridgeCage", 37)
    s.begin("side")                                                                # looks at +Y (outside); the other side is this one turned round
    y = HW
    zb, zt = 0.22, H_SIDE
    s.hbeam((-3.1, y, zb), (3.1, y, zb), 0.24, 0.44, "cage", t=0.022)
    for x in (-2.35, -0.78, 0.0, 0.78, 2.35):                                      # stiffeners in the girder
        for o in (1, -1):
            s.box((0.014, 0.10, 0.39), (x, y + o * 0.06, zb), "cage", bevel=0)
    s.hbeam((-3.1, y, zt), (3.1, y, zt), 0.18, 0.16, "cage", t=0.016)
    s.box((6.2, 0.012, 0.10), (0, y - 0.03, 1.42), "cage_rust", bevel=0.003)        # angle iron half way up
    s.box((6.2, 0.07, 0.012), (0, y, 1.464), "cage_rust", bevel=0.003)
    for px in (-1.55, 1.55):
        s.hbeam((px, y, 0.44), (px, y, zt - 0.08), 0.17, 0.17, "cage", t=0.016, up=(0, 1, 0))
        for z, h in ((0.56, 0.26), (zt - 0.19, 0.24)):                             # gusset plates with rivets, inside and out
            for o in (1, -1):
                s.prism([(-0.30, -h / 2), (0.30, -h / 2), (0.30, 0), (0.12, h / 2), (-0.12, h / 2), (-0.30, 0)] if z < 1 else
                        [(-0.30, h / 2), (-0.30, 0), (-0.12, -h / 2), (0.12, -h / 2), (0.30, 0), (0.30, h / 2)], 0.012,
                        "cage_rust", (px, y + o * 0.091, z), rot=(PI / 2, 0, 0))
                for dx in (-0.22, 0.0, 0.22):
                    s.rivet((px + dx, y + o * 0.097, z + (-0.06 if z < 1 else 0.06)), (0, o, 0), 0.016)
    for x0, x1 in ((-1.55, 1.55), (-4.65, -1.55), (1.55, 4.65)):                    # crossed flat bars; the outer ones go on in the next section
        for k, (za, ze) in enumerate(((0.5, zt - 0.1), (zt - 0.1, 0.5))):
            a, b = Vector((x0, y + 0.035 * (1 - 2 * k), za)), Vector((x1, y + 0.035 * (1 - 2 * k), ze))
            if x0 < -3.1:
                a = a.lerp(b, 0.5)
            if x1 > 3.1:
                b = a.lerp(b, 0.5)
            s.beam(a, b, 0.012, 0.085, "cage_rust", bevel=0)
        c = (x0 + x1) / 2
        if abs(c) < 1:
            s.box((0.24, 0.07, 0.20), (c, y, 1.47), "cage_rust", bevel=0.006)
            for o in (1, -1):
                for dx, dz in ((-0.07, 0.05), (0.07, 0.05), (-0.07, -0.05), (0.07, -0.05)):
                    s.rivet((c + dx, y + o * 0.035, 1.47 + dz), (0, o, 0), 0.014)
    s.density = 0.8                                                                # thin frame that holds the wire mesh on the inside
    for x0, x1 in ((-3.1, -1.64), (-1.46, 1.46), (1.64, 3.1)):
        for z in (0.47, zt - 0.11):
            s.box((x1 - x0, 0.022, 0.03), ((x0 + x1) / 2, y - 0.105, z), "rust_bar", bevel=0)
        for x in ([x0 + 0.012] if x0 > -3 else []) + ([x1 - 0.012] if x1 < 3 else []):
            s.box((0.024, 0.022, zt - 0.6), (x, y - 0.105, (0.47 + zt - 0.11) / 2), "rust_bar", bevel=0)
    s.density = 1.0
    s.tube([(-3.1, y - 0.14, 1.72), (-1.55, y - 0.14, 1.695), (0, y - 0.14, 1.715), (1.55, y - 0.14, 1.695), (3.1, y - 0.14, 1.72)], 0.017, "black_rubber", segs=6)   # power cable
    for x in (-1.55, 1.55):
        s.box((0.05, 0.05, 0.06), (x, y - 0.125, 1.695), "galv", bevel=0.004)

    s.begin("top")
    s.density = 0.8
    for px in (-1.55, 1.55):
        for sy in (1, -1):
            s.hbeam((px, sy * HW, H_SIDE + 0.06), (px, sy * HW_TOP, H_TOP), 0.13, 0.13, "cage", t=0.014, up=(0, sy * 0.68, 0.73))
            s.prism([(-0.16, -0.12), (0.10, -0.12), (0.16, 0.06), (0.0, 0.14), (-0.16, 0.10)], 0.14, "cage_rust", (px, sy * (HW - 0.02), H_SIDE + 0.10), rot=(PI / 2, 0, 0) if sy > 0 else (PI / 2, 0, PI))
        s.hbeam((px, -HW_TOP - 0.07, H_TOP), (px, HW_TOP + 0.07, H_TOP), 0.14, 0.15, "cage", t=0.014)
        for sy in (1, -1):
            for o in (1, -1):
                s.rivet((px + o * 0.04, sy * 1.9, H_TOP - 0.075), (0, 0, -1), 0.014)
    for py in (-HW_TOP, -0.98, 0.98, HW_TOP):
        s.box((6.2, 0.05, 0.06), (0, py, H_TOP + 0.10), "cage_rust", bevel=0.004)
    for x0, x1 in ((-1.55, 1.55),):
        for k in (1, -1):
            s.beam((x0, -k * HW_TOP, H_TOP + 0.05), (x1, k * HW_TOP, H_TOP + 0.05), 0.02, 0.02, "cage_rust", bevel=0)
    for sx in (1, -1):
        for k in (1, -1):
            s.beam((sx * 1.55, -k * HW_TOP, H_TOP + 0.05), (sx * 3.1, 0, H_TOP + 0.05), 0.02, 0.02, "cage_rust", bevel=0)
    s.density = 0.55
    for i, x in enumerate((-2.06, 0.0, 2.06)):                                      # three roof sheets, overlapping
        s.tin(2.24, 2.12, (x, 0, H_TOP + 0.158 + 0.006 * (i % 2)), "cage_roof" if i != 2 else "sheet_rust", rot=(0, 0, PI / 2), rows=1, bent=0.0, pitch=0.20, amp=0.02)
    s.density = 1.0
    s.tube([(-3.1, 1.45, H_TOP - 0.12), (3.1, 1.45, H_TOP - 0.12)], 0.032, "galv", segs=8)                        # conduit and the lamp on it
    for x in (-1.55, 1.55):
        s.box((0.04, 0.09, 0.07), (x, 1.45, H_TOP - 0.105), "cage_rust", bevel=0.004)
    s.box((0.16, 0.11, 0.07), (0, 1.45, H_TOP - 0.13), "galv", bevel=0.008)
    s.tube([(0, 1.45, H_TOP - 0.10), (0, 0.7, H_TOP - 0.07), (0, 0.06, H_TOP - 0.05), (0, 0, H_TOP - 0.12)], 0.011, "black_rubber", segs=5, smooth_path=2)
    s.beam((0, -0.98, H_TOP + 0.06), (0, 0.98, H_TOP + 0.06), 0.05, 0.05, "cage_rust", bevel=0.004)
    s.cyl(0.02, 0.20, (0, 0, H_TOP - 0.05), "cage_rust", segs=8)
    s.lathe([(0.0, 0.0), (0.055, 0.0), (0.06, -0.06), (0.10, -0.085), (0.21, -0.14), (0.215, -0.15), (0.205, -0.148), (0.09, -0.095), (0.0, -0.09)], (0, 0, H_TOP - 0.15), "enamel_green", segs=16)
    for k in range(6):                                                             # wire guard round the bulb
        a = PI * k / 3
        c, sn = math.cos(a), math.sin(a)
        s.tube([(0.085 * c, 0.085 * sn, H_TOP - 0.25), (0.095 * c, 0.095 * sn, H_TOP - 0.36), (0.06 * c, 0.06 * sn, H_TOP - 0.46), (0, 0, H_TOP - 0.485)], 0.004, "cage_rust", segs=4)
    s.lathe([(0.092, -0.004), (0.099, 0), (0.092, 0.004)], (0, 0, H_TOP - 0.36), "cage_rust", segs=12)
    s.bake(int(2048 * q))

    def more(bm, uv, _):
        def bulb(t):
            g = bmesh.ops.create_uvsphere(t, u_segments=10, v_segments=6, radius=0.062)["verts"]
            for v in g:
                v.co.z = v.co.z * 1.35 + H_TOP - 0.36
        tint(bm, uv, bulb, 1)
        for sy in (1, -1):                                                         # the wire mesh: one plane per bay
            for x0, x1 in ((-3.1, -1.64), (-1.46, 1.46), (1.64, 3.1)):
                yy, z0, z1 = sy * (HW - 0.105), 0.47, H_SIDE - 0.11
                P = [(x0, yy, z0), (x1, yy, z0), (x1, yy, z1), (x0, yy, z1)]
                quad(bm, uv, P, [(p[0] / LINK, p[2] / LINK) for p in P], 2)
        return ["M_Dorm_LampGlow", "M_Road_ChainLink"]
    m = "SM_BridgeCageSection"
    for sy in (1, -1):
        s.solid(m, (0, sy * HW, 0.22), (L, 0.24, 0.44))
        for z, h in ((0.93, 0.02), (1.42, 0.1), (1.93, 0.02), (H_SIDE, 0.16)):
            s.solid(m, (0, sy * (HW - 0.05), z), (L, 0.10 if h > 0.05 else 0.04, h))
        for x in (-1.55, 1.55):
            s.solid(m, (x, sy * HW, 1.3), (0.18, 0.18, 2.3))
    s.solid(m, (0, 0, H_TOP + 0.12), (L, 2.2, 0.12))
    for x in (-1.55, 1.55):
        s.solid(m, (x, 0, H_TOP), (0.14, 4.2, 0.15))
    for y in (HW_TOP, -HW_TOP):
        s.solid(m, (0, y, H_TOP + 0.1), (L, 0.06, 0.06))
    ob = s.export(m, [("side", None), ("side", Matrix.Rotation(PI, 4, "Z")), ("top", None)], more, show=False)
    ob.hide_render = False
    look("cage_out", (-5, 8, 2.6), (0, 0, 1.5), 30)
    look("cage_in", (-2.9, -0.9, 1.75), (0.4, 1.8, 1.7), 20)
    look("cage_girder", (0.2, 4.4, 1.4), (-1.2, 2.7, 0.7), 30)
    look("cage_roof", (-2.4, -0.6, 1.5), (0.2, 0.5, 3.0), 22)


# ---- wire mesh tile ------------------------------------------------------------------------------------------------------
LINK = 0.32                                                                        # metres one tile covers: 4 x 4 diamonds


def link(q):
    """T_Road_ChainLink: woven wire, the colour texture carries the mask in alpha"""
    n, k, r = 512, 4, 0.0042
    g = (np.arange(n) + 0.5) / n
    u, v = np.meshgrid(g * k, g * k)
    wob = 0.015 * np.sin(2 * PI * v / k * 2) + 0.010 * np.sin(2 * PI * u / k * 3)
    out, mask, best = np.zeros((n, n, 3)), np.zeros((n, n)), np.full((n, n), -9.0)
    cell = LINK / k
    nx, ny = np.zeros((n, n)), np.zeros((n, n))
    for s in (1, -1):
        c = u + s * v + wob
        d = (c - np.round(c)) * cell / math.sqrt(2)                                # metres from the middle of the wire
        e = u - s * v
        over = np.cos(PI * (np.round(c) + e)) * (1 if s > 0 else 1)                # over and under at every second crossing
        h = np.sqrt(np.maximum(r * r - d * d, 0)) + 0.0022 * over * s
        on = np.abs(d) < r
        top = on & (h > best)
        best[top] = h[top]
        mask[top] = 1
        t = np.clip(d / r, -0.95, 0.95)
        nx[top], ny[top] = (t / math.sqrt(2))[top], (s * t / math.sqrt(2))[top]
        ao = 0.75 + 0.25 * np.clip(over * s, -1, 1)
        out[top] = (ao * (0.7 + 0.3 * np.sqrt(1 - t * t)))[top][:, None]
    rng = np.random.default_rng(4)

    def fbm(lo, hi):
        f = np.fft.fftfreq(n) * n
        R = np.hypot(*np.meshgrid(f, f))
        a = np.fft.ifft2(np.fft.fft2(rng.standard_normal((n, n))) * ((R > lo) & (R < hi)) / np.maximum(R, 1) ** 1.2).real
        return (a - a.min()) / (a.max() - a.min())
    rust = np.clip((fbm(1, 60) - 0.46) / 0.12, 0, 1)
    fine = fbm(20, 200)
    zinc, red = np.array(lin("#8B918F")[:3]), np.array(lin("#6E4228")[:3])
    col = (zinc * (0.75 + 0.5 * fine[..., None])) * (1 - rust[..., None]) + red * (0.6 + 0.8 * fine[..., None]) * rust[..., None]
    # colour under the holes too, so the small mips do not go black
    col = np.where(mask[..., None] > 0, col * np.maximum(out, 0.05), col * 0.7)
    srgb = np.where(col <= 0.0031308, col * 12.92, 1.055 * np.clip(col, 0, 1) ** (1 / 2.4) - 0.055)
    nz = np.sqrt(np.maximum(1 - nx ** 2 - ny ** 2, 0.05))
    for name, rgb, a in (("T_Road_ChainLink_BC", srgb, mask), ("T_Road_ChainLink_N", np.dstack([nx * 0.5 + 0.5, 0.5 - ny * 0.5, nz * 0.5 + 0.5]), np.ones((n, n)))):
        im = bpy.data.images.new(name, n, n, alpha=True)
        im.alpha_mode = "CHANNEL_PACKED"
        im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(np.dstack([rgb, a]).astype(np.float32).ravel())
        im.filepath_raw, im.file_format = os.path.join(TEX, name + ".png"), "PNG"
        im.save()
    print("[ROAD] chain link covers %.0f %%" % (100 * mask.mean()))


if __name__ == "__main__":
    names, q = args()
    for f in names or ("link", "deck", "cage"):
        globals()[f](q)
