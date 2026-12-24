"""
G-128: the game table of the dorm yard (cards and okey, the same carpentry with another cloth), the tea and the ashtray on it, and their steam.

  blender -b --python-exit-code 1 --python Tools/Blender/build_yard_tables_g128.py -- [table] [cloth [green|red]] [set] [wisp]    bake and export (nothing named: all)
      -- pics [views]      pictures of the exported meshes with their textures (Saved/DormPreview)

  SourceArt/Art/Props/YardTables/
    SM_Yard_Table.fbx     98 x 98 cm, cloth flat at z = 58.0 cm out to 46.2, rim at most 0.6 cm higher, box collision. Slots M_Yard_Table (wood), M_Yard_Cloth
    SM_Yard_Tea.fbx       tulip glass on its saucer, 10.8 cm wide, 10.4 cm high. Slots M_Yard_Set, ClubGlass (translucent, /Game/Art/Ships/Club/M_Club_Glass)
    SM_Yard_Ashtray.fbx   9.4 cm wide; the lit cigarette's tip is at EMBER. Slot M_Yard_Set
    SM_Yard_Wisp.fbx      two crossed strips, 3 x 16 cm, from the origin up: steam and smoke. UV 0..1
    T_Yard_Table_*, T_Yard_Cloth_Green_*, T_Yard_Cloth_Red_* (2048), T_Yard_Set_* (1024), T_Yard_Wisp (256, tiles), T_Yard_Cloth_ORM (one colour)

Import: Tools/UE5/import_yard_tables_g128.py. Parts and bake: dorm_detail_kit.py, build_card_table_g08.py, build_okey_table_g109.py.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_card_table_g08 as ct
import build_dorm_cell_props_g47 as props
import build_okey_table_g109 as ok
import dorm_detail_kit as kit
from build_card_table_g08 import Lay
from build_dorm_cell_props_g47 import LAYERS, export
from dorm_detail_kit import Asset, lin, style

PI = math.pi
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "YardTables")
kit.OUT = kit.TEX = props.OUT = ok.OUT = OUT
CLOTH, RIM = 0.580, 0.5854
HALF, RIM_W, RIM_R = 0.490, 0.0280, 0.034
IN = HALF - RIM_W + 0.001                      # half of the cloth
ok.HALF, ok.RIM, ok.RIM_W, ok.RIM_R = HALF, RIM, RIM_W, RIM_R
ct.HALF, ct.RIM = HALF, RIM
LEG = ok.LEG
EMBER = Vector((0.0500, 0.0, 0.0262))          # the ashtray: where the smoke starts

W = dict(kind="wood", wear=0.40, edge=0.004)
style("varnish", a="#83491F", b="#532C11", under="#A67F52", rough=0.36, bump=0.10, grime=0.65, dust=0.25, **W)
style("brass", kind="bare", a="#A98238", b="#86652A", under="#DDBB70", wear=0.8, rough=0.30, metal=0.6, rust=0.03, dust=0.0, streaks=0.0, edge=0.0025, grime=0.6)
style("cloth_green", kind="plain", a="#1D6A43", b="#175838", under="#4B8563", wear=0.0, rough=0.97, bump=0.10, dust=0.0, streaks=0.0, grime=0.30)
style("cloth_red", kind="plain", a="#8C2024", b="#741A1E", under="#A8504A", wear=0.0, rough=0.97, bump=0.10, dust=0.0, streaks=0.0, grime=0.30)
P = dict(kind="plain", dust=0.0, streaks=0.0)
style("china", a="#EFEAE0", b="#E2DBCD", under="#FFFFFF", wear=0.1, rough=0.16, bump=0.02, grime=0.25, **P)
style("tea", a="#A23208", b="#8E2906", under="#C04A12", wear=0.0, rough=0.10, bump=0.0, grime=0.0, **P)
style("sugar", a="#F2EEE6", b="#E4DED2", under="#FFFFFF", wear=0.4, rough=0.85, bump=0.5, grime=0.1, **P)
style("spoon", kind="bare", a="#B9BCBE", b="#9A9EA1", under="#E6E8EA", wear=0.6, rough=0.22, metal=0.85, rust=0.0, dust=0.0, streaks=0.0, edge=0.001, grime=0.3)
style("glaze", a="#1F6C74", b="#185660", under="#7FB7B4", wear=0.45, rough=0.14, bump=0.03, grime=0.45, edge=0.002, **P)
style("ashes", a="#8D8982", b="#57534D", under="#B9B5AE", wear=0.3, rough=1.0, bump=1.0, grime=0.4, **P)
style("paper", a="#EDE8DC", b="#E0D9C9", under="#FFFFFF", wear=0.0, rough=0.9, bump=0.08, grime=0.2, **P)
style("filter", a="#C98A45", b="#B4763A", under="#DDAA6C", wear=0.1, rough=0.85, bump=0.1, grime=0.2, **P)
style("burnt", a="#3A3430", b="#1D1917", under="#6A635C", wear=0.0, rough=1.0, bump=0.6, grime=0.0, **P)
style("ember", a="#FF6A14", b="#E23A06", under="#FFC060", wear=0.0, rough=0.8, bump=0.3, grime=0.0, **P)


# -- the drawing on the cloth: signed distances on a square picture of the cloth ------------------------------------------
N_ = 2048
_g = (np.arange(N_, dtype=np.float32) + 0.5) / N_ * 2 * IN - IN
X, Y = np.meshgrid(_g, _g)                     # picture rows go up in Blender, like y


def line(d, w):
    """a line of half width w (metres) where the distance d is 0"""
    px = 2 * IN / N_
    return np.clip((w - np.abs(d)) / px + 0.5, 0, 1)


def fill(d):
    px = 2 * IN / N_
    return np.clip(-d / px + 0.5, 0, 1)


def rounded(h, r, x=None, y=None):
    x, y = X if x is None else x, Y if y is None else y
    qx, qy = np.abs(x) - (h - r), np.abs(y) - (h - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def rhomb(x, y, a, b):
    return (np.abs(x) / a + np.abs(y) / b - 1) * min(a, b) * 0.72


def circle(x, y, r):
    return np.hypot(x, y) - r


def heart(x, y, s):
    x, y = np.abs(x) / s, y / s + 0.55                       # tip at y = 0, lobes up to 1.1
    lobe = np.hypot(x - 0.25, y - 0.75) - 0.35355
    q = 0.5 * np.maximum(x + y, 0)
    low = np.sqrt(np.minimum(x * x + (y - 1) ** 2, (x - q) ** 2 + (y - q) ** 2)) * np.sign(x - y)
    return np.where(x + y > 1, lobe, low) * s


def spade(x, y, s):
    stem = np.maximum(np.abs(x) / s - (0.05 + np.maximum(0, -(y / s + 0.12)) * 0.38), np.maximum(y / s + 0.05, -(y / s + 0.60))) * s
    return np.minimum(heart(x, -(y - 0.06 * s), s), stem)


def club(x, y, s):
    d = np.minimum(circle(x, y - 0.27 * s, 0.25 * s), np.minimum(circle(x - 0.27 * s, y + 0.10 * s, 0.25 * s), circle(x + 0.27 * s, y + 0.10 * s, 0.25 * s)))
    d = np.minimum(d, circle(x, y, 0.13 * s))
    return np.minimum(d, np.maximum(np.abs(x) / s - (0.05 + np.maximum(0, -(y / s + 0.12)) * 0.38), np.maximum(y / s + 0.02, -(y / s + 0.60))) * s)


def diamond(x, y, s):
    return rhomb(x, y, 0.42 * s, 0.60 * s)


def turned(k, cx, cy):
    """the picture's own coordinates round a point before side k (0: the player at -x looks towards +x)"""
    q = k * PI / 2
    x, y = X * math.cos(q) + Y * math.sin(q), -X * math.sin(q) + Y * math.cos(q)
    return -(y - cy), x - cx                       # right, up as that player sees it


