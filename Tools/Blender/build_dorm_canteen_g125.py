"""
The canteen of the dorm, new (G-125): a painted kiosk that opens in the morning and is shut with a roller curtain in the evening.

  SM_Kantin_Hut       the whole hut with its inside. Slots: M_KantinHut (outside), M_KantinInside (inside, lit by itself), M_Kantin_Glow, M_Kantin_Glass
  SM_Kantin_Goods     what stands inside and is not for sale. Slots: M_KantinGoods, M_CanteenGoods (the atlas of G-115); its light is in the vertex colours
  SM_Kantin_Shutter   the roller curtain, origin at the middle of its top edge when it is closed
  SM_Kantin_Chain     the loop of chain that works it, origin at its top; UV1 and UV2 say where a point lies on the loop (see chain())

  blender.exe --background --factory-startup --python build_dorm_canteen_g125.py -- <steps> [q=0.5]
  raw      a quick picture of everything without baking
  hut, inside, goods      builds and bakes one texture set each; the result waits in Saved/KantinG125
  light    puts them together, bakes the light of the lamps into T_KantinInside_L and into the goods' vertex colours, writes the FBX files
  check    the finished models against what was agreed: sight of every product, room for the keeper, reach on the ground
  pics     pictures of the finished models

Metres, Z up, the counter looks at +X; Unreal gets (x, -y, z), so +Y here is the right hand of a customer and -Y in the game.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_canteen_g115 as old  # noqa: E402  (its goods, its way to draw flat pictures)
import build_dorm_kitchen_g27 as kitchen  # noqa: E402
import build_quota_station_g105 as quota  # noqa: E402
import build_roadside_g36_common as common  # noqa: E402
import dorm_detail_kit as kit  # noqa: E402
import numpy as np  # noqa: E402
from build_roadside_g36_common import PI, Matrix, Paint, Parts, Vector, args, bmesh, bpy, lin, math, style  # noqa: E402

SRC = os.path.join(kit.ROOT, "SourceArt", "Art", "DormIsland", "Canteen")
WORK = os.path.join(kit.ROOT, "Saved", "KantinG125")
common.OUT, common.TEX, common.WORK = SRC, os.path.join(SRC, "Textures"), WORK
kit.TEX, kit.OUT = common.TEX, WORK
kit.PREVIEW = os.environ.get("KANTIN_PICS", WORK)
for d_ in (common.TEX, WORK, kit.PREVIEW):
    os.makedirs(d_, exist_ok=True)
RX, RY, RZ, MV = quota.RX, quota.RY, quota.RZ, quota.MV
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
sin, cos = math.sin, math.cos

# -- shared numbers ------------------------------------------------------------------------------------------------------------
SLOPE = 0.12
zr = lambda x: 2.42 + SLOPE * (x - 0.60)                                            # lower side of the roof's tin
WY, FX, BX = 1.50, 0.555, -0.945                                                    # middle of the corner posts
OPEN, TOP, SILL = 1.25, 2.06, 1.04                                                  # half the opening, its upper edge, the counter
FLOOR = 0.12
LAMPS = [(0.93, y, 2.09) for y in (-0.80, 0.0, 0.80)]                               # bulbs over the counter
INNER = [(-0.22, y, 2.00) for y in (-0.70, 0.78)]                                   # bulbs inside
BACK_LAMP = (-1.130, 0.0, 2.020)
CHAIN = (0.42, -1.04)
SIGN = (0.655, 2.80)                                                                # front of its board, its middle
# product: (y, tier, price); tier 0 stands low in front, tier 1 behind it
# The keeper's hands reach 44 cm to each side when he rests, serves and wipes (measured on his clips), and he pulls the chain at the end of the left side
PLACES = {"Samsun": (0.520, 0, 15), "RoketGold": (0.640, 1, 30), "Maltepe": (0.760, 0, 20), "Mentol": (0.880, 1, 25), "Rulo": (1.000, 0, 10),
          "Gazoz": (-0.515, 0, 12), "Kola": (-0.635, 1, 15), "Enerji": (-0.755, 0, 35)}
STANDS = ((0.460, 1.075), (-0.810, -0.460))
TIER = ((0.455, SILL + 0.055), (0.375, SILL + 0.280))                               # x and top of the two tiers

# -- styles --------------------------------------------------------------------------------------------------------------------
PAINTED = dict(like="wood_weathered", wear=0.35, bump=0.35, rough=0.62)
style("k_teal", a="#2F827C", b="#246A66", under="#A98F6C", dust=0.75, **PAINTED)
style("k_cream", a="#E6D6A8", b="#CDB985", under="#A98F6C", dust=0.4, **PAINTED)
style("k_red", a="#923327", b="#74261C", under="#A98F6C", dust=0.5, **{**PAINTED, "wear": 0.55})
style("k_sign", a="#17373E", b="#102A30", under="#6D6A55", dust=0.0, **PAINTED)
style("k_bare", like="wood_weathered", a="#94795A", b="#604A35", under="#BFA581", wear=0.6, dust=0.6)
style("k_counter", like="wood_pale", a="#B27F47", b="#7E5229", under="#D9B27B", wear=0.65, rough=0.5, dust=0.0, bump=0.4)
style("k_deck", like="wood_weathered", a="#9C8361", b="#6A543C", under="#CBB18C", wear=0.7, dust=0.7, bump=0.8)
style("k_steel", like="steel", a="#969B9C", b="#73797B", under="#D5D8D8", wear=0.8, rough=0.36, rust=0.22, dust=0.0)
style("k_iron", like="steel_rusty", rust=0.6, dust=0.3)
style("k_zinc", like="tin", a="#9BA2A4", b="#7C8486", rust=0.42, dust=0.1)
style("k_tin_red", like="paint_red", a="#8A3828", b="#6E2B1E", under="#8F8B84", wear=0.6, rust=0.5, dust=0.0)
style("k_cloth", like="cloth_canvas", a="#E9DDBD", b="#D3C39C", under="#F2E9D2", dust=0.0, bump=0.35, streaks=0.35, grime=0.55)
style("k_pipe", like="paint_green", a="#3C4B47", b="#2D3936", under="#8D8A84", wear=0.55, rust=0.35, dust=0.0)
style("k_shade", like="enamel_white", a="#1F6B57", b="#175242", under="#1E1C1B", wear=0.32, rust=0.22, dust=0.0, rough=0.25)
style("k_shade_in", like="enamel_white", a="#F1E9D2", b="#E2D8BC", wear=0.03, rust=0.0, dust=0.0, streaks=0.1)
style("k_letter", like="paint_red", a="#C2412B", b="#A23322", wear=0.4, rust=0.25, dust=0.0, rough=0.45)
style("k_sun", like="paint_yellow", a="#E8A733", b="#CB8A24", wear=0.5, rust=0.3, dust=0.0)
style("k_shutter", like="paint_green", a="#2F7F7A", b="#266A66", under="#8E918F", wear=0.35, rust=0.25, dust=0.0, rough=0.5, streaks=0.8)
style("k_shutter_in", like="tin", a="#8F9698", b="#727A7C", rust=0.35, dust=0.0)
style("k_bar", like="steel", a="#8A8F90", b="#666C6E", under="#C9CDCD", wear=0.8, rust=0.45, dust=0.0)
style("k_lock", like="brass", wear=0.7, dust=0.0)
style("k_link", like="steel", a="#A3A8A8", b="#7E8485", under="#DDE0E0", wear=0.8, rough=0.32, rust=0.18, dust=0.0, edge=0.0015)
style("k_gas", like="paint_blue", a="#2E6DA6", b="#235484", under="#8D8A84", wear=0.55, rust=0.4, dust=0.35)
style("k_drum", like="paint_blue", a="#33708A", b="#27586D", under="#8D8A84", wear=0.6, rust=0.6, dust=0.5)
style("k_oil", like="paint_yellow", a="#E2B23C", b="#C9962B", under="#9A968C", wear=0.45, rust=0.4, dust=0.25)
style("k_beer", like="plastic_orange", a="#B8382A", b="#982B20", under="#D98B78", wear=0.4, dust=0.35)
style("k_leaf", kind="plain", a="#5C8A3A", b="#3F6B2A", under="#93B665", wear=0.25, rough=0.62, bump=0.25, dust=0.0, streaks=0.0, grime=0.35)
style("k_bloom", kind="plain", a="#E03A3A", b="#C2262F", under="#FF8C7A", wear=0.25, rough=0.7, bump=0.2, dust=0.0, streaks=0.0, grime=0.3)
style("k_soil", like="dirt", a="#4A3626", b="#33251A")
style("k_water", kind="plain", a="#22342F", b="#1A2925", under="#22342F", wear=0.0, rough=0.08, bump=0.03, grime=0.1, streaks=0.0, dust=0.0)
# inside
style("i_wall", like="wood_pale", a="#D6A55F", b="#B07E3F", under="#EBC88C", wear=0.35, dust=0.0, rough=0.7, grime=0.7)
style("i_floor", like="wood_dark", a="#8C6A48", b="#5E4530", under="#B08F68", wear=0.7, dust=0.0)
style("i_teal", like="k_teal", a="#3C9A90", b="#2D7F77", under="#C7A774", dust=0.0, grime=0.7)
style("i_cream", like="k_cream", a="#EFE1BB", b="#DCCB9B", dust=0.0, grime=0.6)
style("i_red", like="k_red", a="#A93A2A", b="#8A2E21", dust=0.0)
style("i_cooler", like="enamel_white", a="#BE3A2A", b="#A22E20", under="#8E8B85", wear=0.35, rust=0.2, dust=0.0, rough=0.28)
style("i_white", like="enamel_white", a="#EEF1EC", b="#DCE1DB", wear=0.12, rust=0.08, dust=0.0, grime=0.4)
style("i_alu", like="tin", a="#B9BDBC", b="#9CA1A0", rust=0.0, rough=0.34, wear=0.5, dust=0.0)
style("i_chrome", like="steel", a="#C3C7C8", b="#A2A8AA", under="#EEF0F0", rust=0.03, rough=0.2, wear=0.4, dust=0.0)
style("i_reg", like="paint_green", a="#3A3F35", b="#2A2E27", under="#A98743", wear=0.5, rust=0.05, rough=0.4, dust=0.0)
style("i_brass", like="brass", a="#C29A48", b="#957230", under="#E9CB82", dust=0.0, rough=0.3)
style("i_key", kind="plain", a="#EFE8D6", b="#DCD2BA", under="#FFFFFF", wear=0.2, rough=0.35, bump=0.03, dust=0.0, streaks=0.0)
style("i_felt", kind="plain", a="#2C6B4F", b="#22563F", under="#5C9277", wear=0.3, rough=0.97, bump=0.3, dust=0.0, streaks=0.0)
style("i_card", kind="plain", a="#FFF6DC", b="#F4E7C2", under="#FFFFFF", wear=0.08, rough=0.8, bump=0.03, dust=0.0, streaks=0.0, grime=0.25)
style("i_pot", like="enamel_white", a="#F0EEE4", b="#DDD9CB", wear=0.15, rust=0.05, dust=0.0, streaks=0.0)
style("i_apron", like="cloth_canvas", a="#41677E", b="#345366", under="#86A2B2", dust=0.0, bump=0.4)
style("i_dial", like="q_dial", dust=0.0)
# goods
WARES = dict(kind="plain", wear=0.06, rough=0.42, bump=0.02, dust=0.0, streaks=0.0, grime=0.3, edge=0.002)
for n_, a_, b_ in (("bag1", "#E2572B", "#C94721"), ("bag2", "#2F9E63", "#268551"), ("bag3", "#F0B62D", "#DA9F20"), ("wafer", "#7A3F9A", "#64327F"), ("tin1", "#C23B4E", "#A42E3F"),
                   ("tin2", "#2B6EA8", "#22598A"), ("cup", "#EDE3CC", "#DACDB0"), ("lid", "#C9382B", "#AB2B20"), ("sweet", "#E8D9B5", "#D8C596")):
    style("w_" + n_, a=a_, b=b_, under="#F3EBDD", **WARES)
style("w_foil", a="#CFD3D5", b="#B4B9BC", under="#F2F4F5", metal=0.7, **{**WARES, "rough": 0.3})
style("w_glass", a="#CFE4DF", b="#B4CFC8", under="#EFF8F5", **{**WARES, "rough": 0.1})
style("w_tea", a="#8E2F12", b="#74240D", under="#B8552D", **{**WARES, "rough": 0.12})
style("w_card", kind="plain", a="#B98F5E", b="#9C7547", under="#D3AE7E", wear=0.35, rough=0.93, bump=0.12, dust=0.0, streaks=0.0, grime=0.5, edge=0.004)
style("w_tape", kind="plain", a="#D8C08C", b="#C9AE76", under="#E8D7AE", wear=0.1, rough=0.4, bump=0.03, dust=0.0, streaks=0.0)
style("w_simit", kind="plain", a="#B36A28", b="#8A4A18", under="#E2AF63", wear=0.5, rough=0.7, bump=0.5, dust=0.0, streaks=0.0, grime=0.3)
style("w_orange", kind="plain", a="#EE8A22", b="#DB7114", under="#F8B55E", wear=0.1, rough=0.5, bump=0.25, dust=0.0, streaks=0.0, grime=0.3)
style("w_red", a="#D23A2E", b="#B82C22", under="#F08A7C", **WARES)
style("w_blue", a="#3585C4", b="#2A6DA3", under="#9CC8EA", **WARES)
style("w_green", a="#4FA64B", b="#3F8B3C", under="#A7D8A0", **WARES)


class Kiosk(Parts):
    """Parts, or everything in one place without baking (raw)"""
    raw = False

    def begin(self, tag):
        if not self.raw:
            return super().begin(tag)
        self.frame = Matrix()
        self.tags[tag] = [0, 0, Vector()]
        return Vector()


# -- more shapes ---------------------------------------------------------------------------------------------------------------
def slat(s, c, u, n, L, w, t, mat, bev=0.005, jag=0.0, cut=(0.0, 0.0), back=False, side=0.5, tone=None):
    """A board that is seen from one side only (18 triangles). c: middle of its outer face, u: along the grain, n: outwards.
    cut: how much longer it is at its +u end, on the two sides"""
    u, n = Vector(u).normalized(), Vector(n).normalized()
    v = n.cross(u)
    x, y, e = L / 2, w / 2, [s.u(-jag, jag) for _ in range(4)]
    P = [(-x + e[0], -y), (x + cut[0] + e[1], -y), (x + cut[1] + e[2], y), (-x + e[3], y)]
    t0 = bmesh.new()
    ring = lambda d, z: [t0.verts.new((p + (d if p < 0 else -d), q + (d if q < 0 else -d), z)) for p, q in P]
    R = [ring(0, -t), ring(0, -bev), ring(bev, 0)]
    for A, B in zip(R, R[1:]):
        for i in range(4):
            t0.faces.new((A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]))
    t0.faces.new(R[2])
    if back:
        t0.faces.new(R[0][::-1])
    n0 = len(s.bm.faces)
    s.add(t0, mat, c, kitchen.axes(u, v, n), tone=tone)
    s.bm.faces.ensure_lookup_table()
    for i, f in enumerate(s.bm.faces[n0:]):
        f[s.td] = s.density * (side if i < 4 else 1.0 if i < 9 else 0.35)


def screws(s, pts, n, r=0.007, mat="k_iron", segs=5):
    for p in pts:
        s.rivet(p, n, r, mat, segs=segs)


def sweep(s, prof, y0, y1, mat, bevel=0.0):
    """An outline in x and z, drawn along y"""
    with s.at((0, (y0 + y1) / 2, 0)):
        s.prism([(x, z) for x, z in prof], abs(y1 - y0), mat, rot=kitchen.TO_Y, bevel=bevel)


def ring(r, n, z=0.0, a0=0.0):
    return [(r * cos(a0 + 2 * PI * k / n), r * sin(a0 + 2 * PI * k / n), z) for k in range(n)]


# -- paint on the styles -------------------------------------------------------------------------------------------------------
def along(p):
    """Coordinates of a board of its own, x along the grain"""
    return next(x for x in p.nt.nodes if x.type == "ATTRIBUTE" and x.attribute_name == "pc").outputs["Vector"]


def stretched(p, src, k, scale, detail=7.0, rough=0.65):
    v = p.n("ShaderNodeVectorMath", {0: src, 1: k}, operation="MULTIPLY")
    return p.n("ShaderNodeTexNoise", {"Vector": v, "Scale": scale, "Detail": detail, "Roughness": rough})


def peel(p, amount=0.5, where=None, wood=("#A5835A", "#6B4F35")):
    """Paint that comes off old boards in long flakes: bare wood, a pale edge of old primer round it, a step in the relief"""
    n = p.m("ADD", p.m("MULTIPLY", stretched(p, along(p), (1.6, 9.0, 9.0), 3.0, 9.0, 0.7), 0.72), p.m("MULTIPLY", p.noise(2.3, 4.0), 0.28))
    lo = 0.615 - 0.085 * amount
    grain = p.ramp(stretched(p, along(p), (1.3, 30.0, 30.0), 2.2, 5.0), 0.35, 0.65)
    mask, rim = p.ramp(n, lo, lo + 0.008), p.ramp(n, lo - 0.020, lo - 0.010)
    if where:
        mask, rim = p.mul(mask, where), p.mul(rim, where)
    p.put(p.mul(rim, 0.55), lin("#E9E1CB"), 0.8)
    p.put(mask, lin(wood[0]), 0.88)
    p.put(p.mul(mask, grain, 0.75), lin(wood[1]))
    p.relief(mask, 0.0011)
    return mask


def flake(p, amount=0.5, where=None):
    """Paint chipped off steel, rust in the middle of the bigger spots"""
    n = p.m("ADD", p.m("MULTIPLY", p.noise(11.0, 9.0, rough=0.7), 0.7), p.m("MULTIPLY", p.noise(2.6, 4.0), 0.3))
    lo = 0.625 - 0.08 * amount
    mask, core, rim = p.ramp(n, lo, lo + 0.006), p.ramp(n, lo + 0.018, lo + 0.05), p.ramp(n, lo - 0.014, lo - 0.006)
    if where:
        mask, core, rim = (p.mul(q, where) for q in (mask, core, rim))
    p.put(p.mul(rim, 0.35), lin("#D9D2BE"), 0.7)
    p.put(mask, lin("#77736B"), 0.55)
    p.put(core, lin("#7C4124"), 0.92)
    p.relief(mask, 0.0008)
    return mask


def band(p, v, lo, hi, soft=0.0015):
    return p.mul(p.ramp(v, lo - soft, lo + soft), p.ramp(v, hi + soft, hi - soft))


# -- the outside ---------------------------------------------------------------------------------------------------------------
def frame(s):
    """Sleepers, posts and beams: they stand out of the boards by a finger"""
    s.density = 0.55
    for x in (BX + 0.02, FX - 0.01):
        s.box((0.15, 2 * WY + 0.13, 0.46), (x, 0, -0.13), "q_post", bevel=0.010)
    for f in (1, -1):
        s.box((1.40, 0.13, 0.44), (-0.195, f * WY, -0.125), "q_post", bevel=0.010)
        for x in (BX, FX):
            s.box((0.27, 0.27, 0.34), (x, f * WY, -0.115), "concrete", rot=(0, 0, s.u(-0.05, 0.05)), bevel=0.014, segs=2)
    s.density = 0.95
    for f in (1, -1):
        for x in (BX, -0.195, FX):
            z1 = zr(x) - 0.01
            s.box((0.10, 0.10, z1 - 0.08), (x, f * WY, (z1 + 0.08) / 2), "k_red", bevel=0.009, segs=2)
        for z in (0.13, 1.00):                                                    # rails of the sides
            s.box((1.41, 0.055, 0.10), (-0.195, f * (WY + 0.017), z), "k_red", bevel=0.007)
        s.beam((BX + 0.05, f * (WY + 0.014), zr(BX) - 0.075), (FX - 0.05, f * (WY + 0.014), zr(FX) - 0.075), 0.05, 0.11, "k_red", bevel=0.007)
        for a, b in (((BX + 0.07, 0.20), (-0.27, 0.93)), ((FX - 0.07, 0.20), (-0.12, 0.93))):       # braces, both up to the middle post
            s.beam((a[0], f * (WY + 0.040), a[1]), (b[0], f * (WY + 0.040), b[1]), 0.022, 0.085, "k_red", bevel=0.005)
            screws(s, [(a[0] + (b[0] - a[0]) * k, f * (WY + 0.0512), a[1] + (b[1] - a[1]) * k) for k in (0.06, 0.94)], (0, f, 0), 0.009)
        for x in (BX, -0.195, FX):
            screws(s, [(x, f * (WY + 0.0505), z) for z in (0.17, 0.98, 1.05, zr(x) - 0.09)], (0, f, 0), 0.009)


def boards(s):
    """Sides and back: teal below, cream above, the back left bare"""
    for f in (1, -1):
        for x0, x1 in ((BX + 0.05, -0.245), (-0.145, FX - 0.05)):
            n, w = 5, (x1 - x0) / 5
            for k in range(n):
                x, g = x0 + w * (k + 0.5), s.u(0.003, 0.007)
                s.density = 0.85
                slat(s, (x, f * (WY + 0.033 + s.u(-0.002, 0.002)), 0.565), Z, (0, f, 0), 0.80, w - g, 0.022, "k_teal", jag=0.003)
                z1 = zr(x) - 0.10
                slat(s, (x, f * (WY + 0.033 + s.u(-0.002, 0.002)), (1.04 + z1) / 2), Z, (0, f, 0), z1 - 1.04, w - g, 0.022, "k_cream", jag=0.003)
                screws(s, [(x + s.u(-0.02, 0.02), f * (WY + 0.034), z) for z in (0.24, 0.89, 1.10, z1 - 0.06)], (0, f, 0), 0.006)
        s.density = 0.3                                                           # what is dark behind the gaps
        s.box((1.50, 0.006, 2.10), (-0.195, f * (WY + 0.006), 1.13), "black_rubber", bevel=0)
    s.density = 0.6
    n, w = 20, 2.90 / 20
    for k in range(n):
        y = -1.45 + w * (k + 0.5)
        lo = 2.12 if abs(y) < 0.44 else 0.08
        z1 = zr(BX) - 0.03
        slat(s, (BX - 0.034 - s.u(0, 0.004), y, (lo + z1) / 2), Z, (-1, 0, 0), z1 - lo, w - s.u(0.004, 0.009), 0.022, "k_back", jag=0.006 if lo < 1 else 0)
        if lo < 1:
            screws(s, [(BX - 0.036, y + s.u(-0.03, 0.03), z) for z in (0.22, 1.02, z1 - 0.10)], (-1, 0, 0), 0.007)
    s.density = 0.3
    for f in (1, -1):
        s.box((0.006, 1.02, 2.10), (BX - 0.006, f * 0.94, 1.13), "black_rubber", bevel=0)
    s.density = 0.7
    for f in (1, -1):
        for z in (0.30, 1.72):
            slat(s, (BX - 0.060, f * 0.99, z), Y, (-1, 0, 0), 0.92, 0.085, 0.024, "k_back", jag=0.008)


def door(s):
    """The keeper's door in the back"""
    x = BX - 0.052
    s.density = 0.95
    for f in (1, -1):
        s.box((0.075, 0.075, 2.03), (x + 0.010, f * 0.455, 1.085), "k_red", bevel=0.007)
    s.box((0.085, 0.995, 0.085), (x + 0.008, 0, 2.105), "k_red", bevel=0.007)
    n = 6
    for k in range(n):
        slat(s, (x, -0.41 + 0.82 / n * (k + 0.5), 1.075), Z, (-1, 0, 0), 1.93, 0.82 / n - 0.004, 0.030, "k_teal", jag=0.002)
    for z in (0.36, 1.78):
        slat(s, (x - 0.022, 0, z), Y, (-1, 0, 0), 0.76, 0.105, 0.022, "k_teal", jag=0.003)
        for y in (-0.31, -0.03, 0.31):
            screws(s, [(x - 0.022, y, z + 0.02), (x - 0.022, y + 0.05, z - 0.02)], (-1, 0, 0), 0.007)
    d = Vector((0, 0.62, 1.29))
    slat(s, (x - 0.022, 0, 1.07), d, (-1, 0, 0), 1.31, 0.10, 0.022, "k_teal")
    for z in (0.36, 1.78):                                                        # strap hinges on the +y side
        s.box((0.006, 0.34, 0.038), (x - 0.027, 0.27, z), "k_iron", bevel=0.002)
        s.cyl(0.012, 0.075, (x - 0.026, 0.425, z), "k_iron", segs=8)
        screws(s, [(x - 0.030, 0.14 + 0.08 * i, z) for i in range(3)], (-1, 0, 0), 0.008)
    s.tube([(x - 0.020, -0.335, 1.02), (x - 0.065, -0.335, 1.03), (x - 0.065, -0.335, 1.17), (x - 0.020, -0.335, 1.18)], 0.008, "k_steel", segs=6, smooth_path=2)
    s.box((0.010, 0.05, 0.12), (x - 0.003, -0.335, 0.92), "k_iron", bevel=0.002)
    s.cyl(0.010, 0.006, (x - 0.010, -0.335, 0.935), "black_rubber", rot=(0, PI / 2, 0), segs=8)
    s.box((0.13, 0.90, 0.10), (x - 0.045, 0, 0.055), "concrete", bevel=0.012, segs=2)
    # its lamp: a little enamel hood on a bent pipe
    bx, by, bz = BACK_LAMP
    s.density = 1.2
    s.cyl(0.036, 0.012, (BX - 0.105, 0, 2.115), "k_pipe", rot=(0, PI / 2, 0), segs=12)
    s.tube([(BX - 0.10, 0, 2.115), (bx + 0.03, 0, 2.130), (bx, 0, 2.118), (bx, 0, bz + 0.055)], 0.009, "k_pipe", segs=6, smooth_path=3)
    s.lathe([(0.016, 0.065), (0.022, 0.060), (0.050, 0.036), (0.070, 0.0), (0.067, 0.001), (0.047, 0.032), (0.0, 0.050)], (bx, 0, bz - 0.003), "k_shade", segs=14)


