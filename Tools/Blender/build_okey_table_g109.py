"""
G-109: the Okey table of a dorm cell and the rack (ıstaka) of one player. One shared texture set.

  blender -b --python-exit-code 1 --python Tools/Blender/build_okey_table_g109.py        bake and export (about two minutes)
      -- show [views]      pictures of the unbaked models with tiles on them, nothing is written
      -- baked [views]     the same pictures of the exported meshes with their textures

  SourceArt/Art/Props/Okey/SM_Okey_Table.fbx   96 x 96 cm, baize flat at z = 58.0 cm out to 46.2, rim at most 0.3 cm higher, box collision (UCX)
  SourceArt/Art/Props/Okey/SM_Okey_Rack.fbx    47 cm long, two steps; +X points away from the player. Origin: the middle of its length on the table. No collision
  SourceArt/Art/Props/Okey/T_Okey_Table_BC/_N/_ORM.png   2048, both meshes use it (slot M_Okey_Table)

The rack's steps are a contract with the code: the backs of the tiles lie on planes that lean back 50 degrees, U = up, N = towards the player,
F0 / F1 = the lower edge of the backs (see U, N, FOOT). Import: Tools/UE5/import_okey_g109.py. Parts and bake: dorm_detail_kit.py, build_card_table_g08.py.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_card_table_g08 as ct
import build_dorm_cell_props_g47 as props
import dorm_detail_kit as kit
from build_card_table_g08 import Lay
from build_dorm_cell_props_g47 import LAYERS, export
from dorm_detail_kit import Asset, lin, style

PI = math.pi
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Okey")
kit.OUT = kit.TEX = props.OUT = OUT
CLOTH, RIM = 0.580, 0.5822                    # tops of the baize and of the wooden rim (brass corners and screws end at 0.583)
HALF, RIM_W, RIM_R = 0.4794, 0.0174, 0.030      # outer half size (the brass corners end at 0.480), rim width, corner radius
LEG, LH = 0.400, 0.027                        # leg centre, half of its block
RACK = Vector((2.4, 0.0, 0.0))                # where the rack stands during the bake
# the rack, metres: the tiles' backs
U, N = Vector((0.6428, 0.0, 0.7660)), Vector((-0.7660, 0.0, 0.6428))
FOOT = (Vector((-0.036, 0.0, 0.010)), Vector((0.009, 0.0, 0.040)))
RL, CHEEK = 0.2346, 0.0090                     # half length (the screws end at 0.235), thickness of the end pieces
ct.RIM, ct.HALF = RIM, HALF                   # lay_varnish paints by them

W = dict(kind="wood", wear=0.45, edge=0.004)
style("varnish", a="#6A4020", b="#40240F", under="#94714B", rough=0.40, bump=0.10, grime=0.75, dust=0.35, **W)
style("rack_wood", a="#94602F", b="#633A19", under="#B48E5F", rough=0.36, bump=0.09, grime=1.15, dust=0.0, **W)
style("rack_under", kind="wood", a="#7A5C3C", b="#573F28", under="#8D7150", wear=0.3, rough=0.9, bump=0.2, edge=0.002, dust=0.0)
style("baize", kind="plain", a="#58161A", b="#450F13", under="#7A3533", wear=0.0, rough=0.97, bump=0.10, dust=0.0, streaks=0.0, grime=0.55)
style("brass", kind="bare", a="#8E6F36", b="#6B5226", under="#C4A35F", wear=0.75, rough=0.34, metal=0.55, rust=0.06, dust=0.0, streaks=0.0, edge=0.0025, grime=0.7)
style("tinplate", kind="bare", a="#7C7F7C", b="#626561", under="#A2A59F", wear=0.6, rough=0.42, metal=0.5, rust=0.45, dust=0.0, streaks=0.0, edge=0.0015)


# -- surfaces --------------------------------------------------------------------------------------------------------
def lay_varnish():
    ct.lay_varnish()
    l = Lay("varnish")
    x, y, z = l.xyz(l.pos)
    # the piece of new wood in the rim: cut slantwise, never really the colour of the rest
    s, d = l.m_("SUBTRACT", y, l.m_("MULTIPLY", l.m_("SUBTRACT", x, 0.462), 1.2)), l.less(0.4595, x)
    new = l.times(d, l.less(0.055, s), l.less(s, 0.245), l.less(0.560, z))
    l.paint(new, "#A67C4C", 0.72)
    for e in (0.055, 0.245):
        l.paint(l.times(d, l.less(l.abs_(s, e), 0.0011), l.less(0.560, z)), "#1B120A", 0.9)
    # the corner that lost its brass: paler, with a dirty line where it ended
    c = l.times(l.less(x, -0.40), l.less(0.40, y), l.less(0.5605, z), l.less(z, 0.60))
    r = l.m_("MAXIMUM", l.m_("ADD", x, 0.48), l.m_("SUBTRACT", 0.48, y))
    in_, line = l.times(c, l.less(r, 0.0565)), l.times(c, l.less(l.abs_(r, 0.0565), 0.0012))
    l.paint(in_, "#8D6238", 0.45)
    l.paint(line, "#1D130B", 0.75)
    # two cut lines down the outside of every leg
    lx, ly = l.abs_(l.abs_(x), LEG), l.abs_(l.abs_(y), LEG)
    near = l.m_("MINIMUM", lx, ly)
    f = l.times(l.less(l.abs_(near, 0.0062), 0.0013), l.less(0.09, z), l.less(z, 0.352), l.less(l.m_("MAXIMUM", lx, ly), 0.03))
    l.paint(f, "#1E130A", 0.8)
    l.relief(f, -1.6)


def lay_baize():
    """Dark red baize: brushed nap, rubbed thin in the middle and where the racks stand, a sewn tape round the edge, tea, a burn, a patch and a mended tear."""
    l = Lay("baize")
    x, y, z = l.xyz(l.pos)
    ax, ay = l.abs_(x), l.abs_(y)
    far, side = l.m_("MAXIMUM", ax, ay), l.m_("MINIMUM", ax, ay)
    nap = l.noise(480.0, 3.0, 0.65)
    l.paint(l.ramp(nap, 0.50, 0.72), "#7E2E2C", 0.40)
    l.paint(l.ramp(nap, 0.48, 0.28), "#26070A", 0.50)
    brushed = l.noise(4.2, 6.0, 0.62, v=l.mul(l.turn(l.pos, -0.4), (1.0, 5.0, 1.0)), dist=1.2)
    l.paint(l.ramp(brushed, 0.50, 0.72), "#70231F", 0.38)
    l.paint(l.ramp(brushed, 0.48, 0.28), "#320A0E", 0.42)
    # tiles are stirred in the middle; racks are pushed about in front of the players
    mid = l.ramp(l.dist(x, y), 0.235, 0.03)
    rack = l.times(l.ramp(side, 0.262, 0.215), l.ramp(l.abs_(far, 0.412), 0.054, 0.040))
    use = l.m_("MAXIMUM", l.m_("MULTIPLY", mid, 0.95), l.m_("MULTIPLY", rack, 0.62))
    patch = l.noise(8.0, 6.0, 0.62)
    l.paint(l.times(use, l.ramp(patch, 0.25, 0.62)), "#7E4138", 0.42)
    for at_, amt, wob in ((0.3685, 0.55, 0.004), (0.3610, 0.30, 0.010), (0.4590, 0.30, 0.004)):       # the lower edges of the racks, pushed back and forth
        w = l.m_("ADD", at_, l.m_("MULTIPLY", l.m_("SUBTRACT", l.noise(3.0, 2.0, 0.5), 0.5), wob))
        l.paint(l.times(l.ramp(l.abs_(far, w), 0.0030, 0.0008), l.ramp(side, 0.240, 0.225), l.ramp(l.noise(19.0, 5.0, 0.65), 0.40, 0.58)), "#8F574A", amt)
    bare = l.ramp(l.m_("ADD", l.m_("MULTIPLY", use, 0.15), l.noise(19.0, 8.0, 0.72)), 0.695, 0.750)
    k = 2 * PI / 0.0030
    weave = l.m_("ADD", 0.5, l.m_("MULTIPLY", l.m_("MULTIPLY", l.m_("SINE", l.m_("MULTIPLY", l.m_("ADD", x, y), k * 0.7071)), l.m_("SINE", l.m_("MULTIPLY", l.m_("SUBTRACT", x, y), k * 0.7071))), 0.5))
    l.paint(bare, "#8F6A56", 0.60)
    l.paint(l.times(bare, weave), "#4E2A24", 0.62)
    l.relief(bare, -0.5)
    l.relief(nap, 0.5)
    l.paint(l.ramp(l.noise(140.0, 2.0, 0.5), 0.755, 0.78), "#A07468", 0.42)                          # lint
    # long scratches in the nap from the tiles
    for scale, reach in ((7.0, 0.075), (11.0, 0.045)):
        l.paint(l.times(l.scratches(scale, reach, 0.0011), l.ramp(far, 0.36, 0.30)), "#8C4B41", 0.34)
    # tea
    n = l.noise(3.7, 4.0, 0.55, dist=0.5)
    l.paint(l.ramp(n, 0.630, 0.658), "#21090A", 0.45)
    l.paint(l.times(l.ramp(n, 0.616, 0.636), l.ramp(n, 0.674, 0.644)), "#160607", 0.50)
    for cx, cy, r, s in ((0.300, 0.235, 0.0285, 0.75), (0.284, 0.272, 0.0285, 0.50), (-0.262, 0.302, 0.0285, 0.70), (0.255, -0.300, 0.0285, 0.60), (-0.300, -0.215, 0.0285, 0.70), (0.052, 0.290, 0.0285, 0.35)):
        d = l.dist(l.m_("SUBTRACT", x, cx), l.m_("SUBTRACT", y, cy))
        l.paint(l.times(l.ramp(l.abs_(d, r), 0.0028, 0.0009), l.ramp(l.noise(24.0, 3.0, 0.5), 0.40, 0.60)), "#130506", s)
        l.paint(l.ramp(d, r, r * 0.7), "#1C0708", 0.20 * s)
    for cx, cy, r in ((0.158, -0.262, 0.0036), (-0.335, 0.058, 0.0031)):                               # an ember fell on it
        d = l.m_("ADD", l.dist(l.m_("SUBTRACT", x, cx), l.m_("SUBTRACT", y, cy)), l.m_("MULTIPLY", l.m_("SUBTRACT", l.noise(170.0, 2.0, 0.5), 0.5), 0.004))
        l.paint(l.ramp(d, r * 2.6, r), "#1C0C09", 0.85)
        l.paint(l.less(d, r), "#3E2C1E", 0.95)
        l.relief(l.less(d, r), -1.0)
    # a patch of other red cloth, sewn on by hand
    c, s = math.cos(-0.16), math.sin(-0.16)
    dx, dy = l.m_("SUBTRACT", x, -0.205), l.m_("SUBTRACT", y, 0.128)
    u, v = l.m_("ADD", l.m_("MULTIPLY", dx, c), l.m_("MULTIPLY", dy, s)), l.m_("SUBTRACT", l.m_("MULTIPLY", dy, c), l.m_("MULTIPLY", dx, s))
    wav = l.m_("MULTIPLY", l.m_("SUBTRACT", l.noise(26.0, 3.0, 0.5), 0.5), 0.005)
    q = l.m_("ADD", l.m_("MAXIMUM", l.m_("SUBTRACT", l.abs_(u), 0.043), l.m_("SUBTRACT", l.abs_(v), 0.034)), wav)          # < 0 on the patch
    on = l.less(q, 0.0)
    l.paint(l.times(l.ramp(q, 0.0055, 0.0), l.less(0.0, q)), "#1D0508", 0.55)
    l.paint(on, "#7D3A28", 0.62)
    l.paint(l.times(on, l.ramp(nap, 0.50, 0.70)), "#9A5A40", 0.34)
    l.relief(on, 1.3)
    along = l.pick(l.less(l.m_("SUBTRACT", l.abs_(v), 0.034), l.m_("SUBTRACT", l.abs_(u), 0.043)), v, u)
    t = l.m_("FRACT", l.m_("DIVIDE", l.m_("ADD", along, 1.0), 0.0078))
    st = l.times(l.less(l.abs_(t, 0.5), 0.13), l.less(l.abs_(q, 0.0004), 0.0036))
    l.paint(st, "#B9A985", 0.92)
    l.relief(st, 1.2)
    # a tear, sewn up
    c, s = math.cos(1.05), math.sin(1.05)
    dx, dy = l.m_("SUBTRACT", x, 0.225), l.m_("SUBTRACT", y, -0.060)
    u = l.m_("ADD", l.m_("MULTIPLY", dx, c), l.m_("MULTIPLY", dy, s))
    v = l.m_("ADD", l.m_("SUBTRACT", l.m_("MULTIPLY", dy, c), l.m_("MULTIPLY", dx, s)), l.m_("MULTIPLY", l.m_("SINE", l.m_("MULTIPLY", u, 52.0)), 0.0018))
    inside = l.less(l.abs_(u), 0.042)
    l.paint(l.times(inside, l.ramp(l.abs_(v), 0.0085, 0.002)), "#23080A", 0.45)
    l.paint(l.times(inside, l.less(l.abs_(v), 0.0011)), "#0E0304", 0.9)
    lean = l.m_("MULTIPLY", l.m_("SUBTRACT", l.noise(45.0, 0.0, 0.0), 0.35), 1.5)
    q = l.m_("DIVIDE", l.add_(u, l.m_("MULTIPLY", v, lean), 1.0), 0.0072)
    rnd = l.node("ShaderNodeTexWhiteNoise", {"W": l.m_("FLOOR", q)}, noise_dimensions="1D").outputs["Value"]
    th = l.times(inside, l.less(l.abs_(l.m_("FRACT", q), 0.5), 0.12), l.less(l.abs_(l.m_("ADD", v, l.m_("MULTIPLY", l.m_("SUBTRACT", rnd, 0.5), 0.0022))), l.m_("ADD", 0.0034, l.m_("MULTIPLY", rnd, 0.0024))))
    l.paint(th, "#B3A078", 0.9)
    l.relief(th, 1.2)
    # the tape round the edge, two rows of stitches, a few are gone
    tape = l.less(0.4470, l.m_("ADD", far, l.m_("MULTIPLY", l.m_("SUBTRACT", l.noise(14.0, 2.0, 0.5), 0.5), 0.0012)))
    l.paint(l.times(l.less(0.4440, far), l.less(far, 0.4470)), "#1B0507", 0.5)
    l.paint(tape, l.mix(l.ramp(l.noise(30.0, 6.0, 0.7), 0.40, 0.68), "#2A0D0D", "#4C201B"), 0.88)
    l.paint(l.times(tape, l.ramp(nap, 0.52, 0.72)), "#6A3A30", 0.32)
    l.relief(tape, 1.0)
    l.paint(l.times(tape, l.ramp(l.noise(17.0, 7.0, 0.7), 0.60, 0.68)), "#8A6550", 0.55)              # rubbed
    gone = l.ramp(l.noise(6.0, 3.0, 0.6), 0.660, 0.645)
    run = l.pick(l.m_("GREATER_THAN", ax, ay), y, x)
    for at_, off in ((0.4492, 0.0), (0.4598, 0.4)):
        t = l.m_("FRACT", l.m_("ADD", l.m_("DIVIDE", l.m_("ADD", run, 2.0), 0.0105), off))
        st = l.times(l.less(l.abs_(far, at_), 0.00095), l.less(l.abs_(t, 0.5), 0.34), gone)
        l.paint(l.less(l.abs_(far, at_), 0.0021), "#170506", 0.35)
        l.paint(st, "#BFAE86", 0.90)
        l.relief(st, 1.2)
    l.paint(l.times(l.less(l.abs_(ax, ay), 0.0006), tape), "#120304", 0.8)                               # the mitre


def pick(self, f, a, b):
    """f = 1: a, 0: b"""
    x = self.node("ShaderNodeMix", {0: f}, data_type="FLOAT")
    self.nt.links.new(b, x.inputs[2])
    self.nt.links.new(a, x.inputs[3])
    return x.outputs[0]


Lay.pick = pick


def lay_rack():
    """Lacquered beech, held by many hands: bare and polished along the lips and at the ends, dark in the grooves."""
    l = Lay("rack_wood")
    p = l.node("ShaderNodeVectorMath", {0: l.pos, 1: tuple(RACK)}, operation="SUBTRACT").outputs[0]
    x, y, z = l.xyz(p)
    ay = l.abs_(y)
    e = l.edges(0.0028)
    n = l.m_("ADD", l.m_("MULTIPLY", l.noise(44.0, 9.0, 0.72), 0.62), l.m_("MULTIPLY", l.noise(10.0, 4.0, 0.55), 0.38))
    lip0 = l.times(l.ramp(l.dist(l.m_("ADD", x, 0.0455), l.m_("SUBTRACT", z, 0.0205)), 0.0075, 0.002), 1.0)
    lip1 = l.ramp(l.dist(l.m_("SUBTRACT", x, 0.0005), l.m_("SUBTRACT", z, 0.0505)), 0.0060, 0.0015)
    top = l.ramp(l.dist(l.m_("SUBTRACT", x, 0.0335), l.m_("SUBTRACT", z, 0.0655)), 0.0080, 0.002)
    hand = l.ramp(ay, 0.135, 0.215)
    rub = l.m_("MAXIMUM", l.m_("MAXIMUM", lip0, l.m_("MULTIPLY", lip1, 0.8)), top)
    base = l.ramp(z, 0.009, 0.001)
    n = l.add_(n, l.m_("MULTIPLY", e, 0.115), l.m_("MULTIPLY", rub, 0.075), l.times(hand, l.ramp(x, 0.030, 0.042), 0.055), l.times(hand, rub, 0.030), l.m_("MULTIPLY", base, 0.045))
    chip, halo = l.ramp(n, 0.604, 0.617), l.ramp(n, 0.556, 0.606)
    grain = l.ramp(l.noise(2.2, 9.0, 0.66, v=l.mul(l.pc, (1.6, 26.0, 26.0)), dist=0.9), 0.34, 0.68)
    l.paint(l.ramp(grain, 0.3, 0.75), "#A87340", 0.30)
    l.level("Roughness", l.ramp(l.noise(9.0, 6.0, 0.65), 0.45, 0.7), 0.52)
    l.paint(halo, "#A9743F", 0.50)
    for scale, reach in ((26.0, 0.016), (40.0, 0.009)):
        s = l.scratches(scale, reach, 0.0005)
        l.paint(s, "#BE9463", 0.40)
        l.relief(s, -0.2)
    # where the tiles stand: their edges have left faint lines on the wood, dirt has gathered under them
    pitch = l.abs_(l.m_("FRACT", l.m_("DIVIDE", l.m_("ADD", y, 0.225 + 0.03), 0.030)), 0.5)
    stand = l.times(l.less(ay, 0.2262), l.less(x, 0.034), l.less(0.0120, z))
    marks = l.times(stand, l.ramp(pitch, 0.470, 0.496), l.ramp(l.noise(12.0, 4.0, 0.6), 0.36, 0.60))
    l.paint(marks, "#3A2110", 0.42)
    paler = l.times(stand, l.ramp(pitch, 0.46, 0.36), l.ramp(l.noise(7.0, 3.0, 0.5, v=l.mul(l.pos, (0.2, 1.0, 0.2))), 0.44, 0.60))
    l.paint(paler, "#B98650", 0.20)
    l.paint(chip, l.mix(grain, "#8A6238", "#C39A67"), 0.95)
    l.level("Roughness", chip, 0.70)
    l.relief(chip, -0.45)
    l.paint(l.times(chip, l.ramp(l.noise(23.0, 7.0, 0.7), 0.46, 0.68)), "#4E3319", 0.50)
    # grease of the hands
    l.paint(l.times(hand, l.ramp(l.noise(16.0, 5.0, 0.6), 0.36, 0.62)), "#3C2210", 0.30)
    # back: two inlaid lines of pale wood, a crack that a tin plate holds
    back = l.less(0.0385, x)
    for h in (0.0165, 0.0445):
        ln = l.times(back, l.less(l.abs_(z, h), 0.0009), l.less(ay, 0.2262))
        l.paint(l.times(back, l.less(l.abs_(z, h), 0.0016), l.less(ay, 0.2262)), "#22130A", 0.55)
        l.paint(l.times(ln, l.ramp(l.noise(20.0, 4.0, 0.6), 0.70, 0.66)), "#CFAE78", 0.88)
    path = l.add_(0.0300, l.m_("MULTIPLY", l.m_("SUBTRACT", l.noise(14.0, 4.0, 0.6, v=l.mul(l.pos, (0.0, 1.0, 0.0))), 0.5), 0.030))
    crack = l.times(back, l.less(l.abs_(z, path), l.m_("MULTIPLY", l.ramp(l.abs_(y, 0.090), 0.085, 0.010), 0.0011)))
    l.paint(crack, "#140B05", 0.95)
    l.relief(crack, -1.5)
    l.soften(0.0012)


def lay_brass():
    l = Lay("brass")
    l.paint(l.ramp(l.noise(26.0, 7.0, 0.7), 0.52, 0.68), "#4F3D1E", 0.60)                             # tarnish
    l.paint(l.ramp(l.noise(60.0, 5.0, 0.7), 0.66, 0.72), "#5E6A4E", 0.45)
    for scale in (24.0, 38.0):
        l.paint(l.scratches(scale, 0.02, 0.0005), "#D6BB7C", 0.5)
    l.soften(0.0008)


def lay_tin():
    l = Lay("tinplate")
    for scale in (30.0, 47.0):
        l.paint(l.scratches(scale, 0.02, 0.0005), "#B9BBB4", 0.5)
    l.soften(0.0006)


LAYERS.update({"varnish": lay_varnish, "baize": lay_baize, "rack_wood": lay_rack, "brass": lay_brass, "tinplate": lay_tin})


# -- the table ---------------------------------------------------------------------------------------------------------
class Set(ct.Set):
    def __init__(self):
        ct.Set.__init__(self)
        self.name = "SM_Okey_Table"

    def sweep(self, loops, mat, caps=True, loc=(0, 0, 0), rot=(0, 0, 0), flat=(), smooth=True, pc=None, out=None):
        """loops of the same length, each closed; flat: strips of the profile that stay flat"""
        t = bmesh.new()
        R = [[t.verts.new(p) for p in L] for L in loops]
        n = len(R[0])
        for A, B in zip(R, R[1:]):
            for i in range(n):
                t.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i])).smooth = smooth and i not in flat
        if caps:
            t.faces.new(R[0]), t.faces.new(R[-1])
        self.add(t, mat, loc, rot, pc=pc, out=out)


def corner_path(steps, reach, extra=()):
    """stations round one corner of the table (the one at -x -y): (centre x, centre y, direction); reach: how far it runs along the sides"""
    c = HALF - RIM_R
    st = [(-c, -c + reach, Vector((-1, 0)))] + [(-c, -c + e, Vector((-1, 0))) for e in extra]
    st += [(-c, -c, Vector((-math.cos(q), -math.sin(q)))) for q in [PI / 2 * i / steps for i in range(steps + 1)]]
    return st + [(-c + e, -c, Vector((0, -1))) for e in reversed(extra)] + [(-c + reach, -c, Vector((0, -1)))]


def rim(a):
    """Four mitred strips with a small bead below, each with half of the two round corners."""
    prof = [(0.034, 0.5465), (0.0050, 0.5465), (0.0008, 0.5490), (0.0, 0.5535), (0.0012, 0.5570), (0.0040, 0.5580), (0.0040, 0.5600), (0.0, 0.5615), (0.0, RIM - 0.0058),
            (0.0011, RIM - 0.0024), (0.0030, RIM - 0.0006), (0.0055, RIM), (0.0140, RIM), (0.0164, RIM - 0.0006), (RIM_W, RIM - 0.0020), (RIM_W, 0.5790)]
    top, nick, c = 11, (8, 9, 10), HALF - RIM_R
    for k in range(4):
        st = [(-1, PI / 4 * (1 - i / 4.0), 0.0) for i in range(5)] + [(0, 0.0, -c + 2 * c * (i + a.rng.uniform(-0.2, 0.2)) / 10.0) for i in range(1, 10)] + [(1, PI / 4 * i / 4.0, 0.0) for i in range(5)]
        loops = []
        for j, (side, th, x) in enumerate(st):
            hit = side == 0 and a.rng.random() < 0.40
            L = []
            for i, (d, z) in enumerate(prof):
                dd = 0.0
                if i in nick and hit:                                                            # knocks along the outer edge
                    dd = a.rng.uniform(0.0010, 0.0030) if i == 9 else a.rng.uniform(0.0002, 0.0012)
                    z -= dd * 0.6
                rr = RIM_R - d - dd
                p = Vector((side * (c + rr * math.sin(th)) if side else x, -(c + rr * math.cos(th)), z))
                if j in (0, len(st) - 1):
                    p.x -= side * 0.00025                                                         # the mitre shows as a fine line
                L.append(p)
            loops.append(L)
        a.sweep(loops, "varnish", rot=Matrix.Rotation(k * PI / 2, 4, "Z"), flat=(top,), pc=lambda v: tuple(v.co))
    # brass round three corners, the fourth is lost
    g = 0.0006
    cap = [(-g, 0.5622), (-g, RIM - 0.0056), (0.0006, RIM - 0.0021), (0.0027, RIM - 0.0001), (0.0055, RIM + g), (0.0150, RIM + g), (0.0156, RIM - 0.0002), (0.0055, RIM - 0.0008), (0.0014, 0.5700), (0.0010, 0.5622)]
    for k in (0, 1, 2):
        dent = a.rng.uniform(0.0, 1.0)
        loops = []
        for i, (cx, cy, d) in enumerate(corner_path(5, 0.026, (0.013,))):
            w = 0.0010 * noise.noise(Vector((i * 0.9, k * 7.0 + dent, 3)))
            L = []
            for j, (off, z) in enumerate(cap):
                r = RIM_R - off + (w if j in (0, 1) and 0 < i < 9 and k == 1 else 0.0)
                L.append(Vector((cx + d.x * r, cy + d.y * r, z)))
            loops.append(L)
        Q = Matrix.Rotation(k * PI / 2, 4, "Z")
        a.density = 1.6
        a.sweep(loops, "brass", rot=Q, flat=(4,))
        c = HALF - RIM_R
        for q, (x, y) in enumerate(((-HALF + 0.0095, -c + 0.018), (-c + 0.018, -HALF + 0.0095))):
            if k == 1 and q == 0:                                                                 # a screw is missing
                t = bmesh.new()
                t.faces.new([t.verts.new((0.0019 * math.cos(i * PI / 3), 0.0019 * math.sin(i * PI / 3), RIM + g + 0.0001)) for i in range(6)])
                a.add(t, "hole", (0, 0, 0), Matrix.Translation(Q @ Vector((x, y, 0))), out=lambda c: Vector((0, 0, 1)))
            else:
                p = Q @ Vector((x, y, RIM + g - 0.0005))
                a.screw(p.x, p.y, p.z, r=0.0034, h=0.0004, mat="nail" if k == 2 else "brass")
        a.density = 1.0
    for x, y in ((-HALF + 0.0095, HALF - RIM_R - 0.018), (-HALF + RIM_R + 0.018, HALF - 0.0095)):       # the holes it left
        t = bmesh.new()
        t.faces.new([t.verts.new((x + 0.0017 * math.cos(i * PI / 3), y + 0.0017 * math.sin(i * PI / 3), RIM + 0.0002)) for i in range(6)])
        a.add(t, "hole", out=lambda c: Vector((0, 0, 1)))
    for k in range(4):                                                                                 # screws of the rim
        Q = Matrix.Rotation(k * PI / 2, 4, "Z")
        for s in (-0.30, 0.02, 0.31):
            p = Q @ Vector((s + a.rng.uniform(-0.02, 0.02), -HALF + 0.0098, RIM - 0.0004))
            a.screw(p.x, p.y, p.z, r=0.0033, h=0.0005)
    for y in (0.082, 0.205):
        a.screw(HALF - 0.0098, y, RIM - 0.0004, r=0.0033, h=0.0006, mat="brass")


def leg_loop(h, c, z):
    return [Vector((x, y, z)) for x, y in ((h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c), (-h + c, -h), (h - c, -h), (h, -h + c))]


def legs(a):
    """Square legs that get thinner to the floor, three with an iron shoe; the fourth lost it and stands on a wedge."""
    for i, (x, y) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        sec = [(0.0150, 0.0040, 0.0), (0.0168, 0.0042, 0.0035), (0.0170, 0.0042, 0.034), (0.0205, 0.0046, 0.190), (0.0238, 0.0050, 0.358), (0.0262, 0.0040, 0.372), (0.0262, 0.0040, 0.382), (0.0228, 0.0040, 0.387),
               (0.0228, 0.0040, 0.396), (LH, 0.0034, 0.403), (LH, 0.0034, 0.5480)]
        if i == 2:
            sec = [(h, c, max(z, 0.0085 + 0.0001 * j)) for j, (h, c, z) in enumerate(sec)]
        a.sweep([leg_loop(*s) for s in sec], "varnish", loc=(x * LEG, y * LEG, 0), smooth=False, pc=lambda v: (v.co.z, v.co.x, v.co.y))
        if i != 2:
            a.sweep([leg_loop(*s) for s in ((0.0158, 0.0042, 0.0), (0.0178, 0.0044, 0.0025), (0.0182, 0.0044, 0.028), (0.0174, 0.0042, 0.0295))], "angle", loc=(x * LEG, y * LEG, 0), smooth=False)
            for d in ((-x, 0), (0, y)):
                a.screw(x * LEG + d[0] * 0.0181, y * LEG + d[1] * 0.0181, 0.017, r=0.0028, h=0.0008, n=(d[0], d[1], 0))
        t = bmesh.new()                                                                          # glue block behind the corner
        q = [Vector((-x * 0.027, -y * 0.027)), Vector((-x * 0.085, -y * 0.022)), Vector((-x * 0.022, -y * 0.085))]
        A = [[t.verts.new((v.x, v.y, z)) for v in q] for z in (0.488, 0.545)]
        for j in range(3):
            t.faces.new((A[0][j], A[0][(j + 1) % 3], A[1][(j + 1) % 3], A[1][j]))
        t.faces.new(A[0]), t.faces.new(A[1])
        a.density = 0.5
        a.add(t, "under_wood", (x * LEG, y * LEG, 0))
        a.density = 1.0
    t = bmesh.new()
    P = [[t.verts.new((x, y, z)) for x, z in ((-0.030, 0.0), (0.034, 0.0), (0.034, 0.0035), (-0.030, 0.0125))] for y in (-0.018, 0.018)]
    for j in range(4):
        t.faces.new((P[0][j], P[0][(j + 1) % 4], P[1][(j + 1) % 4], P[1][j]))
    t.faces.new(P[0]), t.faces.new(P[1])
    a.add(t, "bare_wood", (-LEG - 0.006, -LEG - 0.004, 0), (0, 0, 0.7))
    # one split leg is bound with wire
    a.helix(Matrix.Translation((LEG, -LEG, 0.2400)) @ Matrix.Rotation(-PI / 2, 4, "Y"), 0.0208, 0.0208, 0.0013, 6.0, 0.0036, "wire", start=0.4)


def aprons(a):
    """Four boards with a small drawer each (score sheets and pencils), the lower edge cut in two shallow curves beside it."""
    L, n, Y = 2 * LEG - 2 * LH, 18, LEG + 0.0085
    for k in range(4):
        Q = Matrix.Rotation(k * PI / 2, 4, "Z")
        loops = []
        for j in range(n + 1):
            u = -1 + 2 * j / n
            f = max(0.0, 1.0 - ((abs(u) - 0.62) / 0.26) ** 2)
            lo = 0.4708 + 0.0190 * f * f * (3 - 2 * f)
            loops.append([Vector((u * L / 2, y, z)) for y, z in ((-0.010, lo), (-0.010, 0.548), (0.010, 0.548), (0.010, lo))])
        t = bmesh.new()
        C = [[t.verts.new(p) for p in l] for l in loops]
        for A, B in zip(C, C[1:]):
            for j in range(4):
                t.faces.new((A[j], A[(j + 1) % 4], B[(j + 1) % 4], B[j]))
        t.faces.new(C[0]), t.faces.new(C[-1])
        a.add(t, "varnish", Q @ Vector((0, -Y, 0)), Q, pc=lambda v: tuple(v.co), back=(Q.to_3x3() @ Vector((0, 1, 0)), Vector((0, 0, 1))))
        # -- the drawer: a dark gap, a front with a cut edge, a knob
        out, turn = (0.0052, 0.012, 0.0040, 0.0046)[k], (0.0, 0.010, 0.0, -0.006)[k]
        F = Q @ Matrix.Translation((0.0, -Y - 0.010, 0.5110))
        t = bmesh.new()
        t.faces.new([t.verts.new((x * 0.1125, -0.0004, z * 0.0282)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        a.add(t, "hole", F.to_translation(), Q, out=lambda c, Q=Q: Q.to_3x3() @ Vector((0, -1, 0)))
        M = F @ Matrix.Rotation(turn, 4, "Y")
        sq = lambda hx, hz, y: [Vector((x * hx, y, z * hz)) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        t = bmesh.new()
        S = [[t.verts.new(p) for p in sq(hx, hz, y)] for hx, hz, y in ((0.1100, 0.0258, 0.002), (0.1100, 0.0258, -out), (0.1080, 0.0238, -out - 0.0016), (0.0955, 0.0150, -out - 0.0016), (0.0935, 0.0130, -out + 0.0006))]
        for A, B in zip(S, S[1:]):
            for j in range(4):
                t.faces.new((A[j], A[(j + 1) % 4], B[(j + 1) % 4], B[j]))
        t.faces.new(S[-1])
        a.add(t, "varnish", M.to_translation(), M.to_3x3().to_4x4(), out=lambda c, M=M: (M.to_3x3() @ (lambda p: Vector((p.x * 0.05 / 0.11, -0.03, p.z * 0.05 / 0.026)))(M.inverted() @ c)))
        K = M @ Matrix.Translation((0, -out + 0.0006, 0)) @ Matrix.Rotation(PI / 2, 4, "X")
        if k != 3:
            a.lathe([(0.0068, 0.0), (0.0050, 0.0035), (0.0048, 0.0080), (0.0090, 0.0125), (0.0098, 0.0160), (0.0076, 0.0195), (0.0, 0.0208)], K.to_translation(), "brass" if k != 1 else "varnish", rot=K.to_3x3().to_4x4(), segs=10)
        else:                                                                                         # the knob is gone: a loop of cord through the hole
            c = K.to_translation()
            f = K.to_3x3() @ Vector((0, 0, 1))
            s = K.to_3x3() @ Vector((1, 0, 0))
            a.cyl(0.0042, 0.0008, c, "hole", rot=K.to_3x3().to_4x4(), segs=8)
            a.tube([c, c + f * 0.007 + s * 0.004, c + f * 0.010 + s * 0.007 + Vector((0, 0, -0.012)), c + f * 0.009 + s * 0.001 + Vector((0, 0, -0.022)), c + f * 0.010 - s * 0.006 + Vector((0, 0, -0.012)), c + f * 0.007 - s * 0.003, c], 0.0014, "lash", segs=5, smooth_path=2)
        for s in (-1, 1):                                                                            # pegs of the joint, on the leg blocks
            a.cyl(0.0040, 0.0020, Q @ Vector((s * (LEG + 0.004), -LEG - LH - 0.0002, 0.514 + 0.008 * s)), "bare_wood", rot=Q @ Matrix.Rotation(PI / 2, 4, "X"), segs=8)


def stretchers(a):
    """Crossed bars with a small shelf of two boards on the crossing."""
    Z, h, w = 0.128, 0.032, 0.022
    D = LEG * math.sqrt(2) - 0.0175
    a.box((2 * D, w, h), (0, 0, Z), "varnish", rot=(0, 0, PI / 4), bevel=0.003, cuts=5, warp=0.0012)
    for s in (-1, 1):
        l0 = D - w / 2 - 0.0004
        Q = Matrix.Rotation(-PI / 4 + (PI if s < 0 else 0), 4, "Z")
        a.box((l0, w, h), Q @ Vector((w / 2 + 0.0004 + l0 / 2, 0, Z)), "varnish", rot=Q, bevel=0.003, cuts=3, warp=0.0010)
        if s > 0:                                                                                     # a batten over a crack
            B = Q @ Matrix.Translation((0.345, w / 2 + 0.0056, Z + 0.001)) @ Matrix.Rotation(0.03, 4, "Y")
            a.box((0.170, 0.0100, 0.026), B.to_translation(), "bare_wood", rot=B.to_3x3().to_4x4(), bevel=0.0018)
            for dx, dz in ((-0.066, 0.004), (-0.022, -0.005), (0.026, 0.005), (0.068, -0.003)):
                p = B @ Vector((dx, 0.0050, dz))
                a.screw(p.x, p.y, p.z, r=0.0036, n=B.to_3x3() @ Vector((0, 1, 0)))
    top = Z + h / 2
    for s, tilt in ((-1, 0.0), (1, 0.012)):
        a.box((0.236, 0.108, 0.0125), (0.003 * s, s * 0.0565, top + 0.0062), "varnish" if s < 0 else "bare_wood", rot=(0, 0, tilt), bevel=0.0022, cuts=2, warp=0.0009)
        for x in (-0.050, 0.052):
            a.screw(x + 0.003 * s, s * 0.050, top + 0.0128, r=0.0040, mat="nail")


def table(a):
    a.start(1, (0, 0, 0))
    t = bmesh.new()
    s = HALF - RIM_W + 0.001
    t.faces.new([t.verts.new((x * s, y * s, CLOTH)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    a.density = 1.50
    a.add(t, "baize", out=lambda c: Vector((0, 0, 1)))
    a.density = 1.30
    rim(a)
    a.density = 0.40
    for i in range(6):                                                                           # the boards under the cloth, seen from below only
        t, y, b = bmesh.new(), (i - 2.5) * 0.1430, 0.0708
        V_ = [[t.verts.new((x, y + yy, z)) for yy, z in ((-b, 0.5700), (-b, 0.5515), (b, 0.5515), (b, 0.5700))] for x in (-0.43, 0.43)]
        for j in range(3):
            t.faces.new((V_[0][j], V_[0][j + 1], V_[1][j + 1], V_[1][j]))
        a.add(t, "under_wood", out=lambda c, y=y: Vector((0, c.y - y, -0.05)), pc=lambda v: tuple(v.co))
    a.density = 0.95
    legs(a)
    aprons(a)
    a.density = 0.85
    stretchers(a)
    a.density = 1.0


# -- the rack ------------------------------------------------------------------------------------------------------------
G_ = 0.0002                                                                                       # the wood stays this far behind the tiles
AT = lambda k, u, n: FOOT[k] + U * (u / 100) + N * (n / 100)


def rack_profile():
    """x, z of the body from the front foot over both steps to the back foot; the second value says which edges get knocks"""
    c = lambda x, z: Vector((x / 100, 0, z / 100))
    P = [(c(-4.86, 0.0), 0), (c(-5.0, 0.14), 1), (c(-5.0, 1.42), 0), (c(-4.93, 1.80), 1), (AT(0, 0.10, 1.53), 1), (AT(0, 0.27, 1.42), 1), (AT(0, 0.33, 1.29), 1), (AT(0, 0.26, 1.17), 0), (AT(0, -0.02, 1.14), 0),
         (AT(0, -0.02, -0.02), 0), (AT(0, 5.02, -0.02), 0), (AT(1, 0.13, 1.46), 1), (AT(1, 0.28, 1.36), 1), (AT(1, 0.33, 1.26), 1), (AT(1, 0.26, 1.17), 0), (AT(1, -0.02, 1.14), 0),
         (AT(1, -0.02, -0.02), 0), (AT(1, 3.20, -0.02), 0), (AT(1, 3.40, -0.09), 1), (AT(1, 3.50, -0.26), 1), (AT(1, 3.44, -0.46), 1), (AT(1, 3.24, -0.60), 1),
         (c(3.72, 5.62), 0), (c(3.88, 5.20), 0), (c(3.98, 5.02), 0), (c(4.06, 4.88), 0), (c(4.02, 4.76), 0), (c(4.02, 1.36), 0), (c(4.10, 1.22), 0), (c(4.20, 1.10), 1), (c(4.20, 0.14), 1), (c(4.08, 0.0), 0)]
    return P


def cheek_outline():
    c = lambda x, z: Vector((x / 100, 0, z / 100))
    return [c(-5.0, 0.0), c(-5.0, 1.60), c(-4.90, 2.12), c(-4.62, 2.46), c(-4.22, 2.52), c(-3.82, 2.34), AT(0, 1.10, 0.62), AT(0, 2.0, 0.58), AT(0, 4.55, 0.58), c(-1.00, 5.10), c(-0.62, 5.42), c(-0.16, 5.54), c(0.32, 5.42), c(0.76, 5.24),
            AT(1, 1.05, 0.60), AT(1, 2.0, 0.58), AT(1, 3.10, 0.56), c(2.66, 7.12), c(3.02, 7.34), c(3.42, 7.28), c(3.72, 6.94), c(3.88, 6.30), c(4.06, 5.00), c(4.20, 2.0), c(4.20, 0.0)]


def rack(a):
    a.start(2, RACK)
    prof, n = rack_profile(), 15
    L = RL - CHEEK + 0.0006
    loops = []
    for j in range(n + 1):
        y = -L + 2 * L * (j + (a.rng.uniform(-0.25, 0.25) if 0 < j < n else 0.0)) / n
        hit = {i: a.rng.uniform(0.0004, 0.0013) for i, (_, k) in enumerate(prof) if k and a.rng.random() < 0.34 and 0 < j < n}
        mid = Vector((0.0, 0.0, 0.02))
        loops.append([Vector((p.x, y, p.z)) + (((mid - p) * Vector((1, 0, 1))).normalized() * hit.get(i, 0.0)) for i, (p, _) in enumerate(prof)])
    m = len(prof)
    flat = tuple(i for i in range(m) if (prof[i][0] - prof[(i + 1) % m][0]).length > 0.0045)
    a.density = 1.95
    t = bmesh.new()
    R = [[t.verts.new(p) for p in l] for l in loops]
    for A, B in zip(R, R[1:]):
        for i in range(m):
            t.faces.new((A[i], A[(i + 1) % m], B[(i + 1) % m], B[i])).smooth = i not in flat
    a.add(t, "rack_wood", pc=lambda v: (v.co.y, v.co.x, v.co.z), back=(Vector((0, 0, -1)),), out=lambda c: rack_out(c))
    # -- the ends: a waved board each, its edge rounded
    O = cheek_outline()
    k = len(O)
    ins = []                                                                                          # the outline drawn in for the round edge
    for i in range(k):
        d0, d1 = (O[i] - O[i - 1]).normalized(), (O[(i + 1) % k] - O[i]).normalized()
        nn = (d0 + d1).normalized()
        ins.append(Vector((nn.z, 0, -nn.x)))
    for s in (-1, 1):
        rows = [(RL - CHEEK, 0.0009), (RL - CHEEK + 0.0010, 0.0), (RL - 0.0016, 0.0), (RL - 0.0005, 0.0006), (RL, 0.0019)]
        lp = []
        for y, d in rows:
            lp.append([Vector((p.x, s * y, p.z)) + (ins[i] * d if p.z > 1e-6 or abs(ins[i].z) < 0.2 else Vector((ins[i].x * d, 0, 0))) for i, p in enumerate(O)])
        t = bmesh.new()
        R = [[t.verts.new(p) for p in l] for l in lp]
        for A, B in zip(R, R[1:]):
            for i in range(k):
                t.faces.new((A[i], A[(i + 1) % k], B[(i + 1) % k], B[i])).smooth = True
        t.faces.new(R[0]), t.faces.new(R[-1])
        a.add(t, "rack_wood", pc=lambda v: (v.co.z * 0.77 + v.co.x * 0.64, v.co.x * 0.77 - v.co.z * 0.64, v.co.y))
        for q, (x, z) in enumerate(((-0.0365, 0.0105), (0.0290, 0.0155), (0.0270, 0.0550))):
            a.screw(x, s * (RL - 0.0002), z, r=0.0032, n=(0, s, 0), h=0.0005, mat="nail" if (s, q) == (1, 1) else "brass")
    # -- the tin plate over the crack at the back, held by five small nails
    a.density = 1.95
    t = bmesh.new()
    pts = [(-0.0215, -0.0088), (0.0190, -0.0096), (0.0212, -0.0074), (0.0205, 0.0090), (0.0060, 0.0098), (-0.0196, 0.0092), (-0.0218, 0.0066)]
    A = [[t.verts.new((x, p[0], p[1])) for p in pts] for x in (0.0400, 0.0408)]
    for i in range(len(pts)):
        t.faces.new((A[0][i], A[0][(i + 1) % len(pts)], A[1][(i + 1) % len(pts)], A[1][i]))
    t.faces.new(A[1])
    a.add(t, "tinplate", (0, 0.090, 0.0300), (0.06, 0, 0), out=lambda c: c - Vector((0.036, 0.090, 0.030)))
    for y, z in ((0.0725, 0.0238), (0.1065, 0.0226), (0.1070, 0.0370), (0.0732, 0.0362)):
        a.lathe([(0.0019, -0.0002), (0.0017, 0.0005), (0.0, 0.0009)], (0.0408, y, z), "nail", rot=(0, PI / 2, 0), segs=7)
    a.density = 1.0


def rack_out(c):
    """a direction that points out of the body at c (rack frame): away from a line inside it"""
    spine = [Vector((-0.045, 0, 0.007)), Vector((-0.030, 0, 0.004)), Vector((0.004, 0, 0.034)), Vector((0.016, 0, 0.040)), Vector((0.0335, 0, 0.058))]
    best = None
    for p, q in zip(spine, spine[1:]):
        d = q - p
        t = max(0.0, min(1.0, (Vector((c.x, 0, c.z)) - p).dot(d) / d.length_squared))
        w = Vector((c.x, 0, c.z)) - (p + d * t)
        if best is None or w.length < best.length:
            best = w
    return best


# -- bake and export -------------------------------------------------------------------------------------------------
BOXES = [((0, 0, 0.5645), (0.960, 0.960, 0.037)), ((0, 0, 0.5095), (0.854, 0.854, 0.079))] + [((x * LEG, y * LEG, 0.235), (0.054, 0.054, 0.470)) for x in (-1, 1) for y in (-1, 1)]
NAMES = (("SM_Okey_Table", 1, Vector()), ("SM_Okey_Rack", 2, RACK))


def parts():
    a = Set()
    table(a)
    rack(a)
    for g, n in ((1, "table"), (2, "rack")):
        print("[G109] %s: %d tris" % (n, sum(len(f.verts) - 2 for f in a.bm.faces if f[a.grp] == g)))
    for m in a.mats:
        kit._material(m)
        if m in LAYERS:
            LAYERS[m]()
    return a


def split(ob):
    """one object a mesh, both at their own origin"""
    got = {}
    for n, g, o in NAMES:
        me = ob.data.copy()
        b = bmesh.new()
        b.from_mesh(me)
        l = b.faces.layers.int["grp"]
        bmesh.ops.delete(b, geom=[f for f in b.faces if f[l] != g], context="FACES")
        b.faces.layers.int.remove(b.faces.layers.int["grp"])
        bmesh.ops.translate(b, vec=-o, verts=b.verts)
        b.to_mesh(me)
        b.free()
        got[n] = (me, bpy.data.objects.new("part", me))
        bpy.context.scene.collection.objects.link(got[n][1])
    bpy.data.objects.remove(ob)
    for n, (me, o) in got.items():
        me.name = o.name = n
        print("[G109] %s x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f" % ((n,) + tuple(f(v.co[i] for v in me.vertices) for i in range(3) for f in (min, max))))
    return {n: o for n, (me, o) in got.items()}


def fits(o):
    """no point of the rack inside a tile that stands on it; how far the wood is behind the backs and under the edges"""
    worst = [9.0, 9.0]
    for v in o.data.vertices:
        if abs(v.co.y) > RL - CHEEK - 1e-5:
            continue
        for k in (0, 1):
            d = Vector((v.co.x, 0, v.co.z)) - FOOT[k]
            u, n = d.dot(U) * 100, d.dot(N) * 100
            assert not (0.0 < u < 4.0 and 0.0 < n < 1.1), ("wood in a tile", k, round(u, 3), round(n, 3))
            if 0 <= u <= 4.0 and abs(n) < 0.2:
                worst[0] = min(worst[0], -n)
            if -0.1 <= n <= 1.2 and abs(u) < 0.1:
                worst[1] = min(worst[1], -u)
    print("[G109] rack: wood ends %.3f cm behind the backs, %.3f cm under the lower edges" % tuple(worst))


def build():
    a = parts()
    got = split(Asset.finish(a, tex=2048, samples=32, preview=False))
    fits(got["SM_Okey_Rack"])
    for n, o in got.items():
        export(o, n, BOXES if n == "SM_Okey_Table" else ())
    return got


# -- pictures --------------------------------------------------------------------------------------------------------
def seat_eye(tilt=60.0):
    """what the player at -x sees: 90 degrees wide, 1920 x 1080"""
    e = Vector((-0.75, 0.0, 1.18))
    q = math.radians(tilt)
    return e, e + Vector((math.cos(q), 0, -math.sin(q)))


VIEWS = {                                      # eye, target, lens (36 mm film), size
    "seat": (*seat_eye(), 18, (1920, 1080)),
    "seat2": (*seat_eye(40), 18, (1920, 1080)),
    "near": ((-0.78, 0.80, 1.18), (0.0, 0.0, 0.50), 30, (1500, 1000)),
    "stand": ((-0.55, -1.45, 1.65), (0.0, -0.05, 0.36), 26, (1500, 1000)),
    "cloth": ((-0.05, -0.62, 1.20), (-0.02, 0.02, 0.58), 30, (1500, 1000)),
    "corner": ((-0.74, -0.70, 0.84), (-0.42, -0.40, 0.565), 55, (1500, 1000)),
    "corner2": ((-0.70, 0.74, 0.86), (-0.42, 0.42, 0.565), 55, (1500, 1000)),
    "low": ((-1.15, -0.95, 0.44), (-0.05, -0.02, 0.27), 38, (1500, 1000)),
    "rackback": ((-0.10, 0.17, 0.78), (-0.41, 0.02, 0.60), 45, (1500, 1000)),
    "rackfront": ((-0.72, 0.20, 0.80), (-0.41, 0.03, 0.60), 45, (1500, 1000)),
    "rackend": ((-0.52, 0.52, 0.72), (-0.40, 0.17, 0.60), 60, (1500, 1000)),
}
HAND = ([[(0, 3), (0, 4), (0, 5), (0, 6)], [(1, 9), (2, 9), (3, 9)], [(3, 11), (3, 12), (3, 13)], [(4, 1)]], [[(1, 1), (2, 1), (0, 1), (3, 1)], [(2, 6), (2, 7), (2, 8)], [(1, 13), (0, 13)], [(3, 2), (3, 10)]])


def tiles(racks):
    """the exported tiles in Blender: 22 on every rack, some on the table"""
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SM_OkeyTile.fbx"))
    src = (set(bpy.data.objects) - old).pop()
    src.hide_render = True
    m = bpy.data.materials.new("tile")
    m.use_nodes = True
    nt = m.node_tree
    bs, im = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), nt.nodes.new("ShaderNodeTexImage")
    im.image = bpy.data.images.load(os.path.join(OUT, "T_OkeyTiles.png"))
    nt.links.new(im.outputs[0], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.34
    kinds, base = {}, src.matrix_world.to_3x3().to_4x4()

    def put(face, M):
        if face not in kinds:
            me = src.data.copy()
            me.transform(base)
            uv, col = me.uv_layers.active.data, me.color_attributes[0].data
            c = (13, 0) if face == 52 else (13, 1) if face == 53 else (face % 13, face // 13)
            for i in range(len(me.loops)):
                x, y = c if col[i].color[0] > 0.5 else (13, 1)
                q = uv[i].uv
                uv[i].uv = ((x + min(0.994, max(0.006, q[0]))) / 14, 1 - (y + 1 - min(0.994, max(0.006, q[1]))) / 4)
            me.materials.clear()
            me.materials.append(m)
            kinds[face] = me
        o = bpy.data.objects.new("tile", kinds[face])
        o.matrix_world = M
        bpy.context.scene.collection.objects.link(o)

    code = lambda c, n: 52 if c == 4 else c * 13 + n - 1
    B = Matrix((U, (0, 1, 0), N)).transposed().to_4x4()
    for r, R in enumerate(racks):
        for step in (0, 1):
            i = 0
            for grp in HAND[(step + r) % 2]:
                for c, n in grp:
                    y = -(-21.0 + 3.0 * i) / 100                                                 # Unreal's right is Blender's -y
                    put(code(c, n) if r == 0 else 53, R @ Matrix.Translation(FOOT[step] + U * 0.020 + Vector((0, y, 0))) @ B)
                    i += 1
                i += 1 if step == 0 else 0
    flat = lambda x, y, z, q: Matrix.Translation((x, y, CLOTH + z)) @ Matrix.Rotation(q, 4, "Z")
    for i, (c, n) in enumerate([(2, 4), (2, 5), (2, 6), (2, 7), (2, 8)]):                             # an open run and a set of the first player
        put(code(c, n), flat(-0.255, -(-0.02 + 0.0305 * i), 0, 0))
    for i, c in enumerate((0, 1, 3)):
        put(code(c, 12), flat(-0.255, -(-0.17 + 0.0305 * i), 0, 0))
    for i, (c, n) in enumerate([(1, 3), (1, 4), (1, 5), (0, 10), (3, 6), (0, 7)]):
        put(code(c, n), flat(0.20 + 0.045 * (i // 3), -0.05 + 0.0305 * (i % 3), 0, PI))
    for i in range(5):                                                                             # the stock
        for h in range(4 if i else 2):
            put(53, flat(-0.02 + 0.0415 * i, 0.0, 0.0112 * h, 0.03 * ((i * 7 + h * 3) % 3 - 1)) @ Matrix.Translation((0, 0, 0.011)) @ Matrix.Rotation(PI, 4, "X"))
    put(code(1, 8), flat(0.19, 0.0, 0.0, 0.0))
    put(code(3, 7), flat(-0.30, -0.33, 0, 0.3)), put(code(1, 6), flat(-0.31, 0.33, 0, -0.2)), put(code(0, 9), flat(0.31, 0.32, 0, 2.8))


def pictures(tag, names, table_, rack_):
    sc = bpy.context.scene
    stool = None
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(kit.ROOT, "SourceArt", "Art", "DormIsland", "SM_Dorm_CardStool.fbx"))
    for o in set(bpy.data.objects) - old:
        stool = o
    m = bpy.data.materials.new("stool")
    m.use_nodes = True
    im = m.node_tree.nodes.new("ShaderNodeTexImage")
    im.image = bpy.data.images.load(os.path.join(kit.ROOT, "SourceArt", "Art", "DormIsland", "Textures", "T_Dorm_CardTable_BC.png"))
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    m.node_tree.links.new(im.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    stool.data.materials.clear()
    stool.data.materials.append(m)
    stool.data.update()
    ct.scene(table_, stool)                                                                        # lights, floor, four stools
    for i, o in enumerate([o for o in bpy.data.objects if o.data == stool.data]):
        q = (i - 1) * PI / 2
        o.location, o.rotation_euler = (0.71 * math.sin(q), -0.71 * math.cos(q), 0), (0, 0, q + 0.06 * i)
        o.hide_render = tag == "x" or i == 0 and any(n.startswith("seat") for n in names)
    racks = []
    for i in range(4):
        R = Matrix.Rotation(i * PI / 2, 4, "Z") @ Matrix.Translation((-0.41, 0, CLOTH)) @ Matrix.Rotation((0, 0.03, -0.02, 0.015)[i], 4, "Z")
        o = rack_ if i == 0 else bpy.data.objects.new("rack%d" % i, rack_.data)
        if i:
            sc.collection.objects.link(o)
        o.matrix_world = R
        racks.append(R)
    if "empty" not in names:
        tiles(racks)
    names = [n for n in names if n != "empty"]
    ct.VIEWS = VIEWS
    ct.pictures(tag, names or list(VIEWS))


def show(names):
    a = parts()
    me = bpy.data.meshes.new("both")
    a.bm.to_mesh(me)
    for m in a.mats:
        me.materials.append(kit._material(m))
    ob = bpy.data.objects.new("both", me)
    bpy.context.scene.collection.objects.link(ob)
    got = split(ob)
    fits(got["SM_Okey_Rack"])
    # the procedural materials look at the world position: the rack is painted where it is baked
    for m in ("rack_wood",):
        for n in bpy.data.materials[m].node_tree.nodes:
            if n.type == "NEW_GEOMETRY":
                nt = n.id_data
                t = nt.nodes.new("ShaderNodeTexCoord")
                v = nt.nodes.new("ShaderNodeVectorMath")
                v.operation = "ADD"
                v.inputs[1].default_value = tuple(RACK)
                nt.links.new(t.outputs["Object"], v.inputs[0])
                for k in list(n.outputs["Position"].links):
                    nt.links.new(v.outputs[0], k.to_socket)
    pictures("show", names, got["SM_Okey_Table"], got["SM_Okey_Rack"])


def baked(names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    got = {}
    for n, _, _ in NAMES:
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, n + ".fbx"))
        for o in set(bpy.data.objects) - old:
            if o.name.startswith("UCX"):
                bpy.data.objects.remove(o)
            else:
                got[n] = o
    m = bpy.data.materials.new("baked")
    m.use_nodes = True
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    im = {}
    for k in ("BC", "N", "ORM"):
        im[k] = nt.nodes.new("ShaderNodeTexImage")
        im[k].image = bpy.data.images.load(os.path.join(OUT, "T_Okey_Table_%s.png" % k))
        im[k].image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
    s, g, inv, cb, nm = (nt.nodes.new("ShaderNode" + k) for k in ("SeparateColor", "SeparateColor", "Math", "CombineColor", "NormalMap"))
    inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
    for p, q in ((im["BC"].outputs[0], bs.inputs["Base Color"]), (im["ORM"].outputs[0], s.inputs[0]), (s.outputs[1], bs.inputs["Roughness"]), (s.outputs[2], bs.inputs["Metallic"]), (im["N"].outputs[0], g.inputs[0]),
                 (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]), (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]), (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
        nt.links.new(p, q)
    for o in got.values():
        o.data.materials.clear()
        o.data.materials.append(m)
        o.data.update()
    fits(got["SM_Okey_Rack"])
    pictures("baked", names, got["SM_Okey_Table"], got["SM_Okey_Rack"])


if __name__ == "__main__":
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if arg[:1] == ["show"]:
        show(arg[1:])
    elif arg[:1] == ["baked"]:
        baked(arg[1:])
    else:
        build()