def star8(x, y, r):
    """an eight-pointed star: two squares"""
    a = np.maximum(np.abs(x), np.abs(y)) - r
    b = (np.abs(x) + np.abs(y)) * 0.7071 - r
    return np.minimum(a, b)


def drawing(kind):
    """red: strong lines (gold thread), green: soft tone on tone, blue: thin dark outline round the threads"""
    gold, soft = np.zeros_like(X), np.zeros_like(X)

    def on(t, m):
        np.maximum(t, m, out=t)
    if kind == "green":
        on(gold, line(rounded(0.4400, 0.020), 0.00130)), on(gold, line(rounded(0.4320, 0.016), 0.00055))
        # corners: a quarter circle with a suit in it
        for k, f in enumerate((spade, heart, club, diamond)):
            q = k * PI / 2 + PI / 4
            x, y = X * math.cos(q) + Y * math.sin(q), -X * math.sin(q) + Y * math.cos(q)      # along the diagonal
            ring = line(np.hypot(np.abs(X) - 0.432, np.abs(Y) - 0.432) - 0.105, 0.0006) * (np.abs(X) < 0.431) * (np.abs(Y) < 0.431)
            on(gold, ring)
            on(gold, line(np.hypot(np.abs(X) - 0.432, np.abs(Y) - 0.432) - 0.112, 0.0012) * (np.abs(X) < 0.431) * (np.abs(Y) < 0.431))
        # the middle: a ring with the four suits, each upright for one player
        on(soft, fill(np.abs(circle(X, Y, 0.176)) - 0.0220) * 0.55)
        on(gold, line(circle(X, Y, 0.1985), 0.0011)), on(gold, line(circle(X, Y, 0.2035), 0.0005)), on(gold, line(circle(X, Y, 0.1535), 0.0011)), on(gold, line(circle(X, Y, 0.1485), 0.0005))
        for k, f in enumerate((spade, heart, club, diamond)):
            r, u = turned(k, -0.176, 0.0)
            on(gold, fill(f(r, u, 0.033)))
            for side in (-1, 1):                                                                # small lozenges between them
                q = side * PI / 4 / 1.0
                a = k * PI / 2 + PI / 4
                cx, cy = 0.176 * math.cos(a), 0.176 * math.sin(a)
                xx, yy = (X - cx) * math.cos(a) + (Y - cy) * math.sin(a), -(X - cx) * math.sin(a) + (Y - cy) * math.cos(a)
                on(gold, fill(rhomb(xx, yy, 0.0062, 0.0120)))
        th = np.arctan2(Y, X)
        on(soft, fill(np.abs((th * 24 / PI + 100) % 2 - 1) * 0.004 - 0.0016) * fill(np.abs(circle(X, Y, 0.176)) - 0.0205) * 0.55)
        # lozenge net, tone on tone, between the ring and the border
        n = 0.0440
        net = np.minimum(np.abs(((X + Y) / n + 100.5) % 1 - 0.5), np.abs(((X - Y) / n + 100.5) % 1 - 0.5)) * n * 0.7071
        out = fill(0.2060 - np.hypot(X, Y)) * fill(rounded(0.4300, 0.016)) * fill(0.1145 - np.hypot(np.abs(X) - 0.432, np.abs(Y) - 0.432))
        on(soft, np.clip((0.0009 - net) / 0.0005, 0, 1) * out * 0.75)
        node = np.hypot(((X / n + 100.5) % 1 - 0.5) * n, ((Y / n + 100.5) % 1 - 0.5) * n)
        on(soft, np.clip((0.0030 - node) / 0.0005, 0, 1) * out)
    else:
        on(gold, line(rounded(0.4470, 0.020), 0.00130)), on(gold, line(rounded(0.4400, 0.016), 0.00055))
        # a woven border just inside the racks, as on a small carpet: lozenges between two lines
        on(gold, line(rounded(0.3560, 0.004), 0.0010)), on(gold, line(rounded(0.3400, 0.004), 0.0010))
        far, run = np.maximum(np.abs(X), np.abs(Y)), np.where(np.abs(X) > np.abs(Y), Y, X)
        band = fill(np.abs(rounded(0.3480, 0.004)) - 0.0066)
        step = 0.3480 * 2 / 26
        u = ((run / step + 100.5) % 1 - 0.5) * step
        on(soft, band * 0.55)
        on(gold, fill(rhomb(u, far - 0.3480, 0.0088, 0.0056)) * (np.abs(np.abs(X) - np.abs(Y)) > 0.010) * band)
        on(gold, fill(star8(np.abs(X) - 0.3480, np.abs(Y) - 0.3480, 0.0050)))
        # the middle: an eight-pointed star in its ring, soft: the tiles lie on it
        th, r = np.arctan2(Y, X), np.hypot(X, Y)
        on(gold, line(star8(X, Y, 0.0960), 0.0010) * 0.8), on(gold, line(star8(X, Y, 0.0885), 0.0005) * 0.8)
        on(soft, fill(star8(X, Y, 0.0870)) * 0.40)
        on(gold, line(star8(X, Y, 0.0420), 0.0007) * 0.7), on(soft, fill(star8(X, Y, 0.0400)) * 0.8)
        petals = r - (0.066 + 0.014 * np.cos(th * 8))
        on(soft, line(petals, 0.0016))
        # small stars in rows, tone on tone
        n = 0.0580
        gx, gy = ((X / n + 100.0) % 1 - 0.5) * n, ((Y / n + 100.0) % 1 - 0.5) * n
        out = fill(0.1420 - r) * fill(rounded(0.3340, 0.004))
        on(soft, fill(star8(gx, gy, 0.0042)) * out), on(soft, line(rhomb(((X / n + 100.5) % 1 - 0.5) * n, ((Y / n + 100.5) % 1 - 0.5) * n, 0.0090, 0.0090), 0.0006) * out * 0.8)
    edge = np.zeros_like(X)
    for ax in (0, 1):
        for d in (-1, 1, 2, -2):
            np.maximum(edge, np.roll(gold, d, ax), out=edge)
    img = bpy.data.images.new("draw_" + kind, N_, N_, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.stack([gold, soft, np.clip(edge - gold, 0, 1), np.ones_like(X)], -1).astype(np.float32).ravel())
    img.update()
    img.pack()
    return img