def front(s):
    """The painted wall under the counter, the counter, the frame of the opening"""
    x = FX + 0.050
    s.density = 1.05
    s.box((0.05, 2 * WY - 0.10, 0.12), (x - 0.022, 0, 0.14), "k_red", bevel=0.007)
    s.box((0.05, 2 * WY - 0.10, 0.10), (x - 0.022, 0, 0.945), "k_red", bevel=0.007)
    cuts = (-1.45, -0.50, 0.50, 1.45)
    for y in (-0.50, 0.50):
        s.box((0.05, 0.09, 0.70), (x - 0.021, y, 0.545), "k_red", bevel=0.007)
        screws(s, [(x + 0.005, y, z) for z in (0.24, 0.85)], X, 0.009)
    for a, b in zip(cuts, cuts[1:]):
        a, b = a + (0.045 if a > -1.4 else 0), b - (0.045 if b < 1.4 else 0)
        n = round((b - a) / 0.115)
        w = (b - a) / n
        for k in range(n):
            y = a + w * (k + 0.5)
            slat(s, (x - 0.024 + s.u(-0.0015, 0.0015), y, 0.545), Z, X, 0.71, w - s.u(0.002, 0.005), 0.02, "k_teal", jag=0.002)
        for y0, y1 in ((a, a + 0.018), (b - 0.018, b)):                             # thin mouldings in the corners of the panels
            s.box((0.014, 0.016, 0.69), (x - 0.018, (y0 + y1) / 2, 0.545), "k_cream", bevel=0.004)
        for z in (0.207, 0.888):
            s.box((0.014, b - a - 0.036, 0.016), (x - 0.018, (a + b) / 2, z), "k_cream", bevel=0.004)
    s.density = 0.9
    s.box((0.004, 2 * WY - 0.06, 0.135), (x + 0.006, 0, 0.145), "k_kick", bevel=0.001, warp=0.002, cuts=8)      # kicked tin
    screws(s, [(x + 0.008, -1.40 + 0.28 * i, z) for i in range(11) for z in (0.095, 0.195)], X, 0.006, "k_steel")
    # brackets
    s.density = 1.1
    prof = [(0, 0), (0.300, 0), (0.300, -0.038), (0.262, -0.052), (0.215, -0.060), (0.170, -0.085), (0.135, -0.125), (0.112, -0.172), (0.095, -0.205), (0.060, -0.225), (0.050, -0.262), (0.030, -0.290), (0, -0.295)]
    for y in (-1.38, -0.50, 0.50, 1.38):
        with s.at((x - 0.002, y, 0.992)):
            s.prism(prof, 0.062, "k_red", rot=kitchen.TO_Y, bevel=0.006)
            for f in (1, -1):
                s.lathe([(0.030, 0.0), (0.030, 0.006), (0.020, 0.011), (0.0, 0.012)], (0.072, f * 0.031, -0.090), "k_sun", rot=(-f * PI / 2, 0, 0), segs=10)
    # counter
    s.density = 1.55
    for x0, x1, L in ((0.340, 0.537, 2.92), (0.541, 0.742, 2.92), (0.746, 0.942, 2.95)):
        s.box((x1 - x0, L, 0.046), ((x0 + x1) / 2, 0, SILL - 0.023), "k_counter", bevel=0.005, segs=2, warp=0.0012, cuts=5)
    s.density = 1.3
    s.box((0.005, 2.965, 0.056), (0.9455, 0, SILL - 0.026), "k_edge", bevel=0.0015, warp=0.0010, cuts=9)
    s.box((0.036, 2.965, 0.004), (0.930, 0, SILL + 0.0012), "k_edge", bevel=0.0012)
    for f in (1, -1):
        s.box((0.40, 0.005, 0.056), (0.745, f * 1.4785, SILL - 0.026), "k_edge", bevel=0.0015)
    screws(s, [(0.930, -1.40 + 0.28 * i, SILL + 0.003) for i in range(11)], Z, 0.0055, "k_steel", 6)
    screws(s, [(0.948, -1.40 + 0.28 * i, SILL - 0.028) for i in range(11)], X, 0.0055, "k_steel", 6)
    # opening: its posts, casing, the steel rails of the curtain
    s.density = 1.1
    for f in (1, -1):
        s.box((0.095, 0.085, 1.40), (FX, f * 1.345, 1.74), "k_red", bevel=0.007)
        s.box((0.030, 0.150, 1.035), (x + 0.006, f * 1.376, 1.5575), "k_cream", bevel=0.007, segs=2)
        s.box((0.012, 0.030, 1.035), (x + 0.021, f * 1.318, 1.5575), "k_red", bevel=0.004)
        screws(s, [(x + 0.021, f * 1.40, z) for z in (1.12, 1.55, 1.98)], X, 0.007)
        for dx in (0.0265, -0.0265):
            s.box((0.004, 0.078, TOP - SILL), (0.56 + dx, f * 1.264, (TOP + SILL) / 2), "k_steel", bevel=0.001)
        s.box((0.050, 0.004, TOP - SILL), (0.56, f * 1.301, (TOP + SILL) / 2), "k_steel", bevel=0)
        screws(s, [(0.589, f * 1.285, z) for z in (1.10, 1.40, 1.72, 2.01)], X, 0.006, "k_iron")
    # box of the curtain, and the painted fascia before it
    s.density = 0.7
    sweep(s, [(0.600, 2.37), (0.460, 2.37), (0.405, 2.32), (0.378, 2.24), (0.378, 2.085), (0.392, TOP), (0.600, TOP)], -1.36, 1.36, "k_zinc", bevel=0.004)
    s.density = 1.1
    for z, h in ((2.155, 0.150), (2.315, 0.160)):
        s.box((0.030, 3.10, h), (x + 0.012, 0, z), "k_teal", bevel=0.005, warp=0.001, cuts=4)
    for z, h, d in ((2.075, 0.040, 0.050), (2.418, 0.050, 0.060)):
        s.box((d, 3.14, h), (x + d / 2 - 0.003, 0, z), "k_red", bevel=0.010, segs=2)
    screws(s, [(x + 0.027, y, z) for y in (-1.46, -0.40, 0.40, 1.46) for z in (2.12, 2.19, 2.28, 2.35)], X, 0.007)


def arch(y):
    """Upper edge of the front board"""
    y = abs(y)
    return 2.985 if y > 1.30 else 3.055 + 0.315 * cos(PI / 2 * y / 1.30) ** 0.85


def parapet(s):
    s.density = 1.0
    n, w, x = 27, 3.24 / 27, 0.618
    for k in range(n):
        y0, y1 = -1.62 + w * k, -1.62 + w * (k + 1)
        ym = (y0 + y1) / 2
        e = 0.0
        zm = arch(ym)
        near = [arch(max(min(q, 1.2999), -1.2999)) if abs(ym) < 1.30 else 2.985 for q in (y0 + e, y1 - e)]
        z0 = 2.445
        slat(s, (x + s.u(-0.0015, 0.0015), ym, (z0 + zm) / 2), Z, X, zm - z0, w, 0.022, "k_cream", cut=(near[1] - zm, near[0] - zm), back=True)
    # its cap: a moulding that follows the arch, and one on each shoulder
    s.density = 1.1
    sec = [(-0.045, 0.0), (-0.045, 0.030), (0.035, 0.036), (0.052, 0.024), (0.052, 0.006), (0.030, -0.012), (0.030, -0.030), (-0.045, -0.030)]
    pts = [-1.30 + 2.60 * i / 22 for i in range(23)]
    rings = []
    for i, y in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, 22)]
        d = Vector((0, b - a, arch(b * 0.9999) - arch(a * 0.9999))).normalized()
        nn = Vector((0, -d.z, d.y))
        rings.append([Vector((x + q, y, arch(y * 0.9999))) + nn * h for q, h in sec])
    s.loft(rings, "k_red", smooth=False)
    for f in (1, -1):
        s.loft([[Vector((x + q, f * y, 2.985 + h)) for q, h in sec] for y in (1.255, 1.665)], "k_red", smooth=False)
        s.box((0.085, 0.09, 0.135), (x - 0.002, f * 1.285, 3.020), "k_red", bevel=0.010, segs=2)
        s.lathe([(0.0, 0.0), (0.034, 0.0), (0.038, 0.010), (0.022, 0.020), (0.020, 0.030), (0.046, 0.055), (0.052, 0.080), (0.040, 0.108), (0.014, 0.125), (0.010, 0.142), (0.0, 0.150)], (x, f * 1.60, 3.018), "k_sun", segs=14)
    # half a sun over the sign
    s.density = 1.3
    zc = 3.118
    s.lathe([(0.0, 0.024), (0.040, 0.022), (0.066, 0.012), (0.074, 0.0)], (x + 0.002, 0, zc), "k_sun", rot=(0, PI / 2, 0), segs=20)
    for i in range(9):
        a = PI * (i + 0.5) / 9
        L = 0.105 if i % 2 else 0.078
        with s.at((x + 0.002, 0, zc), RX(a - PI / 2)):
            r0 = 0.088
            s.loft([[(0.0, -0.014, r0), (0.014, 0, r0), (0.0, 0.014, r0)], [(0.0, -0.011, r0 + L * 0.6), (0.011, 0, r0 + L * 0.6), (0.0, 0.011, r0 + L * 0.6)], [(0, -0.001, r0 + L), (0.002, 0, r0 + L), (0, 0.001, r0 + L)]],
                   "k_sun" if i % 2 else "k_red", smooth=False)
    # behind: studs, struts down to the roof
    s.density = 0.45
    for y in (-1.45, -0.72, 0.0, 0.72, 1.45):
        z1 = arch(y) - 0.10
        s.box((0.05, 0.07, z1 - 2.40), (x - 0.048, y, (z1 + 2.40) / 2), "q_post", bevel=0.005)
        if abs(y) > 0.1:
            s.beam((x - 0.06, y, z1 - 0.12), (0.10, y, zr(0.10) + 0.03), 0.045, 0.045, "q_post", up=Y, bevel=0.004)
    for z in (2.62, 2.92):
        s.box((0.022, 3.10, 0.08), (x - 0.033, 0, z), "q_post", bevel=0.004)


# letters drawn as outlines on a square whose height is 1; heavy strokes, a little wider at their feet
GLYPH = {
    "K": (0.92, [(0, 0), (0.27, 0), (0.255, 0.33), (0.345, 0.435), (0.605, 0), (0.92, 0), (0.525, 0.640), (0.880, 1), (0.545, 1), (0.255, 0.660), (0.27, 1), (0, 1)], None),
    "A": (1.00, [(0, 0), (0.27, 0), (0.325, 0.185), (0.675, 0.185), (0.73, 0), (1.0, 0), (0.655, 1), (0.345, 1)], [(0.390, 0.385), (0.610, 0.385), (0.500, 0.745)]),
    "N": (0.93, [(0, 0), (0.26, 0), (0.248, 0.575), (0.650, 0), (0.93, 0), (0.93, 1), (0.67, 1), (0.682, 0.425), (0.280, 1), (0, 1)], None),
    "T": (0.88, [(0.295, 0), (0.585, 0), (0.572, 0.755), (0.865, 0.735), (0.88, 1), (0, 1), (0.015, 0.735), (0.308, 0.755)], None),
    "İ": (0.28, [(0, 0), (0.28, 0), (0.265, 0.5), (0.28, 1), (0, 1), (0.015, 0.5)], None),
}


def grow(pts, d):
    """The outline moved outwards by d (counter-clockwise outlines)"""
    out, n = [], len(pts)
    for i in range(n):
        a, b, c = (Vector((*pts[(i + k) % n], 0)) for k in (-1, 0, 1))
        e, f = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((e.y, -e.x, 0)), Vector((f.y, -f.x, 0))
        m = (n1 + n2).normalized()
        q = b + m * (d / max(0.45, m.dot(n1)))
        out.append((q.x, q.y))
    return out


def letters():
    """[(outline, hole)] in metres round the middle of the sign: y to the right, z up"""
    h, gap, out, x = 0.300, 0.060, [], 0.0
    for ch in "KANTİN":
        w, o, hole = GLYPH[ch]
        P = lambda q: [(x + a * h, b * h) for a, b in q]
        out.append((P(o), P(hole) if hole else None))
        if ch == "İ":
            out.append((P([(0.14 + 0.155 * cos(2 * PI * k / 12), 1.215 + 0.155 * sin(2 * PI * k / 12)) for k in range(12)]), None))
        x += w * h + gap
    wide = x - gap
    return [([(a - wide / 2, b - h / 2 - 0.030) for a, b in o], [(a - wide / 2, b - h / 2 - 0.030) for a, b in g] if g else None) for o, g in out], wide


def letter_mesh(t, outline, hole, x0, x1, faces="both"):
    """A letter standing between x0 (back, open) and x1 (front)"""
    from mathutils.geometry import tessellate_polygon
    loops = [outline] + ([hole] if hole else [])
    V = [[Vector((x1, a, b)) for a, b in lp] for lp in loops]
    flat = [t.verts.new(v) for lp in V for v in lp]
    for tri in tessellate_polygon([[Vector((v.y, v.z, 0)) for v in lp] for lp in V]):
        f = t.faces.new([flat[i] for i in tri])
        f.normal_update()
        if f.normal.x < 0:
            f.normal_flip()
    if faces == "front":
        return
    i0 = 0
    for lp in V:
        lo = [t.verts.new((x0, v.y, v.z)) for v in lp]
        for i in range(len(lp)):
            j = (i + 1) % len(lp)
            t.faces.new((flat[i0 + i], lo[i], lo[j], flat[i0 + j]))
        i0 += len(lp)


