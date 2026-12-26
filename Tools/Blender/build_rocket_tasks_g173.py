"""
G-173: what the tasks on the middle board of the rocket rig are worked with (RYRocket::FBoardTask, drawn by ARocketTaskView). Two texture sets:

  T_Tactile_TasksA   rivets, the panel for two hands, sanding and the patch, the chain hoist, the work glove
  T_Tactile_TasksB   valves, straps, cables, the firing order

  blender.exe --background --factory-startup --python build_rocket_tasks_g173.py -- [a] [b] [q=0.25] [nobake]

Everything is written in cm: x out of the board to the player, y to HIS right, z up; the origin of a board is RocketRig::Boards of the middle bay.
Unreal gets (x, -y, z). The numbers are those of the rules (Escape/RocketTasks.h) and of Escape/RocketTaskView.cpp.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_tactile_props_g120 as g120  # noqa: E402
from build_tactile_props_g120 import MV, PI, RX, SEAM, SIDEWAYS, UPRIGHT, Cm, Matrix, Paint, Vector, args, bmesh, bpy, clear, kit, np, picture, place, road, style  # noqa: E402
from mathutils import noise  # noqa: E402

road.WORK = kit.OUT = kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "TasksG173")
os.makedirs(road.WORK, exist_ok=True)

_near = dict(edge=0.004, dust=0.0, streaks=0.0)
# the paints of the scrap rocket (rocket_kit_g53), seen from close by
for n_, a_, b_, r_ in (("tt_white", "#B0A993", "#8D8570", 0.34), ("tt_navy", "#3C566C", "#2C3F50", 0.42), ("tt_red", "#A03F2E", "#772C20", 0.40), ("tt_green", "#66785E", "#4B5A45", 0.40),
                       ("tt_grey", "#737C7B", "#59615F", 0.36), ("tt_box", "#5C6A63", "#47534D", 0.34)):
    style(n_, like="paint_white", a=a_, b=b_, under="#8A8177", wear=0.66, rough=0.56, rust=r_, bump=0.14, **_near)
style("tt_bare", like="steel", a="#8F9699", b="#757C80", under="#C9CFD2", wear=0.6, rough=0.36, metal=0.8, rust=0.16, bump=0.12, **_near)
style("tt_rust", like="steel_rusty", a="#93522B", b="#5F301C", under="#B26A3A", wear=0.5, rough=0.95, metal=0.1, rust=0.7, bump=1.1, **_near)
style("tt_dark", kind="plain", a="#17130F", b="#0E0B09", under="#2A231D", wear=0.2, rough=0.95, bump=0.2, **_near)
style("tt_chalk", kind="plain", a="#D8D4C6", b="#B9B4A4", under="#EDEADF", wear=0.5, rough=0.95, bump=0.2, **_near)
style("tt_leather", kind="plain", a="#B58A50", b="#8B6535", under="#D6B684", wear=0.5, rough=0.8, bump=0.35, grime=1.0, **_near)
style("tt_cloth", kind="plain", a="#7D5C3A", b="#5F4327", under="#A98458", wear=0.45, rough=0.85, bump=0.4, grime=1.0, **_near)   # long gauntlets: they go with any prisoner's clothes
style("tt_vial", kind="plain", a="#A9C84C", b="#8FAE38", under="#D2E58F", wear=0.1, rough=0.2, bump=0.02, **_near)
style("tt_bubble", kind="plain", a="#F2F7D8", b="#E2ECB8", under="#FFFFFF", wear=0.1, rough=0.15, bump=0.0, **_near)
style("tt_paper", kind="plain", a="#7B4526", b="#5D321A", under="#9C6640", wear=0.3, rough=1.0, bump=1.0, **_near)
style("tt_rope", kind="plain", a="#B49A68", b="#8A7448", under="#D3BE92", wear=0.4, rough=0.95, bump=0.6, **_near)
style("tt_rivet", like="steel", a="#8B8F92", b="#6C7174", under="#D5D9DB", wear=0.6, rough=0.38, metal=0.85, rust=0.05, bump=0.10, **_near)
style("tt_quilt", kind="plain", a="#A39A84", b="#82785F", under="#C6BEA8", wear=0.35, rough=0.95, bump=0.55, grime=1.0, **_near)
style("tt_tape", kind="plain", a="#8F9292", b="#707374", under="#B4B6B6", wear=0.4, rough=0.45, bump=0.12, **_near)
style("tt_strap", kind="plain", a="#B96A2C", b="#96521F", under="#DB9A63", wear=0.45, rough=0.9, bump=0.5, **_near)
style("tt_strap_b", kind="plain", a="#54331B", b="#3E2513", under="#7E5A3C", wear=0.4, rough=0.9, bump=0.4, **_near)
style("tt_lamp", kind="plain", a="#C9A15A", b="#A98242", under="#E9CF9A", wear=0.1, rough=0.22, bump=0.02, **_near)
style("tt_dial", like="enamel_white", a="#EAE4D2", b="#D8D0BB", under="#B8AD94", wear=0.05, rough=0.4, rust=0.0, bump=0.02, grime=0.7, **_near)
# six colours that differ in lightness as well; each has its shape besides
COLOURS = (("tt_c0", "#BE3526", "#96271B"), ("tt_c1", "#2F6CB4", "#235390"), ("tt_c2", "#E0AE2E", "#BA8C1F"), ("tt_c3", "#3F9A50", "#2F783D"), ("tt_c4", "#DDD9CC", "#C2BDAE"), ("tt_c5", "#7C4C9E", "#5F387B"))
for n_, a_, b_ in COLOURS:
    style(n_, kind="plain", a=a_, b=b_, under="#C9C4B8", wear=0.3, rough=0.42, bump=0.05, **_near)
STEP_X = {k: v for k, v in (("cable", 10.0), ("lamp", 12.0), ("strap", 20.0), ("wheel", 21.0))}


class Tasks(Cm):
    def flat_back(self):
        """What lies on the boards is never seen: hardly any texture for it"""
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[self.tags[self.now][0]:]:
            f.normal_update()
            if f.normal.x < -0.85:
                f[self.td] = 0.05

    def screw(self, y, z, x, r=0.75, mat="tr_bolt"):
        self.spin([(r * 1.4, 0), (r * 1.4, 0.10), (r * 1.1, 0.16)], "tr_seat", y, z, x=x, segs=12)
        self.hexa(r, x + 0.08, x + 0.08 + r * 0.75, mat, y, z, turn=self.u(0, 1), bevel=0.07)

    def along(self, rows, p, d, mat, segs=16):
        """A turned piece whose axis runs from p along d"""
        self.lathe(rows, p, mat, rot=Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4(), segs=segs)

    def ragged(self, edge, inner, mat, x=0.03, th=0.08):
        """A strip of old paint: edge = the straight side [(y, z), (y, z)], inner(t) = how far it reaches in (cm)"""
        (y0, z0), (y1, z1) = edge
        n = max(6, int(math.hypot(y1 - y0, z1 - z0) / 1.6))
        L = math.hypot(y1 - y0, z1 - z0)
        ny, nz = -(z1 - z0) / L, (y1 - y0) / L
        pts = [(y0, z0), (y1, z1)]
        for k in range(n, -1, -1):
            t = k / n
            d = max(0.25, inner(t) * (0.75 + 1.1 * noise.noise((t * n * 0.62, y0 + z0, 3.7))))
            pts.append((y0 + (y1 - y0) * t + ny * d, z0 + (z1 - z0) * t + nz * d))
        self.prism(pts, th, mat, loc=(x, 0, 0), rot=UPRIGHT)

    def plate(self, mat, front=0.0, hy=30.0, hz=17.8, th=1.1, bevel=0.22):
        self.box((th, 2 * hy, 2 * hz), (front - th / 2, 0, 0), mat, bevel=bevel)


def shape(k, r):
    """The mark of a colour, an outline (y, z): disc, square, triangle, diamond, bar, cross"""
    if k == 0:
        return [(r * math.cos(2 * PI * i / 14), r * math.sin(2 * PI * i / 14)) for i in range(14)]
    if k == 1:
        q = r * 0.88
        return [(-q, -q), (q, -q), (q, q), (-q, q)]
    if k == 2:
        return [(-r * 1.08, -r * 0.80), (r * 1.08, -r * 0.80), (0, r * 1.12)]
    if k == 3:
        return [(0, -r * 1.2), (r * 0.82, 0), (0, r * 1.2), (-r * 0.82, 0)]
    if k == 4:
        return [(-r * 1.15, -r * 0.42), (r * 1.15, -r * 0.42), (r * 1.15, r * 0.42), (-r * 1.15, r * 0.42)]
    a, b = r * 0.36, r * 1.08
    return [(-a, -b), (a, -b), (a, -a), (b, -a), (b, a), (a, a), (a, b), (-a, b), (-a, a), (-b, a), (-b, -a), (-a, -a)]


def link(z, k, w=0.75, h=1.45, r=0.26, segs=5, n=8):
    """One link of a chain: outline points, every second one turned"""
    return [((0, w * math.cos(t), z + h * math.sin(t)) if k % 2 == 0 else (w * math.cos(t), 0, z + h * math.sin(t))) for t in (2 * PI * i / n for i in range(n))], r, segs


# -- set A -------------------------------------------------------------------------------------------------------------------
def rivet_sheet(s):
    s.begin("rivets", 1.0)
    s.box((1.1, 60, 25), (-0.55, 0, -5.3), "tt_navy", bevel=0.15)                  # two skins of the hull, the upper one lies over the lower
    s.box((0.9, 60, 25), (0.45, 0, 5.3), "tt_white", bevel=0.2)
    for z in (-4.2, 4.2):                                                          # struck with chalk: where the rivets go
        for a, b in ((-28, -9), (-9.4, 11), (10.6, 28)):
            s.beam((0.91, a, z + s.u(-0.12, 0.12)), (0.91, b, z + s.u(-0.12, 0.12)), 0.03, 0.26, "tt_chalk", up=(0, 0, 1), bevel=0)
    for k in range(13):                                                            # old rivets that still hold
        y = -27 + 4.5 * k
        if abs(abs(y) - 21) > 3:
            s.rivet((0.9, y, 15.6), (1, 0, 0), 0.95, "tr_iron" if k % 4 == 1 else "tt_white", segs=9)
            s.rivet((0.0, y, -15.8), (1, 0, 0), 0.95, "tr_iron" if k % 5 == 2 else "tt_navy", segs=9)
    s.box((0.10, 60, 2.6), (0.02, 0, -11.2), "tt_red", bevel=0.03)
    s.box((0.30, 8.4, 6.0), (1.0, 23.5, 9.6), "tr_plate_b", rot=(0.05, 0, 0), bevel=0.12)  # a patch from before
    for y, z in ((20.2, 7.4), (26.8, 7.6), (20.0, 11.6), (26.7, 11.9)):
        s.rivet((1.15, y, z), (1, 0, 0), 0.5, "tr_steel", segs=8)
    s.tube([(0.95, -28.6, 9.8), (0.98, -25.5, 10.9), (0.98, -22.6, 10.2), (0.95, -19.6, 11.2)], 0.34, "tr_bead", segs=6, smooth_path=4)  # a welded crack
    for y in (-28.4, 28.4):
        s.box((0.5, 1.6, 12.5), (1.0, y, 0.6), "tr_iron", bevel=0.15)
    s.flat_back()

    s.begin("rivet", 1.6)                                                          # as it comes out of the fire; the code flattens it
    s.spin([(1.6, 0), (1.6, 0.35), (1.25, 0.62), (1.12, 2.3), (0.95, 2.95), (0.55, 3.32), (0, 3.4)], "tt_rivet", segs=20)


def hammer(s):
    s.begin("hammer", 1.0)                                                         # its face is at the origin and looks at the board
    s.spin([(0, 0), (1.75, 0), (1.98, 0.22), (1.98, 1.7), (1.62, 2.2), (1.28, 2.7), (1.28, 3.5)], "tr_tool", segs=24)
    s.box((3.8, 3.0, 3.3), (5.1, 0, 0), "tr_seat", bevel=0.5, segs=2)
    s.spin([(1.2, 6.8), (1.36, 7.5), (1.6, 8.2), (1.52, 9.2), (1.02, 10.0), (0, 10.3)], "tr_tool", segs=24)
    p, d = Vector((5.1, 0, 0)), HANDLE
    s.along([(0, -2.5), (0.95, -2.5), (1.02, -2.1), (0.95, 1.6), (0.82, 4.5), (0.95, 9), (1.18, 15), (1.30, 21), (1.18, 25), (0.78, 26.6), (0, 26.8)], p, d, "tr_board", segs=14)
    s.along([(1.05, 0), (1.32, 0.15), (1.36, 1.1), (1.30, 1.25), (1.38, 2.5), (1.32, 2.6), (1.42, 3.9), (1.35, 4.0), (1.42, 5.2), (1.15, 5.4)], p + d * 14.2, d, "tt_tape", segs=14)


HANDLE = Vector((0.30, 0.70, -0.65)).normalized()


def panel_frame(s):
    s.begin("pframe", 0.85)
    s.density = 0.3
    s.box((0.3, 60, 35.6), (-0.95, 0, 0), "tt_dark", bevel=0)                      # the inside of the hull behind the opening
    s.density = 0.85
    for z in (-5.2, 5.2):
        s.box((0.9, 52, 0.5), (-0.35, 0, z + 0.9), "tr_iron", bevel=0.08)
        s.box((0.9, 52, 0.5), (-0.35, 0, z - 0.9), "tr_iron", bevel=0.08)
        s.box((0.3, 52, 1.6), (-0.6, 0, z), "tr_iron", bevel=0)
    for y in (-15, -1, 14):
        s.box((1.0, 1.6, 22), (-0.3, y, 0), "tr_teal", bevel=0.12)
        for z in (-5.2, 5.2):
            s.rivet((0.2, y, z), (1, 0, 0), 0.42, "tr_bolt", segs=8)
    for pts, r, m in (([(-0.1, -26, -8.6), (0.3, -17, -7.9), (0.25, -6, -8.9), (0.3, 6, -7.6), (0.2, 26, -8.8)], 0.42, "tr_copper"), ([(-0.1, -26, 1.6), (0.35, -14, 2.4), (0.3, 0, 0.6), (0.35, 13, 2.2), (0, 26, 1.0)], 0.5, "tt_c0"),
                      ([(-0.1, -26, 0.4), (0.4, -12, -0.6), (0.3, 1, 1.8), (0.4, 15, -0.8), (0, 26, 0.0)], 0.44, "tr_black")):
        s.tube(pts, r, m, segs=8, smooth_path=5)
    for z in (-1, 1):                                                              # the rim, an angle iron inside it
        s.box((1.1, 60, 6.9), (-0.55, 0, z * 14.35), "tt_white", bevel=0.2)
        s.box((1.9, 53, 1.2), (0.45, 0, z * 11.3), "tr_iron", bevel=0.15)
        for y in (-27, -15.5, -10, -4, 4, 10, 15.5, 27):
            s.rivet((0.0, y, z * 14.6), (1, 0, 0), 0.7, "tt_white", segs=8)
        s.box((1.9, 1.2, 22.6), (0.45, z * 26.2, 0), "tr_iron", bevel=0.15)
        s.box((1.1, 4.0, 23), (-0.55, z * 28.0, 0), "tt_white", bevel=0.2)
        # what the pointers stand on
        s.box((3.6, 1.5, 3.0), (1.8, z * 28.4, 0), "tr_seat", bevel=0.25)
        s.box((0.5, 3.0, 4.8), (3.7, z * 28.4, 0), "tr_iron", bevel=0.12)
        for w in (-1, 1):
            s.rivet((3.95, z * 28.4, w * 1.9), (1, 0, 0), 0.4, "tr_bolt", segs=8)
            y0, z0 = z * 21.5, w * 7.2                                             # where the pegs go in
            s.box((0.8, 4.2, 4.2), (-0.2, y0, z0), "tr_steel", bevel=0.15)
            s.spin([(1.6, 0.2), (1.6, 0.9), (1.0, 0.9), (0.95, 0.3)], "tr_brass", y0, z0, segs=16)
            s.spin([(0, 0.25), (1.0, 0.25)], "tt_dark", y0, z0, segs=12)
    s.flat_back()

    s.begin("arrow", 1.4)                                                          # points to the left, at the panel; turned over it points to the right
    s.prism([(-2.6, 0), (0.2, 1.8), (0.2, 0.7), (1.6, 0.7), (1.6, -0.7), (0.2, -0.7), (0.2, -1.8)], 0.5, "tr_yellow", rot=UPRIGHT, bevel=0.06)


def panel(s):
    s.begin("panel", 1.1)
    sd = 4.2

    def skin(u, v):
        y, z = (u - 0.5) * 49, (v - 0.5) * 20.4
        e = max(abs(2 * u - 1) ** 10, abs(2 * v - 1) ** 6)
        return 0.35 + 0.55 * (1 - e) + 0.16 * noise.noise((y * 0.11, z * 0.15, sd)), y, z
    s.shell(skin, 26, 12, 0.5, "tt_green")
    s.box((0.10, 3.4, 20.0), (0.99, -13.2, 0), "tt_white", bevel=0.03)
    s.box((0.10, 1.2, 20.0), (0.99, -10.4, 0), "tt_red", bevel=0.03)
    for z in (-3.7, 0.0):                                                          # swages
        s.tube([(0.7, -7.5, z), (1.02, -6.8, z), (1.05, 17.2, z), (0.7, 18.0, z)], 0.55, "tt_green", segs=10)
    s.box((0.34, 9.4, 6.4), (1.05, 9.5, -6.2), "tr_plate_b", rot=(-0.04, 0, 0), bevel=0.1)
    for y, z in ((5.6, -8.5), (13.4, -8.7), (5.6, -4.0), (13.4, -4.1)):
        s.rivet((1.2, y, z), (1, 0, 0), 0.42, "tr_steel", segs=8)
    for k in range(9):
        for z in (-9.2, 9.2):
            y = -16 + 4 * k
            if not (z > 0 and abs(y) < 7) and not (z < 0 and 4 < y < 15):
                s.rivet((0.72, y, z), (1, 0, 0), 0.45, "tt_green", segs=8)
    for f in (-1, 1):
        for w in (-1, 1):
            s.spin([(1.75, 0.5), (1.75, 1.05), (1.5, 1.15), (0.95, 1.15), (0.9, 0.6)], "tr_steel", f * 21.5, w * 7.2, segs=18)
            s.spin([(0, 0.8), (0.95, 0.8)], "tt_dark", f * 21.5, w * 7.2, segs=12)
        y = f * 24.0                                                               # the handles
        for w in (-1, 1):
            s.box((0.5, 2.6, 2.4), (0.9, f * 23.0, w * 4.7), "tr_iron", bevel=0.12)
        s.tube([(0.8, f * 23.2, -4.7), (3.0, y, -4.6), (4.6, y, -3.4), (4.6, y, 3.4), (3.0, y, 4.6), (0.8, f * 23.2, 4.7)], 0.6, "tr_steel", segs=10, smooth_path=4)
        s.tube([(4.62, y, -2.9), (4.64, y, 0), (4.62, y, 2.9)], 0.95, "tt_c0", segs=12)
    # the spirit level on its upper edge
    s.box((1.7, 12.6, 2.9), (1.7, 0, 6.6), "tr_yellow", bevel=0.32, segs=2)
    s.box((0.2, 7.6, 1.9), (2.52, 0, 6.6), "tr_black", bevel=0.06)
    s.cyl(0.78, 7.0, (2.35, 0, 6.6), "tt_vial", rot=SIDEWAYS, segs=14)
    for y in (-1.35, 1.35):
        s.lathe([(0.80, -0.09), (0.86, -0.09), (0.86, 0.09), (0.80, 0.09)], (2.35, y, 6.6), "tr_black", rot=SIDEWAYS, segs=14)
    for y in (-5.3, 5.3):
        s.rivet((2.55, y, 6.6), (1, 0, 0), 0.5, "tr_bolt", segs=8)
    s.flat_back()

    s.begin("bubble", 1.4)
    s.sphere(1.0, (0, 0, 0), "tt_bubble", scale=(0.38, 1.05, 0.52), u=14, v=8)
    s.begin("peg", 1.3)                                                            # its collar rests on the panel when it is in
    s.spin([(0, -3.0), (0.55, -3.0), (0.78, -2.6), (0.78, 0), (1.55, 0), (1.55, 0.45), (1.3, 0.6)], "tr_tool", segs=16)
    s.spin([(0.85, 0.5), (1.25, 0.9), (1.35, 1.6), (1.2, 2.3), (0.7, 2.65), (0, 2.7)], "tt_c0", segs=16)


def glove(s):
    """A right hand round a bar that stands along z through the origin; the arm comes from the player, below on the right"""
    s.begin("glove", 1.5)
    R = 1.95
    for z, r in ((2.62, 1.02), (0.86, 1.06), (-0.90, 1.02), (-2.58, 0.90)):
        a = [math.radians(d) for d in (75, 110, 145, 180, 215, 250, 285, 318, 335)]
        s.tube([(R * math.cos(t), R * math.sin(t), z + 0.06 * math.sin(5 * t)) for t in a], r, "tt_leather", segs=9)
        s.sphere(r * 1.0, (R * math.cos(a[-1]), R * math.sin(a[-1]), z), "tt_leather", u=9, v=6)
    s.sphere(1.0, (0.7, 2.75, 0.0), "tt_leather", scale=(2.3, 1.45, 3.95), u=16, v=10)
    s.sphere(1.0, (2.5, 3.7, -0.5), "tt_leather", scale=(2.5, 1.9, 3.0), rot=(0, 0.35, 0.45), u=16, v=10)
    thumb = [(1.5, 3.0, 2.9), (2.35, 1.9, 3.3), (2.45, 0.5, 3.1), (2.1, -0.9, 2.6)]
    s.tube(thumb, 1.0, "tt_leather", segs=9, smooth_path=3)
    s.sphere(1.0, thumb[-1], "tt_leather", u=9, v=6)
    d = Vector((0.82, 0.42, -0.40)).normalized()
    p = Vector((3.4, 4.2, -1.1))
    s.along([(2.1, 0), (2.5, 0.5), (2.55, 1.4), (2.5, 1.5)], p, d, "tt_strap_b", segs=16)
    s.density = 0.55
    s.along([(2.2, 1.3), (2.6, 1.7), (2.68, 2.2), (2.68, 4.4), (2.52, 4.7), (2.62, 5.0), (2.70, 7.6), (2.84, 8.4), (2.70, 9.2), (2.80, 13.0), (2.98, 14.2), (2.82, 15.2), (2.92, 21), (3.12, 23), (2.96, 24.5), (3.2, 35), (0, 35.5)], p, d, "tt_cloth", segs=16)


def sand_plate(s):
    s.begin("sand", 1.0)
    s.plate("tt_bare")
    for edge, k in ((((-30, -17.7), (30, -17.7)), 2.7), (((30, 17.7), (-30, 17.7)), 2.7), (((30, -17.7), (30, 17.7)), 2.2), (((-30, 17.7), (-30, -17.7)), 2.2)):
        s.ragged(edge, lambda t, k=k: k * (1 + 0.5 * math.sin(9 * t)), "tt_navy")
    for k in range(13):
        y = -27 + 4.5 * k
        if abs(abs(y) - 21) > 3:
            for z in (-16.4, 16.4):
                s.rivet((0.06, y, z), (1, 0, 0), 0.75, "tt_navy", segs=8)
    s.flat_back()

    def rough_ring(rad, seed, n):
        return [rad * (1 + 0.30 * noise.noise((2.2 * math.cos(2 * PI * k / n) + seed, 2.2 * math.sin(2 * PI * k / n), seed))) for k in range(n)]
    s.begin("hole", 1.4)                                                           # rusted through, its rim bent up
    n = 18
    rad = rough_ring(2.5, 3.3, n)
    at = lambda k, r: (r * math.cos(2 * PI * k / n), r * math.sin(2 * PI * k / n))
    s.prism([at(k, rad[k] + 0.1) for k in range(n)], 0.05, "tt_dark", loc=(0.045, 0, 0), rot=UPRIGHT)
    t = bmesh.new()
    rows = [[t.verts.new((x + (0.14 if k % 2 else 0.0) * (x > 0.1), *at(k, rad[k] + o))) for k in range(n)] for o, x in ((-0.05, 0.04), (0.25, 0.26), (1.0, 0.03))]
    for A, B in zip(rows, rows[1:]):
        for k in range(n):
            t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]))
    t.faces.new(rows[0])
    t.faces.new(rows[-1])
    s.add(t, "tt_rust")
    s.flat_back()

    for i, tag in enumerate(("rust_a", "rust_b", "rust_c")):                       # a scab of rust
        s.begin(tag, 1.1)
        n = 20
        rad = rough_ring(5.6, 11.1 * (i + 1), n)
        t = bmesh.new()
        rows = []
        for f, x in ((1.0, 0.0), (0.93, 0.22), (0.62, 0.40), (0.3, 0.46)):
            rows.append([t.verts.new((x * (1 + 0.5 * noise.noise((k * 0.7, f * 3, i * 5.0))) if x else 0.0, *at(k * 18 / n, rad[k] * f))) for k in range(n)])
        for A, B in zip(rows, rows[1:]):
            for k in range(n):
                t.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k])).smooth = True
        t.faces.new(rows[-1]).smooth = True
        t.faces.new(rows[0])
        s.add(t, "tt_rust")
        s.flat_back()

    s.begin("block", 1.1)                                                          # the paper is at the origin and looks at the board
    s.box((0.5, 10.2, 6.2), (0.25, 0, 0), "tt_paper", bevel=0.12)
    s.box((2.4, 9.8, 5.8), (1.6, 0, 0), "tr_board", bevel=0.35, segs=2)
    for y in (-4.4, 4.4):
        s.box((0.5, 0.9, 6.1), (2.95, y, 0), "tr_steel", bevel=0.1)
        s.box((2.6, 0.9, 0.3), (1.7, y, 3.0), "tr_steel", bevel=0.05)
        s.box((2.6, 0.9, 0.3), (1.7, y, -3.0), "tr_steel", bevel=0.05)
        s.hexa(0.55, 3.15, 3.7, "tr_bolt", y, 0, bevel=0.06)
    s.box((2.6, 6.4, 2.9), (3.9, 0, 0), "tt_red", bevel=1.0, segs=3)

    s.begin("patch", 1.2)
    a, b, c = 5.9, 4.9, 1.3
    s.prism([(-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)], 0.6, "tt_red", loc=(0.3, 0, 0), rot=UPRIGHT, bevel=0.12)
    for y, z in ((-4.3, -3.3), (4.3, -3.3), (4.3, 3.3), (-4.3, 3.3)):
        s.screw(y, z, 0.6, 0.62)
    s.box((0.2, 6.4, 0.7), (0.65, 0, 0), "tt_white", bevel=0.05)
    s.flat_back()


HOIST = dict(load_y=-10.0, chain_y=(10.8, 19.2), wheel=(15.0, 12.0), sprocket_z=13.0, chain_x=3.6)


def hoist(s):
    s.begin("hoist", 0.85)
    s.plate("tr_teal")
    for y in (-18, -2):                                                            # the rails the load runs between
        s.box((1.0, 2.0, 33), (0.5, y, -0.4), "tr_iron", bevel=0.12)
        s.box((1.4, 0.9, 33), (1.6, y, -0.4), "tr_steel", bevel=0.12)
        for z in (-14, -7, 0, 7):
            s.rivet((1.0, y + (0.72 if y < -10 else -0.72), z), (1, 0, 0), 0.3, "tr_bolt", segs=8)
    for k in range(9):                                                             # how high it is
        z = -13.5 + 2.6 * k
        s.box((0.12, 2.6 if k % 4 == 0 else 1.5, 0.45), (0.05, -21.6 + (0.0 if k % 4 == 0 else 0.55), z), "tt_white" if k < 8 else "tt_c3", bevel=0.02)
    for y, f in ((-18, 1), (-2, -1)):                                              # the pawls that catch it
        s.prism([(0, 1.9), (f * 3.4, 0.5), (f * 3.4, -0.4), (f * 0.6, -1.7), (0, -1.7)], 1.3, "tt_c0", loc=(2.6, y, 8.2), rot=UPRIGHT, bevel=0.15)
        s.rod(0.7, 1.6, 3.7, "tr_bolt", y + f * 0.4, 8.3, segs=10)
    s.box((3.6, 24, 4.8), (2.6, 2.5, 12.6), "tr_yellow", bevel=0.5, segs=2)        # the gear case
    s.spin([(4.3, 0.4), (4.3, 5.9), (3.8, 6.4), (1.7, 6.5), (1.6, 7.0), (0, 7.05)], "tr_yellow", HOIST["load_y"], HOIST["sprocket_z"], segs=28)
    y, z = HOIST["wheel"]
    s.spin([(5.6, 0.4), (5.6, 5.9), (5.0, 6.5), (2.0, 6.6), (1.9, 7.2), (0, 7.25)], "tr_yellow", y, z, segs=32)
    s.spin([(5.75, 2.2), (5.75, 3.9), (5.6, 4.0)], "tr_iron", y, z, segs=32)
    for cy, cz, r, n in ((y, z, 4.1, 6), (HOIST["load_y"], HOIST["sprocket_z"], 3.0, 5)):
        for k in range(n):
            a = 2 * PI * (k + 0.3) / n
            s.rivet((6.5, cy + r * math.cos(a), cz + r * math.sin(a)), (1, 0, 0), 0.42, "tr_bolt", segs=8)
    s.box((0.2, 7.4, 2.0), (4.5, 2.4, 12.6), "tr_iron", bevel=0.05)
    for k in range(5):
        s.box((0.16, 0.8, 2.6), (4.6, -0.2 + 1.3 * k, 12.6), "tr_black", rot=(0.5, 0, 0), bevel=0)
    s.lathe([(0, -17.2), (5.4, -17.2), (5.7, -16.8), (6.1, -11.6), (6.35, -11.2), (6.0, -11.1), (5.4, -16.4), (0, -16.4)], (4.6, y, 0), "tr_plate_b", segs=22)  # the chain falls into a tin
    s.tube([(4.6, y - 6.0, -11.6), (9.2, y - 4.2, -13.4), (11.2, y, -14.2), (9.2, y + 4.2, -13.4), (4.6, y + 6.0, -11.6)], 0.22, "tr_steel", segs=6, smooth_path=4)
    s.flat_back()

    s.begin("load", 1.0)                                                           # the tip of the rocket; the origin is the ring it hangs from
    s.tube([(0, 0.95 * math.cos(t), -0.2 + 0.95 * math.sin(t)) for t in (2 * PI * i / 12 for i in range(12))], 0.28, "tr_steel", segs=7, closed=True)
    s.lathe([(0, -1.6), (0.9, -1.7), (1.15, -2.2), (1.9, -3.4), (2.05, -3.6)], (0, 0, 0), "tr_brass", segs=24)
    s.lathe([(2.0, -3.4), (2.9, -5.2), (3.55, -6.9)], (0, 0, 0), "tt_red", segs=24)
    s.lathe([(3.55, -6.9), (4.1, -8.7), (4.4, -10.2), (4.5, -10.9), (4.2, -11.3), (0, -11.3)], (0, 0, 0), "tt_white", segs=24)
    s.lathe([(3.5, -6.6), (3.68, -6.75), (3.72, -7.1), (3.62, -7.2)], (0, 0, 0), "tr_iron", segs=24)
    for k in range(10):
        a = 2 * PI * k / 10
        s.rivet((4.42 * math.cos(a), 4.42 * math.sin(a), -10.2), (math.cos(a), math.sin(a), 0.2), 0.32, "tr_bolt", segs=6)
    for k in range(3):                                                             # slung in a rope
        a = 2 * PI * k / 3 + 0.35
        c, q = math.cos(a), math.sin(a)
        s.tube([(0, 0, -1.0), (1.7 * c, 1.7 * q, -2.6), (3.15 * c, 3.15 * q, -5.2), (4.3 * c, 4.3 * q, -8.6), (4.75 * c, 4.75 * q, -11.0), (2.6 * c, 2.6 * q, -11.7), (0, 0, -11.8)], 0.32, "tt_rope", segs=6, smooth_path=3)

    s.begin("run", 0.8)                                                            # 26.4 long; it runs through one pair of links and begins again
    for k in range(12):
        pts, r, segs = link(12.1 - 2.2 * k, k)
        s.tube(pts, r, "tr_steel" if k % 8 else "tr_iron", segs=segs, closed=True)
    s.begin("links", 0.8)
    for k in range(2):
        pts, r, segs = link(-1.1 - 2.2 * k, k, segs=6, n=10)
        s.tube(pts, r, "tr_steel", segs=segs, closed=True)


# -- set B -------------------------------------------------------------------------------------------------------------------
DIAL_Z, DIAL_X, WHEEL_Z = 7.4, 3.4, -8.0


def mask_png(name, fn, w, h):
    """fn(x 0..1, y 0..1 from below) -> mask"""
    y, x = np.mgrid[0:h, 0:w]
    img = np.clip(fn((x + 0.5) / w, (y + 0.5) / h), 0, 1)
    im = bpy.data.images.new(name, w, h)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.dstack([img, img, img, np.ones((h, w))]).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = os.path.join(road.WORK, "txt_%s.png" % name), "PNG"
    im.save()
    return im.filepath_raw


def manifold(s, strokes, danger):
    p = Paint("tt_dial")                                                           # the first piece: it stands at the origin of the bake
    for i in range(3):
        at = (DIAL_X * 0.01, (i - 1) * 0.21, DIAL_Z * 0.01)
        for png, colour in ((danger, "#B3281C"), (strokes, "#26231F")):
            p.decal(png, at, (0, 1, 0), (0, 0, 1), (0.144, 0.144), (1, 0, 0), colour, worn=0.0, depth=0.004)
    s.begin("manifold", 0.8)
    s.plate("tt_navy")
    for i in range(3):
        y = (i - 1) * 21.0
        s.density = 1.2
        s.spin([(7.3, 0.0), (7.6, 0.5), (7.6, 3.4), (7.35, 3.75), (6.95, 3.75), (6.72, 3.5), (6.65, DIAL_X)], "tr_brass", y, DIAL_Z, segs=44)
        s.density = 1.9
        s.spin([(0, DIAL_X - 0.4), (6.7, DIAL_X - 0.4), (6.7, DIAL_X), (6.55, DIAL_X), (3.0, DIAL_X), (0, DIAL_X)], "tt_dial", y, DIAL_Z, segs=44)
        s.density = 0.9
        s.cyl(1.15, 3.6, (2.0, y, -1.2), "tr_brass", segs=14)
        s.cyl(1.75, 1.3, (2.0, y, -0.9), "tr_brass", segs=6, bevel=0.12)
        s.sphere(2.1, (2.0, y, -3.6), "tr_brass", u=16, v=10)
        for f in (-1, 1):
            s.cyl(1.75, 1.2, (2.0, y + f * 2.7, -3.6), "tr_brass", rot=SIDEWAYS, segs=6, bevel=0.12)
        # the valve under it, its wheel is another piece
        s.spin([(3.3, 0.0), (3.3, 0.7), (2.7, 1.0), (2.5, 2.4), (2.0, 3.0)], "tr_iron", y, WHEEL_Z, segs=22)
        s.hexa(1.75, 2.8, 4.1, "tr_brass", y, WHEEL_Z)
        s.rod(0.75, 4.0, 5.6, "tr_tool", y, WHEEL_Z, segs=12)
        s.cyl(1.2, 4.4, (1.6, y, -13.0), "tr_copper", segs=14)
        s.cyl(1.9, 1.0, (1.6, y, -11.6), "tr_iron", segs=16, bevel=0.12)
        s.cyl(2.2, 0.9, (1.6, y, -15.4), "tr_iron", segs=16, bevel=0.12)
        for k in range(4):
            a = PI / 4 + PI / 2 * k
            s.cyl(0.38, 1.5, (1.6 + 1.75 * math.cos(a), y + 1.75 * math.sin(a), -15.4), "tr_bolt", segs=6)
        s.box((0.2, 3.6, 1.7), (0.1, y + 7.6, -8.0), "tr_plate_b", bevel=0.05)     # a plate nobody can read any more
        for f in (-1, 1):
            s.rivet((0.2, y + 7.6 + f * 1.4, -8.0), (1, 0, 0), 0.24, "tr_bolt", segs=6)
    s.density = 0.9
    s.tube([(2.0, -29.4, -3.6), (2.0, 29.4, -3.6)], 1.15, "tr_copper", segs=14)
    for y in (-29.0, 29.0):
        s.cyl(1.9, 1.6, (2.0, y, -3.6), "tr_iron", rot=SIDEWAYS, segs=14, bevel=0.15)
    for y in (-13.2, 8.4):
        s.box((1.4, 1.5, 3.4), (1.1, y, -3.6), "tr_iron", bevel=0.2)
    s.flat_back()

    s.begin("wheel", 1.2)
    n = 26
    s.tube([(1.2, 5.0 * math.cos(2 * PI * k / n), 5.0 * math.sin(2 * PI * k / n)) for k in range(n)], 0.72, "tt_c0", segs=9, closed=True)
    for k in range(3):
        a = PI / 2 + 2 * PI * k / 3
        s.tube([(0.35, 1.0 * math.cos(a), 1.0 * math.sin(a)), (0.7, 3.0 * math.cos(a), 3.0 * math.sin(a)), (1.2, 4.9 * math.cos(a), 4.9 * math.sin(a))], 0.52, "tt_white" if k == 0 else "tt_c0", segs=8, smooth_path=2)
    s.spin([(1.5, -0.3), (1.5, 0.6), (1.2, 0.9), (0.95, 0.9)], "tt_c0", segs=18)
    s.hexa(0.8, 0.8, 1.5, "tr_bolt", bevel=0.08)


def straps(s):
    s.begin("bed", 0.8)

    def quilt(u, v):
        y, z = (u - 0.5) * 59, (v - 0.5) * 35.4
        between = (max(0.0, abs(math.sin(PI * y / 20.0)) - 0.34) / 0.66) ** 0.6   # pressed flat under the straps
        edge = max(0.0, 1 - (abs(z) / 17.7) ** 5) * max(0.0, 1 - (abs(y) / 29.6) ** 14)
        small = 0.32 * abs(math.sin(PI * (y + z) / 7.4) * math.sin(PI * (y - z) / 7.4)) ** 0.5
        return 0.15 + (1.65 * between + small) * edge, y, z
    s.shell(quilt, 62, 30, 0.4, "tt_quilt")
    s.box((0.5, 59.6, 35.8), (-0.55, 0, 0), "tt_tape", bevel=0.1)
    for i in range(3):                                                             # the scales: from slack below to torn above
        y = (i - 1) * 20.0 + 6.4
        s.box((0.5, 4.2, 21.4), (2.6, y, 0), "tr_steel", bevel=0.15)
        s.box((0.1, 1.0, 19.0), (2.86, y - 0.9, 0), "tt_dark", bevel=0)
        for k in range(11):
            s.box((0.08, 0.9 if k % 5 else 1.3, 0.16), (2.88, y + 0.55 if k % 5 else y + 0.35, -9 + 1.8 * k), "tr_black", bevel=0)
        s.box((0.1, 1.9, 1.3), (2.87, y - 0.9, 9.0), "tt_c0", bevel=0)
        for z in (-9.9, 9.9):
            s.rivet((2.85, y + 1.2, z), (1, 0, 0), 0.34, "tr_bolt", segs=8)
            s.rod(0.45, 0.2, 2.5, "tr_iron", y, z, segs=8)
    s.flat_back()

    s.begin("strap", 1.0)
    rows, t = [], bmesh.new()
    for k in range(17):
        z = -17.9 + 35.8 * k / 16
        x = 0.55 if abs(z) < 15 else 0.35
        rows.append([t.verts.new((x + o, y, z)) for y, o in ((-1.9, 0.0), (-1.75, 0.34), (1.75, 0.34), (1.9, 0.0))])
    for A, B in zip(rows, rows[1:]):
        for i in range(4):
            t.faces.new((A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]))
    t.faces.new(rows[0])
    t.faces.new(rows[-1])
    s.add(t, "tt_strap")
    for y in (-1.25, 1.25):
        s.box((0.06, 0.42, 29.6), (0.90, y, 0), "tt_strap_b", bevel=0)
    for k in range(5):                                                             # sewn double at the lower end
        s.box((0.08, 2.6, 0.16), (0.91, 0, -14.0 + 0.8 * k), "tt_chalk", rot=(0.12 * (-1) ** k, 0, 0), bevel=0)
    s.flat_back()

    s.begin("ratchet", 1.2)                                                        # its axle is at the origin
    for y in (-2.35, 2.35):
        s.prism([(-2.2, -3.4), (0.6, -3.4), (1.5, -1.2), (1.3, 1.0), (0.2, 2.6), (-2.2, 3.0)], 0.32, "tr_steel", loc=(0, y, 0), rot=SIDEWAYS, bevel=0.06)
        n = 12
        teeth = [((2.0 if i % 2 else 1.5) * math.cos(PI * i / n), (2.0 if i % 2 else 1.5) * math.sin(PI * i / n)) for i in range(2 * n)]
        s.prism(teeth, 0.34, "tr_seat", loc=(0, y * 0.80, 0), rot=SIDEWAYS)
    s.cyl(1.15, 3.4, (0, 0, 0), "tt_strap", rot=SIDEWAYS, segs=16)
    s.cyl(0.62, 5.6, (0, 0, 0), "tr_bolt", rot=SIDEWAYS, segs=12, bevel=0.08)
    s.box((0.4, 4.6, 5.8), (-2.1, 0, -0.2), "tr_steel", bevel=0.08)
    s.cyl(0.5, 5.0, (-1.0, 0, -2.6), "tr_bolt", rot=SIDEWAYS, segs=10)

    s.begin("lever", 1.2)                                                          # out to the player from the same axle
    for y in (-2.9, 2.9):
        s.prism([(-1.0, -1.0), (0.6, -1.3), (7.6, -0.75), (8.4, 0), (7.6, 0.75), (0.6, 1.3), (-1.0, 1.0)], 0.32, "tr_yellow", loc=(0, y, 0), rot=SIDEWAYS, bevel=0.06)
    s.box((3.2, 5.6, 0.3), (4.6, 0, 0.45), "tr_yellow", bevel=0.05)
    s.cyl(0.92, 6.6, (7.9, 0, 0), "tt_c0", rot=SIDEWAYS, segs=14, bevel=0.15)

    s.begin("mark", 1.0)                                                           # 1 high, the code makes it as high as the band
    s.box((0.22, 1.9, 1.0), (0, 0, 0), "tr_mark", bevel=0)
    s.begin("pointer", 1.4)                                                        # its tip is at the origin, it comes from the right
    s.prism([(0, 0), (1.4, 0.8), (3.0, 0.8), (3.0, -0.8), (1.4, -0.8)], 0.5, "tt_c0", loc=(0.25, 0, 0), rot=UPRIGHT, bevel=0.07)


CABLE_X = [(k - 2.5) * 10.0 for k in range(6)]


def cables(s):
    s.begin("cables", 0.95)
    s.plate("tt_grey")
    s.box((1.6, 59, 12.2), (0.6, 0, 8.6), "tt_box", bevel=0.3, segs=2)             # the sockets sit in the upper one
    s.box((2.0, 59, 4.4), (0.8, 0, -15.4), "tt_box", bevel=0.3, segs=2)
    for y in CABLE_X:
        s.lathe([(1.7, 0), (1.7, 0.9), (1.35, 1.2), (1.3, 1.9), (0.85, 2.0), (0.85, 0.6)], (1.7, y, -13.3), "tr_brass", segs=14)
        s.cyl(1.9, 0.7, (1.7, y, -13.1), "tr_seat", segs=6, bevel=0.08)
    for k in range(6):                                                             # louvres
        s.box((0.9, 47, 0.26), (0.35, 0, -7.6 + 1.6 * k), "tt_grey", rot=(0, 0.55, 0), bevel=0.05)
        s.box((0.06, 47, 0.8), (0.02, 0, -7.0 + 1.6 * k), "tt_dark", bevel=0)
    for y in (-25.4, 25.4):
        s.box((1.0, 1.4, 11.2), (0.4, y, -3.4), "tr_iron", bevel=0.12)
        for z in (-7.6, 0.8):
            s.screw(y + (2.4 if y > 0 else -2.4), z, 0.0, 0.6)
    for y in (-28.4, 28.4):
        for z in (4.0, 13.2):
            s.screw(y, z, 1.4, 0.55)
    s.flat_back()
    for k in range(6):
        c = COLOURS[k][0]
        s.begin("socket%d" % k, 1.2)                                               # its rim lies on the box; the mark below it
        s.spin([(3.55, 0), (3.55, 0.35), (3.3, 0.55), (2.75, 0.6)], "tr_steel", segs=26)
        s.spin([(2.8, 0.2), (2.8, 1.1), (2.55, 1.3), (1.9, 1.3), (1.75, 1.1), (1.7, 0.2)], c, segs=26)
        s.spin([(0, 0.25), (1.75, 0.25)], "tt_dark", segs=16)
        for a in (90, 210, 330):
            s.rod(0.24, 0.2, 0.7, "tr_brass", 0.85 * math.cos(math.radians(a)), 0.85 * math.sin(math.radians(a)), segs=8)
        s.prism(shape(k, 1.05), 0.35, c, loc=(0.15, 0, -4.9), rot=UPRIGHT)
        s.flat_back()
        s.begin("plug%d" % k, 1.2)                                                 # pushed in up to the origin; its face looks at the player
        s.spin([(0, -1.2), (1.25, -1.2), (1.35, -1.0), (1.35, 0.0), (2.0, 0.05), (2.15, 0.3), (2.15, 3.0), (2.45, 3.2)], "tr_black", segs=22)
        s.spin([(2.4, 3.1), (2.62, 3.3), (2.62, 4.2), (2.35, 4.5), (0, 4.5)], c, segs=24)
        s.prism(shape(k, 1.3), 0.3, "tr_black" if k in (2, 4) else "tt_c4", loc=(4.6, 0, 0), rot=UPRIGHT)
        s.lathe([(0.7, -4.4), (0.95, -4.3), (1.0, -3.6), (0.85, -3.45), (1.1, -3.3), (1.15, -2.6), (0.95, -2.45), (1.25, -2.3), (1.4, -1.4), (1.4, 0)], (1.6, 0, 0), "tr_black", segs=12)
    s.begin("cord", 0.7)                                                           # 1 long, from the origin up
    s.cyl(0.62, 1.0, (0, 0, 0.5), "tr_black", segs=8, cap=False)


def spark(s, stripes):
    n = len(s.tags)
    p = Paint("tt_box", (40.0 * (n % 8), 40.0 * (n // 8), 0.0))
    p.decal(stripes, (0.0205, 0, -0.163), (0, 1, 0), (0, 0, 1), (0.56, 0.018), (1, 0, 0), "#C99A2C", worn=0.6, depth=0.006)
    s.begin("spark", 1.0)
    s.plate("tt_grey")
    s.box((2.6, 57.4, 34.6), (0.7, 0, 0.0), "tt_box", bevel=0.55, segs=2)
    for k in range(5):
        y = (k - 2) * 12.0
        s.spin([(3.7, 2.0), (3.7, 2.4), (3.3, 2.8), (2.85, 2.8), (2.7, 2.5), (2.65, 2.1)], "tr_steel", y, 7.0, segs=26)
        s.spin([(0, 2.15), (2.7, 2.15)], "tt_dark", y, 7.0, segs=16)
        s.box((0.3, 5.4, 8.4), (2.1, y, -9.0), "tr_steel", bevel=0.1)
        s.spin([(1.5, 2.2), (1.5, 2.7), (1.2, 3.0), (0.9, 3.0)], "tr_black", y, -9.0, segs=16)
        for f in (-1, 1):
            s.rivet((2.25, y, -9.0 + f * 3.4), (1, 0, 0), 0.34, "tr_bolt", segs=8)
        s.tube([(1.9, y, 1.9), (2.35, y, 0.8), (2.35, y, -2.8), (1.9, y, -3.9)], 0.42, "tt_c0" if k % 2 == 0 else "tr_black", segs=8, smooth_path=3)  # from each switch to its lamp
        for z in (1.9, -3.9):
            s.spin([(0.8, 1.95), (0.8, 2.3), (0.45, 2.45)], "tr_brass", y, z, segs=10)
        if k < 4:
            s.box((3.4, 0.5, 6.4), (3.4, y + 6.0, -9.0), "tr_iron", bevel=0.12)    # so that nobody throws two
    s.tube([(2.2, -27.0, 13.6), (2.6, -14, 14.0), (2.5, 0, 13.4), (2.6, 14, 14.1), (2.2, 27.0, 13.7)], 0.75, "tr_hose", segs=9, smooth_path=4)
    for y in (-22, -7.5, 7.5, 22):
        s.box((0.5, 1.2, 2.6), (3.0, y, 13.8), "tr_steel", bevel=0.1)
    s.flat_back()
    s.begin("toggle", 1.3)                                                         # out to the player from its ball joint
    s.spin([(0, -0.6), (0.8, -0.5), (0.85, 0.2), (0.5, 0.6), (0.46, 1.2), (0.62, 3.2), (0.86, 4.6), (0.8, 5.3), (0.45, 5.7), (0, 5.8)], "tr_tool", segs=14)
    s.spin([(0.70, 3.3), (0.94, 4.6), (0.88, 5.4), (0.5, 5.85), (0, 5.95)], "tt_c0", segs=14)
    s.begin("lamp", 1.4)
    s.spin([(2.7, 0), (2.62, 0.7), (2.15, 1.8), (1.2, 2.5), (0, 2.7)], "tt_lamp", segs=22)


SET_A = {"RivetSheet": "rivets", "Rivet": "rivet", "Hammer": "hammer", "PanelFrame": "pframe", "Arrow": "arrow", "Panel": "panel", "Bubble": "bubble", "Peg": "peg", "Glove": "glove", "SandPlate": "sand",
         "Hole": "hole", "RustA": "rust_a", "RustB": "rust_b", "RustC": "rust_c", "SandBlock": "block", "Patch": "patch", "HoistFrame": "hoist", "Load": "load", "ChainRun": "run", "ChainLinks": "links"}
SET_B = {"Manifold": "manifold", "Wheel": "wheel", "StrapBed": "bed", "Strap": "strap", "Ratchet": "ratchet", "RatchetLever": "lever", "Mark": "mark", "Pointer": "pointer", "CableBoard": "cables", "Cord": "cord",
         "SwitchBox": "spark", "Toggle": "toggle", "Lamp": "lamp"}
SET_B.update({"Socket_%d" % k: "socket%d" % k for k in range(6)})
SET_B.update({"Plug_%d" % k: "plug%d" % k for k in range(6)})


# -- pictures: a moment of each task as the player sees it --------------------------------------------------------------------
RY, RZ = lambda a: Matrix.Rotation(a, 4, "Y"), lambda a: Matrix.Rotation(a, 4, "Z")
SC = lambda x, y, z: Matrix.Diagonal((x, y, z, 1))
B = lambda x, y, z: MV(SEAM[0] + x, y, SEAM[2] + z)                                # out, right, up on the middle board
M = lambda n: "SM_Task_" + n


def hand(at, thumb, elbow=(52, 20, -44), left=False):
    """The same as GloveAt in RocketTaskView.cpp"""
    f = -1 if left else 1
    z = Vector(thumb).normalized()
    x = Vector(elbow) - Vector(at)
    x = (x - z * x.dot(z)).normalized()
    m = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    return M("Glove"), B(*at) @ m @ RZ(-f * math.atan2(0.42, 0.82)) @ SC(1, f, 1)


def look(obs, name, spots):
    shown = place(obs, [("SM_Rig_Frame", None)] + spots)
    picture("task_" + name, (62, 7, 124), SEAM, 64, (1120, 630))
    clear(shown)


def frame_of_rig():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(road.OUT, "SM_Rig_Frame.fbx"))
    o = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
    o.data.materials.clear()
    o.data.transform(o.matrix_world)
    o.hide_render = True
    m = bpy.data.materials.new("frame")
    m.use_nodes = True
    next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.16, 0.12, 0.08, 1)
    o.data.materials.append(m)
    return o


def pictures_a(obs):
    sp = [(M("RivetSheet"), B(0, 0, 0))]
    for i in range(6):
        y, z = (i - 2.5) * 9.6, 4.2 if i % 2 else -4.2
        f = 1.0 if i < 2 else 0.5 if i == 2 else 0.0
        sp.append((M("Rivet"), B(0.9, y, z) @ SC(1 - 0.62 * f, 1 + 0.45 * f, 1 + 0.45 * f)))
    ang = -0.42
    grip = Vector((5.1, 0, 0)) + HANDLE * 24
    axis = HANDLE.cross(Vector((1, 0, 0))).normalized()
    swing = MV(2.6, -4.8, -4.2) @ MV(*grip) @ Matrix.Rotation(ang, 4, axis) @ MV(*(-grip))
    sp.append((M("Hammer"), B(0, 0, 0) @ swing))
    sp.append(hand(swing @ ((Vector((5.1, 0, 0)) + HANDLE * 17) * 0.01) * 100, swing.to_3x3() @ -HANDLE))
    look(obs, "rivets", sp)
    pose = B(4.0, 0, -2.0) @ RX(math.atan2(3.0, 48))
    look(obs, "panel", [(M("PanelFrame"), B(0, 0, 0)), (M("Panel"), pose), (M("Bubble"), pose @ MV(3.05, 1.2, 6.7)), hand((8.6, 24, -0.5), (0, -0.06, 1), (60, 40, -24)), hand((8.6, -24, -3.5), (0, -0.06, 1), (60, -26, -24), True),
                        (M("Arrow"), B(4.3, 28.4, 0)), (M("Arrow"), B(4.3, -28.4, 0) @ RX(PI))]
         + [(M("Peg"), pose @ MV(1.15 + (0 if k < 2 else 3.2), y, z)) for k, (y, z) in enumerate(((-21.5, 7.2), (21.5, 7.2), (21.5, -7.2), (-21.5, -7.2)))])
    rng = __import__("random").Random(5)
    rust = [(M("Rust" + "ABC"[k % 3]), B(0.0, (k % 9 - 4) * 6.2 + rng.uniform(-0.7, 0.7), (k // 9 - 2) * 6.4 + rng.uniform(-0.7, 0.7)) @ RX(k * 1.7)) for k in range(45) if k % 9 > 2 and (k * 7) % 5]
    look(obs, "sand", [(M("SandPlate"), B(0, 0, 0)), (M("Hole"), B(0, -14, -3)), (M("SandBlock"), B(0.6, -6, 2) @ RX(0.3)), hand((5.0, -6, 2), (0, -math.cos(0.3), -math.sin(0.3)))] + rust)
    look(obs, "patch", [(M("SandPlate"), B(0, 0, 0)), (M("Hole"), B(0, -14, -3)), (M("Patch"), B(4, -6, 1)), hand((4.4, 0.2, -0.5), (0, -0.2, 1))])
    h = 0.45
    y0, y1 = HOIST["chain_y"]
    sp = [(M("HoistFrame"), B(0, 0, 0)), (M("Load"), B(5.2, -10, -5.0 + 12.6 * h)), (M("ChainRun"), B(3.6, y0, -0.7)), (M("ChainRun"), B(3.6, y1, -0.7) @ RZ(PI / 2)),
          hand((3.6, y0, -2.5), (0, 0, 1), (60, -14, -28), True), hand((3.6, y0, 4.5), (0, 0, 1), (60, 30, -26))]
    sp += [(M("ChainLinks"), B(5.2, -10, -5.0 + 12.6 * h + 4.4 * (k + 1))) for k in range(3)]
    look(obs, "hoist", sp)


def pictures_b(obs):
    sp = [(M("Manifold"), B(0, 0, 0))]
    for i in range(3):
        y, pr, mid = (i - 1) * 21.0, (0.66, 0.40, 0.12)[i], (0.66, 0.52, 0.72)[i]
        sp += [(M("Wheel"), B(5.2, y, WHEEL_Z) @ RX(-0.7 * i)), ("SM_Rig_Needle", B(DIAL_X + 0.35, y, DIAL_Z) @ RX(-math.radians((pr - 0.5) * 240)) @ SC(0.6, 0.6, 0.6))]
        sp += [("SM_Rig_GaugeMark", B(DIAL_X, y, DIAL_Z) @ RX(-math.radians((mid - 0.05 + 0.1 * (k + 0.5) / 5 - 0.5) * 240)) @ SC(0.6, 0.6, 0.6)) for k in range(5)]
    a = math.radians(-20)
    look(obs, "valves", sp + [hand((6.4, 5.0 * math.cos(a), WHEEL_Z + 5.0 * math.sin(a)), (0, -math.sin(a), math.cos(a)))])
    sp = [(M("StrapBed"), B(0, 0, 0))]
    for i in range(3):
        y, mid, at, lev = (i - 1) * 20.0, (0.7, 0.62, 0.78)[i], (0.7, 0.34, 0.05)[i], (0.0, 0.7, 0.0)[i]
        a = -math.radians(-42 + 84 * lev)
        sp += [(M("Strap"), B(0, y, 0)), (M("Ratchet"), B(3.0, y, -1)), (M("RatchetLever"), B(3.0, y, -1) @ RY(a)), (M("Mark"), B(2.95, y + 5.5, -9 + 18 * mid) @ SC(1, 1, 18 * 0.13)),
               (M("Pointer"), B(3.0, y + 5.5, -9 + 18 * at))]
        if i == 1:
            sp.append(hand((3.0 + 7.9 * math.cos(a), y, -1 - 7.9 * math.sin(a)), (0, -1, 0)))
    look(obs, "straps", sp)
    plugs, sockets = (3, 0, 5, 1, 4, 2), (1, 4, 0, 3, 5, 2)
    sp = [(M("CableBoard"), B(0, 0, 0))]
    for c in range(6):
        y0, y1 = CABLE_X[plugs[c]], CABLE_X[sockets[c]]
        sp.append((M("Socket_%d" % c), B(1.4, y1, 10)))
        end = (2.0, y1, 10.0) if c < 2 else (6.0, 9, 1) if c == 2 else (1.9, y0, -9.4)
        sp.append((M("Plug_%d" % c), B(*end)))
        P = [Vector((1.7, y0, -11.6)), Vector((3.5 if c > 2 else 6.0, y0, -9.0 if c > 2 else -7.5)), Vector((end[0] + (1.8 if c > 2 else 3.2), end[1], end[2] - (7.0 if c > 2 else 9.0))), Vector((end[0] + 1.6, end[1], end[2] - 4.2))]
        Q = [P[0] * (1 - t) ** 3 + P[1] * 3 * t * (1 - t) ** 2 + P[2] * 3 * t * t * (1 - t) + P[3] * t ** 3 for t in (k / 8 for k in range(9))]
        for a, b in zip(Q, Q[1:]):
            q = Vector((0, 0, 1)).rotation_difference(b - a).to_matrix().to_4x4()
            sp.append((M("Cord"), B(*a) @ q @ SC(1, 1, (b - a).length * 1.06)))
    look(obs, "cables", sp + [hand((7.6, 9, -1.6), (-0.25, 0, 1))])
    sp = [(M("SwitchBox"), B(0, 0, 0))]
    for k in range(5):
        sp += [(M("Toggle"), B(2.5, (k - 2) * 12.0, -9) @ RY(math.radians(-26 if k == 1 else 26))), (M("Lamp"), B(2.4, (k - 2) * 12.0, 7))]
    sp.append(hand((7.8, -12, -6.8), (0.2, 0, 1)))
    look(obs, "spark", sp)


def do(name, build, names, pics, q, extra=()):
    s = Tasks("Tasks" + name, 1, 173)
    build(s)
    s.bake(int(2048 * q))
    obs = {M(n): s.export(M(n), [(t, None)], show=False) for n, t in names.items()}
    print("[G173] set %s: %d meshes, %d triangles" % (name, len(obs), sum(len(p.vertices) - 2 for o in obs.values() for p in o.data.polygons)))
    obs["SM_Rig_Frame"] = frame_of_rig()
    for mesh in extra:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(road.OUT, mesh + ".fbx"))
        obs[mesh] = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
        obs[mesh].data.transform(obs[mesh].matrix_world)
        obs[mesh].hide_render = True
        m = next(iter(obs[mesh].data.materials), None)
        if m and m.use_nodes:
            flat = (0.7, 0.05, 0.03, 1) if "Needle" in mesh else (0.45, 0.25, 0.08, 1) if "Glove" in mesh else (0.1, 0.5, 0.12, 1)
            next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = flat
    pics(obs)


def build_a(s):
    for f in (rivet_sheet, hammer, panel_frame, panel, glove, sand_plate, hoist):
        f(s)


def build_b(s):
    strokes = g120.dial_png("strokes173", g120.dial_strokes)
    danger = g120.dial_png("danger173", lambda r, a: ((r > 8.95) & (r < 10.4) & (a > (0.965 - 0.5) * 240) & (a <= 120)).astype(float))
    stripes = mask_png("stripes173", lambda x, y: (((x * 31.1 + y) % 1.0) < 0.5).astype(float), 2048, 66)
    manifold(s, strokes, danger)
    for f in (straps, cables):
        f(s)
    spark(s, stripes)


if __name__ == "__main__":
    names_, q_ = args()
    if not names_ or "a" in names_:
        do("A", build_a, SET_A, pictures_a, q_)
    if not names_ or "b" in names_:
        do("B", build_b, SET_B, pictures_b, q_, ("SM_Rig_Needle", "SM_Rig_GaugeMark", "SM_Task_Glove"))