# -- surfaces ------------------------------------------------------------------------------------------------------------
def lay_varnish():
    ct.lay_varnish()
    l = Lay("varnish")
    x, y, z = l.xyz(l.pos)
    ax, ay = l.abs_(x), l.abs_(y)
    far = l.m_("MAXIMUM", ax, ay)
    top = l.less(RIM - 0.0008, z)
    for at_, w, col, amt in ((HALF - 0.0152, 0.0030, "#1D0F06", 0.75), (HALF - 0.0152, 0.0019, "#E2BE80", 0.95)):       # the line of pale wood let into the rim
        l.paint(l.times(l.less(l.abs_(far, at_), w), top), col, amt)
    # two cut lines down the outside of every leg
    lx, ly = l.abs_(ax, LEG), l.abs_(ay, LEG)
    near = l.m_("MINIMUM", lx, ly)
    f = l.times(l.less(l.abs_(near, 0.0062), 0.0013), l.less(0.09, z), l.less(z, 0.352), l.less(l.m_("MAXIMUM", lx, ly), 0.03))
    l.paint(f, "#241207", 0.8)
    l.relief(f, -1.6)


def lay_cloth(kind):
    dark, light, thread, bare_ = dict(green=("#0F4229", "#2F8658", "#E8D08E", "#8FA67E"), red=("#54100F", "#AD3835", "#EBC479", "#B88270"))[kind]

    def lay():
        l = Lay("cloth_" + kind)
        x, y, z = l.xyz(l.pos)
        ax, ay = l.abs_(x), l.abs_(y)
        far = l.m_("MAXIMUM", ax, ay)
        nap = l.noise(520.0, 3.0, 0.65)
        l.paint(l.ramp(nap, 0.50, 0.72), light, 0.34)
        l.paint(l.ramp(nap, 0.48, 0.28), dark, 0.40)
        brushed = l.noise(4.2, 6.0, 0.62, v=l.mul(l.turn(l.pos, 0.5), (1.0, 5.0, 1.0)), dist=1.2)
        l.paint(l.ramp(brushed, 0.50, 0.72), light, 0.28)
        l.paint(l.ramp(brushed, 0.48, 0.28), dark, 0.26)
        uv = l.node("ShaderNodeVectorMath", {0: l.node("ShaderNodeVectorMath", {0: l.pos, 1: (1 / (2 * IN),) * 3}, operation="MULTIPLY").outputs[0], 1: (0.5, 0.5, 0.0)}, operation="ADD").outputs[0]
        gold, soft, edge = l.xyz(l.node("ShaderNodeTexImage", {"Vector": uv}, image=drawing(kind), interpolation="Cubic", extension="EXTEND").outputs[0])
        l.paint(soft, light, 0.42)
        l.relief(soft, 0.35)
        l.paint(edge, dark, 0.55)
        worn = l.ramp(l.noise(17.0, 7.0, 0.7), 0.66, 0.60)                                        # the thread is rubbed off here and there
        twist = l.noise(900.0, 1.0, 0.5)
        l.paint(l.times(gold, l.m_("ADD", 0.35, l.m_("MULTIPLY", worn, 0.65))), thread, 0.92)
        l.paint(l.times(gold, l.ramp(twist, 0.52, 0.66)), "#8E6A32", 0.35)
        l.relief(gold, 1.3)
        # rubbed where the hands and the cards are
        side = l.m_("MINIMUM", ax, ay)
        use = l.m_("MAXIMUM", l.ramp(l.dist(x, y), 0.17, 0.02), l.times(l.ramp(side, 0.26, 0.14), l.ramp(l.abs_(far, 0.400), 0.075, 0.03)))
        l.paint(l.times(use, l.ramp(l.noise(8.0, 6.0, 0.62), 0.32, 0.66)), light, 0.24)
        bare = l.ramp(l.m_("ADD", l.m_("MULTIPLY", use, 0.13), l.noise(21.0, 8.0, 0.72)), 0.725, 0.780)
        l.paint(bare, bare_, 0.45)
        l.relief(bare, -0.5)
        l.relief(nap, 0.5)
        n = l.noise(3.9, 4.0, 0.55, dist=0.5)                                                    # one or two old spills
        l.paint(l.ramp(n, 0.655, 0.690), dark, 0.30)
        for cx, cy, r, s in ((0.268, 0.231, 0.0275, 0.55), (-0.240, 0.292, 0.0275, 0.50), (0.215, -0.303, 0.0275, 0.45)):   # and what the glasses left
            d = l.dist(l.m_("SUBTRACT", x, cx), l.m_("SUBTRACT", y, cy))
            l.paint(l.times(l.ramp(l.abs_(d, r), 0.0024, 0.0008), l.ramp(l.noise(24.0, 3.0, 0.5), 0.44, 0.62)), dark, s)
        # against the rim: a dark seam
        l.paint(l.ramp(far, IN - 0.010, IN - 0.001), dark, 0.75)
    return lay