BULBS = [(y, z) for z in (2.500, 3.090) for y in [-1.17 + 2.34 * i / 17 for i in range(18)]] + [(y, z) for y in (-1.17, 1.17) for z in (2.6475, 2.795, 2.9425)]
DEAD = (3, 22, 29)                                                                 # nobody has changed these


def sign(s):
    x, zc = SIGN
    zc = 2.795
    s.density = 1.35
    for k in range(4):
        s.box((0.026, 2.32, 0.140), (x - 0.013 + s.u(-0.001, 0.001), 0, zc - 0.2145 + 0.143 * k), "k_sign", bevel=0.004)
    for f in (1, -1):
        s.box((0.055, 2.42, 0.060), (x - 0.006, 0, zc + f * 0.295), "k_red", bevel=0.010, segs=2)
        s.box((0.055, 0.060, 0.54), (x - 0.006, f * 1.17, zc), "k_red", bevel=0.010, segs=2)
        s.box((0.012, 2.27, 0.012), (x + 0.006, 0, zc + f * 0.259), "i_brass", bevel=0.003)
        s.box((0.012, 0.012, 0.506), (x + 0.006, f * 1.134, zc), "i_brass", bevel=0.003)
    for y, z in BULBS:
        s.lathe([(0.0155, 0.0), (0.0155, 0.010), (0.011, 0.012)], (x + 0.0205, y, z), "k_iron", rot=(0, PI / 2, 0), segs=9)
    s.density = 1.5
    for o, hole in letters()[0]:
        t = bmesh.new()
        letter_mesh(t, [(a, b + zc) for a, b in o], [(a, b + zc) for a, b in hole] if hole else None, x + 0.004, x + 0.044)
        n0 = len(s.bm.faces)
        s.add(t, "k_letter")
        s.bm.faces.ensure_lookup_table()
        for f in s.bm.faces[n0:]:
            f[s.td] = s.density * 0.8


def awning(s):
    x0, z0, x1, z1, half = 0.672, 2.440, 1.500, 2.150, 1.60
    s.density = 0.95
    s.box((0.045, 2 * half + 0.06, 0.055), (x0, 0, z0 + 0.012), "k_red", bevel=0.007)

    def cloth(u, v):
        y = (2 * u - 1) * half
        sag = 0.030 * abs(sin(PI * (y + half) / (half / 2))) * sin(PI * min(1.0, v * 0.96 + 0.04)) + 0.006 * sin(y * 9.0 + v * 4)
        return x0 + 0.02 + (x1 - x0 - 0.02) * v, y, z0 + 0.036 + (z1 - z0 - 0.012) * v - sag

    s.shell(cloth, 48, 7, 0.0035, "k_cloth")
    n = 16

    def valance(u, v):
        y = (2 * u - 1) * half
        q = (u * n) % 1.0
        drop = 0.105 + 0.062 * abs(sin(PI * q)) ** 0.8
        wind = 0.012 * sin(y * 7.0 + 0.6) + 0.007 * sin(y * 19.0)
        return x1 + 0.016 + 0.014 * sin(PI * v) + wind * v, y, z1 + 0.024 - drop * v

    s.shell(valance, n * 6, 2, 0.0035, "k_cloth")
    s.density = 0.7
    s.tube([(x1, -half - 0.03, z1), (x1, half + 0.03, z1)], 0.015, "k_pipe", segs=8)
    for y in [-half + half / 2 * k for k in range(5)]:
        s.tube([(x0 + 0.01, y, z0 + 0.004), (x1, y, z1 + 0.004)], 0.010, "k_pipe", segs=6)
        s.cyl(0.018, 0.028, (x1, y, z1), "k_iron", rot=(PI / 2, 0, 0), segs=8)
    for f in (1, -1):
        y = f * (half - 0.045)
        a, b = Vector((0.622, y, 1.815)), Vector((x1 - 0.03, y, z1 - 0.012))
        s.tube([a, b], 0.011, "k_pipe", segs=6)
        s.box((0.012, 0.060, 0.110), (0.612, y, 1.815), "k_iron", bevel=0.002)
        screws(s, [(0.618, y, 1.815 + q) for q in (-0.036, 0.036)], X, 0.008)
        s.cyl(0.017, 0.030, a, "k_iron", rot=(PI / 2, 0, 0), segs=8)
        m = a.lerp(b, 0.42)
        s.tube([m, Vector((0.640, y, 2.27))], 0.007, "k_pipe", segs=5)


def lamps(s):
    """Three enamel shades over the counter; their bulbs are in glow()"""
    s.density = 1.3
    for x, y, z in LAMPS:
        s.cyl(0.048, 0.014, (0.638, y, 2.215), "k_pipe", rot=(0, PI / 2, 0), segs=14, bevel=0.003)
        screws(s, [(0.646, y + 0.032 * cos(a), 2.215 + 0.032 * sin(a)) for a in (0.5, 2.6, 4.7)], X, 0.005)
        s.tube([(0.640, y, 2.215), (0.745, y, 2.268), (0.860, y, 2.290), (x - 0.004, y, 2.262), (x, y, 2.215)], 0.0115, "k_pipe", segs=8, smooth_path=3)
        z0 = 2.060
        s.lathe([(0.0, 0.168), (0.020, 0.168), (0.026, 0.160), (0.026, 0.130), (0.036, 0.122), (0.060, 0.108), (0.105, 0.070), (0.134, 0.022), (0.146, 0.004), (0.146, 0.0)], (x, y, z0), "k_shade", segs=22)
        s.lathe([(0.146, 0.0), (0.1425, 0.0005), (0.130, 0.020), (0.100, 0.066), (0.055, 0.100), (0.0, 0.106)], (x, y, z0), "k_shade_in", segs=22)
        s.cyl(0.020, 0.034, (x, y, z0 + 0.088), "i_brass", segs=10)


def roof(s):
    s.density = 0.5
    for y in (-1.62, -0.81, 0.0, 0.81, 1.62):                                       # rafters, their tails show at the back
        s.beam((FX + 0.02, y, zr(FX + 0.02) - 0.045), (-1.235, y, zr(-1.235) - 0.045), 0.05, 0.085, "q_post", bevel=0.005)
    s.box((0.035, 3.40, 0.10), (-1.250, 0, zr(-1.25) - 0.050), "k_red", bevel=0.005)
    s.density = 0.75
    tilt = math.atan(SLOPE)
    x0, x1 = -1.315, 0.597
    for k, (y, m) in enumerate(((-1.29, "k_zinc"), (-0.43, "k_tin_red"), (0.43, "k_zinc"), (1.29, "q_rust"))):
        bend = 0.012 if k in (0, 3) else 0.004

        def tin(u, v, y=y, k=k, bend=bend):
            x, q = x0 + (x1 - x0) * v, (u - 0.5) * 0.93
            return x, y + q, zr(x) + 0.018 + 0.005 * (k % 2) + 0.0145 * cos(2 * PI * q / 0.1033) + bend * (1 - v) ** 3 * sin(5 * u + 3 * k)
        s.shell(tin, 54, 3, 0.0015, m)
        for px in (-1.18, -0.55, 0.10):
            for q in (-2.5, -0.5, 1.5, 3.5):
                yy = y + q * 0.1033
                s.rivet((px, yy, zr(px) + 0.036 + 0.005 * (k % 2)), (-SLOPE, 0, 1), 0.011, "k_iron", segs=5)
    for f in (1, -1):
        s.beam((0.59, f * 1.775, zr(0.59) - 0.020), (-1.31, f * 1.775, zr(-1.31) - 0.020), 0.022, 0.115, "k_red", bevel=0.005)
    s.shell(lambda u, v: ((0.595, 0, 0.115), (0.560, 0, 0.040), (0.440, 0, 0.026))[round(v * 2)][0:1] + ((2 * u - 1) * 1.72, zr(0.5) + (0.115, 0.045, 0.030)[round(v * 2)]), 12, 2, 0.002, "k_zinc")
    # what keeps the tin down, and the chimney of the tea kettle
    for x, y, a in ((-0.72, -1.02, 0.12), (-0.98, 0.52, -0.2)):
        with s.at((x, y, zr(x) + 0.032), RY(-tilt) @ RZ(a)):
            s.cinder()
    s.tube([(-0.62 + 0.24 * cos(a), -0.12 + 0.24 * sin(a), zr(-0.62 + 0.24 * cos(a)) + 0.105) for a in [2 * PI * k / 16 for k in range(16)]], 0.073, "black_rubber", segs=8, closed=True)
    cx, cy = -0.66, 0.98
    s.density = 0.8
    s.lathe([(0.130, 0.0), (0.125, 0.012), (0.066, 0.050), (0.058, 0.060)], (cx, cy, zr(cx) + 0.012), "k_zinc", segs=14)
    s.cyl(0.056, 0.74, (cx, cy, zr(cx) + 0.38), "k_zinc", segs=14, cap=False)
    s.lathe([(0.060, 0.0), (0.063, 0.006), (0.060, 0.012)], (cx, cy, zr(cx) + 0.42), "k_iron", segs=14)
    z = zr(cx) + 0.75
    for k in range(3):
        a = 2 * PI * k / 3
        s.tube([(cx + 0.052 * cos(a), cy + 0.052 * sin(a), z - 0.05), (cx + 0.058 * cos(a), cy + 0.058 * sin(a), z + 0.075)], 0.004, "k_iron", segs=4)
    s.lathe([(0.0, 0.075), (0.012, 0.072), (0.115, 0.0), (0.118, -0.004), (0.110, -0.002), (0.0, 0.062)], (cx, cy, z + 0.065), "k_tin_red", rot=(0.05, 0.03, 0), segs=16)
    for q in ((0.18, 1.52), (-1.10, 1.50), (-0.55, 0.42)):
        s.tube([(cx, cy, zr(cx) + 0.43), (q[0], q[1], zr(q[0]) + 0.03)], 0.0022, "k_iron", segs=3)
    # gutter with its brackets, the pipe down into the barrel
    gx, gz = -1.372, zr(-1.31) - 0.018
    r = 0.056
    s.shell(lambda u, v: (gx - r * cos(PI * u), (2 * v - 1) * 1.80, gz - r * sin(PI * u) - 0.012 * v), 8, 4, 0.003, "k_zinc")
    for f in (1, -1):
        s.prism([(r * cos(PI + PI * k / 8), r * sin(PI + PI * k / 8)) for k in range(9)], 0.003, "k_zinc", (gx, f * 1.80, gz - (0.012 if f > 0 else 0)), kitchen.TO_Y)
    for y in (-1.62, -0.81, 0.0, 0.81, 1.62):
        zz = gz - 0.012 * (y / 1.8 + 1) / 2
        s.tube([(gx - 0.058, y, zz + 0.010)] + [(gx - 0.0605 * cos(a), y, zz - 0.0605 * sin(a)) for a in [PI * k / 5 for k in range(1, 5)]] + [(gx + 0.075, y, zz + 0.012), (-1.262, y, zz - 0.02)], 0.006, "k_iron", segs=4)
    P = [(gx, 1.70, gz - 0.055), (gx, 1.70, gz - 0.13), (-1.20, 1.70, gz - 0.27), (-1.060, 1.665, gz - 0.42), (-1.045, 1.655, 1.10), (-1.045, 1.655, 0.985), (-0.985, 1.700, 0.905), (-0.93, 1.745, 0.868)]
    s.tube(P, 0.031, "k_zinc", segs=10, smooth_path=3)
    for z in (1.62, 1.14):
        s.lathe([(0.033, -0.012), (0.037, -0.010), (0.037, 0.010), (0.033, 0.012)], (-1.047, 1.657, z), "k_iron", segs=10)
        s.box((0.05, 0.12, 0.014), (-1.010, 1.60, z), "k_iron", bevel=0.002)


def deck(s):
    """The step the customers stand on"""
    top, x0, x1, half = 0.080, 1.035, 2.200, 1.40
    s.density = 1.05
    n = 8
    w = (x1 - x0) / n
    for k in range(n):
        x = x0 + w * (k + 0.5)
        slat(s, (x, s.u(-0.008, 0.008), top + s.u(-0.002, 0.002)), Y, Z, 2 * half, w - s.u(0.006, 0.011), 0.034, "k_deck", bev=0.007, jag=0.010, side=0.35)
        for y in (-1.26, -0.43, 0.43, 1.26):
            for q in (-0.036, 0.036):
                s.nail((x + q + s.u(-0.006, 0.006), y + s.u(-0.02, 0.02), top + 0.001), r=0.008, mat="k_iron")
    s.density = 0.5
    for y in (-1.26, -0.43, 0.43, 1.26):
        s.box((x1 - x0 - 0.05, 0.09, 0.34), ((x0 + x1) / 2, y, top - 0.036 - 0.17), "q_post", bevel=0.006)
    s.density = 0.9
    s.box((0.030, 2 * half + 0.03, 0.150), (x1 + 0.012, 0, top - 0.085), "k_deck", bevel=0.007, warp=0.002, cuts=4)
    s.box((0.036, 2 * half + 0.03, 0.005), (x1 + 0.006, 0, top + 0.0005), "k_edge", bevel=0.0015)       # the worn iron on its edge
    screws(s, [(x1 + 0.006, -1.32 + 0.33 * i, top + 0.0025) for i in range(9)], Z, 0.007, "k_steel")
    for f in (1, -1):
        s.box((x1 - x0, 0.028, 0.150), ((x0 + x1) / 2, f * (half + 0.004), top - 0.085), "k_deck", bevel=0.007)


def crate(s, L, W, H, mat, rows=3):
    """An open crate, boards seen from both sides; stands on z = 0"""
    h = H / rows
    for sx in (1, -1):
        for sy in (1, -1):
            s.box((0.028, 0.028, H - 0.004), (sx * (L / 2 - 0.026), sy * (W / 2 - 0.026), H / 2), mat, bevel=0)
    for i in range(rows):
        z = h * (i + 0.5)
        for f in (1, -1):
            slat(s, (0, f * W / 2, z), X, (0, f, 0), L, h * s.u(0.74, 0.86), 0.011, mat, bev=0.003, back=True, jag=0.003)
            slat(s, (f * L / 2, 0, z), Y, (f, 0, 0), W - 0.024, h * s.u(0.74, 0.86), 0.011, mat, bev=0.003, back=True)
            screws(s, [(e * (L / 2 - 0.024), f * (W / 2 + 0.001), z) for e in (1, -1)], (0, f, 0), 0.005, segs=4)
    for i in range(4):
        slat(s, (0, -W / 2 + W / 4 * (i + 0.5), 0.012), X, Z, L - 0.03, W / 4 * 0.86, 0.011, mat, bev=0.002)


def bottles(s, xs, ys, z, skip=(), mats=("glass_green", "g_glass")):
    for i, x in enumerate(xs):
        for j, y in enumerate(ys):
            if (i, j) not in skip:
                s.lathe([(0.032, 0.02), (0.032, 0.125), (0.014, 0.180), (0.013, 0.212), (0.016, 0.214), (0.016, 0.224), (0.009, 0.224), (0.0, 0.215)], (x, y, z), mats[(i * 3 + j) % len(mats)], segs=9)


def plant(s, r, h, n=20, blooms=4, seed=0.0):
    """Geranium: round leaves on stalks, heads of red flowers. Its soil is at z = 0"""
    for i in range(n):
        a, q = i * 2.399 + seed, 0.35 + 0.65 * (i / n)
        z = h * (0.95 - 0.70 * q) + s.u(-0.02, 0.03)
        p = Vector((r * q * cos(a), r * q * sin(a), z))
        d = s.u(0.036, 0.052)
        out = Vector((cos(a) * q, sin(a) * q, 1.1)).normalized()
        M = Matrix.Translation(p) @ Z.rotation_difference(out).to_matrix().to_4x4() @ RZ(s.u(0, 6))

        def leaf(u, v, d=d):
            t, e = 2 * PI * u * 0.93, v
            k = d * e * (1 + 0.10 * cos(7 * t))
            return k * cos(t), k * sin(t), 0.35 * d * e * e - 0.004 + 0.10 * d * e * sin(3 * t)
        s.shell(leaf, 8, 1, 0.0025, "k_leaf", rot=M)
        if i % 2 == 0:
            s.tube([(0.2 * p.x, 0.2 * p.y, 0), (0.75 * p.x, 0.75 * p.y, 0.6 * z), tuple(p)], 0.004, "k_leaf", segs=3)
    for i in range(blooms):
        a, q = i * 2.4 + 0.7 + seed, 0.25 + 0.5 * ((i * 0.618) % 1)
        c = Vector((r * q * cos(a), r * q * sin(a), h * (1.08 + 0.16 * ((i * 0.37) % 1))))
        s.tube([(0.3 * c.x, 0.3 * c.y, 0.4 * h), tuple(c)], 0.0035, "k_leaf", segs=3)
        for k in range(8):
            t = k * 2.4
            e = 0.030 * math.sqrt((k + 0.4) / 8)
            s.lump(0.0165, c + Vector((e * cos(t), e * sin(t), 0.016 - 14 * e * e)), "k_bloom", sub=0, rough=0.25)


