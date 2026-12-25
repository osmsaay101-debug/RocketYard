"""
G-160: what the second player holds at the rocket rig, and the tin cans that show how loud the work is. One texture set, T_Tactile_Crew:

  SM_Rig_LeverStand   foot, bearing and toothed arc of the lever beside the rig, braced to the rig's post, and the bracket of the weight
  SM_Rig_LeverArm     the lever; its origin is the axle
  SM_Rig_LeverWeight  the iron block that swings to the side the load pulls to; its origin is the hook
  SM_Rig_CanLine      the string between two nails in the rig's upper beam, in rig space
  SM_Rig_TinCan       one can; its origin is where it hangs on the string

  blender.exe --background --factory-startup --python build_rig_crew_g160.py -- [q=0.5]

Everything is written in cm, Unreal gets (x, -y, z). The numbers are those of the code: namespace RocketLever (Escape/RocketRigHelper.cpp),
RocketCrew::CanAt (Escape/RocketCrew.cpp) and ARocketRigHelper::PlaceAtRig.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_tactile_props_g120 as g120  # noqa: E402
from build_tactile_props_g120 import MV, PI, RX, Cm, args, bpy, clear, kit, picture, place, road, style  # noqa: E402

road.WORK = kit.OUT = kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "TactileG160")
os.makedirs(road.WORK, exist_ok=True)

_near = dict(edge=0.004, dust=0.0, streaks=0.0)
style("tc_can", like="steel", a="#A9AEAE", b="#878C8C", under="#DADEDE", wear=0.5, rough=0.34, metal=0.85, rust=0.22, bump=0.10, **_near)
style("tc_inside", like="steel_dark", a="#6A5C4E", b="#4C4036", under="#8E8273", wear=0.3, rough=0.6, metal=0.5, rust=0.5, bump=0.12, **_near)
style("tc_band", like="paint_red", a="#B4472F", b="#93361F", under="#A9AEAE", wear=0.5, rough=0.55, rust=0.2, bump=0.08, **_near)
style("tc_string", kind="plain", a="#A48E67", b="#7C6A4A", under="#C6B48F", wear=0.4, rough=0.9, bump=0.5, **_near)

PLACE = (13.0, 112.0, 0.0)                                                         # the stand in rig space (Blender's y)
PIVOT, HOOK = (0.0, 0.0, 58.0), (-12.0, 22.0, 108.0)
CANS = (-31.0, -11.0, 9.0, 33.0, 45.0)                                             # Blender's y; Unreal has them the other way round
NAILS = (-38.0, 52.0)
LINE_X = 8.0


def can_z(y):
    """The string sags between its nails"""
    return 140.3 - 2.6 * (1 - ((y - 7.0) / 45.0) ** 2)


def lever_stand(s):
    s.begin("stand", 0.75)
    # a plate on two planks, screwed down
    for y in (-5.5, 5.5):
        s.box((38, 9.5, 3.0), (-3, y + 1.5, 1.5), "tr_post", bevel=0.4)
    s.box((24, 17, 0.9), (0, 0, 3.4), "tr_iron", bevel=0.15)
    for x in (-10, 10):
        for y in (-6.6, 6.6):
            s.hexa_z(1.1, 3.8, 4.7, "tr_bolt", x, y)
    # the two cheeks that hold the axle, with a rib in front and behind
    for y in (-3.6, 3.6):
        s.prism([(-7.5, 3.8), (7.5, 3.8), (4.0, 57.5), (2.8, 61.0), (0, 62.6), (-2.8, 61.0), (-4.0, 57.5)], 0.9, "tr_teal", loc=(0, y, 0), rot=g120.SIDEWAYS)
    for x in (-5.2, 5.2):
        s.box((0.8, 6.4, 22), (x, 0, 14.8), "tr_teal", bevel=0.1)
    s.cyl(1.5, 13.0, (0, 0, 58), "tr_steel", rot=g120.SIDEWAYS, segs=20, bevel=0.2)
    for y in (-5.4, 5.4):
        s.cyl(2.5, 1.5, (0, y, 58), "tr_bolt", rot=g120.SIDEWAYS, segs=6, bevel=0.2)
    # the arc behind the lever: green where it belongs, red where it slips
    r0, r1, x = 25.5, 30.5, -5.2
    def ring(a0, a1, ra, rb, n):
        a = [a0 + (a1 - a0) * k / n for k in range(n + 1)]
        return [(ra * math.sin(t), 58 + ra * math.cos(t)) for t in a] + [(rb * math.sin(t), 58 + rb * math.cos(t)) for t in reversed(a)]
    d = math.radians
    s.prism(ring(d(-44), d(44), r0, r1, 22), 0.7, "tr_iron", loc=(x, 0, 0), rot=g120.UPRIGHT)
    for a0, a1, mat in ((-42, -20, "tr_red"), (-19.4, -9.4, "tr_yellow"), (-8.8, 8.8, "tr_mark"), (9.4, 19.4, "tr_yellow"), (20, 42, "tr_red")):
        s.prism(ring(d(a0), d(a1), r0 + 0.8, r1 - 0.8, 6), 0.3, mat, loc=(x + 0.45, 0, 0), rot=g120.UPRIGHT)
    for k in range(-5, 6):
        a = d(8 * k)
        s.box((1.1, 1.5, 1.8), (x, (r1 + 0.5) * math.sin(a), 58 + (r1 + 0.5) * math.cos(a)), "tr_iron", rot=(-a, 0, 0), bevel=0.15)
    for a in (-30, 30):
        s.beam((x - 0.6, 3.9 * (1 if a > 0 else -1), 50), (x - 0.6, r0 * math.sin(d(a)), 58 + r0 * math.cos(d(a)) + 1), 1.8, 0.7, "tr_iron", bevel=0.1)
    # braced to the right post of the rig: what he holds is the frame itself
    for z0, z1 in ((44, 52), (20, 12)):
        s.beam((-6, -3.8, z0), (-20.5, -12.6, z1), 3.2, 1.2, "tr_iron", bevel=0.2)
        s.box((6.4, 0.7, 6.4), (-20.5, -12.2, z1), "tr_iron", bevel=0.12)
        for x1 in (-22.5, -18.5):
            s.rivet((x1, -11.85, z1), (0, 1, 0), 0.6, "tr_bolt", segs=8)
    # the bracket of the weight
    x, y = HOOK[0], HOOK[1]
    s.box((11, 11, 0.8), (x - 7, y, 0.4), "tr_iron", bevel=0.12)
    for a in (-3.8, 3.8):
        s.hexa_z(0.9, 0.8, 1.6, "tr_bolt", x - 7 + a, y + a)
    s.tube([(x - 7, y, 0.4), (x - 7, y, 60), (x - 7, y, 105), (x - 5.5, y, 109.6), (x, y, 110.4), (x + 2.0, y, 110.0)], 1.25, "tr_iron", segs=12, smooth_path=4)
    s.beam((x - 7, y, 34), (-6, 4, 34), 1.8, 1.0, "tr_iron", bevel=0.1)
    s.tube([(x, y, 109.4), (x, y + 0.9, 108.6), (x, y, 107.7), (x, y - 0.9, 108.6)], 0.32, "tr_steel", segs=8, closed=True, smooth_path=4)
    s.solid("SM_Rig_LeverStand", (-0.01, 0.0, 0.32), (0.20, 0.17, 0.64))


def lever_arm(s):
    s.begin("arm", 1.0)
    s.cyl(3.1, 5.6, (0, 0, 0), "tr_steel", rot=g120.SIDEWAYS, segs=24, bevel=0.35)
    s.box((3.2, 2.2, 21), (0, 0, -2.5), "tr_steel", bevel=0.3)
    s.beam((0, 0, 6), (2.0, 0, 52), 3.0, 1.8, "tr_steel", bevel=0.35)
    for z, x in ((14, 0.4), (46, 1.75)):
        s.box((3.0, 4.0, 2.4), (x, 0, z), "tr_iron", bevel=0.25)
    s.box((3.6, 1.1, 5.0), (-2.2, 0, 27.4), "tr_yellow", bevel=0.2)                # the pointer over the arc
    s.lathe([(0, -1.0), (1.5, -1.0), (1.5, 0), (1.25, 0.6), (1.7, 2.0), (1.95, 6), (1.9, 11), (2.05, 16), (2.35, 18.6), (2.1, 20.6), (1.2, 21.6), (0, 21.8)],
            (2.1, 0, 52.5), "tr_red", segs=24)
    s.lathe([(1.5, 0), (2.3, 0.1), (2.4, 0.7), (2.3, 1.3), (1.5, 1.4)], (2.1, 0, 51.4), "tr_brass", segs=24)
    s.box((3.6, 4.4, 5.0), (0, 0, -14.5), "tr_iron", bevel=0.5)                    # what hangs below makes it easier
    s.cyl(0.8, 5.6, (0, 0, -14.5), "tr_bolt", rot=g120.SIDEWAYS, segs=6, bevel=0.1)


def lever_weight(s):
    s.begin("weight", 1.0)
    z = 0.0
    for k in range(7):                                                             # a chain of flat links, every second one turned
        a = [(0.75 * math.cos(t), 1.45 * math.sin(t)) for t in [2 * PI * i / 10 for i in range(10)]]
        s.tube([((0, u, z - 0.9 + v) if k % 2 == 0 else (u, 0, z - 0.9 + v)) for u, v in a], 0.26, "tr_steel", segs=6, closed=True)
        z -= 2.25
    s.tube([(0, -1.6, z - 2.2), (0, -1.3, z - 0.4), (0, 0, z + 0.4), (0, 1.3, z - 0.4), (0, 1.6, z - 2.2)], 0.45, "tr_iron", segs=8, smooth_path=3)
    s.lathe([(0, 0), (3.4, 0), (4.3, -0.7), (4.7, -2.0), (5.0, -10.5), (4.7, -11.6), (3.8, -12.2), (0, -12.2)], (0, 0, z - 1.8), "tr_iron", segs=22)
    s.lathe([(4.88, 0), (5.08, -0.25), (5.12, -2.2), (4.95, -2.5)], (0, 0, z - 5.6), "tr_yellow", segs=22)


def can_line(s):
    s.begin("line", 1.0)
    ys = sorted(NAILS + CANS)
    pts = [(LINE_X, y, can_z(y)) for y in ys]
    s.tube(pts, 0.16, "tc_string", segs=6, smooth_path=2)
    for y in NAILS:                                                                # a nail in the front of the beam, the string wound round it
        z = can_z(y)
        s.rod(0.28, 1.2, LINE_X + 0.9, "tr_bolt", y, z + 0.1, segs=10)
        s.rod(0.62, LINE_X + 0.9, LINE_X + 1.15, "tr_bolt", y, z + 0.1, segs=12)
        for x in (-0.35, 0.0, 0.35):
            s.spin([(0.27, -0.16), (0.52, -0.1), (0.52, 0.1), (0.27, 0.16)], "tc_string", y, z + 0.1, x=LINE_X + x, segs=12)
        s.tube([(LINE_X, y, z), (LINE_X + 0.3, y + 0.5, z - 1.6), (LINE_X, y + 0.2, z - 3.4)], 0.13, "tc_string", segs=5, smooth_path=3)


def tin_can(s):
    s.begin("can", 1.5)
    s.spin([(0.3, -0.2), (0.5, -0.12), (0.5, 0.12), (0.3, 0.2)], "tc_string", 0, 0, segs=10)
    s.tube([(0, -0.35, 0.1), (0, -0.6, -0.8), (0, -0.15, -1.9), (0, 0, -2.3)], 0.11, "tr_steel", segs=6, smooth_path=3)
    s.tube([(0, 0.35, 0.1), (0, 0.6, -0.8), (0, 0.15, -1.9), (0, 0, -2.3)], 0.11, "tr_steel", segs=6, smooth_path=3)
    # it hangs with its open end down, so that it sounds
    t = -2.2
    s.lathe([(0, t), (2.1, t), (2.25, t + 0.12), (2.5, t + 0.15), (2.62, t), (2.62, t - 0.35), (2.48, t - 0.5)], (0, 0, 0), "tc_can", segs=20)
    rows = [(2.48, t - 0.5), (2.48, t - 1.2)]
    s.lathe(rows, (0, 0, 0), "tc_can", segs=20)
    s.lathe([(2.48, t - 1.2), (2.52, t - 1.25), (2.52, t - 5.2), (2.48, t - 5.25)], (0, 0, 0), "tc_band", segs=20)
    body = [(2.48, t - 5.25)]
    for k in range(3):
        z = t - 5.45 - 0.42 * k
        body += [(2.48, z), (2.38, z - 0.12), (2.38, z - 0.22), (2.48, z - 0.34)]
    body += [(2.48, t - 6.9), (2.62, t - 7.0), (2.62, t - 7.25), (2.4, t - 7.3)]
    s.lathe(body, (0, 0, 0), "tc_can", segs=20)
    s.lathe([(2.4, t - 7.3), (2.36, t - 6.9), (2.36, t - 0.4), (0, t - 0.35)], (0, 0, 0), "tc_inside", segs=20)
    s.beam((2.3, 0, t - 7.2), (4.6, 0.3, t - 6.3), 3.4, 0.14, "tc_can", bevel=0.05)  # the lid, bent up
    s.tube([(0, 0, t - 0.4), (0.1, 0.1, t - 3.0), (0, 0, t - 5.8)], 0.1, "tc_string", segs=5, smooth_path=2)
    s.hexa_z(0.75, t - 6.7, t - 5.8, "tr_bolt", 0, 0)                               # a nut that strikes it


class Crew(Cm):
    def hexa_z(self, r, z0, z1, mat, x=0.0, y=0.0):
        self.cyl(r, z1 - z0, (x, y, (z0 + z1) / 2), mat, segs=6, bevel=0.12)


MESHES = {"SM_Rig_LeverStand": "stand", "SM_Rig_LeverArm": "arm", "SM_Rig_LeverWeight": "weight", "SM_Rig_CanLine": "line", "SM_Rig_TinCan": "can"}


def rig_frame():
    """The bench of G-120 for the pictures only"""
    out = {}
    for name in ("SM_Rig_Frame", "SM_Rig_WeldPlates"):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(road.OUT, name + ".fbx"))
        out[name] = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
        out[name].data.materials.clear()
        out[name].data.transform(out[name].matrix_world)
        out[name].hide_render = True
    return out


def main(q):
    s = Crew("Crew", 1, 160)
    lever_stand(s)
    lever_arm(s)
    lever_weight(s)
    can_line(s)
    tin_can(s)
    s.bake(int(2048 * q))
    obs = {m: s.export(m, [(t, None)], show=False) for m, t in MESHES.items()}
    for m, o in obs.items():
        print("[G160] %s: %d triangles, size %s cm" % (m, sum(len(p.vertices) - 2 for p in o.data.polygons), [round(c * 100, 1) for c in o.dimensions]))
    obs.update(rig_frame())

    def spots(lean, swing):
        out = [("SM_Rig_Frame", None), ("SM_Rig_WeldPlates", MV(*g120.SEAM)), ("SM_Rig_CanLine", None), ("SM_Rig_LeverStand", MV(*PLACE)),
               ("SM_Rig_LeverArm", MV(*[a + b for a, b in zip(PLACE, PIVOT)]) @ RX(-math.radians(lean))),
               ("SM_Rig_LeverWeight", MV(*[a + b for a, b in zip(PLACE, HOOK)]) @ RX(math.radians(swing)))]
        return out + [("SM_Rig_TinCan", MV(LINE_X, y, can_z(y))) for y in CANS]
    shown = place(obs, spots(0, 0))
    picture("crew_all", (230, 120, 165), (0, 40, 88), 60)
    picture("crew_bolts", (68, -54, 121), g120.BOLTS, 64)
    picture("crew_seam", (62, 7, 124), g120.SEAM, 64)
    picture("crew_gauge", (98, 55, 122), g120.GAUGE, 64)
    eye, to = (94, -4, 153), (-4, -14, 108)
    at = lambda p: tuple(a + b for a, b in zip(PLACE, p))
    picture("lever_view", at(eye), at(to), 76)
    clear(shown)
    shown = place(obs, spots(34, 27))
    picture("lever_slipped", at(eye), at(to), 76)
    clear(shown)
    shown = place(obs, [("SM_Rig_TinCan", None)])
    picture("can", (22, -14, 1), (0, 0, -5), 40)
    clear(shown)


if __name__ == "__main__":
    main(args()[1])