def lay_china():
    """white with the red and gold of every tea saucer; the pattern goes by the angle"""
    l = Lay("china")
    x, y, z = l.xyz(l.node("ShaderNodeVectorMath", {0: l.pos, 1: tuple(TEA)}, operation="SUBTRACT").outputs[0])
    d = l.dist(x, y)
    a = l.m_("ARCTAN2", y, x)
    t = l.m_("FRACT", l.m_("ADD", l.m_("MULTIPLY", a, 12 / (2 * PI)), 50.0))
    up = l.less(0.0045, z)
    band = l.times(l.less(0.0395, d), l.less(d, 0.0500), up)
    l.paint(l.times(band, l.less(l.abs_(t, 0.5), 0.27)), "#B8171F", 0.95)
    for r in (0.0384, 0.0513):
        l.paint(l.times(l.less(l.abs_(d, r), 0.00085), up), "#C99A3A", 0.95)
    ring = l.dist(l.m_("MULTIPLY", l.m_("SUBTRACT", t, 0.0), 0.0), l.m_("SUBTRACT", d, 0.0448))
    l.paint(l.times(l.less(l.abs_(l.m_("FRACT", l.m_("ADD", t, 0.5)), 0.5), 0.075), l.less(ring, 0.0030), up), "#C99A3A", 0.95)


def lay_tea():
    l = Lay("tea")
    x, y, z = l.xyz(l.node("ShaderNodeVectorMath", {0: l.pos, 1: tuple(TEA)}, operation="SUBTRACT").outputs[0])
    l.paint(l.ramp(z, 0.055, 0.015), "#6E1B04", 0.75)                                            # darker where the glass is thick
    l.paint(l.ramp(z, 0.066, 0.080), "#CF5A17", 0.65)
    top = l.less(TEA_TOP - 0.0004, z)
    d = l.dist(x, y)
    l.paint(top, "#8C2706", 0.9)
    l.paint(l.times(top, l.ramp(d, 0.0165, 0.0225)), "#E07A2C", 0.85)


def lay_glaze():
    l = Lay("glaze")
    x, y, z = l.xyz(l.node("ShaderNodeVectorMath", {0: l.pos, 1: tuple(ASH)}, operation="SUBTRACT").outputs[0])
    l.paint(l.ramp(z, 0.0215, 0.0255), "#9FD0C8", 0.50)                                           # the glaze runs thin over the lip
    d = l.dist(x, y)
    l.paint(l.times(l.ramp(d, 0.040, 0.030), l.ramp(l.noise(60.0, 6.0, 0.7), 0.40, 0.62), l.less(0.004, z)), "#4A4742", 0.85)
    l.level("Roughness", l.ramp(d, 0.040, 0.032), 0.85)


LAYERS.update({"varnish": lay_varnish, "cloth_green": lay_cloth("green"), "cloth_red": lay_cloth("red"), "china": lay_china, "tea": lay_tea, "glaze": lay_glaze})


def painted(a):
    for m in a.mats:
        kit._material(m)
        if m in LAYERS:
            LAYERS[m]()
    return a