def oil_tin(s, w, h, mat="k_oil"):
    """A big tin that held oil, now a flower pot: pressed frame on its sides, open above"""
    b = w / 2
    s.loft([[(e * (b - k), f * (b - k), z) for e, f in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for k, z in ((0.004, 0), (0, 0.006), (0, h - 0.006), (-0.004, h), (0.004, h), (0.006, h - 0.05))], mat, smooth=False)
    s.box((w - 0.014, w - 0.014, 0.02), (0, 0, h - 0.045), "k_soil", bevel=0)
    for a in range(4):
        with s.at((0, 0, 0), RZ(a * PI / 2)):
            for z in (0.05, h - 0.06):
                s.box((0.004, w * 0.80, 0.008), (b + 0.001, 0, z), mat, bevel=0.0015)


def around(s):
    """What stands round the hut"""
    s.density = 1.0
    # left of the customer: bin, gas bottle, crates
    with s.at((0.880, -1.780, 0)):
        r, h = 0.172, 0.50
        s.lathe([(0.0, 0.02), (r * 0.80, 0.02), (r * 0.82, 0.0), (r * 0.85, 0.004), (r * 0.93, h * 0.46), (r * 0.955, h * 0.48), (r * 0.95, h * 0.51), (r, h), (r + 0.007, h + 0.004), (r - 0.004, h)], (0, 0, 0), "k_zinc", segs=18)
        for k in range(12):
            a = 2 * PI * k / 12
            s.beam((r * 0.87 * cos(a), r * 0.87 * sin(a), 0.04), (r * 0.985 * cos(a), r * 0.985 * sin(a), h - 0.03), 0.018, 0.010, "k_zinc", up=(cos(a), sin(a), 0), bevel=0)
        with s.at((0.012, 0.0, h + 0.004), (0.10, -0.06, 0)):
            s.lathe([(r + 0.012, -0.022), (r + 0.014, 0.0), (r * 0.9, 0.016), (r * 0.45, 0.036), (0, 0.042)], (0, 0, 0), "k_zinc", segs=18)
            s.tube([(-0.045, 0, 0.034), (-0.040, 0, 0.070), (0.040, 0, 0.070), (0.045, 0, 0.034)], 0.007, "k_iron", segs=5, smooth_path=2)
        for f in (1, -1):
            s.tube([(-0.05, f * r * 0.96, h * 0.80), (-0.045, f * (r + 0.035), h * 0.80), (0.045, f * (r + 0.035), h * 0.80), (0.05, f * r * 0.96, h * 0.80)], 0.006, "k_iron", segs=5, smooth_path=2)
    gx, gy = 0.300, -1.760
    s.box((0.36, 0.36, 0.10), (gx, gy, 0.0), "concrete", rot=(0, 0, 0.06), bevel=0.012)
    with s.at((gx, gy, 0.05)):
        r = 0.148
        s.lathe([(0.0, 0.02), (r * 0.86, 0.02), (r * 0.86, 0.0), (r * 0.90, 0.0), (r * 0.90, 0.045), (r * 0.98, 0.065), (r, 0.10), (r, 0.245), (r * 1.012, 0.250), (r * 1.012, 0.258), (r, 0.263), (r, 0.425), (r * 0.93, 0.475), (r * 0.70, 0.520), (r * 0.30, 0.542), (0.0, 0.545)],
                (0, 0, 0), "k_gas", segs=20)
        for k in range(3):
            a = 2 * PI * k / 3 + 0.4
            s.beam((r * 0.62 * cos(a), r * 0.62 * sin(a), 0.515), (r * 0.62 * cos(a), r * 0.62 * sin(a), 0.625), 0.040, 0.006, "k_gas", up=(cos(a), sin(a), 0), bevel=0.001)
        s.tube(ring(r * 0.63, 16, 0.628), 0.009, "k_gas", segs=6, closed=True)
        s.cyl(0.018, 0.05, (0, 0, 0.565), "i_brass", segs=10)
        s.lathe([(0.0, 0.0), (0.030, 0.0), (0.034, 0.010), (0.030, 0.022), (0.010, 0.026), (0.0, 0.026)], (0, 0, 0.592), "k_iron", segs=12)
    s.tube([(gx, gy + 0.03, 0.638), (gx + 0.01, gy + 0.13, 0.665), (gx - 0.04, gy + 0.19, 0.60), (gx - 0.10, gy + 0.215, 0.56)], 0.009, "hose", segs=6, smooth_path=4)
    s.box((0.05, 0.012, 0.05), (gx - 0.10, -1.541, 0.56), "k_iron", bevel=0.002)
    s.tube([(gx - 0.17, -1.535, 0.40), (gx - 0.155, gy - 0.02, 0.385), (gx - 0.10, gy - 0.118, 0.38), (gx, gy - 0.156, 0.378), (gx + 0.10, gy - 0.118, 0.38), (gx + 0.155, gy - 0.02, 0.385), (gx + 0.17, -1.535, 0.40)], 0.0055, "k_iron", segs=5, smooth_path=2)
    for (x, y, z, a), mat in (((-0.480, -1.775, 0, 0.05), "q_bin"), ((-0.470, -1.765, 0.285, -0.07), "k_bare")):
        with s.at((x, y, z), RZ(a)):
            crate(s, 0.50, 0.36, 0.28, mat)
    with s.at((-0.470, -1.765, 0.285), RZ(-0.07)):
        bottles(s, (-0.17, -0.06, 0.05, 0.16), (-0.09, 0.01, 0.10), 0.0, {(1, 0), (2, 2), (3, 0), (0, 1)})
    # right of him: flowers, crates of a drinks firm with empties, the broom, the barrel under the pipe
    with s.at((0.860, 1.760, 0.0), RZ(0.25)):
        oil_tin(s, 0.245, 0.34)
        with s.at((0, 0, 0.30)):
            plant(s, 0.21, 0.27, 24, 6, 0.3)
    with s.at((1.075, 1.560, 0.0), RZ(-0.2)):
        s.lathe([(0.0, 0.0), (0.062, 0.0), (0.082, 0.120), (0.092, 0.122), (0.092, 0.148), (0.082, 0.148), (0.078, 0.128), (0.0, 0.126)], (0, 0, 0), "k_pot", segs=14)
        with s.at((0, 0, 0.125)):
            plant(s, 0.12, 0.18, 12, 3, 2.0)
    for z, a in ((0.0, 0.04), (0.262, -0.05)):
        with s.at((0.300, 1.765, z), RZ(a)):
            beer(s)
    with s.at((0.300, 1.765, 0.262), RZ(-0.05)):
        bottles(s, (-0.15, -0.05, 0.05, 0.15), (-0.09, 0.0, 0.09), 0.012, {(0, 0), (2, 1), (3, 2), (1, 2)}, ("glass_green", "glass_green", "glass_brown"))
    with s.at((-0.225, 1.625, 0.0)):
        s.tube([(0, 0.03, 0.17), (-0.01, -0.052, 1.42)], 0.012, "k_bare", segs=6)
        with s.at((0.002, 0.036, 0.0), (0.06, 0, 0.1)):
            s.box((0.30, 0.055, 0.035), (0, 0, 0.170), "k_red", bevel=0.006)
            for k in range(3):
                s.loft([[(-0.142, -0.022 + 0.022 * k, 0.158), (0.142, -0.022 + 0.022 * k, 0.158), (0.142, 0.022 * k - 0.004, 0.158), (-0.142, 0.022 * k - 0.004, 0.158)],
                        [(-0.170 + 0.01 * k, -0.034 + 0.030 * k, 0.0), (0.160 + 0.01 * k, -0.034 + 0.030 * k, 0.004), (0.160 + 0.01 * k, 0.026 * k - 0.002, 0.0), (-0.170 + 0.01 * k, 0.026 * k - 0.002, 0.004)]], "k_bristle", smooth=False)
    with s.at((-0.830, 1.795, 0.0)):
        r, h = 0.235, 0.80
        P = [(0.0, 0.01), (r - 0.006, 0.01), (r, 0.0), (r + 0.004, 0.010), (r, 0.022), (r, 0.255), (r + 0.010, 0.265), (r, 0.280), (r, 0.520), (r + 0.010, 0.532), (r, 0.545), (r, h - 0.014), (r + 0.006, h - 0.004), (r, h), (r - 0.010, h - 0.004), (r - 0.012, h - 0.09)]
        s.lathe(P, (0, 0, 0), "k_drum", segs=22)
        s.cyl(r - 0.012, 0.004, (0, 0, h - 0.085), "k_water", segs=22)


def beer(s, L=0.42, W=0.31, H=0.25):
    """A plastic crate for bottles"""
    t = 0.012
    for f in (1, -1):
        s.box((L, t, 0.075), (0, f * (W - t) / 2, 0.040), "k_beer", bevel=0.003)
        s.box((L, t, 0.050), (0, f * (W - t) / 2, H - 0.027), "k_beer", bevel=0.003)
        s.box((t, W, 0.075), (f * (L - t) / 2, 0, 0.040), "k_beer", bevel=0.003)
        s.box((t, W, 0.050), (f * (L - t) / 2, 0, H - 0.027), "k_beer", bevel=0.003)
        for x in (-0.196, -0.07, 0.07, 0.196):
            s.box((0.026, t, H - 0.10), (x, f * (W - t) / 2, H / 2 + 0.01), "k_beer", bevel=0.002)
        for y in (-0.05, 0.05):
            s.box((t, 0.026, H - 0.10), (f * (L - t) / 2, y, H / 2 + 0.01), "k_beer", bevel=0.002)
    s.box((L - 0.02, W - 0.02, 0.008), (0, 0, 0.008), "k_beer", bevel=0)


def walls(s):
    """On the side walls: fuse box with its cables, the vent, a little shuttered window"""
    s.density = 1.1
    y = -WY - 0.035
    x, z = 0.190, 1.600
    s.box((0.235, 0.085, 0.330), (x, y - 0.043, z), "k_fuse", bevel=0.008, segs=2)
    s.box((0.205, 0.008, 0.290), (x, y - 0.090, z), "k_fuse", bevel=0.003)
    for q in (-0.10, 0.10):
        s.cyl(0.008, 0.055, (x - 0.108, y - 0.088, z + q), "k_iron", segs=7)
    s.cyl(0.012, 0.010, (x + 0.080, y - 0.096, z), "k_steel", rot=(PI / 2, 0, 0), segs=10)
    s.prism([(-0.030, -0.026), (0.030, -0.026), (0.0, 0.030)], 0.003, "k_sun", (x - 0.02, y - 0.0955, z + 0.07), kitchen.TO_Y)
    s.box((0.034, 0.030, 0.090), (x + 0.150, y - 0.040, z + 0.02), "k_iron", bevel=0.003)
    s.tube([(x + 0.150, y - 0.055, z + 0.02), (x + 0.150, y - 0.085, z + 0.06), (x + 0.150, y - 0.110, z + 0.125)], 0.007, "k_iron", segs=5)
    s.sphere(0.016, (x + 0.150, y - 0.114, z + 0.133), "k_letter", u=8, v=6)
    for dx, z0, z1 in ((-0.05, 0.02, z - 0.165), (0.05, z + 0.165, zr(x) - 0.10)):
        s.tube([(x + dx, y - 0.030, z0), (x + dx, y - 0.030, z1)], 0.012, "k_zinc", segs=7)
        for q in (0.25, 0.75):
            s.box((0.050, 0.010, 0.016), (x + dx, y - 0.034, z0 + (z1 - z0) * q), "k_iron", bevel=0.002)
    s.tube([(x + 0.14, y - 0.012, z - 0.03), (x + 0.20, y - 0.010, z - 0.12), (0.45, y - 0.012, z - 0.10), (0.500, y - 0.022, 1.75), (0.505, y - 0.022, 2.26)], 0.006, "black_rubber", segs=5, smooth_path=3)
    # vent with a wire before it
    x, z = -0.590, 1.660
    for f in (1, -1):
        s.box((0.36, 0.034, 0.034), (x, y - 0.017, z + f * 0.125), "k_red", bevel=0.005)
        s.box((0.034, 0.034, 0.284), (x + f * 0.165, y - 0.017, z), "k_red", bevel=0.005)
    s.box((0.32, 0.004, 0.24), (x, y - 0.002, z), "black_rubber", bevel=0)
    for k in range(5):
        s.box((0.30, 0.036, 0.004), (x, y - 0.016, z - 0.09 + 0.045 * k), "k_zinc", rot=(-0.75, 0, 0), bevel=0)
    # the shuttered window on the other side
    y = WY + 0.035
    x, z = 0.180, 1.600
    for f in (1, -1):
        s.box((0.60, 0.036, 0.046), (x, y + 0.016, z + f * 0.312), "k_red", bevel=0.006)
        s.box((0.046, 0.036, 0.59), (x + f * 0.277, y + 0.016, z), "k_red", bevel=0.006)
        for k in range(3):
            slat(s, (x + f * (0.043 + 0.083 * k), y + 0.024, z), Z, Y, 0.565, 0.079, 0.018, "k_teal", jag=0.002)
        for q in (-0.19, 0.19):
            s.box((0.235, 0.014, 0.045), (x + f * 0.128, y + 0.031, z + q), "k_teal", bevel=0.003)
            s.box((0.105, 0.005, 0.024), (x + f * 0.205, y + 0.0405, z + q), "k_iron", bevel=0.001)
            s.cyl(0.009, 0.050, (x + f * 0.252, y + 0.040, z + q), "k_iron", segs=7)
        s.cyl(0.024, 0.004, (x + f * 0.126, y + 0.0245, z), "black_rubber", rot=(PI / 2, 0, 0), segs=12)      # the hole that lets a little light in
        s.tube([(x + f * 0.126 + 0.026 * cos(a), y + 0.0255, z + 0.026 * sin(a)) for a in [2 * PI * k / 12 for k in range(12)]], 0.004, "k_cream", segs=4, closed=True)
    s.box((0.11, 0.008, 0.018), (x, y + 0.030, z), "k_iron", bevel=0.002)
    s.box((0.66, 0.085, 0.026), (x, y + 0.040, z - 0.350), "k_red", bevel=0.006)


def on_counter(s):
    """Small things on its outer half; nothing before the products and nothing in the middle"""
    s.density = 1.5
    s.lathe([(0.0, 0.004), (0.060, 0.004), (0.070, 0.016), (0.076, 0.017), (0.070, 0.0), (0.0, 0.0)], (0.800, -0.18, SILL + 0.001), "i_brass", segs=18)
    for i in range(5):
        s.cyl(0.012, 0.003, (0.800 + s.u(-0.035, 0.035), -0.18 + s.u(-0.035, 0.035), SILL + 0.0085 + 0.0014 * i), "i_chrome" if i % 3 else "k_edge", rot=(s.u(-0.1, 0.1), s.u(-0.1, 0.1), 0), segs=9)
    s.lathe([(0.0, 0.005), (0.050, 0.005), (0.056, 0.026), (0.062, 0.028), (0.058, 0.0), (0.0, 0.0)], (0.810, -1.30, SILL + 0.001), "glass_brown", segs=14)
    for i in range(4):
        a = i * 1.7 + 0.4
        s.tube([(0.810 + 0.012 * cos(a), -1.30 + 0.012 * sin(a), SILL + 0.010), (0.810 + 0.052 * cos(a), -1.30 + 0.052 * sin(a), SILL + 0.034)], 0.0045, "g_filter" if i % 2 else "g_white", segs=5)
    with s.at((0.785, 1.300, SILL), RZ(0.5)):
        s.lathe([(0.0, 0.0), (0.058, 0.0), (0.064, 0.004), (0.064, 0.112), (0.067, 0.116), (0.062, 0.118), (0.060, 0.098), (0.0, 0.096)], (0, 0, 0), "k_can", segs=16)
        with s.at((0, 0, 0.095)):
            plant(s, 0.105, 0.17, 12, 4, 1.1)


def curtain(s):
    """The roller curtain; origin at the middle of its upper edge. Eleven slats and the bar with its lock"""
    s.begin("shutter")
    half, bar, n = OPEN, 0.070, 11
    h = (TOP - SILL - bar) / n
    s.density = 1.35
    dent = lambda y, z: 0.0035 * kitchen.noise.noise((y * 2.3, z * 4.0, 3.0)) - 0.007 * math.exp(-((y - 0.62) ** 2 + (z + 0.72) ** 2) / 0.030) - 0.005 * math.exp(-((y + 0.88) ** 2 + (z + 0.55) ** 2) / 0.02)
    out = [(0.0035, 0.0), (0.0105, 0.10), (0.0135, 0.30), (0.0140, 0.55), (0.0115, 0.80), (0.0050, 0.94), (0.0035, 1.0)]     # one slat from below: x, part of its height
    prof = [(x, -TOP + SILL + bar + h * (k + q)) for k in range(n) for x, q in (out if k == n - 1 else out[:-1])]
    ny = 14

    def skin(front):
        t = bmesh.new()
        rows = []
        P = prof if front else [(-0.006, prof[0][1]), (-0.006, prof[len(prof) // 2][1]), (-0.006, prof[-1][1])]
        for x, z in P:
            rows.append([t.verts.new((x + (dent(y, z) if front else 0.0), y, z)) for y in [half * (2 * i / ny - 1) for i in range(ny + 1)]])
        for A, B in zip(rows, rows[1:]):
            for i in range(ny):
                f = t.faces.new((A[i], A[i + 1], B[i + 1], B[i]) if front else (A[i + 1], A[i], B[i], B[i + 1]))
                f.smooth = front
        return t
    s.add(skin(True), "k_shutter")
    s.density = 0.4
    s.add(skin(False), "k_shutter_in")
    s.density = 1.2
    z0 = -TOP + SILL
    s.box((0.036, 2 * half - 0.05, bar - 0.010), (0.002, 0, z0 + bar / 2 + 0.004), "k_bar", bevel=0.005, segs=2)
    s.box((0.030, 2 * half - 0.06, 0.008), (0.002, 0, z0 + 0.005), "black_rubber", bevel=0.002)
    for y in (-1.10, -0.55, 0.55, 1.10):
        s.rivet((0.020, y, z0 + bar / 2), X, 0.008, "k_iron")
    for f in (1, -1):                                                             # handles
        s.tube([(0.018, f * 0.72 - 0.07, z0 + 0.038), (0.042, f * 0.72 - 0.06, z0 + 0.036), (0.042, f * 0.72 + 0.06, z0 + 0.036), (0.018, f * 0.72 + 0.07, z0 + 0.038)], 0.006, "k_steel", segs=6, smooth_path=2)
    # hasp and padlock
    s.density = 1.6
    s.box((0.006, 0.075, 0.046), (0.022, 0, z0 + 0.042), "k_iron", bevel=0.001)
    screws(s, [(0.025, y, z0 + 0.042) for y in (-0.028, 0.028)], X, 0.005, "k_steel")
    s.tube([(0.030, -0.013, z0 + 0.018), (0.030, -0.013, z0 + 0.040), (0.030, 0.0, z0 + 0.054), (0.030, 0.013, z0 + 0.040), (0.030, 0.013, z0 + 0.018)], 0.0038, "k_steel", segs=6, smooth_path=2)
    s.box((0.018, 0.046, 0.036), (0.030, 0, z0 + 0.019), "k_lock", bevel=0.004, segs=2)
    s.cyl(0.005, 0.002, (0.040, 0, z0 + 0.016), "black_rubber", rot=(0, PI / 2, 0), segs=8)


LINK = 0.0330                                                                      # from one link of the chain to the next


def link(s):
    s.begin("link")
    s.density = 3.0
    a, b, r = 0.0130, 0.0092, 0.0029                                               # half the straight part, half the width, thickness
    P = [(0, b * cos(t), (a if k < 5 else -a) + b * sin(t)) for k, t in enumerate([PI * i / 4 for i in range(5)] + [PI + PI * i / 4 for i in range(5)])]
    s.tube(P, r, "k_link", segs=5, closed=True)


def paints_out(s):
    """Colours and wear over the styles of the outside"""
    for mat, k in (("k_teal", 0.55), ("k_cream", 0.50), ("k_red", 0.62), ("k_sign", 0.35)):
        p = Paint(mat)
        peel(p, k, wood=("#A5835A", "#6B4F35"))
        if mat in ("k_teal", "k_cream"):                                          # rain that splashes up from the ground
            wet = p.mul(p.ramp(p.z, 0.42, 0.10), p.ramp(p.noise(7.0, 8.0), 0.34, 0.62), 0.55)
            p.put(wet, lin("#6E5C43"), 0.9)
    p = Paint("k_back")                                                           # only rests of paint
    m = p.mul(p.ramp(stretched(p, along(p), (1.2, 7.0, 7.0), 2.2, 8.0, 0.7), 0.50, 0.515), p.ramp(p.noise(1.7, 3.0), 0.44, 0.56))
    p.put(m, lin("#4C7F78"), 0.75)
    p.relief(m, -0.0006)
    # stripes of the awning, 16 of them
    p = Paint("k_cloth")
    q = p.m("FRACT", p.m("ADD", p.m("DIVIDE", p.y, 0.4), 8.0))
    red = band(p, q, 0.0, 0.5, 0.003)
    p.put(red, lin("#A53226"), 0.95)
    p.put(p.mul(red, p.ramp(p.noise(5.0, 6.0), 0.35, 0.7), 0.45), lin("#94301F"))
    seam = p.ramp(p.absv(p.m("SUBTRACT", p.m("FRACT", p.m("MULTIPLY", q, 2.0)), 0.5)), 0.480, 0.492)
    p.put(p.mul(seam, 0.6), lin("#6B5A41"))
    weave = p.m("MULTIPLY", p.m("SINE", p.m("MULTIPLY", p.y, 900.0)), p.m("SINE", p.m("MULTIPLY", p.x, 900.0)))
    p.relief(p.mul(weave, 0.5), 0.0004)
    p.put(p.mul(p.ramp(p.noise(3.0, 7.0), 0.52, 0.70), 0.35), lin("#A08C64"))
    p.put(p.mul(p.ramp(p.up, 0.2, 0.9), p.ramp(p.noise(9.0, 7.0), 0.5, 0.72), 0.5), lin("#7C735C"))
    # the counter: bright where the elbows and the goods go, rings of wet glasses
    p = Paint("k_counter")
    mid = p.mul(p.ramp(p.absv(p.y), 1.25, 0.55), p.ramp(p.up, 0.5, 0.9))
    p.put(p.mul(mid, p.ramp(stretched(p, along(p), (1.0, 6.0, 6.0), 2.0), 0.36, 0.62), 0.55), lin("#DDB67C"), 0.42)
    for cx, cy, r in ((0.70, 0.36, 0.036), (0.76, 0.41, 0.036), (0.68, -0.74, 0.033), (0.82, 0.86, 0.036), (0.72, -0.44, 0.034), (0.83, -0.92, 0.036)):
        d = p.n("ShaderNodeVectorMath", {0: p.pos, 1: (cx, cy, SILL)}, out=1, operation="DISTANCE")
        p.put(p.mul(band(p, d, r - 0.0030, r, 0.0012), p.ramp(p.noise(14.0), 0.40, 0.55), 0.7), lin("#5B3A1E"), 0.6)
    p.put(p.mul(p.ramp(p.noise(30.0, 4.0, (1, 0.1, 1)), 0.62, 0.66), p.ramp(p.up, 0.5, 0.9), 0.6), lin("#5F3D20"))
    flake(Paint("k_letter"), 0.35)
    flake(Paint("k_sun"), 0.35)
    flake(Paint("k_fuse"), 0.55)
    p = Paint("k_edge")
    p.put(p.mul(p.ramp(p.noise(60.0, 3.0, (0.3, 1, 1)), 0.55, 0.62), 0.5), lin("#C9CCCB"), 0.28)


def paint_curtain(s):
    """Rays in two colours that go up from half a yellow disc: no word on it"""
    p = Paint("k_shutter", s.tags["shutter"][2])
    zc = -TOP + SILL + 0.075
    dy, dz = p.y, p.m("SUBTRACT", p.z, zc)
    r = p.m("SQRT", p.m("ADD", p.mul(dy, dy), p.mul(dz, dz)))
    a = p.m("DIVIDE", p.m("ARCTAN2", dz, dy), PI)
    ray = p.m("FRACT", p.m("ADD", p.m("MULTIPLY", a, 7.5), 2.25))
    face = p.ramp(p.nor and p.n("ShaderNodeSeparateXYZ", {0: p.nor}, 0), 0.0, 0.1)
    frame_ = p.mul(p.ramp(p.absv(p.y), 1.178, 1.174), p.ramp(p.z, -0.046, -0.050))
    dust = p.ramp(p.noise(6.0, 8.0), 0.30, 0.40, 1.0)
    p.put(p.mul(band(p, ray, 0.0, 0.5, 0.006), frame_, face, dust), lin("#E6D6A8"), 0.52)
    p.put(p.mul(p.ramp(r, 0.452, 0.448), frame_, face), lin("#2A6E6A"), 0.5)
    p.put(p.mul(p.ramp(r, 0.432, 0.428), frame_, face), lin("#B23A2B"), 0.5)
    p.put(p.mul(p.ramp(r, 0.404, 0.400), frame_, face), lin("#E6D6A8"), 0.5)
    p.put(p.mul(p.ramp(r, 0.384, 0.380), frame_, face), lin("#E3A535"), 0.5)
    line = p.m("MAXIMUM", band(p, p.absv(p.y), 1.186, 1.200, 0.001), p.mul(band(p, p.z, -0.038, -0.024, 0.001), p.ramp(p.absv(p.y), 1.200, 1.198)))
    p.put(p.mul(line, face), lin("#B23A2B"), 0.5)
    q = p.absv(p.m("SUBTRACT", p.m("FRACT", p.m("DIVIDE", p.m("ADD", p.z, TOP - SILL - 0.070), (TOP - SILL - 0.070) / 11)), 0.5))      # 0 on a slat's back, 0.5 between two
    p.put(p.mul(p.ramp(q, 0.16, 0.02), p.ramp(p.noise(26.0, 6.0, (1, 0.25, 1)), 0.46, 0.60), face, 0.45), lin("#C9C7B8"), 0.42)
    p.put(p.mul(p.ramp(q, 0.36, 0.47), face, 0.70), lin("#1A2524"), 0.85)
    p.put(p.mul(p.ramp(p.noise(4.0, 6.0, (1, 1, 0.12)), 0.52, 0.72), face, 0.40), lin("#4F4433"), 0.8)                 # rain
    low = p.mul(p.ramp(p.z, -0.62, -0.98), 0.35)
    p.put(p.mul(low, p.ramp(p.noise(8.0, 8.0), 0.35, 0.6)), lin("#5E4C36"), 0.85)
    flake(p, 0.62, face)
    for y0, z0, y1, z1 in ((-0.35, -0.72, 0.10, -0.66), (0.72, -0.40, 0.98, -0.47), (-0.98, -0.30, -0.80, -0.36)):       # long scratches
        d = Vector((0, y1 - y0, z1 - z0))
        n = Vector((0, -d.z, d.y)).normalized()
        off = p.m("ADD", p.m("MULTIPLY", p.y, n.y), p.m("ADD", p.m("MULTIPLY", p.z, n.z), -(n.y * y0 + n.z * z0)))
        p.put(p.mul(p.ramp(p.absv(off), 0.0022, 0.0012), band(p, p.y, y0, y1, 0.02), p.ramp(p.noise(40.0), 0.42, 0.5), face), lin("#A9ABA8"), 0.4)


def more_styles():
    style("k_back", like="k_bare")
    style("k_kick", like="tin", a="#8A9092", b="#6D7577", rust=0.5, dust=0.7, wear=0.6)
    style("k_edge", like="k_steel", rust=0.15, wear=0.9, edge=0.02)
    style("k_fuse", like="paint_green", a="#7E8F86", b="#66776F", wear=0.5, rust=0.4, dust=0.0)
    style("k_pot", like="ceramic", a="#B4623A", b="#96502E", under="#D28E67", bump=0.2, dust=0.3)
    style("k_can", like="paint_blue", a="#3E86B0", b="#306D92", under="#A9ABA8", wear=0.4, rust=0.25, dust=0.0)
    style("k_bristle", kind="plain", a="#C9A24E", b="#8F6E2E", under="#E2C57E", wear=0.4, rough=0.97, bump=1.2, dust=0.4, streaks=0.0)


more_styles()


def outside(s):
    s.begin("hut")
    for part in (frame, boards, door, front, parapet, sign, awning, lamps, roof, deck, around, walls, on_counter):
        part(s)
    paints_out(s)
    curtain(s)
    paint_curtain(s)
    if not s.raw:
        link(s)


# -- the inside ----------------------------------------------------------------------------------------------------------------
def pictures():
    """Flat pictures for cards, calendar and wrappers: numbers and patterns, no words"""
    for tag, (_, _, price) in PLACES.items():
        a = old.Art("price_" + tag, 1.5, 256)
        a.rect(0, 0, 1.5, 1, "#C23A2B")
        a.rect(0.06, 0.06, 1.44, 0.94, "#FFF4D6")
        a.rect(0.06, 0.06, 1.44, 0.20, "#F2B93B")
        a.text(str(price), 0.75, 0.59, 0.60, "#1F1B18", bold=0.045)
        a.save()
    a = old.Art("calendar", 0.76, 1024)
    a.rect(0, 0, 0.76, 1, "#F3EAD2")
    a.rect(0, 0.80, 0.76, 1, "#B8392B")
    for i in range(9):
        a.oval(0.06 + 0.08 * i, 0.965, 0.012, 0.012, "#5A1B14")
    a.text("12", 0.38, 0.880, 0.105, "#FFF4D6", bold=0.04)
    for d in range(31):
        c, r = (d + 1) % 7, (d + 1) // 7
        x, y = 0.095 + 0.095 * c, 0.715 - 0.125 * r
        if c == 6:
            a.round(x, y, 0.082, 0.102, 0.012, "#F1D9B0")
        a.text(str(d + 1), x, y, 0.052, "#B8392B" if c == 6 else "#2A2623", bold=0.03)
        if d < 23:
            a.line([(x - 0.032, y - 0.036), (x + 0.032, y + 0.036)], 0.007, "#3A66A8")
    a.save()
    a = old.Art("bag1", 0.72, 512)                                                # crisps: a sun of slices
    a.rect(0, 0, 0.72, 1, "#E2572B")
    for i in range(14):
        t = 2 * PI * i / 14
        a.poly([(0, 0), (1.0 * cos(t - 0.11), 1.0 * sin(t - 0.11)), (1.0 * cos(t + 0.11), 1.0 * sin(t + 0.11))], "#F0803B", (0.36, 0.52))
    for x, y, r in ((0.36, 0.52, 0.20), (0.20, 0.36, 0.12), (0.53, 0.35, 0.13), (0.50, 0.70, 0.12), (0.22, 0.70, 0.10)):
        a.oval(x, y, r, r * 0.86, "#C98A1E")
        a.oval(x, y + 0.006, r * 0.90, r * 0.77, "#FBD25A")
    a.save()
    a = old.Art("bag2", 0.72, 512)                                                # nuts: diamonds
    a.rect(0, 0, 0.72, 1, "#2F9E63")
    for i in range(5):
        for j in range(6):
            a.poly([(0, -0.075), (0.065, 0), (0, 0.075), (-0.065, 0)], "#F6E7B8" if (i + j) % 2 else "#1F7A49", (0.06 + 0.15 * i + (0.075 if j % 2 else 0), 0.08 + 0.165 * j))
    a.oval(0.36, 0.52, 0.215, 0.20, "#F6E7B8")
    for x, y in ((0.29, 0.50), (0.43, 0.55), (0.37, 0.42)):
        a.oval(x, y, 0.070, 0.048, "#A5662E", rot=0.5)
        a.oval(x - 0.012, y + 0.010, 0.040, 0.020, "#D59A58", rot=0.5)
    a.save()
    a = old.Art("bag3", 0.72, 512)                                                # corn puffs: waves
    a.rect(0, 0, 0.72, 1, "#F0B62D")
    a.wave(0.86, 0.03, 0.24, "#D8442E", 0.4, 1.0)
    a.wave(0.16, 0.03, 0.24, "#D8442E", 1.7, 0.0)
    a.wave(0.12, 0.03, 0.24, "#8E2A20", 1.7, 0.0)
    for x, y, r in ((0.24, 0.42, 0.4), (0.46, 0.60, -0.5), (0.27, 0.66, 1.2), (0.48, 0.38, 2.0)):
        a.oval(x, y, 0.110, 0.045, "#B9661A", rot=r)
        a.oval(x, y + 0.008, 0.100, 0.036, "#FFE08A", rot=r)
    a.save()
    a = old.Art("wafer", 3.0, 256)
    a.rect(0, 0, 3, 1, "#7A3F9A")
    a.poly([(0, 0.15), (3, 0.45), (3, 0.62), (0, 0.32)], "#F3D44A")
    a.poly([(0, 0.38), (3, 0.68), (3, 0.76), (0, 0.46)], "#EFE3F6")
    for i in range(3):
        a.round(2.30 + 0.05 * i, 0.30 + 0.12 * i, 0.85, 0.16, 0.03, "#B87838" if i % 2 else "#D9A25B")
    a.save()
    a = old.Art("tin1", 1.3, 512)
    a.rect(0, 0, 1.3, 1, "#C23B4E")
    a.rect(0.06, 0.08, 1.24, 0.92, "#F2D9A0")
    a.rect(0.09, 0.12, 1.21, 0.88, "#A92C40")
    for i in range(12):
        t = 2 * PI * i / 12
        a.oval(0.65 + 0.27 * cos(t), 0.5 + 0.27 * sin(t), 0.072, 0.046, "#F2D9A0", rot=t)
    a.oval(0.65, 0.5, 0.15, 0.15, "#E5A93B")
    a.oval(0.65, 0.5, 0.10, 0.10, "#F2D9A0")
    a.save()


def card(s, name, at, u, v, size, mat="i_card", nrm=None):
    """A picture on what is there"""
    nrm = nrm or Vector(u).cross(Vector(v)).normalized()
    s.art.append((mat, name, tuple(at), tuple(u), tuple(v), size, tuple(nrm)))


def flush(s, org):
    for mat, name, at, u, v, size, nrm in s.art:
        old.flat(s.paint(mat, org), name, at, u, v, size, nrm, 0.004, 0.75)
    s.art = []


def shelf(s, x0, x1, y0, y1, z, brackets=(), t=0.024):
    s.box((x1 - x0, y1 - y0, t), ((x0 + x1) / 2, (y0 + y1) / 2, z - t / 2), "i_teal", bevel=0.004)


def room(s):
    """Boards on the walls, the floor and under the roof"""
    s.density = 0.75
    n = 14
    for k in range(n):
        z = FLOOR + 0.16 * (k + 0.5)
        if z + 0.08 > zr(BX) - 0.02:
            break
        for y0, y1 in (((-1.47, -0.42), (0.42, 1.47)) if z < 2.06 else ((-1.47, 1.47),)):                 # the door between them
            slat(s, (-0.905, (y0 + y1) / 2, z), Y, X, y1 - y0, 0.160, 0.012, "i_wall", bev=0.0025, side=0.2)
        for f in (1, -1):
            slat(s, (-0.19, f * 1.458, z), X, (0, -f, 0), 1.44, 0.160, 0.012, "i_wall", bev=0.0025, side=0.2)
    s.density = 0.5
    for k in range(9):
        slat(s, (-0.86 + 0.155 * k, 0, FLOOR), Y, Z, 2.94, 0.150, 0.02, "i_floor", bev=0.004, side=0.2)
    s.density = 0.6
    for k in range(10):
        x = -0.86 + 0.145 * k
        slat(s, (x, 0, zr(x) - 0.012), Y, (SLOPE, 0, -1), 2.94, 0.146, 0.012, "i_cream", bev=0.0025, side=0.2)
    s.box((0.022, 2.93, 0.090), (-0.892, 0, zr(-0.892) - 0.050), "i_red", bevel=0.005)      # mouldings where walls and ceiling meet
    for f in (1, -1):
        s.beam((-0.90, f * 1.446, zr(-0.90) - 0.085), (0.52, f * 1.446, zr(0.52) - 0.085), 0.024, 0.165, "i_red", bevel=0.005)
    for f in (1, -1):                                                             # beside the rails of the curtain
        s.box((0.020, 0.130, 1.30), (0.518, f * 1.385, 1.700), "i_wall", bevel=0.003)
        s.box((0.024, 0.026, 1.04), (0.516, f * 1.309, 1.560), "i_red", bevel=0.004)
    for f in (1, -1):                                                             # the timber of the frame that shows in here
        s.box((0.114, 0.022, zr(-0.195) - FLOOR - 0.10), (-0.195, f * 1.443, (zr(-0.195) + FLOOR - 0.10) / 2), "i_red", bevel=0.004)
    for y in (-0.81, 0.0, 0.81):
        s.beam((0.50, y, zr(0.50) - 0.054), (-0.895, y, zr(-0.895) - 0.054), 0.064, 0.104, "i_cream", bevel=0.005)
    # the back door from inside
    s.density = 0.8
    for k in range(6):
        slat(s, (-0.912, -0.41 + 0.82 / 6 * (k + 0.5), 1.09), Z, X, 1.94, 0.82 / 6 - 0.004, 0.02, "i_teal")
    for z in (0.40, 1.24, 1.92):
        slat(s, (-0.892, 0, z), Y, X, 0.80, 0.10, 0.02, "i_teal")
    for f in (1, -1):
        s.box((0.035, 0.06, 2.00), (-0.900, f * 0.442, 1.11), "i_red", bevel=0.005)
    s.box((0.035, 0.945, 0.06), (-0.900, 0, 2.09), "i_red", bevel=0.005)
    s.density = 1.4
    x = -0.8885                                                                   # the sheet with the days hangs on it
    s.box((0.004, 0.285, 0.375), (x, 0.10, 1.585), "i_card", bevel=0.001)
    card(s, "calendar", (x + 0.002, 0.10, 1.585), Y, Z, (0.285, 0.375))
    s.box((0.010, 0.30, 0.016), (x + 0.003, 0.10, 1.772), "i_brass", bevel=0.003)
    s.density = 1.0
    s.tube([(-0.89, -0.24, 1.80), (-0.845, -0.24, 1.79), (-0.840, -0.24, 1.825)], 0.006, "i_brass", segs=5, smooth_path=2)       # apron

    def apron(u, v):
        w = 0.050 + 0.150 * min(1.0, v * 2.2)
        return -0.862 + 0.020 * sin(u * 11 + 2 * v) * v + 0.012, -0.24 + (2 * u - 1) * w, 1.800 - 0.68 * v
    s.shell(apron, 10, 7, 0.004, "i_apron")
    s.box((0.006, 0.17, 0.12), (-0.828, -0.24, 1.36), "i_apron", bevel=0.002)


def cooler(s):
    """Drinks behind a glass door. The pane itself is in glow()"""
    x0, x1, y0, y1, z0, z1 = -0.885, -0.440, -1.105, -0.535, FLOOR, 1.900
    ym, t = (y0 + y1) / 2, 0.030
    s.density = 0.9
    for y in (y0 + t / 2, y1 - t / 2):
        s.box((x1 - x0, t, z1 - z0), ((x0 + x1) / 2, y, (z0 + z1) / 2), "i_cooler", bevel=0.008, segs=2)
    s.box((x1 - x0, y1 - y0 - 2 * t, 0.05), ((x0 + x1) / 2, ym, z1 - 0.025), "i_cooler", bevel=0.004)
    s.box((x1 - x0 - 0.02, y1 - y0 - 2 * t, 0.30), ((x0 + x1) / 2 - 0.01, ym, z0 + 0.15), "i_cooler", bevel=0.004)
    for k in range(5):
        s.box((0.010, 0.44, 0.012), (x1 - 0.018, ym, z0 + 0.08 + 0.035 * k), "i_alu", bevel=0.002)
    s.box((0.012, y1 - y0 - 2 * t, 1.55), (x0 + 0.010, ym, 1.12), "i_white", bevel=0)
    for f in (1, -1):
        s.box((x1 - x0 - 0.03, 0.006, 1.50), ((x0 + x1) / 2, ym + f * (0.285 - t - 0.004), 1.13), "i_white", bevel=0)
    s.density = 1.2
    rr = [(0.0, 1.665), (0.030, 1.672), (0.052, 1.700), (0.060, 1.750), (0.058, 1.820), (0.042, 1.875), (0.012, 1.900), (-0.05, 1.905), (-0.05, 1.665)]
    with s.at((x1, 0, 0)):
        sweep(s, rr, y0, y1, "i_header")
    for z in (0.62, 0.90, 1.18, 1.44):                                            # wire shelves
        s.box((x1 - x0 - 0.07, 0.49, 0.008), ((x0 + x1) / 2 - 0.01, ym, z - 0.004), "i_white", bevel=0)
        s.box((0.010, 0.49, 0.026), (x1 - 0.050, ym, z + 0.003), "i_white", bevel=0.002)
    # door
    s.density = 1.2
    for f in (1, -1):
        s.box((0.026, 0.040, 1.235), (x1 + 0.014, ym + f * 0.262, 1.040), "i_alu", bevel=0.005)
        s.box((0.026, 0.485, 0.040), (x1 + 0.014, ym, 1.040 + f * 0.598), "i_alu", bevel=0.005)
    s.tube([(x1 + 0.026, y1 - 0.030, 0.92), (x1 + 0.050, y1 - 0.030, 0.935), (x1 + 0.050, y1 - 0.030, 1.165), (x1 + 0.026, y1 - 0.030, 1.18)], 0.008, "i_chrome", segs=7, smooth_path=2)
    p = s.paint("i_header")
    q = p.m("FRACT", p.m("MULTIPLY", p.m("SUBTRACT", p.z, 1.66), 12.5))
    p.put(p.mul(band(p, p.z, 1.735, 1.805, 0.001)), lin("#F3E9D0"), 0.3)
    p.put(p.mul(band(p, p.z, 1.752, 1.788, 0.001)), lin("#2F8F88"), 0.3)


def bench(s):
    """Right of the door: a cupboard with the tea on it, shelves above"""
    x0, x1, y0, y1, top = -0.890, -0.470, 0.500, 1.445, 0.930
    s.density = 0.9
    s.box((x1 - x0 - 0.03, y1 - y0, top - FLOOR - 0.03), ((x0 + x1) / 2 - 0.015, (y0 + y1) / 2, (top + FLOOR) / 2 - 0.015), "i_teal", bevel=0.004)
    s.box((x1 - x0 + 0.02, y1 - y0 + 0.02, 0.034), ((x0 + x1) / 2 + 0.005, (y0 + y1) / 2, top - 0.017), "i_alu", bevel=0.006)
    for k in range(2):
        y = y0 + 0.236 + 0.472 * k
        s.box((0.018, 0.435, 0.52), (x1 - 0.024, y, 0.44), "i_cream", bevel=0.005)
        s.box((0.012, 0.330, 0.41), (x1 - 0.018, y, 0.44), "i_teal", bevel=0.005)
        s.box((0.018, 0.435, 0.125), (x1 - 0.024, y, 0.795), "i_cream", bevel=0.005)
        for z in (0.795,):
            s.sphere(0.014, (x1 - 0.002, y, z), "i_brass", u=8, v=6)
        s.sphere(0.014, (x1 - 0.002, y + (0.18 if k == 0 else -0.18), 0.52), "i_brass", u=8, v=6)
    s.density = 1.0
    for z, d in ((1.500, 0.285), (1.770, 0.270), (2.035, 0.250)):
        shelf(s, -0.898, -0.898 + d, 0.480, 1.452, z)
        s.box((0.012, 0.972, 0.040), (-0.898 + d + 0.004, 0.966, z - 0.013), "i_cream", bevel=0.003)
        for y in (0.52, 0.97, 1.42):
            s.prism([(0, 0), (d - 0.04, 0), (0.03, -0.12), (0, -0.14)], 0.020, "i_red", (-0.897, y, z - 0.024), kitchen.TO_Y, bevel=0.002)
    # tea: a steel boiler with two pots on it
    s.density = 1.3
    mx, my = -0.675, 0.700
    with s.at((mx, my, top)):
        s.box((0.30, 0.34, 0.030), (0, 0, 0.030), "i_chrome", bevel=0.006)
        for a in (-0.12, 0.12):
            for b in (-0.14, 0.14):
                s.cyl(0.014, 0.018, (a, b, 0.008), "black_rubber", segs=8)
        s.box((0.27, 0.31, 0.215), (-0.005, 0, 0.152), "i_chrome", bevel=0.018, segs=3)
        s.box((0.29, 0.33, 0.018), (-0.002, 0, 0.268), "i_chrome", bevel=0.006)
        s.box((0.004, 0.10, 0.055), (0.1315, -0.075, 0.185), "i_reg", bevel=0.002)
        for q in (-0.10, -0.05):
            s.cyl(0.011, 0.014, (0.138, q, 0.185), "i_key" if q < -0.07 else "k_letter", rot=(0, PI / 2, 0), segs=9)
        s.cyl(0.010, 0.050, (0.150, 0.075, 0.115), "i_brass", rot=(0, PI / 2, 0), segs=8)
        s.cyl(0.008, 0.036, (0.170, 0.075, 0.098), "i_brass", segs=8)
        s.box((0.010, 0.040, 0.008), (0.160, 0.075, 0.138), "black_rubber", bevel=0.002)
        s.box((0.055, 0.13, 0.010), (0.160, 0.075, 0.052), "i_alu", bevel=0.003)
        for y, m, h in ((-0.082, "i_pot", 0.0), (0.082, "i_potblue", 0.0)):
            with s.at((0.0, y, 0.277), RZ(-0.5 if y > 0 else 0.35)):
                teapot(s, m)
    # a tray of small glasses, sugar
    tx, ty = -0.640, 1.075
    s.lathe([(0.0, 0.003), (0.128, 0.003), (0.142, 0.017), (0.146, 0.016), (0.130, 0.0), (0.0, 0.0)], (tx, ty, top), "i_chrome", segs=22)
    s.lathe([(0.0, 0.0), (0.052, 0.0), (0.056, 0.006), (0.056, 0.088), (0.0, 0.090)], (-0.700, 1.335, top), "i_pot", segs=16)
    s.lathe([(0.058, 0.088), (0.060, 0.094), (0.040, 0.112), (0.010, 0.116), (0.012, 0.128), (0.0, 0.133)], (-0.700, 1.335, top), "k_letter", segs=16)


def teapot(s, mat):
    """Bottom at z = 0, spout to +x"""
    s.lathe([(0.0, 0.0), (0.048, 0.0), (0.066, 0.020), (0.072, 0.048), (0.060, 0.080), (0.042, 0.094), (0.044, 0.098), (0.030, 0.110), (0.010, 0.116), (0.008, 0.122), (0.014, 0.130), (0.010, 0.138), (0.0, 0.140)], (0, 0, 0), mat, segs=16)
    s.tube([(0.060, 0, 0.035), (0.092, 0, 0.055), (0.108, 0, 0.092)], 0.010, mat, segs=6, smooth_path=2)
    s.tube([(-0.052, 0, 0.084), (-0.098, 0, 0.088), (-0.108, 0, 0.056), (-0.068, 0, 0.030)], 0.0065, "black_rubber", segs=6, smooth_path=3)


def sides_in(s):
    """Low cupboards at both sides with the till and the scales, a shelf over each"""
    for f in (1, -1):
        y0, y1 = 1.125, 1.448
        s.density = 0.8
        s.box((0.70, y1 - y0 - 0.012, 0.77), (-0.055, f * (y0 + y1 + 0.012) / 2, 0.505), "i_teal", bevel=0.004)
        s.box((0.73, y1 - y0 + 0.004, 0.032), (-0.050, f * (y0 + y1) / 2, 0.906), "i_cream", bevel=0.006)
        s.density = 1.0
        shelf(s, -0.42, 0.26, *sorted((f * 1.290, f * 1.452)), 1.420)
        s.box((0.68, 0.010, 0.036), (-0.08, f * 1.287, 1.408), "i_cream", bevel=0.003)
        for x in (-0.36, 0.20):
            s.prism([(0, 0), (0.13, 0), (0.02, -0.10), (0, -0.11)], 0.018, "i_red", (x, f * 1.452, 1.396), kitchen.TO_Y @ RY(0) if False else kitchen.axes((0, -f, 0), (0, 0, 1), (-f, 0, 0)), bevel=0.002)
    # the till: its keys look at the keeper, a little towards the customers
    s.density = 1.4
    with s.at((-0.015, 1.285, 0.922), RZ(-PI / 2 + 0.75)):
        s.box((0.300, 0.300, 0.085), (0, 0, 0.0425), "i_reg", bevel=0.006, segs=2)
        s.box((0.008, 0.260, 0.058), (0.151, 0, 0.044), "i_brass", bevel=0.003)
        s.sphere(0.012, (0.162, 0, 0.044), "i_brass", u=8, v=6)
        prof = [(0.135, 0.085), (0.128, 0.120), (0.010, 0.215), (-0.010, 0.300), (-0.050, 0.318), (-0.125, 0.318), (-0.138, 0.300), (-0.138, 0.085)]
        sweep(s, prof, -0.135, 0.135, "i_reg", bevel=0.005)
        for y in (-0.139, 0.139):
            s.prism([(a * 1.03 - 0.001, (b - 0.09) * 1.02 + 0.088) for a, b in prof], 0.010, "i_brass", (0, y, 0), kitchen.TO_Y, bevel=0.003)
        nrm = Vector((0.095, 0, 0.118)).normalized()
        for i in range(4):
            for j in range(5):
                p = Vector((0.118 - 0.029 * i, -0.092 + 0.046 * j, 0.130 + 0.0235 * i))
                s.cyl(0.0125, 0.012, p + nrm * 0.010, "i_key" if (i + j) % 6 else "k_letter", rot=Z.rotation_difference(nrm).to_matrix(), segs=8)
        s.box((0.006, 0.200, 0.058), (-0.018, 0, 0.268), "i_key", rot=(0, -0.22, 0), bevel=0.002)
        for j in range(4):
            s.box((0.004, 0.034, 0.040), (-0.0135, -0.066 + 0.044 * j, 0.269), "black_rubber", rot=(0, -0.22, 0), bevel=0.001)
        s.lathe([(0.0, 0.0), (0.045, 0.0), (0.040, 0.010), (0.012, 0.016), (0.0, 0.016)], (-0.085, 0, 0.318), "i_brass", segs=12)
        s.tube([(-0.02, 0.146, 0.19), (-0.02, 0.170, 0.19), (0.045, 0.172, 0.235)], 0.008, "i_brass", segs=6)
        s.sphere(0.015, (0.052, 0.172, 0.240), "k_letter", u=8, v=6)
    # the scales, their face to the customers
    with s.at((0.050, -1.285, 0.922), RZ(0.45)):
        s.lathe([(0.0, 0.0), (0.095, 0.0), (0.100, 0.010), (0.085, 0.026), (0.055, 0.045), (0.045, 0.075), (0.0, 0.080)], (0, 0, 0), "i_scale", segs=16)
        s.lathe([(0.0, 0.0), (0.100, 0.0), (0.108, 0.008), (0.108, 0.048), (0.100, 0.056), (0.0, 0.056)], (-0.028, 0, 0.170), "i_scale", rot=(0, PI / 2, 0), segs=24)
        s.cyl(0.092, 0.003, (0.0285, 0, 0.170), "i_dial", rot=(0, PI / 2, 0), segs=24)
        s.box((0.003, 0.007, 0.080), (0.0325, 0.018, 0.196), "q_needle", rot=(-0.58, 0, 0), bevel=0.001)
        s.cyl(0.010, 0.006, (0.033, 0, 0.170), "i_brass", rot=(0, PI / 2, 0), segs=10)
        s.cyl(0.012, 0.050, (0, 0, 0.300), "i_chrome", segs=8)
        s.lathe([(0.0, 0.004), (0.075, 0.004), (0.120, 0.030), (0.128, 0.031), (0.128, 0.027), (0.078, 0.0), (0.0, 0.0)], (0, 0, 0.322), "i_chrome", segs=22)
    # a stool in the corner behind the scales
    with s.at((-0.295, -1.020 - 0.27, 0.922)):
        pass


def stands(s):
    """Two steps on each side of the counter for the eight products, with their prices"""
    (xl, zl), (xh, zh) = TIER
    for y0, y1 in STANDS:
        L, ym = y1 - y0, (y0 + y1) / 2
        s.density = 1.6
        sweep(s, [(0.402, SILL + 0.001), (0.5135, SILL + 0.001), (0.4985, zl - 0.004), (0.402, zl - 0.004)], y0, y1, "i_cream", bevel=0.003)
        s.box((0.092, L - 0.006, 0.005), (xl - 0.002, ym, zl - 0.0025), "i_felt", bevel=0.001)
        s.box((0.120, L, zh - SILL - 0.006), (xh, ym, (zh + SILL) / 2 - 0.002), "i_teal", bevel=0.004)
        s.box((0.118, L - 0.006, 0.005), (xh, ym, zh - 0.0025), "i_felt", bevel=0.001)
        s.box((0.006, L + 0.006, 0.016), (xh + 0.0625, ym, zh - 0.007), "i_brass", bevel=0.002)
        s.box((0.006, L + 0.006, 0.010), (0.4990, ym, zl - 0.004), "i_brass", bevel=0.002)
        for y in (y0 - 0.004, y1 + 0.004):                                          # cheeks, cut in two steps
            s.prism([(0.310, SILL + 0.001), (0.512, SILL + 0.001), (0.499, zl + 0.012), (0.446, zl + 0.030), (0.440, zh + 0.010), (0.310, zh + 0.010)], 0.010, "i_red", (0, y, 0), kitchen.TO_Y, bevel=0.002)
    s.density = 4.0
    for tag, (y, tier, _) in PLACES.items():
        if tier:
            c, n = Vector((xh + 0.0655, y, zh - 0.050)), Vector((1, 0, 0.22)).normalized()
        else:
            n = Vector((0.055, 0, 0.015)).normalized()
            c = Vector((0.5085, y, SILL + 0.0290))
        v = n.cross(Y).normalized()
        w, h = 0.075, 0.050
        s.box((h, w, 0.003), c, "i_card", rot=kitchen.axes(v, Y, v.cross(Y)), bevel=0.0006)
        card(s, "price_" + tag, c + n * 0.0015, Y, v, (w, h), nrm=n)


def lamps_in(s):
    s.density = 1.0
    for x, y, z in INNER:
        s.tube([(x, y, zr(x) - 0.01), (x + 0.002, y, z + 0.10)], 0.004, "black_rubber", segs=5)
        s.lathe([(0.0, 0.110), (0.016, 0.108), (0.020, 0.085), (0.055, 0.066), (0.112, 0.018), (0.122, 0.0), (0.118, 0.001), (0.108, 0.015), (0.052, 0.058), (0.0, 0.066)], (x, y, z + 0.020), "k_shade", segs=20)
    # the line along the opening that the bags hang from
    for y0, y1 in ((0.78, 1.26), (-0.78, -0.36)):
        s.tube([(0.345, y0, 2.045), (0.345, (y0 + y1) / 2, 2.036), (0.345, y1, 2.045)], 0.0025, "i_chrome", segs=4)


def paints_in(s):
    for mat, k in (("i_teal", 0.35), ("i_cream", 0.25), ("i_red", 0.40)):
        peel(s.paint(mat), k, wood=("#C79A5F", "#8D6438"))
    p = s.paint("i_wall")                                                         # a joint of smoke under the roof
    p.put(p.mul(p.ramp(p.z, 1.6, 2.3), 0.35), lin("#6B4522"))
    dial = quota_dial()
    p = s.paint("i_dial")
    a = 0.45
    p.decal(dial, tuple(Vector((0.050, -1.285, 1.092)) + Vector((0.030 * cos(a), 0.030 * sin(a), 0))), (-sin(a), cos(a), 0), (0, 0, 1), (0.184, 0.184), (cos(a), sin(a), 0), "#25211E", worn=0.0, depth=0.02)


DIAL = []


def quota_dial():
    return DIAL[0]


def inside(s):
    s.art = []
    s.begin("inside")
    for part in (room, cooler, bench, sides_in, stands, lamps_in):
        part(s)
    paints_in(s)
    flush(s, (0, 0, 0))


def inside_styles():
    style("i_header", like="i_cooler")
    style("i_potblue", like="i_pot", a="#3E7FB0", b="#2F6691")
    style("i_scale", like="enamel_white", a="#D8DCCF", b="#BEC4B4", wear=0.4, rust=0.15, dust=0.0)


inside_styles()


# -- what is not for sale ------------------------------------------------------------------------------------------------------
def wares(s):
    """The pieces, each round its own origin; stock_places() says where they stand"""
    s.art = []

    def piece(tag, density):
        org = s.begin(tag)
        s.density = density
        return org

    for k in (1, 2, 3):                                                           # bags, hung by their upper edge, front to +x
        org = piece("bag%d" % k, 2.2)
        w, h, mat = 0.135, 0.188, "w_bag%d" % k

        def bag(side, u, v, k=k):
            y, z = (u - 0.5) * w * (1 - 0.05 * sin(PI * v)), -h * v
            puff = max(0.0, sin(PI * u)) ** 0.55 * max(0.0, sin(PI * min(1, max(0, (v - 0.07) / 0.86)))) ** 0.6
            return side * (0.0012 + 0.026 * puff + 0.003 * puff * sin(9 * u + 5 * v + k)), y, z
        t = bmesh.new()
        nu, nv = 8, 9
        for side in (1, -1):
            g = [[t.verts.new(bag(side, i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
            for j in range(nv):
                for i in range(nu):
                    f = t.faces.new((g[j][i], g[j + 1][i], g[j + 1][i + 1], g[j][i + 1]))
                    f.smooth = True
        s.add(t, mat)
        p = Paint(mat, org)
        for f in (1, -1):
            old.flat(p, "bag%d" % k, (0, 0, -h / 2), (0, f, 0), (0, 0, 1), (w, h), (f, 0, 0), 0.05, 0.38)
        p.put(p.mul(p.ramp(p.absv(p.m("ADD", p.z, h / 2)), h * 0.435, h * 0.442), 0.8), lin("#D9DBDC"), 0.3)
        s.box((0.010, 0.022, 0.030), (0, 0, 0.004), "w_red" if k != 1 else "w_blue", bevel=0.002)

    for k, (fill, lid) in enumerate((("w_sweets", "w_lid"), ("w_simit", "w_lid"), ("w_seeds", "w_blue"))):       # jars
        org = piece("jar%d" % k, 1.7)
        r, h = 0.062, 0.175
        s.lathe([(0.0, 0.0), (r * 0.90, 0.0), (r, 0.010), (r, h * 0.70)], (0, 0, 0), fill, segs=16)
        s.lathe([(r, h * 0.70), (r, h * 0.76), (r * 0.78, h * 0.86), (r * 0.78, h * 0.88)], (0, 0, 0), "w_glass", segs=16)
        s.lathe([(r * 0.84, h * 0.86), (r * 0.86, h * 0.875), (r * 0.86, h * 0.985), (r * 0.78, h), (0, h)], (0, 0, 0), lid, segs=16)
    for mat, sets in (("w_sweets", ("#D8372B", "#F2C233", "#3C8FD0", "#54A84C", "#F07E2A", "#F4EFE2")), ("w_seeds", ("#2E2723", "#D9CDB2", "#443A33", "#C2B394", "#2A2420", "#8D7F69"))):
        p = Paint(mat)
        v = p.n("ShaderNodeTexVoronoi", {"Vector": p.world, "Scale": 62.0 if mat == "w_sweets" else 110.0}, 1)
        d = p.n("ShaderNodeTexVoronoi", {"Vector": p.world, "Scale": 62.0 if mat == "w_sweets" else 110.0}, 0)
        c = p.n("ShaderNodeSeparateColor", {0: v})
        for i, col in enumerate(sets):
            p.put(band(p, c, i / 6, (i + 1) / 6, 0.0005), lin(col), 0.22)
        p.put(p.mul(p.ramp(d, 0.42, 0.62), 0.75), lin("#4A3626"), 0.3)
        p.relief(p.ramp(d, 0.2, 0.62), 0.003)

    org = piece("tin", 1.3)                                                       # a biscuit tin
    s.box((0.17, 0.235, 0.165), (0, 0, 0.0825), "w_tin1", bevel=0.010, segs=2)
    s.box((0.176, 0.241, 0.030), (0, 0, 0.158), "w_foil", bevel=0.006)
    old.flat(Paint("w_tin1", org), "tin1", (0.085, 0, 0.072), Y, Z, (0.215, 0.135), X, 0.01, 0.35)
    org = piece("coffee", 1.5)                                                    # a round tin with bands
    r = 0.050
    s.lathe([(0.0, 0.0), (r * 0.97, 0.0), (r, 0.004), (r, 0.128), (r * 1.03, 0.131), (r * 1.03, 0.146), (r * 0.97, 0.150), (0.0, 0.150)], (0, 0, 0), "w_tin2", segs=16)
    p = Paint("w_tin2", org)
    for lo, hi, c in ((0.030, 0.100, "#F1E3BF"), (0.034, 0.096, "#7B4320"), (0.056, 0.074, "#F1E3BF"), (0.128, 0.152, "#C9A24A")):
        p.put(band(p, p.z, lo, hi, 0.0006), lin(c), 0.35)
    org = piece("wafers", 1.6)                                                    # an open box of bars
    s.box((0.17, 0.155, 0.004), (0, 0, 0.002), "w_card", bevel=0)
    for f in (1, -1):
        s.box((0.17, 0.004, 0.060), (0, f * 0.0755, 0.030), "w_card", bevel=0)
        s.box((0.004, 0.147, 0.045 if f > 0 else 0.110), (f * 0.083, 0, 0.0225 if f > 0 else 0.055), "w_wafer", bevel=0)
    for i in range(5):
        for j in range(2):
            s.box((0.145, 0.024, 0.028), (0.002 * j, -0.058 + 0.029 * i, 0.020 + 0.030 * j), "w_wafer", rot=(0, s.u(-0.02, 0.02) * j, s.u(-0.03, 0.03)), bevel=0.004)
    p = Paint("w_wafer", org)
    q = p.m("FRACT", p.m("ADD", p.m("ADD", p.m("MULTIPLY", p.x, 9.0), p.m("MULTIPLY", p.y, 3.0)), 20.0))
    p.put(band(p, q, 0.30, 0.52, 0.004), lin("#F3D44A"), 0.4)
    p.put(band(p, q, 0.60, 0.66, 0.004), lin("#F2E7F7"), 0.4)
    org = piece("cup", 1.5)                                                       # cups of soup
    s.lathe([(0.0, 0.0), (0.038, 0.0), (0.040, 0.004), (0.052, 0.098), (0.055, 0.100), (0.055, 0.105), (0.0, 0.106)], (0, 0, 0), "w_cup", segs=14)
    p = Paint("w_cup", org)
    p.put(band(p, p.z, 0.020, 0.084, 0.0008), lin("#D8442E"), 0.5)
    w = p.m("ADD", 0.052, p.m("MULTIPLY", p.m("SINE", p.m("MULTIPLY", p.m("ARCTAN2", p.y, p.x), 5.0)), 0.012))
    p.put(p.mul(p.ramp(p.m("SUBTRACT", p.z, w), 0.001, -0.001), band(p, p.z, 0.020, 0.084, 0.0008)), lin("#F2BE3A"), 0.5)
    for k, (a, b, h) in enumerate(((0.30, 0.36, 0.24), (0.24, 0.30, 0.17))):       # cartons with tape
        piece("carton%d" % k, 0.8)
        s.box((a, b, h), (0, 0, h / 2), "w_card", bevel=0.004)
        s.box((a + 0.001, 0.050, 0.0012), (0, 0, h + 0.0006), "w_tape", bevel=0)
        s.box((0.0012, 0.050, 0.07), (a / 2 + 0.0006, 0, h - 0.035), "w_tape", bevel=0)
        s.box((a, 0.003, 0.0008), (0, 0, h + 0.0014), "black_rubber", bevel=0)
    piece("glass", 2.4)                                                           # tea in its small glass, on a saucer
    s.lathe([(0.0, 0.003), (0.030, 0.003), (0.046, 0.010), (0.047, 0.008), (0.031, 0.0), (0.0, 0.0)], (0, 0, 0), "i_pot", segs=12)
    s.lathe([(0.0, 0.004), (0.020, 0.004), (0.023, 0.016), (0.0165, 0.042), (0.0205, 0.062)], (0, 0, 0), "w_tea", segs=10)
    s.lathe([(0.0205, 0.062), (0.0235, 0.078), (0.0215, 0.078), (0.0180, 0.060), (0.0, 0.060)], (0, 0, 0), "w_glass", segs=10)
    org = piece("simit", 1.6)                                                     # a ring with sesame
    P = [(0.048 * cos(a), 0.048 * sin(a), 0.0145 + 0.0015 * sin(5 * a)) for a in [2 * PI * k / 14 for k in range(14)]]
    s.tube(P, 0.0145, "w_simit", segs=7, closed=True)
    p = Paint("w_simit")
    d = p.n("ShaderNodeTexVoronoi", {"Vector": p.world, "Scale": 150.0}, 0)
    p.put(p.mul(p.ramp(d, 0.38, 0.30), p.ramp(p.noise(9.0), 0.36, 0.5)), lin("#EFD9A4"), 0.6)
    p.relief(p.ramp(d, 0.38, 0.30), -0.0015)
    piece("orange", 1.3)
    s.lump(0.037, (0, 0, 0.036), "w_orange", sub=1, rough=0.03, smooth=True)
    piece("lolly", 2.0)                                                           # a pot of lollipops
    s.lathe([(0.0, 0.0), (0.040, 0.0), (0.042, 0.004), (0.042, 0.070), (0.038, 0.070), (0.036, 0.055), (0.0, 0.055)], (0, 0, 0), "w_foil", segs=14)
    for i in range(9):
        a, q = i * 2.399, 0.022 * math.sqrt(i / 9)
        d = Vector((q * cos(a) * 9, q * sin(a) * 9, 1)).normalized()
        p0 = Vector((q * cos(a), q * sin(a), 0.050))
        L = 0.065 + 0.018 * ((i * 0.618) % 1)
        s.tube([p0, p0 + d * L], 0.0018, "i_card", segs=3)
        s.sphere(0.0150, p0 + d * (L + 0.010), ("w_red", "w_orange", "w_green", "w_blue")[i % 4], u=8, v=5)
    piece("fruitbox", 1.0)
    crate(s, 0.36, 0.30, 0.13, "q_bin", rows=2)
    piece("radio", 1.7)                                                           # an old set on the shelf
    s.box((0.085, 0.260, 0.155), (0, 0, 0.0835), "w_radio", bevel=0.012, segs=2)
    s.box((0.004, 0.120, 0.100), (0.0435, -0.055, 0.082), "w_foil", bevel=0.001)
    for k in range(7):
        s.box((0.004, 0.112, 0.006), (0.0465, -0.055, 0.044 + 0.0127 * k), "w_radio", bevel=0)
    s.box((0.004, 0.105, 0.040), (0.0435, 0.066, 0.118), "i_card", bevel=0.001)
    for y in (0.038, 0.094):
        s.cyl(0.016, 0.014, (0.049, y, 0.062), "i_brass", rot=(0, PI / 2, 0), segs=12)
    s.tube([(0.0, -0.110, 0.158), (0.0, -0.105, 0.190), (0.0, 0.105, 0.190), (0.0, 0.110, 0.158)], 0.005, "i_brass", segs=5, smooth_path=2)
    s.tube([(-0.03, 0.115, 0.160), (-0.035, 0.03, 0.42)], 0.0020, "w_foil", segs=4)


style("w_sweets", like="w_sweet")
style("w_seeds", like="w_sweet")
style("w_radio", like="plastic_orange", a="#C2502E", b="#A54124", under="#E09A7C", wear=0.3, dust=0.0)

OLD_GOODS = ("Samsun", "Maltepe", "RoketGold", "Mentol", "Kola", "Gazoz", "Enerji", "Rulo")


def stock_places(rng):
    """[(tag, matrix)]; tags with a capital are the goods of G-115"""
    out = []
    put = lambda tag, x, y, z, a=0.0, m=None: out.append((tag, MV(x, y, z) @ RZ(a) @ (m or Matrix())))
    j = lambda d: rng.uniform(-d, d)
    # behind the glass of the cooler; what is behind the front rows hardly shows
    ym = -0.820
    for z, tag, step in ((1.440, "Enerji", 0.074), (1.180, "Kola", 0.086), (0.900, "Gazoz", 0.076), (0.620, "Kola", 0.086)):
        n = int(0.47 / step)
        for row in range(2):
            for i in range(n):
                if not (row == 0 and (tag, i) in (("Kola", 1), ("Gazoz", 4))) and not (tag == "Enerji" and row and i % 2):
                    put(tag, -0.555 - row * step, ym + (i - (n - 1) / 2) * step + j(0.003), z, j(0.5))
    # shelves over the tea
    z = 1.500
    for i, tag in enumerate(("jar0", "jar1", "jar2")):
        put(tag, -0.760 + j(0.01), 0.575 + 0.138 * i, z, j(1.0))
    put("tin", -0.760, 1.080, z, 0.06)
    for i, (y, k) in enumerate(((1.245, 0), (1.352, 0), (1.300, 1))):
        put("coffee", -0.752 + j(0.01), y, z + 0.1505 * k, j(2.0))
    z = 1.770
    for b, (tag, y) in enumerate((("Samsun", 0.585), ("Maltepe", 0.815), ("RoketGold", 1.045), ("Mentol", 1.275))):
        for x in (-0.690, -0.735):
            for f in (-0.5, 0.5, 1.5) if x < -0.7 or b % 2 else (-0.5, 0.5):
                put(tag, x + j(0.003), y + (f - 0.5) * 0.090 + j(0.002), z, j(0.05))
        put(tag, -0.712 + j(0.004), y - 0.02 + j(0.02), z + 0.121, j(0.12))
    z = 2.035
    put("carton1", -0.775, 0.640, z, 0.05)
    put("Rulo", -0.720, 0.880, z, 0.4)
    put("Rulo", -0.725, 0.995, z, 1.4)
    put("radio", -0.735, 1.215, z, -0.10)
    # beside the cooler: cartons, a box of oranges on top
    put("carton0", -0.700, -1.290, FLOOR, 0.04)
    put("carton0", -0.695, -1.285, FLOOR + 0.243, -0.05)
    put("carton0", -0.705, -1.290, FLOOR + 0.486, 0.03)
    put("carton1", -0.690, -1.290, FLOOR + 0.729, -0.06)
    put("fruitbox", -0.680, -1.290, FLOOR + 0.901, PI / 2 + 0.03)
    for k in range(11):
        a, q, lay = k * 2.399, 0.105 * math.sqrt((k % 8 + 0.3) / 8), k // 8
        put("orange", -0.680 + q * cos(a) * (1 - 0.4 * lay), -1.290 + q * sin(a) * 1.15 * (1 - 0.4 * lay), FLOOR + 0.935 + 0.050 * lay, j(3), RX(j(0.8)))
    put("carton1", -0.660, -0.820, 1.906, 0.12)                                       # on the cooler
    put("carton0", -0.660, -0.820 + 0.0, 1.906, 1.6) if False else None
    # tray
    for k, (x, y) in enumerate(((-0.055, -0.045), (0.050, -0.050), (0.0, 0.055))):
        put("glass", -0.640 + x, 1.075 + y, 0.933, k * 1.1)
    # side shelves
    for i, tag in enumerate(("cup", "cup", "cup", "cup", "cup")):
        put(tag, 0.195 - 0.118 * i, 1.372, 1.420, j(2))
    for i in range(3):
        put("cup", 0.136 - 0.118 * i, 1.372, 1.527, j(2))
    for i in range(3):
        put("wafers", 0.165 - 0.180 * i, -1.368, 1.420, PI / 2 + j(0.05))
    put("wafers", 0.075, -1.368, 1.482, PI / 2 + 0.06)
    put("coffee", -0.350, -1.368, 1.420, 0.3)
    # rings on a plate beside the till, lollipops at the end of the counter
    for k in range(4):
        put("simit", -0.310 + j(0.004), 1.265 + j(0.004), 0.922 + 0.028 * k, k * 0.7, RX(j(0.05)))
    for k in range(3):
        put("simit", -0.300 + j(0.004), 1.375 + j(0.004), 0.922 + 0.028 * k, k * 0.5)
    put("lolly", 0.435, 1.165, SILL, 0.0)
    put("wafers", 0.435, -0.905, SILL, -0.05)
    # bags on the line along the opening
    for i, (y, k) in enumerate(((0.830, 1), (0.975, 3), (1.120, 2), (-0.440, 3), (-0.600, 1))):
        put("bag%d" % k, 0.345, y, 2.028 + (0.004 if i % 2 else 0), j(0.12), RX(j(0.05)) @ RY(j(0.05)))
    for i, (y, k) in enumerate(((0.905, 2), (1.050, 1), (1.200, 3))):
        put("bag%d" % k, 0.300, y, 2.028, j(0.2), RX(j(0.05)))
    return out


# -- what glows, the pane ------------------------------------------------------------------------------------------------------
WARM, COOL, DEADC, ALWAYS = (0.25, 0.17), (0.25, 0.50), (0.25, 0.83), (0.75, 0.17)   # u > 0.5: also when the canteen is shut; v: warm, cool, never


def glow(bm, uv, first):
    slots = ["M_Kantin_Glow", "M_Kantin_Glass"]
    x, zc = SIGN[0], 2.795

    def put(build, code, smooth=True):
        n0 = len(bm.faces)
        common.tint(bm, uv, build, first, code)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[n0:]:
            f.smooth = smooth

    def name(t):
        for o, hole in letters()[0]:
            letter_mesh(t, [(a, b + zc) for a, b in grow(o, -0.0125)], [(a, b + zc) for a, b in grow(hole[::-1], -0.0125)] if hole else None, x, x + 0.0475, "front")
    put(name, WARM, False)

    def ball(t, c, r, axis=Z, squash=1.0, u=8, v=5):
        b = bmesh.new()
        bmesh.ops.create_uvsphere(b, u_segments=u, v_segments=v, radius=r)
        q = Z.rotation_difference(Vector(axis)).to_matrix()
        for w in b.verts:
            w.co = q @ Vector((w.co.x, w.co.y, w.co.z * squash)) + Vector(c)
        me = bpy.data.meshes.new("b")
        b.to_mesh(me)
        b.free()
        t.from_mesh(me)
    live = [q for i, q in enumerate(BULBS) if i not in DEAD]
    put(lambda t: [ball(t, (x + 0.043, y, z), 0.0175, X, 1.25, 7, 5) for y, z in live], WARM)
    put(lambda t: [ball(t, (x + 0.043, *BULBS[i]), 0.0175, X, 1.25, 7, 5) for i in DEAD], DEADC)
    put(lambda t: [ball(t, p, 0.034, Z, 1.25, 12, 8) for p in LAMPS], WARM)
    put(lambda t: [ball(t, p, 0.032, Z, 1.25, 10, 7) for p in INNER], WARM)
    put(lambda t: ball(t, BACK_LAMP, 0.022, Z, 1.25, 10, 7), ALWAYS)

    def tube_(t):
        bmesh.ops.create_cube(t, size=1.0)
        for v in t.verts:
            v.co = Vector((v.co.x * 0.012 - 0.462, v.co.y * 0.46 - 0.82, v.co.z * 0.016 + 1.640))
    put(tube_, COOL, False)
    xg, ym = -0.428, -0.820
    common.quad(bm, uv, [(xg, ym - 0.243, 0.461), (xg, ym + 0.243, 0.461), (xg, ym + 0.243, 1.619), (xg, ym - 0.243, 1.619)], [(0, 0), (1, 0), (1, 1), (0, 1)], first + 1)
    return slots


# -- collision -----------------------------------------------------------------------------------------------------------------
def boxes():
    """[centre, size] in metres, these axes. The opening over the counter is free: the class has a box of its own there"""
    zt = 2.42
    b = [((-0.195, 0, 0.44), (1.62, 3.12, 1.10)),                                     # up to the counter
         ((0.650, 0, 1.012), (0.62, 2.97, 0.058)),                                  # counter
         ((-0.970, 0, (0.98 + zt) / 2 - 0.05), (0.10, 3.12, zt - 1.05)),               # back
         ((0.590, 0, 2.255), (0.14, 3.24, 0.39)),                                   # over the opening
         ((-0.340, 0, 2.355), (1.98, 3.60, 0.10)),                                  # roof, a little lower at its back in truth
         ((0.610, 0, 2.90), (0.12, 3.26, 0.92)),                                    # front board and sign
         ((1.625, 0, -0.04), (1.21, 2.84, 0.24)),                                   # step
         ((0.880, -1.780, 0.27), (0.35, 0.35, 0.54)),                                # bin
         ((0.300, -1.755, 0.34), (0.32, 0.36, 0.70)),                                # gas bottle
         ((-0.475, -1.770, 0.28), (0.53, 0.40, 0.58)),                               # crates
         ((0.300, 1.765, 0.255), (0.45, 0.34, 0.53)),
         ((0.860, 1.760, 0.17), (0.27, 0.27, 0.36)),                                 # flowers
         ((-0.830, 1.795, 0.40), (0.48, 0.48, 0.82))]                                # barrel
    for f in (1, -1):
        b.append(((-0.195, f * 1.505, (0.98 + zt) / 2 - 0.03), (1.62, 0.11, zt - 1.02)))     # sides
        b.append(((0.565, f * 1.405, 1.55), (0.12, 0.29, 1.06)))                      # beside the opening
    return b


# -- steps ---------------------------------------------------------------------------------------------------------------------
def keep(name, objects):
    p = os.path.join(WORK, name + ".blend")
    bpy.data.libraries.write(p, set(objects), path_remap="ABSOLUTE", fake_user=True, compress=True)
    print("[KANTIN] kept", p)


def fetch(name):
    with bpy.data.libraries.load(os.path.join(WORK, name + ".blend")) as (src, dst):
        dst.objects = list(src.objects)
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        o.hide_render = False
    return {o.name.split(".")[0]: o for o in dst.objects}


def cutout(s, name, items):
    """The baked pieces as an object; items as in Parts.export"""
    bm = bmesh.new()
    uv, suv = bm.loops.layers.uv.new("UVMap"), s.src.loops.layers.uv.active
    for tag, mx in items:
        a, b, off = s.tags[tag]
        mx = mx @ Matrix.Translation(-off)
        new = {}
        for f in s.src.faces[a:b]:
            for v in f.verts:
                if v not in new:
                    new[v] = bm.verts.new(mx @ v.co)
            g = bm.faces.new([new[v] for v in f.verts])
            for l0, l1 in zip(f.loops, g.loops):
                l1[uv].uv = l0[suv].uv
            g.smooth = f.smooth
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(s.mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    print("[KANTIN] %s: %d triangles" % (name, sum(len(p.vertices) - 2 for p in me.polygons)))
    return o


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def painter(s):
    """One Paint per style and place"""
    known = {}

    def get(mat, org=(0, 0, 0)):
        return known.setdefault((mat, tuple(org)), Paint(mat, org))
    return get


def do_raw():
    DIAL[:] = [quota.dial_png()]
    pictures()
    Kiosk.raw = True
    s = Kiosk("KantinRaw", 125)
    s.paint = painter(s)
    outside(s)
    inside(s)
    # the curtain is up: only its bar shows
    s._end = lambda: None
    me = bpy.data.meshes.new("raw")
    extra = bmesh.new()
    s.bm.to_mesh(me)
    ob = bpy.data.objects.new("raw", me)
    bpy.context.scene.collection.objects.link(ob)
    for m in s.mats:
        me.materials.append(kit._material(m))
    print("[KANTIN] raw: %d triangles" % tris(ob))
    uv = extra.loops.layers.uv.new("UVMap")
    slots = glow(extra, uv, 0)
    g = bpy.data.meshes.new("glow")
    extra.to_mesh(g)
    for n in slots:
        g.materials.append(shine(n))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("glow", g))
    lights(1.0)
    pics("ilk", (("", (5.7, 2.9, 1.80), (0.35, 0.0, 1.62), 34), ("_sol", (3.4, -4.4, 1.75), (0.2, -0.7, 1.5), 32), ("_arka", (-4.6, 3.3, 2.2), (-0.3, 0, 1.35), 32)))


def shine(name):
    """Preview only"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    if "Glass" in name:
        b.inputs["Transmission Weight"].default_value, b.inputs["Roughness"].default_value, b.inputs["IOR"].default_value = 1.0, 0.02, 1.02
        return m
    uv, sep = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs[0], sep.inputs[0])
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = "CONSTANT"
    e = r.color_ramp.elements
    e[0].position, e[0].color = 0.0, (1.0, 0.62, 0.27, 1)
    e[1].position, e[1].color = 0.34, (0.75, 0.92, 1.0, 1)
    k = e.new(0.67)
    k.color = (0.02, 0.018, 0.015, 1)
    nt.links.new(sep.outputs[1], r.inputs[0])
    nt.links.new(r.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 2.2
    b.inputs["Base Color"].default_value = (0.8, 0.7, 0.5, 1)
    return m


def lights(k):
    """The lamps as real lights, only here: for the bake and the pictures"""
    out = []
    for n, (p, w, c, r) in enumerate([(p, 9.0, (1.0, 0.70, 0.40), 0.03) for p in LAMPS] + [(p, 16.0, (1.0, 0.72, 0.42), 0.03) for p in INNER]):
        d = bpy.data.lights.new("lamp%d" % n, "POINT")
        d.energy, d.color, d.shadow_soft_size = w * k, c, r
        o = bpy.data.objects.new("lamp%d" % n, d)
        o.location = (p[0], p[1], p[2] - 0.045)
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    d = bpy.data.lights.new("cool", "AREA")
    d.energy, d.color, d.shape, d.size, d.size_y = 5.0 * k, (0.80, 0.93, 1.0), "RECTANGLE", 0.44, 0.03
    o = bpy.data.objects.new("cool", d)
    o.location, o.rotation_euler = (-0.470, -0.82, 1.620), (0, 0.45, PI)
    o.rotation_euler = Vector((-0.10, 0, -0.55)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    d2 = d.copy()                                                                 # further down, as a real one has a tube along its side
    d2.energy, d2.size, d2.size_y = 7.0 * k, 0.02, 1.0
    o2 = bpy.data.objects.new("cool2", d2)
    o2.location, o2.rotation_euler = (-0.462, -0.590, 1.05), Vector((-0.15, -0.3, 0)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o2)
    return out + [o, o2]


def pics(prefix, shots, size=(1500, 1000), sun=2.6, sky=0.55, samples=48):
    sc = bpy.context.scene
    if "KitGround" not in bpy.data.objects:
        kit.shoot(prefix + "_tmp", ((-1, -1, 0), (1, 1, 1)), size=(64, 48))
        os.remove(os.path.join(kit.PREVIEW, prefix + "_tmp.png"))
        for o in bpy.data.objects:
            if o.type == "LIGHT" and o.data.type == "SUN":
                o.rotation_euler, o.data.energy = Vector((-0.55, -0.62, -0.75)).to_track_quat("-Z", "Y").to_euler(), sun
    next(x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND").inputs[1].default_value = sky
    for tag, eye, to, lens in shots:
        c = bpy.data.cameras.new("c")
        c.lens = lens
        o = bpy.data.objects.new("c", c)
        o.location, o.rotation_euler = eye, (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(o)
        sc.camera = o
        sc.render.engine = "CYCLES"
        kit._gpu(sc)
        sc.cycles.samples, sc.cycles.use_denoising = samples, True
        sc.render.resolution_x, sc.render.resolution_y = size
        sc.render.filepath = os.path.join(kit.PREVIEW, prefix + tag + ".png")
        bpy.ops.render.render(write_still=True)
        print("[KANTIN] picture", sc.render.filepath)


def do_hut(q):
    s = Kiosk("KantinHut", 125)
    s.paint = painter(s)
    outside(s)
    s.bake(int(4096 * q))
    obs = [cutout(s, "hut", [("hut", Matrix())]), cutout(s, "shutter", [("shutter", Matrix())]), cutout(s, "link", [("link", Matrix())])]
    keep("hut", obs)


def do_inside(q):
    DIAL[:] = [quota.dial_png()]
    pictures()
    s = Kiosk("KantinInside", 126)
    s.paint = painter(s)
    inside(s)
    s.bake(int(4096 * q))
    keep("inside", [cutout(s, "inside", [("inside", Matrix())])])


def do_goods(q):
    import random
    pictures()
    s = Kiosk("KantinGoods", 127)
    s.paint = painter(s)
    wares(s)
    s.bake(int(2048 * q))
    its = stock_places(random.Random(125))
    new = cutout(s, "goods", [i for i in its if i[0] in s.tags])
    # the goods of G-115 keep their own atlas; the copies in the back are thinned out
    parts = [new]
    for tag in OLD_GOODS:
        bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, "SM_Canteen_%s.fbx" % tag))
        o = bpy.context.selected_objects[0]
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        n0 = tris(o)
        if n0 > 150:
            m = o.modifiers.new("d", "DECIMATE")
            m.ratio = 0.42 if tag != "Rulo" else 0.5
            bpy.ops.object.modifier_apply(modifier="d")
        print("[KANTIN] %s: %d -> %d triangles" % (tag, n0, tris(o)))
        for t, mx in its:
            if t == tag:
                c = o.copy()
                c.data = o.data.copy()
                c.data.transform(mx)
                bpy.context.scene.collection.objects.link(c)
                parts.append(c)
        bpy.data.objects.remove(o)
    slot = shine("M_CanteenGoods")
    nt = slot.node_tree
    nt.nodes.clear()
    b, out, t = nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(common.TEX, "T_CanteenGoods_BC.png"))
    nt.links.new(t.outputs[0], b.inputs["Base Color"])
    nt.links.new(b.outputs[0], out.inputs[0])
    for o in parts[1:]:
        o.data.materials.clear()
        o.data.materials.append(slot)
        o.data.uv_layers[0].name = "UVMap"
    for m in list(bpy.data.materials):                                            # the imported files brought their own of that name
        if m is not slot and m.name.startswith("M_CanteenGoods"):
            bpy.data.materials.remove(m)
    slot.name = "M_CanteenGoods"
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = new
    bpy.ops.object.join()
    print("[KANTIN] goods with the old ones: %d triangles, slots %s" % (tris(new), [m.name for m in new.data.materials]))
    keep("goods", [new])


def write(o, name):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    o.name = name
    bpy.ops.export_scene.fbx(filepath=os.path.join(SRC, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                             use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, colors_type="SRGB")
    v = [o.matrix_world @ q.co for q in o.data.vertices]
    lo, hi = [min(q[i] for q in v) for i in range(3)], [max(q[i] for q in v) for i in range(3)]
    print("[KANTIN] %s: %d triangles, slots %s, Unreal cm x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (
        name, tris(o), [m.name for m in o.data.materials], lo[0] * 100, hi[0] * 100, -hi[1] * 100, -lo[1] * 100, lo[2] * 100, hi[2] * 100))


def loop(link_ob):
    """The loop of chain: two straight strands beside each other and a bow below. UV1 = (place along the loop, offset in its plane),
    UV2 = (offset across it, 0), all in cm: the material moves every point on along the loop and bends the links in the bow."""
    gap, low = 0.035, -(TOP - 1.14)
    arc = PI * gap
    ln, over = -low - gap, 0.070                                                   # one strand, what is up in the box

    def place(q):
        """q runs down the strand at +y, round the bow and up the one at -y; 0 = the upper edge of the opening"""
        if q < ln:
            return Vector((0, gap, -q)), Vector((0, 0, -1)), Vector((0, 1, 0))
        if q < ln + arc:
            a = (q - ln) / gap
            return Vector((0, gap * cos(a), -ln - gap * sin(a))), Vector((0, -sin(a), -cos(a))), Vector((0, cos(a), -sin(a)))
        return Vector((0, -gap, -ln + (q - ln - arc))), Vector((0, 0, 1)), Vector((0, -1, 0))
    total = 2 * ln + arc
    n = 2 * round((total + 2 * over) / LINK / 2)
    bm = bmesh.new()
    uv, u1, u2 = (bm.loops.layers.uv.new(k) for k in ("UVMap", "Loop", "Side"))
    src = link_ob.data
    suv = src.uv_layers.active.data
    for k in range(n):
        q0 = -over + LINK * (k + 0.5)
        P = []
        for v in src.vertices:
            a, b = (v.co.y, v.co.x) if k % 2 else (v.co.x, v.co.y)
            P.append((q0 - v.co.z, a, b))                                          # along, in the plane, across
        new = []
        for q, a, b in P:
            c, _, o = place(q)
            new.append(bm.verts.new(c + o * a + Vector((b, 0, 0))))
        for p in src.polygons:
            vs = [new[i] for i in p.vertices]
            f = bm.faces.new(vs)
            f.smooth = True
            for l, li, i in zip(f.loops, p.loop_indices, p.vertices):
                l[uv].uv, l[u1].uv, l[u2].uv = suv[li].uv, (P[i][0] * 100, P[i][1] * 100), (P[i][2] * 100, 0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("chain")
    bm.to_mesh(me)
    me.materials.append(src.materials[0])
    o = bpy.data.objects.new("chain", me)
    bpy.context.scene.collection.objects.link(o)
    json.dump(dict(gap=gap * 100, strand=ln * 100, link=LINK * 200), open(os.path.join(SRC, "chain_g125.json"), "w"))
    print("[KANTIN] chain: %d links, strand %.2f cm, bow %.2f cm" % (n, ln * 100, arc * 100))
    return o


def do_light(q):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next((x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"), None) or sc.world.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.75, 0.86, 1.0, 1), 0.10
    o = {**fetch("hut"), **fetch("inside"), **fetch("goods")}
    chain, link_ob = loop(o["link"]), o["link"]
    link_ob.hide_render = True
    o["shutter"].location = (0.56, 0, TOP + 0.96)                                    # open
    chain.location = (CHAIN[0], CHAIN[1], TOP)
    lights(1.0)
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    b = sc.render.bake
    b.use_pass_direct, b.use_pass_indirect, b.use_pass_color = True, True, False

    def bake(ob, n):
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        sc.cycles.samples = n
        bpy.ops.object.bake(type="DIFFUSE")

    # walls and furniture: a picture on the same UVs
    size = int(2048 * q)
    im = bpy.data.images.new("L", size, size, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    m = o["inside"].data.materials[0]
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = im
    m.node_tree.nodes.active = t
    b.target, b.margin = "IMAGE_TEXTURES", 8
    bake(o["inside"], 512)
    m.node_tree.nodes.remove(t)
    a = np.empty(size * size * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(size, size, 4)
    lum = a[..., :3].max(axis=2)
    ref = float(np.percentile(lum[lum > 0.001], 97.0))
    # soft shoulder: the spots right under a bulb do not burn out
    # and the corners are lifted a little
    tone = lambda v: (lambda x: np.where(x < 0.7, x, 0.7 + 0.3 * (1 - np.exp(-(x - 0.7) / 0.3))))((np.maximum(v, 0) / ref) ** 0.82)
    print("[KANTIN] light: 97 %% of the inside is under %.3f" % ref)
    for _ in range(1):                                                            # what is left of the noise
        k = a[..., :3]
        a[..., :3] = (k * 4 + np.roll(k, 1, 0) + np.roll(k, -1, 0) + np.roll(k, 1, 1) + np.roll(k, -1, 1)) / 8
    a[..., :3] = np.power(np.clip(tone(a[..., :3]), 0, 1), 1 / 2.2)
    a[..., 3] = 1
    out = bpy.data.images.new("T_KantinInside_L", size, size)
    out.colorspace_settings.name = "Non-Color"
    out.pixels.foreach_set(a.ravel())
    out.filepath_raw, out.file_format = os.path.join(common.TEX, "T_KantinInside_L.png"), "PNG"
    out.save()

    # goods: they share their pictures, so the light is in the corners of their faces
    me = o["goods"].data
    lay = me.color_attributes.new("Light", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = lay
    b.target = "VERTEX_COLORS"
    bake(o["goods"], 512)
    v = np.empty(len(lay.data) * 4, np.float32)
    lay.data.foreach_get("color", v)
    v = v.reshape(-1, 4)
    v[:, :3] = np.clip(tone(v[:, :3]), 0, 1)
    v[:, 3] = 1
    me.color_attributes.remove(lay)
    lay = me.color_attributes.new("Light", "BYTE_COLOR", "CORNER")
    lay.data.foreach_set("color", v.ravel())
    me.color_attributes.active_color = me.color_attributes["Light"]
    me.color_attributes.render_color_index = 0
    print("[KANTIN] goods: light %.3f..%.3f, middle %.3f" % (v[:, :3].min(), v[:, :3].max(), v[:, :3].mean()))
    for c in list(bpy.data.objects):
        if c.type == "LIGHT":
            bpy.data.objects.remove(c)

    # the files
    extra = bmesh.new()
    slots = glow(extra, extra.loops.layers.uv.new("UVMap"), 0)
    g = bpy.data.meshes.new("glow")
    extra.to_mesh(g)
    for n in slots:
        g.materials.append(shine(n))
    go = bpy.data.objects.new("glow", g)
    sc.collection.objects.link(go)
    bpy.ops.object.select_all(action="DESELECT")
    for c in (go, o["inside"], o["hut"]):
        c.select_set(True)
    bpy.context.view_layer.objects.active = o["hut"]
    bpy.ops.object.join()
    write(o["hut"], "SM_Kantin_Hut")
    write(o["goods"], "SM_Kantin_Goods")
    for c, n in ((o["shutter"], "SM_Kantin_Shutter"), (chain, "SM_Kantin_Chain")):
        c.location = (0, 0, 0)
        bpy.context.view_layer.update()
        write(c, n)
    p = os.path.join(SRC, "boxes_g36.json")                                        # the file that the kit and the import use
    all_ = json.load(open(p)) if os.path.exists(p) else {}
    all_["SM_Kantin_Hut"] = [[round(100 * q, 2) for q in (c[0], -c[1], c[2], *d)] + [0.0] for c, d in boxes()]
    json.dump(all_, open(p, "w"), indent=0)
    json.dump({k: [round(TIER[t][0] * 100, 1), round(-y * 100, 1), round(TIER[t][1] * 100, 1)] for k, (y, t, _) in PLACES.items()}, open(os.path.join(SRC, "places_g125.json"), "w"), indent=0)
    keep("all", [o["hut"], o["goods"], o["shutter"], chain])


def do_check():
    """Everything in Unreal cm"""
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = fetch("all")
    say = lambda *a: print("[KANTIN] check:", *a)
    pts, polys, name = [], [], []

    def take(ob, at=Vector(), tag=None):
        n = len(pts)
        for v in ob.data.vertices:
            w = v.co + at
            pts.append(Vector((w.x * 100, -w.y * 100, w.z * 100)))
        for q in ob.data.polygons:
            polys.append([n + i for i in q.vertices])
            name.append(tag or "%s/%s" % (ob.name, ob.data.materials[q.material_index].name))
    take(o["SM_Kantin_Hut"])
    take(o["SM_Kantin_Goods"])
    a, b = len(pts), len(polys)
    low = [p for p in pts if p.z < 60]
    say("below 60 cm x %.0f..%.0f y %.0f..%.0f; all x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % tuple(f(getattr(p, k) for p in q) for q, ks in ((low, "xy"), (pts, "xyz")) for k in ks for f in (min, max)))
    into = {}
    for q, n in zip(polys, name):
        c = sum((pts[i] for i in q), Vector()) / len(q)
        if -40 < c.x < 30 and abs(c.y) < 110 and 13 < c.z < 195:
            k = into.setdefault(n, [0, c.copy(), c.copy()])
            k[0] += 1
            for i in range(3):
                k[1][i], k[2][i] = min(k[1][i], c[i]), max(k[2][i], c[i])
    say("in the keeper's room:", {n: (k[0], [round(x) for x in k[1]], [round(x) for x in k[2]]) for n, k in into.items()} or "nothing")
    # he himself and the chain stand in the way as well
    for (x0, x1, y0, y1, z0, z1), n in (((-14, 22, -38, 38, 12, 180), "keeper"), ((22, 66, -44, 44, 104, 117), "keeper's hands")):
        i = len(pts)
        pts.extend(Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1))
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            polys.append([i + k for k in q])
            name.append(n)
    take(o["SM_Kantin_Chain"], Vector((CHAIN[0], CHAIN[1], TOP)))
    take(o["SM_Kantin_Shutter"], Vector((0.56, 0, TOP + 0.96)), "shutter")
    size = {"Kola": (3.9, 14), "Enerji": (3.2, 17.5), "Gazoz": (3.4, 19), "Rulo": (5.6, 10.6)}
    spots = {k: Vector((TIER[t][0] * 100, -y * 100, TIER[t][1] * 100)) for k, (y, t, _) in PLACES.items()}
    for tag, at in spots.items():
        r_, h = size.get(tag, (4.2, 12))
        i = len(pts)
        d = r_ if tag in size else 1.6
        pts.extend(at + Vector((x * d, y * r_, z)) for x in (-1, 1) for y in (-1, 1) for z in (0.2, h))
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            polys.append([i + k for k in q])
            name.append(tag)
    tree = BVHTree.FromPolygons(pts, polys)
    for tag, at in spots.items():
        r_, h = size.get(tag, (4.2, 12))
        worst, by, mid = 1.0, {}, 0
        for x in range(150, 236, 17):
            for y in range(-100, 101, 20):
                eye, seen, n = Vector((x, y, 180)), 0, 0
                for q in (-0.8, -0.4, 0, 0.4, 0.8):
                    for z in (0.12, 0.35, 0.6, 0.9):
                        to = at + Vector((0, q * r_, z * h))
                        hit = tree.ray_cast(eye, (to - eye).normalized())
                        n += 1
                        if hit[2] is not None and name[hit[2]] != tag:
                            by[name[hit[2]]] = by.get(name[hit[2]], 0) + 1
                        else:
                            seen += 1
                worst = min(worst, seen / n)
                hit = tree.ray_cast(eye, (at + Vector((0, 0, 6.5)) - eye).normalized())
                mid += hit[2] is not None and name[hit[2]] != tag
        near = min((at - p).length for k, p in spots.items() if k != tag)
        say("%-10s %s seen from everywhere at least %.0f %%, middle hidden from %d spots, next product %.0f cm; in the way: %s" % (tag, tuple(round(v, 1) for v in at), worst * 100, mid, near, by or "nothing"))


def do_pics():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    o = fetch("all")
    o["SM_Kantin_Shutter"].location = (0.56, 0, TOP + 0.96)
    o["SM_Kantin_Chain"].location = (CHAIN[0], CHAIN[1], TOP)
    for tag, (y, t, _) in PLACES.items():
        bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, "SM_Canteen_%s.fbx" % tag))
        p = bpy.context.selected_objects[0]
        p.location = (TIER[t][0], y, TIER[t][1])
        p.data.materials.clear()
        p.data.materials.append(o["SM_Kantin_Goods"].data.materials[1])
    lights(1.0)
    pics("son", (("_butun", (4.6, 2.3, 1.72), (0.5, 0.0, 1.55), 34), ("_musteri", (1.95, 0.10, 1.80), (0.0, 0.05, 1.42), 20), ("_arka", (-4.2, -3.0, 1.9), (-0.2, 0, 1.25), 34),
                 ("_sol", (1.6, -4.2, 1.7), (0.1, -1.0, 1.2), 34), ("_sag", (1.6, 4.2, 1.7), (0.1, 1.0, 1.2), 34)))


def main():
    names, q = args()
    if "raw" in names:
        do_raw()
    if "hut" in names:
        do_hut(q)
    if "inside" in names:
        do_inside(q)
    if "goods" in names:
        do_goods(q)
    if "light" in names:
        do_light(q)
    if "check" in names:
        do_check()
    if "pics" in names:
        do_pics()


if __name__ == "__main__":
    main()