# -- the table -----------------------------------------------------------------------------------------------------------
def rim(a):
    """Four mitred strips with a bead below, brass on all four corners."""
    prof = [(0.044, 0.5465), (0.0050, 0.5465), (0.0008, 0.5490), (0.0, 0.5535), (0.0012, 0.5570), (0.0040, 0.5580), (0.0040, 0.5600), (0.0, 0.5615), (0.0, RIM - 0.0066),
            (0.0011, RIM - 0.0028), (0.0032, RIM - 0.0008), (0.0062, RIM), (0.0236, RIM), (0.0264, RIM - 0.0008), (RIM_W, RIM - 0.0028), (RIM_W, 0.5790)]
    top, nick, c = 11, (8, 9, 10), HALF - RIM_R
    for k in range(4):
        st = [(-1, PI / 4 * (1 - i / 5.0), 0.0) for i in range(6)] + [(0, 0.0, -c + 2 * c * (i + a.rng.uniform(-0.2, 0.2)) / 10.0) for i in range(1, 10)] + [(1, PI / 4 * i / 5.0, 0.0) for i in range(6)]
        loops = []
        for j, (side, th, x) in enumerate(st):
            hit = side == 0 and a.rng.random() < 0.35
            L = []
            for i, (d, z) in enumerate(prof):
                dd = 0.0
                if i in nick and hit:
                    dd = a.rng.uniform(0.0008, 0.0024) if i == 9 else a.rng.uniform(0.0002, 0.0010)
                    z -= dd * 0.6
                rr = RIM_R - d - dd
                p = Vector((side * (c + rr * math.sin(th)) if side else x, -(c + rr * math.cos(th)), z))
                if j in (0, len(st) - 1):
                    p.x -= side * 0.00025
                L.append(p)
            loops.append(L)
        a.sweep(loops, "varnish", rot=Matrix.Rotation(k * PI / 2, 4, "Z"), flat=(top,), pc=lambda v: tuple(v.co))
    g = 0.0007
    cap = [(-g, 0.5622), (-g, RIM - 0.0064), (0.0006, RIM - 0.0025), (0.0029, RIM - 0.0002), (0.0062, RIM + g), (0.0240, RIM + g), (0.0252, RIM - 0.0002), (0.0062, RIM - 0.0010), (0.0014, 0.5700), (0.0010, 0.5622)]
    for k in range(4):
        loops = []
        path = ok.corner_path(6, 0.052, (0.030, 0.014))
        for i, (cx, cy, d) in enumerate(path):
            w = 0.0007 * noise.noise(Vector((i * 0.9, k * 7.0, 3)))
            end = min(i, len(path) - 1 - i)
            L = []
            for j, (off, z) in enumerate(cap):
                if end == 0 and j in (5, 6):
                    off = 0.0150                                                                  # the plate ends in a point
                if end == 0 and j in (4, 7):
                    off = 0.0122
                L.append(Vector((cx + d.x * (RIM_R - off + (w if j in (0, 1) else 0.0)), cy + d.y * (RIM_R - off + (w if j in (0, 1) else 0.0)), z)))
            loops.append(L)
        Q = Matrix.Rotation(k * PI / 2, 4, "Z")
        a.density = 1.6
        a.sweep(loops, "brass", rot=Q, flat=(4,))
        c = HALF - RIM_R
        for x, y in ((-HALF + 0.0150, -c + 0.034), (-c + 0.034, -HALF + 0.0150), (-c - 0.0135, -c - 0.0135)):
            p = Q @ Vector((x, y, RIM + g - 0.0004))
            a.screw(p.x, p.y, p.z, r=0.0036, h=0.0007, mat="nail" if (k, x < y) == (2, True) else "brass")
        a.density = 1.0


def table():
    a = ok.Set()
    a.name = "SM_Yard_Table"
    a.start(1, (0, 0, 0))
    a.density = 1.45
    rim(a)
    a.density = 0.35
    for i in range(6):
        t, y, b = bmesh.new(), (i - 2.5) * 0.1480, 0.0733
        V_ = [[t.verts.new((x, y + yy, z)) for yy, z in ((-b, 0.5700), (-b, 0.5515), (b, 0.5515), (b, 0.5700))] for x in (-0.445, 0.445)]
        for j in range(3):
            t.faces.new((V_[0][j], V_[0][j + 1], V_[1][j + 1], V_[1][j]))
        a.add(t, "under_wood", out=lambda c, y=y: Vector((0, c.y - y, -0.05)), pc=lambda v: tuple(v.co))
    a.density = 1.0
    ok.legs(a)
    ok.aprons(a)
    a.density = 0.85
    ok.stretchers(a)
    a.density = 1.0
    return a


def cloth(kind):
    a = Asset("SM_Yard_Cloth_" + kind.capitalize())
    t = bmesh.new()
    t.faces.new([t.verts.new((x * IN, y * IN, CLOTH)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    a.add(t, "cloth_" + kind)
    return a


BOXES = [((0, 0, 0.5660), (0.980, 0.980, 0.0390)), ((0, 0, 0.5095), (0.854, 0.854, 0.079))] + [((x * LEG, y * LEG, 0.235), (0.054, 0.054, 0.470)) for x in (-1, 1) for y in (-1, 1)]


def drop(name):
    for f in (os.path.join(OUT, name + ".fbx"),):
        if os.path.exists(f):
            os.remove(f)


def quad():
    """the cloth of the exported table: over the whole texture, the same way round as it is baked"""
    me = bpy.data.meshes.new("cloth")
    b = bmesh.new()
    f = b.faces.new([b.verts.new((x * IN, y * IN, CLOTH)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    uv = b.loops.layers.uv.new("UVMap")
    for l, q in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[uv].uv = q
    b.to_mesh(me)
    b.free()
    return me


def bake_cloth(kind):
    """One flat square: baked straight, no packing, so that a pixel of the drawing is a pixel of the texture."""
    painted(cloth(kind))
    sc = bpy.context.scene
    me = quad()
    me.materials.append(kit._material("cloth_" + kind))
    ob = bpy.data.objects.new("cloth_" + kind, me)
    sc.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.render.bake.margin = 24, 4
    nt = me.materials[0].node_tree
    bs, out = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    for k in ("BC", "N"):
        im = bpy.data.images.new("T_Yard_Cloth_%s_%s" % (kind.capitalize(), k), N_, N_)
        im.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image, nt.nodes.active = im, t
        if k == "BC":
            em = nt.nodes.new("ShaderNodeEmission")
            nt.links.new(bs.inputs["Base Color"].links[0].from_socket, em.inputs[0])
            nt.links.new(em.outputs[0], out.inputs[0])
            bpy.ops.object.bake(type="EMIT")
            nt.links.new(bs.outputs[0], out.inputs[0])
        else:
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", normal_r="POS_X", normal_g="NEG_Y", normal_b="POS_Z")
        nt.nodes.remove(t)
        im.filepath_raw, im.file_format = os.path.join(OUT, im.name + ".png"), "PNG"
        im.save()
        print("[G128] baked", im.name)
    bpy.data.objects.remove(ob)


def join(name, *obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
        while len(o.data.uv_layers) > 1:
            o.data.uv_layers.remove(o.data.uv_layers[-1])
        o.data.uv_layers[0].name = "UVMap"
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    o = obs[0]
    o.name = o.data.name = name
    vs = [v.co for v in o.data.vertices]
    print("[G128] %s x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f slots %s" % ((name,) + tuple(f(v[i] for v in vs) for i in range(3) for f in (min, max)) + ([m.name for m in o.data.materials],)))
    return o


def slot(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def build_table():
    o = Asset.finish(painted(table()), tex=2048, samples=32, preview=False)
    me = quad()
    me.materials.append(slot("M_Yard_Cloth"))
    q = bpy.data.objects.new("cloth", me)
    bpy.context.scene.collection.objects.link(q)
    export(join("SM_Yard_Table", o, q), "SM_Yard_Table", BOXES)


# -- tea and ashtray --------------------------------------------------------------------------------------------------------
TEA, ASH = Vector((0.0, 0.0, 0.0)), Vector((0.2, 0.0, 0.0))             # where they stand during the bake
FOOT_Z, TEA_TOP = 0.0062, 0.0840
GLASS = [(0.0, 0.0), (0.0196, 0.0), (0.0214, 0.0016), (0.0218, 0.0040), (0.0212, 0.0062), (0.0226, 0.0100), (0.0238, 0.0170), (0.0234, 0.0240), (0.0212, 0.0330), (0.0186, 0.0420), (0.0176, 0.0490), (0.0184, 0.0570),
         (0.0208, 0.0680), (0.0236, 0.0790), (0.0262, 0.0890), (0.0275, 0.0962), (0.0276, 0.0974), (0.0268, 0.0978), (0.0258, 0.0966), (0.0247, 0.0890), (0.0232, 0.0830)]


def tea(a):
    a.start(1, TEA)
    a.density = 1.0
    a.lathe([(0.0, 0.0016), (0.0280, 0.0016), (0.0296, 0.0), (0.0318, 0.0002), (0.0330, 0.0022), (0.0420, 0.0060), (0.0505, 0.0108), (0.0535, 0.0128), (0.0540, 0.0136), (0.0533, 0.0143), (0.0500, 0.0133), (0.0415, 0.0090),
             (0.0325, 0.0056), (0.0268, 0.0052), (0.0252, 0.0062), (0.0, 0.0062)], (0, 0, 0), "china", segs=40)
    # the tea stands a little inside the glass
    body = [(0.0, FOOT_Z + 0.0065), (0.0200, FOOT_Z + 0.0068), (0.0213, FOOT_Z + 0.0110)] + [(r - 0.0015, z + FOOT_Z) for r, z in GLASS[6:13]] + [(0.0222, TEA_TOP - 0.0030), (0.0229, TEA_TOP), (0.0, TEA_TOP)]
    a.lathe(body, (0, 0, 0), "tea", segs=28)
    # the spoon lies on the saucer behind the glass
    pts = [Vector((-0.0100, 0.0360, 0.0118)), Vector((0.0080, 0.0375, 0.0128)), Vector((0.0320, 0.0365, 0.0150)), Vector((0.0600, 0.0330, 0.0200))]
    a.tube(pts, 0.0011, "spoon", segs=6, smooth_path=2)
    a.sphere(1.0, (-0.0175, 0.0350, 0.0112), "spoon", scale=(0.0112, 0.0072, 0.0020), rot=(0.12, 0, 0.12), u=14, v=8)
    a.sphere(1.0, (0.0612, 0.0328, 0.0203), "spoon", scale=(0.0046, 0.0028, 0.0011), rot=(0, -0.2, -0.13), u=8, v=6)
    for x, y, q, z in ((-0.0350, -0.0200, 0.5, 0.0122), (-0.0255, -0.0315, 1.3, 0.0120)):          # two lumps of sugar
        a.box((0.0112, 0.0112, 0.0105), (x, y, z), "sugar", rot=(0.05, -0.12, q), bevel=0.0010, segs=2)


def tray(a):
    a.start(2, ASH)
    a.density = 1.0
    prof = [(0.0, 0.0012), (0.0330, 0.0012), (0.0345, 0.0), (0.0385, 0.0), (0.0410, 0.0016), (0.0448, 0.0130), (0.0466, 0.0215), (0.0470, 0.0240), (0.0462, 0.0256), (0.0440, 0.0262), (0.0412, 0.0256), (0.0398, 0.0236), (0.0372, 0.0130),
            (0.0335, 0.0068), (0.0290, 0.0052), (0.0, 0.0050)]
    seg = 48
    t = bmesh.new()
    rows = []
    for r, z in prof:
        row = []
        for i in range(seg):
            q = 2 * PI * i / seg
            d = min(abs((q - k * 2 * PI / 3 + PI) % (2 * PI) - PI) for k in range(3))                # three notches for the cigarettes
            dip = max(0.0, 1.0 - (d / 0.135) ** 2)
            zz = z - (0.0078 * dip ** 0.6 * max(0.0, min(1.0, (z - 0.0150) / 0.0080)) if r > 0.036 else 0.0)
            row.append(t.verts.new((r * math.cos(q), r * math.sin(q), zz)) if r else None)
        if not r:
            v = t.verts.new((0, 0, z))
            row = [v] * seg
        rows.append(row)
    for A, B in zip(rows, rows[1:]):
        for i in range(seg):
            f = [v for v in dict.fromkeys((A[i], A[(i + 1) % seg], B[(i + 1) % seg], B[i]))]
            if len(f) > 2:
                t.faces.new(f).smooth = True
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    a.add(t, "glaze", smooth=True)
    # ash: a low uneven heap
    t = bmesh.new()
    rows = []
    for j in range(6):
        r = 0.0305 * j / 5
        rows.append([t.verts.new((r * math.cos(2 * PI * i / 18), r * math.sin(2 * PI * i / 18), 0.0052 + 0.0042 * (1 - (j / 5) ** 2) + 0.0022 * noise.noise(Vector((r * 90 * math.cos(2 * PI * i / 18), r * 90 * math.sin(2 * PI * i / 18), 1.7))))) for i in range(18)]
                    if j else [t.verts.new((0, 0, 0.0096))] * 18)
    for A, B in zip(rows, rows[1:]):
        for i in range(18):
            t.faces.new([v for v in dict.fromkeys((A[i], B[i], B[(i + 1) % 18], A[(i + 1) % 18]))]).smooth = True
    a.add(t, "ashes", out=lambda c: Vector((0, 0, 1)))

    def smoke(p, d, long, lit=False, bent=0.0):
        """a cigarette from its filter (p) along d"""
        d = Vector(d).normalized()
        R = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
        r = 0.0036
        a.lathe([(0.0, 0.0), (r * 0.94, 0.0), (r, 0.0006), (r, 0.0150)], p, "filter", rot=R, segs=10)
        a.lathe([(r * 1.003, 0.0150), (r, 0.0156), (r * (1 - bent), long * 0.7 + 0.0045), (r * 0.97, long)], p, "paper", rot=R, segs=10)
        if lit:
            a.lathe([(r * 0.97, long), (r * 0.95, long + 0.0016), (r * 0.80, long + 0.0040), (0.0, long + 0.0052)], p, "ember", rot=R, segs=10)
        else:
            a.lathe([(r * 0.97, long), (r * 1.10, long + 0.0012), (r * 0.70, long + 0.0024), (0.0, long + 0.0026)], p, "burnt", rot=R, segs=10)

    # stubs pressed into the ash, burnt end down; one still burns in a notch: its tip looks out of the tray
    for x, y, q, up, long in ((0.004, 0.012, 2.4, 0.42, 0.0215), (-0.013, 0.004, 0.3, 0.30, 0.0230), (0.013, -0.009, 4.4, 0.55, 0.0200), (-0.006, -0.014, 5.4, 0.36, 0.0240), (0.019, 0.007, 1.3, 0.26, 0.0225)):
        d = Vector((math.cos(q), math.sin(q), up)).normalized()
        end = Vector((x, y, 0.0100))
        smoke(end + d * (long + 0.0022), -d, long)
    tip = EMBER
    d = (tip - Vector((0.0020, 0.0, 0.0165))).normalized()
    smoke(tip - d * 0.0510, d, 0.0462, lit=True)


def build_set():
    a = ok.Set()
    a.name = "SM_Yard_Set"
    tea(a), tray(a)
    ob = Asset.finish(painted(a), tex=1024, samples=48, preview=False)
    ok.NAMES = (("SM_Yard_Tea", 1, TEA), ("SM_Yard_Ashtray", 2, ASH))
    got = ok.split(ob)
    drop("SM_Yard_Set")
    me, b, seg = bpy.data.meshes.new("glass"), bmesh.new(), 32                                       # not baked: only a shell
    uv = b.loops.layers.uv.new("UVMap")
    rows = [[b.verts.new((r * math.cos(2 * PI * i / seg), r * math.sin(2 * PI * i / seg), z + FOOT_Z)) for i in range(seg)] if r else [b.verts.new((0, 0, z + FOOT_Z))] * seg for r, z in GLASS]
    for j, (A, B) in enumerate(zip(rows, rows[1:])):
        for i in range(seg):
            f = b.faces.new(list(dict.fromkeys((A[i], A[(i + 1) % seg], B[(i + 1) % seg], B[i]))))
            f.smooth = True
            for l in f.loops:
                l[uv].uv = (i / seg, j / len(rows))
    b.normal_update()
    b.to_mesh(me)
    b.free()
    me.materials.append(slot("ClubGlass"))
    glass = bpy.data.objects.new("glass", me)
    bpy.context.scene.collection.objects.link(glass)
    export(join("SM_Yard_Tea", got["SM_Yard_Tea"], glass), "SM_Yard_Tea")
    export(join("SM_Yard_Ashtray", got["SM_Yard_Ashtray"]), "SM_Yard_Ashtray")


def build_wisp():
    b = bmesh.new()
    uv = b.loops.layers.uv.new("UVMap")
    for q in (0.35, 0.35 + PI / 2):
        rows = [[b.verts.new((s * 0.015 * math.cos(q), s * 0.015 * math.sin(q), 0.16 * j / 6)) for s in (-1, 1)] for j in range(7)]
        for j in range(6):
            f = b.faces.new((rows[j][0], rows[j][1], rows[j + 1][1], rows[j + 1][0]))
            for l, (u, v) in zip(f.loops, ((0, j), (1, j), (1, j + 1), (0, j + 1))):
                l[uv].uv = (u, v / 6)
    me = bpy.data.meshes.new("SM_Yard_Wisp")
    b.to_mesh(me)
    me.materials.append(slot("M_Yard_Wisp"))
    o = bpy.data.objects.new("SM_Yard_Wisp", me)
    bpy.context.scene.collection.objects.link(o)
    export(join("SM_Yard_Wisp", o), "SM_Yard_Wisp")
    # soft noise that tiles: some waves whose lengths fit into the picture
    n, rng = 256, np.random.default_rng(128)
    u, v = np.meshgrid(np.arange(n) / n, np.arange(n) / n)
    out = []
    for _ in range(2):
        h = np.zeros((n, n))
        for _ in range(70):
            fx, fy = rng.integers(-6, 7), rng.integers(-6, 7)
            h += np.cos(2 * PI * (fx * u + fy * v) + rng.uniform(0, 2 * PI)) / (1 + 0.5 * math.hypot(fx, fy)) ** 1.6
        h = (h - h.min()) / (h.max() - h.min())
        out.append(h)
    im = bpy.data.images.new("T_Yard_Wisp", n, n)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.stack([out[0], out[1], np.zeros((n, n)), np.ones((n, n))], -1).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = os.path.join(OUT, "T_Yard_Wisp.png"), "PNG"
    im.save()
    # and what the cloth has instead of an ORM map: no hollows, dull, no metal
    im = bpy.data.images.new("T_Yard_Cloth_ORM", 32, 32)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.tile(np.array([1.0, 0.94, 0.0, 1.0], np.float32), 32 * 32))
    im.filepath_raw, im.file_format = os.path.join(OUT, "T_Yard_Cloth_ORM.png"), "PNG"
    im.save()


# -- pictures ---------------------------------------------------------------------------------------------------------------
VIEWS = {
    "green": ((-0.62, -0.05, 1.20), (0.03, 0.0, 0.52), 24, (1600, 900)),
    "red": ((-0.62, 2.95, 1.20), (0.03, 3.0, 0.52), 24, (1600, 900)),
    "stand": ((-0.95, -1.15, 1.45), (0.0, 0.0, 0.40), 32, (1600, 1000)),
    "tea": ((-0.62, 0.12, 0.86), (-0.385, 0.37, 0.615), 62, (1400, 1000)),
    "tray": ((-0.44, 0.20, 0.80), (-0.31, 0.40, 0.595), 70, (1400, 1000)),
    "corner": ((-0.72, -0.72, 0.86), (-0.43, -0.43, 0.565), 60, (1400, 1000)),
}


def look(name, bc, n=None, orm=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")

    def tex(f, space):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, f + ".png"))
        t.image.colorspace_settings.name = space
        return t.outputs[0]
    nt.links.new(tex(bc, "sRGB"), bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.95
    if orm:
        s = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex(orm, "Non-Color"), s.inputs[0])
        nt.links.new(s.outputs[1], bs.inputs["Roughness"]), nt.links.new(s.outputs[2], bs.inputs["Metallic"])
    if n:
        g, inv, cb, nm = (nt.nodes.new("ShaderNode" + k) for k in ("SeparateColor", "Math", "CombineColor", "NormalMap"))
        inv.operation, inv.inputs[0].default_value = "SUBTRACT", 1.0
        for p, q in ((tex(n, "Non-Color"), g.inputs[0]), (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]), (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]), (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], bs.inputs["Normal"])):
            nt.links.new(p, q)
    return m


def pics(names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    got = {}
    for n in ("SM_Yard_Table", "SM_Yard_Tea", "SM_Yard_Ashtray"):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, n + ".fbx"))
        for o in set(bpy.data.objects) - old:
            if o.name.startswith("UCX"):
                bpy.data.objects.remove(o)
            else:
                got[n] = o
    wood, green, red = look("wood", "T_Yard_Table_BC", "T_Yard_Table_N", "T_Yard_Table_ORM"), look("green", "T_Yard_Cloth_Green_BC", "T_Yard_Cloth_Green_N"), look("red", "T_Yard_Cloth_Red_BC", "T_Yard_Cloth_Red_N")
    st = look("set", "T_Yard_Set_BC", "T_Yard_Set_N", "T_Yard_Set_ORM")
    glass = bpy.data.materials.new("g")
    glass.use_nodes = True
    b = next(x for x in glass.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Transmission Weight"].default_value, b.inputs["Roughness"].default_value, b.inputs["IOR"].default_value = 1.0, 0.02, 1.15
    T, sc = got["SM_Yard_Table"], bpy.context.scene

    def dress(o, *ms):
        for i, m in enumerate(ms):
            o.data.materials[i] = m
        o.data.update()
    dress(T, wood, green), dress(got["SM_Yard_Tea"], st, glass), dress(got["SM_Yard_Ashtray"], st)
    T2 = bpy.data.objects.new("T2", T.data.copy())
    sc.collection.objects.link(T2)
    dress(T2, wood, red)
    base = T.matrix_world.copy()
    T2.matrix_world = Matrix.Translation((0, 3, 0)) @ base
    for y in (0, 3):
        for k in range(4):
            Q = Matrix.Translation((0, y, 0)) @ Matrix.Rotation(k * PI / 2, 4, "Z")
            for n, spot, turn, on in (("SM_Yard_Tea", (-0.395, 0.405, CLOTH), 0.6, True), ("SM_Yard_Ashtray", (-0.292, 0.405, CLOTH), 2.2, k % 2 == 0)):
                if on:
                    o = bpy.data.objects.new(n, got[n].data)
                    o.matrix_world = Q @ Matrix.Translation(spot) @ Matrix.Rotation(turn, 4, "Z") @ base
                    sc.collection.objects.link(o)
    for n in ("SM_Yard_Tea", "SM_Yard_Ashtray"):
        got[n].hide_render = True
    m = bpy.data.materials.new("floor")
    m.use_nodes = True
    next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = lin("#A79C86")
    bpy.ops.mesh.primitive_plane_add(size=20)
    bpy.context.object.data.materials.append(m)
    l = bpy.data.lights.new("sun", "SUN")
    l.energy, l.angle, l.color = 3.6, 0.02, (1.0, 0.94, 0.84)
    o = bpy.data.objects.new("sun", l)
    o.rotation_euler = (0.75, 0.25, 0.6)
    sc.collection.objects.link(o)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next((x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"), None)
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.55, 0.70, 1.0, 1), 0.7
    ct.VIEWS = VIEWS
    ct.pictures("yard", names or list(VIEWS))


if __name__ == "__main__":
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    if arg[:1] == ["pics"]:
        pics(arg[1:])
    else:
        for n, f in (("table", build_table), ("cloth", lambda: [bake_cloth(k) for k in ("green", "red") if k in arg or not {"green", "red"} & set(arg)]), ("set", build_set), ("wisp", build_wisp)):
            if not arg or n in arg:
                f()
