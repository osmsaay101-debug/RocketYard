"""
The canteen of the dorm, where the kitchen was (G-115). Two texture sets: T_Canteen (the hut) and T_CanteenGoods (what is sold).

  SM_DormCanteen             a hut of boards under a tin roof: counter, barred window, shelves behind it, the lit name over the roof
  SM_DormCanteen_Stock       the rest of the goods behind and over those for sale
  SM_Canteen_<row>           the eight products of DT_Canteen, origin at the middle of the bottom, front to +X
  SM_Canteen_Cigarette       what he smokes: the filter at the origin, the lit end up

  blender.exe --background --factory-startup --python build_dorm_canteen_g115.py -- [art] [goods] [hut] [q=0.5]

Metres, Z up, the front looks at +X, +Y is the right hand of who stands before it; Unreal gets (x, -y, z).
ADormCanteen (Activities/DormCanteen.cpp) knows the window; DT_Canteen the places on the shelf: x 0.60, z 1.12 and 1.46, every 0.44 m.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_quota_station_g105 as quota  # noqa: E402  (its woods, tins and paints: the two stand on the same islands)
import build_roadside_g36_common as common  # noqa: E402
import dorm_detail_kit as kit  # noqa: E402
from build_roadside_g36_common import PI, Matrix, Paint, Parts, Vector, args, bmesh, bpy, lin, math, style  # noqa: E402

common.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "DormIsland", "Canteen")
common.TEX = kit.TEX = os.path.join(common.OUT, "Textures")
common.WORK = kit.OUT = kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "CanteenPreview")
for d in (common.TEX, common.WORK):
    os.makedirs(d, exist_ok=True)
RX, RY, RZ, MV = quota.RX, quota.RY, quota.RZ, quota.MV

HUT, STOCK = "SM_DormCanteen", "SM_DormCanteen_Stock"
TILT, LIFT = 0.155, 2.42
under = lambda x: LIFT + math.tan(TILT) * x                                         # lower side of the tin
WIDE, BACK, FRONT, OPEN = 1.42, -1.0, 0.90, 1.12                                    # corner posts (y, x, x), half of the window
LOW, HIGH = 1.12, 1.46                                                             # tops of the two shelves
COLS = (-0.66, -0.22, 0.22, 0.66)

style("c_front", like="wood_weathered", a="#3F7F79", b="#2B5E5B", under="#A98F6C", wear=0.75, dust=0.5)
style("c_frame", like="wood_weathered", a="#D9CDAF", b="#B3A583", under="#9A7F5C", wear=0.6, dust=0.1)
style("c_case", like="wood_pale", a="#B98F5C", b="#8B673E", under="#D8B788", wear=0.4, dust=0.0)
style("c_sign", like="paint_red", a="#3A2320", b="#2A1816", under="#7D6A58", wear=0.45, rust=0.35, dust=0.0)
style("c_stripe", like="cloth_canvas", a="#D9CFB4", b="#B9AD8E", under="#EAE2CC", dust=0.0)
PLAIN = dict(kind="plain", wear=0.06, rough=0.42, bump=0.02, dust=0.0, streaks=0.0, grime=0.25, edge=0.002)
for n_, a_, b_, u_ in (("samsun", "#2FA9A4", "#27938F", "#D9F2EC"), ("maltepe", "#231F27", "#18151B", "#6B6470"), ("gold", "#E3AE2E", "#CC9620", "#F8E3A0"),
                       ("mentol", "#A9DECF", "#8FCBBB", "#E8FAF4"), ("kola", "#4B1E4F", "#3C1740", "#9A7A9C"), ("enerji", "#171A33", "#101226", "#6A6F92"),
                       ("tag", "#F7D046", "#E9BD2D", "#FFF0B0"), ("band", "#223A8F", "#1A2D73", "#8E9CD0")):
    style("g_" + n_, a=a_, b=b_, under=u_, **PLAIN)
style("g_foil", a="#C9CDD0", b="#AEB3B7", under="#EDF0F2", metal=0.7, **{**PLAIN, "rough": 0.3})
style("g_glass", a="#8FC9BF", b="#74B3A8", under="#D5F0EA", **{**PLAIN, "rough": 0.12})
style("g_cap", a="#2C6FB3", b="#215891", under="#A9C6E2", **{**PLAIN, "rough": 0.35})
style("g_roll", a="#F1EEE6", b="#E2DED3", under="#FBFAF6", **{**PLAIN, "rough": 0.95, "bump": 0.12})
style("g_core", a="#A9835A", b="#8B6A46", under="#C7A67F", **{**PLAIN, "rough": 0.95})
style("g_white", a="#F2EFE8", b="#E6E2D8", under="#FFFFFF", **{**PLAIN, "rough": 0.8})
style("g_filter", a="#D79A4E", b="#C48640", under="#EBC08A", **{**PLAIN, "rough": 0.8})
style("g_ember", a="#E8542A", b="#7B2A18", under="#FFC27A", **{**PLAIN, "rough": 0.9})


# -- the pictures on the goods: flat shapes, rendered from above ---------------------------------------------------------------
class Art:
    """A picture of height 1 and width w, painted back to front"""

    def __init__(self, name, w, high=1024):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name, self.w, self.high, self.k, self.mats = name, w, high, 0, {}

    def mat(self, colour):
        if colour not in self.mats:
            m = self.mats[colour] = bpy.data.materials.new(colour)
            m.use_nodes = True
            m.node_tree.nodes.clear()
            e, o = m.node_tree.nodes.new("ShaderNodeEmission"), m.node_tree.nodes.new("ShaderNodeOutputMaterial")
            e.inputs[0].default_value = lin(colour)
            m.node_tree.links.new(e.outputs[0], o.inputs[0])
        return self.mats[colour]

    def _put(self, data, colour, at=(0, 0), rot=0.0):
        self.k += 1
        data.materials.append(self.mat(colour))
        o = bpy.data.objects.new("a", data)
        o.location, o.rotation_euler = (at[0] - self.w / 2, at[1] - 0.5, 0.001 * self.k), (0, 0, rot)
        bpy.context.scene.collection.objects.link(o)
        return o

    def poly(self, pts, colour, at=(0, 0), rot=0.0):
        me = bpy.data.meshes.new("p")
        me.from_pydata([(x, y, 0) for x, y in pts], [], [list(range(len(pts)))])
        return self._put(me, colour, at, rot)

    def rect(self, x0, y0, x1, y1, colour):
        return self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], colour)

    def oval(self, x, y, rx, ry, colour, a0=0.0, a1=360.0, rot=0.0):
        n = 48
        pts = [(rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n if a1 - a0 >= 360 else n + 1)]
        return self.poly(pts, colour, (x, y), rot)

    def round(self, x, y, w, h, r, colour, rot=0.0):
        pts = []
        for cx, cy, a in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
            pts += [(cx + r * math.cos(math.radians(a + 15 * i)), cy + r * math.sin(math.radians(a + 15 * i))) for i in range(7)]
        return self.poly(pts, colour, (x, y), rot)

    def line(self, pts, w, colour):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            d = math.hypot(x1 - x0, y1 - y0)
            self.poly([(0, -w / 2), (d, -w / 2), (d, w / 2), (0, w / 2)], colour, (x0, y0), math.atan2(y1 - y0, x1 - x0))
        for x, y in pts:
            self.oval(x, y, w / 2, w / 2, colour)

    def star(self, x, y, r, colour, n=5, inner=0.42, rot=0.0):
        self.poly([((r if i % 2 == 0 else r * inner) * math.cos(PI / 2 + PI * i / n), (r if i % 2 == 0 else r * inner) * math.sin(PI / 2 + PI * i / n)) for i in range(2 * n)], colour, (x, y), rot)

    def wave(self, y, amp, length, colour, phase=0.0, to=0.0):
        n = 120
        self.poly([(0, to)] + [(self.w * i / n, y + amp * math.sin(2 * PI * self.w * i / n / length + phase)) for i in range(n + 1)] + [(self.w, to)], colour)

    def text(self, t, x, y, h, colour, wide=None, bold=0.02, rot=0.0, shear=0.0, spacing=1.0, edge=None, edge_w=0.02):
        """h: height of the capitals; edge: an outline in that colour behind it"""
        for c, more in ((edge, edge_w), (colour, 0.0)) if edge else ((colour, 0.0),):
            cu = bpy.data.curves.new("t", "FONT")
            cu.body, cu.size, cu.align_x, cu.align_y, cu.space_character, cu.shear = t, h * 1.40, "CENTER", "CENTER", spacing, shear
            cu.offset = bold * h + more
            cu.resolution_u = 8
            o = self._put(cu, c, (x, y), rot)
            bpy.context.view_layer.update()
            size = o.dimensions.x - 2 * more
            if wide and size > wide:
                o.scale.x = wide / size

    def save(self):
        sc = bpy.context.scene
        cam = bpy.data.cameras.new("c")
        cam.type, cam.ortho_scale = "ORTHO", max(self.w, 1.0)
        co = bpy.data.objects.new("c", cam)
        co.location = (0, 0, 5)
        sc.collection.objects.link(co)
        sc.camera, sc.world = co, bpy.data.worlds.new("w")
        sc.render.engine = "CYCLES"
        kit._gpu(sc)
        sc.cycles.samples, sc.cycles.use_denoising = 24, False
        sc.view_settings.view_transform = "Standard"
        sc.render.resolution_x, sc.render.resolution_y = int(self.high * self.w), self.high
        sc.render.filepath = png(self.name)
        bpy.ops.render.render(write_still=True)


def png(name):
    return os.path.join(common.WORK, "art_%s.png" % name)


def arts():
    PACK = 0.70
    # Ada Samsun 2000: the sun of the island has a day off
    a = Art("samsun", PACK)
    a.rect(0, 0, PACK, 1, "#2FA9A4")
    for i in range(16):
        t = 2 * PI * i / 16
        a.poly([(0, 0), (0.9 * math.cos(t - 0.09), 0.9 * math.sin(t - 0.09)), (0.9 * math.cos(t + 0.09), 0.9 * math.sin(t + 0.09))], "#49BFB6", (0.35, 0.60))
    a.oval(0.35, 0.60, 0.205, 0.205, "#F9C96A")
    a.oval(0.35, 0.60, 0.175, 0.175, "#F39A2B")
    for x in (0.285, 0.415):
        a.round(x, 0.635, 0.115, 0.075, 0.028, "#1E2A33")
        a.poly([(-0.035, -0.01), (-0.01, 0.025), (0.005, 0.025), (-0.02, -0.01)], "#6FA9B0", (x, 0.635))
    a.line([(0.225, 0.65), (0.475, 0.65)], 0.014, "#1E2A33")
    a.line([(0.29, 0.545), (0.33, 0.525), (0.38, 0.527), (0.42, 0.55)], 0.013, "#8C3F14")
    a.poly([(0, -0.012), (0.10, -0.012), (0.10, 0.012), (0, 0.012)], "#FFFFFF", (0.40, 0.535), -0.35)
    a.oval(0.497, 0.50, 0.014, 0.014, "#D8442E")
    for i, (x, y, r) in enumerate(((0.52, 0.545, 0.016), (0.535, 0.59, 0.021), (0.52, 0.645, 0.027))):
        a.oval(x, y, r, r, "#E9F6F1")
    a.wave(0.455, 0.012, 0.14, "#1B7F88")
    a.oval(0.13, 0.425, 0.14, 0.055, "#EBCB86", 0, 180)
    a.poly([(-0.012, 0), (0.010, 0), (0.030, 0.13), (0.022, 0.24), (0.008, 0.24), (0.012, 0.13)], "#8A5B34", (0.10, 0.46))
    for r in (0.25, 0.95, 1.75, 2.5, 3.15, 3.9):
        a.poly([(0, 0), (0.05, 0.030), (0.10, 0.028), (0.15, -0.012), (0.10, 0.004), (0.05, 0.000)], "#2C7A45" if r < 2.6 else "#3C9455", (0.115, 0.70), r)
    a.wave(0.425, 0.012, 0.14, "#145F6B", 1.6)
    a.wave(0.395, 0.010, 0.11, "#F4E9CF", 0.5)
    a.text("ADA", PACK / 2, 0.905, 0.085, "#F4E9CF", spacing=1.35, edge="#17636B", edge_w=0.010)
    a.text("SAMSUN", PACK / 2, 0.275, 0.135, "#C6452B", wide=0.60, bold=0.035)
    a.text("2000", PACK / 2, 0.105, 0.105, "#F4E9CF", spacing=1.1, shear=0.25, edge="#17636B", edge_w=0.022)
    for i in range(3):
        a.rect(0.03, 0.075 + 0.028 * i, 0.12 - 0.02 * i, 0.087 + 0.028 * i, "#F39A2B")
        a.rect(0.58 + 0.02 * i, 0.075 + 0.028 * i, 0.67, 0.087 + 0.028 * i, "#F39A2B")
    a.save()

    # Korsan Maltepe
    a = Art("maltepe", PACK)
    a.rect(0, 0, PACK, 1, "#231F27")
    a.oval(0.35, 0.575, 0.29, 0.29, "#8E1F2D")
    a.oval(0.35, 0.575, 0.265, 0.265, "#B22B38")
    for r in (0.72, PI - 0.72):
        for x0, x1, h, c in ((-0.32, 0.32, 0.027, "#18151B"), (-0.31, 0.31, 0.020, "#F6F0E2"), (-0.31, -0.19, 0.020, "#E09A46"), (0.285, 0.31, 0.020, "#FF7A2E")):
            a.poly([(x0, -h), (x1, -h), (x1, h), (x0, h)], c, (0.35, 0.53), r)
    a.oval(0.35, 0.625, 0.158, 0.150, "#18151B")
    a.round(0.35, 0.505, 0.196, 0.15, 0.035, "#18151B")
    a.oval(0.35, 0.625, 0.142, 0.135, "#EFE5CD")
    a.round(0.35, 0.51, 0.165, 0.13, 0.028, "#EFE5CD")
    a.oval(0.288, 0.605, 0.042, 0.047, "#231F27")
    a.oval(0.298, 0.612, 0.013, 0.013, "#FFD35A")
    a.poly([(-0.018, 0), (0.018, 0), (0.0, 0.045)], "#231F27", (0.35, 0.535))
    for i in range(5):
        a.rect(0.284 + 0.031 * i, 0.450, 0.290 + 0.031 * i, 0.500, "#231F27")
    a.line([(0.215, 0.685), (0.485, 0.565)], 0.016, "#231F27")
    a.line([(0.40, 0.605), (0.475, 0.70)], 0.016, "#231F27")
    a.oval(0.415, 0.605, 0.052, 0.050, "#231F27")
    a.poly([(-0.20, 0.0), (0.20, 0.0), (0.155, 0.075), (0.0, 0.105), (-0.155, 0.075)], "#18151B", (0.35, 0.685))   # bandana
    a.poly([(-0.17, 0.012), (0.17, 0.012), (0.135, 0.066), (0.0, 0.092), (-0.135, 0.066)], "#D9A33B", (0.35, 0.685))
    for x, y in ((-0.09, 0.040), (0.0, 0.055), (0.09, 0.040)):
        a.oval(0.35 + x, 0.685 + y, 0.013, 0.013, "#8E1F2D")
    a.text("KORSAN", PACK / 2, 0.915, 0.085, "#EFE5CD", wide=0.60, bold=0.03, spacing=1.15)
    a.poly([(0, 0.075), (PACK, 0.105), (PACK, 0.285), (0, 0.255)], "#D9A33B")
    a.poly([(0, 0.090), (PACK, 0.120), (PACK, 0.270), (0, 0.240)], "#8E1F2D")
    a.text("MALTEPE", PACK / 2, 0.180, 0.105, "#EFE5CD", wide=0.60, bold=0.035, rot=0.043)
    a.save()

    # Roket Gold
    a = Art("gold", PACK)
    a.rect(0, 0, PACK, 1, "#E3AE2E")
    for i in range(14):
        t = 2 * PI * i / 14
        a.poly([(0, 0), (1.0 * math.cos(t - 0.11), 1.0 * math.sin(t - 0.11)), (1.0 * math.cos(t + 0.11), 1.0 * math.sin(t + 0.11))], "#F2CB58", (0.35, 0.54))
    a.oval(0.35, 0.54, 0.250, 0.250, "#FFF1BE")
    a.oval(0.35, 0.54, 0.232, 0.232, "#1F2C57")
    for x, y, r in ((0.20, 0.62, 0.020), (0.25, 0.42, 0.014), (0.49, 0.45, 0.020), (0.33, 0.73, 0.013), (0.46, 0.35, 0.012)):
        a.star(x, y, r, "#FFE08A")
    a.oval(0.185, 0.50, 0.032, 0.032, "#D9DCE6")
    a.oval(0.196, 0.510, 0.028, 0.028, "#1F2C57")

    def ship(pts, colour, r=-0.62):
        a.poly(pts, colour, (0.355, 0.545), r)
    for w, h, c in ((0.052, -0.30, "#F07A28"), (0.032, -0.245, "#FFD35A")):
        ship([(-w, -0.13), (w, -0.13), (w * 0.75, h * 0.72), (w * 0.35, h * 0.80), (0, h), (-w * 0.35, h * 0.80), (-w * 0.75, h * 0.72)], c)
    ship([(-0.055, -0.03), (-0.115, -0.155), (-0.045, -0.12)], "#C8372D")
    ship([(0.055, -0.03), (0.115, -0.155), (0.045, -0.12)], "#C8372D")
    ship([(-0.045, -0.13), (0.045, -0.13)] + [(0.066 * math.cos(t) ** 0.7, -0.02 + 0.21 * math.sin(t)) for t in [PI / 2 * i / 12 for i in range(12)]] + [(0, 0.19)]
         + [(-0.066 * math.cos(t) ** 0.7, -0.02 + 0.21 * math.sin(t)) for t in [PI / 2 * i / 12 for i in range(11, -1, -1)]], "#F6F1E4")
    ship([(0.040 * math.cos(t) ** 0.7, 0.115 + 0.075 * math.sin(t)) for t in [PI / 2 * i / 8 for i in range(8)]] + [(0, 0.19)] + [(-0.040 * math.cos(t) ** 0.7, 0.115 + 0.075 * math.sin(t)) for t in [PI / 2 * i / 8 for i in range(7, -1, -1)]], "#C8372D")
    c, s_ = math.cos(-0.62), math.sin(-0.62)
    hole = (0.355 - 0.035 * s_, 0.545 + 0.035 * c)
    a.oval(*hole, 0.036, 0.036, "#1F2C57")
    a.oval(*hole, 0.027, 0.027, "#62C6DD")
    a.oval(hole[0] - 0.008, hole[1] + 0.009, 0.008, 0.008, "#E6FAFF")
    a.text("ROKET", PACK / 2, 0.895, 0.115, "#1F2C57", wide=0.60, bold=0.045, spacing=1.05)
    a.rect(0, 0.075, PACK, 0.245, "#1F2C57")
    a.rect(0, 0.088, PACK, 0.096, "#F2CB58")
    a.rect(0, 0.224, PACK, 0.232, "#F2CB58")
    a.text("GOLD", PACK / 2, 0.160, 0.095, "#FFE08A", bold=0.035, spacing=1.35)
    a.save()

    # Zindan Mentol: a mint leaf that did it
    a = Art("mentol", PACK)
    a.rect(0, 0, PACK, 1, "#A9DECF")
    for i in range(9):
        a.poly([(-0.1, 0.12 * i - 0.05), (0.8, 0.12 * i + 0.25), (0.8, 0.12 * i + 0.30), (-0.1, 0.12 * i)], "#B9E7DA")
    a.round(0.35, 0.565, 0.50, 0.46, 0.05, "#0F4A45")
    a.round(0.35, 0.565, 0.455, 0.415, 0.035, "#1B6B61")
    for sgn, cc in ((1, "#57C07C"), (-1, "#3FA66B")):
        a.poly([(0, -0.16), (0.075 * sgn, -0.10), (0.112 * sgn, 0.0), (0.095 * sgn, 0.08), (0.05 * sgn, 0.135), (0, 0.175)], cc, (0.35, 0.565))
    a.line([(0.35, 0.40), (0.35, 0.71)], 0.007, "#2B7F4E")
    for k in range(4):
        for sgn in (1, -1):
            a.line([(0.35, 0.44 + 0.055 * k), (0.35 + sgn * 0.055, 0.475 + 0.055 * k)], 0.005, "#2B7F4E")
    for x in (0.312, 0.388):
        a.oval(x, 0.595, 0.030, 0.034, "#FFFFFF")
        a.oval(x, 0.583, 0.012, 0.014, "#16302C")
        a.line([(x - 0.030, 0.640 - 0.014 * (1 if x < 0.35 else -1)), (x + 0.030, 0.640 + 0.014 * (1 if x < 0.35 else -1))], 0.010, "#16302C")
    a.line([(0.325, 0.500), (0.35, 0.512), (0.375, 0.500)], 0.009, "#16302C")
    for i in range(5):
        x = 0.35 + (i - 2) * 0.096
        a.rect(x - 0.015, 0.345, x + 0.015, 0.785, "#5C6B72")
        a.rect(x - 0.010, 0.345, x + 0.002, 0.785, "#B7C4C9")
    for x in (0.254, 0.446):                                                       # hands round the bars
        a.round(x, 0.495, 0.062, 0.050, 0.020, "#2B7F4E")
        for k in range(3):
            a.round(x + 0.002, 0.479 + 0.016 * k, 0.052, 0.013, 0.006, "#57C07C")
    for x, y, r in ((0.055, 0.72, 0.030), (0.648, 0.40, 0.030), (0.060, 0.42, 0.020), (0.645, 0.75, 0.020)):
        for k in range(3):
            d = (r * math.cos(PI * k / 3 + 0.3), r * math.sin(PI * k / 3 + 0.3))
            a.line([(x - d[0], y - d[1]), (x + d[0], y + d[1])], 0.007, "#FFFFFF")
    a.text("ZİNDAN", PACK / 2, 0.895, 0.092, "#0F4A45", wide=0.60, bold=0.035, spacing=1.05)
    a.rect(0, 0.075, PACK, 0.265, "#FFFFFF")
    a.rect(0, 0.092, PACK, 0.248, "#12806F")
    a.text("MENTOL", PACK / 2, 0.170, 0.098, "#FFFFFF", wide=0.60, bold=0.035, spacing=1.05)
    a.save()

    # Kantin Kola, all the way round: the front is in the middle, the other half of the name at both ends
    w = 1.77
    a = Art("kola", w)
    a.rect(0, 0, w, 1, "#4B1E4F")
    a.wave(0.80, 0.055, w / 2, "#6A2D6B", 0.9, 1.0)
    a.wave(0.30, 0.080, w / 2, "#F6B53C", 2.6)
    a.wave(0.255, 0.080, w / 2, "#EE7B22", 2.6)
    a.wave(0.20, 0.080, w / 2, "#C9471F", 2.6)
    for i in range(26):
        x, y, r = (i * 0.6180339 % 1.0) * w, 0.05 + 0.90 * (i * 0.7548776 % 1.0), 0.012 + 0.020 * (i * 0.5698 % 1.0)
        if y > 0.36 and min(abs(x - c) for c in (0.0, w / 2, w)) < 0.40:
            continue                                                               # not over the name
        a.oval(x, y, r, r, "#F3E6C8" if i % 3 else "#F6B53C")
        a.oval(x + r * 0.15, y - r * 0.15, r * 0.72, r * 0.72, "#7A3A78" if y > 0.32 else "#EE7B22")
    for x in (0.0, w / 2, w):
        a.text("KANTİN", x, 0.765, 0.105, "#F6B53C", wide=0.60, bold=0.04, spacing=1.1, edge="#2C0F30", edge_w=0.012)
        a.text("KOLA", x, 0.535, 0.235, "#FBF1DA", wide=0.70, bold=0.055, shear=0.12, edge="#2C0F30", edge_w=0.026)
    a.save()

    # Ada Gazozu, the label round the bottle
    w = 2.96
    a = Art("gazoz", w)
    a.rect(0, 0, w, 1, "#F7D046")
    for i in range(22):
        a.poly([(0, 0), (0.07, 0), (0.37, 1), (0.30, 1)], "#FBE07A", (w * i / 20 - 0.30, 0))
    a.wave(0.20, 0.035, w / 10, "#5DB9D6")
    a.wave(0.13, 0.035, w / 10, "#2C6FB3", 1.5)
    for x in (0.0, w / 2, w):
        a.text("ADA", x, 0.80, 0.17, "#2C6FB3", bold=0.05, spacing=1.2, edge="#FFFFFF", edge_w=0.022)
        a.text("GAZOZU", x, 0.475, 0.27, "#D8442E", wide=0.98, bold=0.055, edge="#FFFFFF", edge_w=0.030)
        for k, (dx, y, r) in enumerate(((-0.62, 0.66, 0.05), (0.62, 0.70, 0.06), (-0.70, 0.38, 0.035), (0.70, 0.42, 0.035), (0.55, 0.88, 0.03), (-0.55, 0.88, 0.035))):
            a.oval(x + dx, y, r, r, "#FFFFFF")
            a.oval(x + dx + r * 0.15, y - r * 0.15, r * 0.74, r * 0.74, "#5DB9D6")
    a.rect(0, 0.965, w, 1, "#2C6FB3")
    a.save()

    # Kaçak Enerji: whoever drank it has not slept since
    w = 1.18
    a = Art("enerji", w)
    a.rect(0, 0, w, 1, "#171A33")
    for x in (0.0, w / 2, w):
        for c, d, k in (("#FF3D8B", 0.016, 1.0), ("#FFE11A", 0.0, 0.93)):
            a.poly([(0.10 * k, 0.50 * k), (-0.17 * k, 0.02 * k), (-0.02 * k, 0.03 * k), (-0.10 * k, -0.50 * k), (0.18 * k, 0.09 * k), (0.03 * k, 0.08 * k)], c, (x + d, 0.52 - d))
        a.poly([(-0.215, 0.045), (-0.10, 0.075), (0, 0.050), (0.10, 0.075), (0.215, 0.045), (0.195, -0.050), (0.09, -0.080), (0, -0.045), (-0.09, -0.080), (-0.195, -0.050)], "#0B0C18", (x, 0.60))
        for f in (-1, 1):
            a.oval(x + f * 0.090, 0.605, 0.066, 0.058, "#FFFFFF")
            for t in range(9):
                an = 2 * PI * t / 9 + 0.2 * f
                a.line([(x + f * 0.090 + 0.062 * math.cos(an), 0.605 + 0.054 * math.sin(an)), (x + f * 0.090 + 0.034 * math.cos(an + 0.2), 0.605 + 0.030 * math.sin(an + 0.2))], 0.0035, "#E2384F")
            a.oval(x + f * 0.090, 0.605, 0.021, 0.021, "#171A33")
            a.oval(x + f * 0.090 - 0.006, 0.612, 0.006, 0.006, "#FFFFFF")
        a.text("KAÇAK", x, 0.855, 0.085, "#FFFFFF", wide=0.44, bold=0.05, edge="#0B0C18", edge_w=0.016)
        a.text("ENERJİ", x, 0.375, 0.115, "#FFE11A", wide=0.46, bold=0.05, shear=0.15, edge="#0B0C18", edge_w=0.022)
    a.rect(0, 0, w, 0.05, "#FF3D8B")
    a.rect(0, 0.05, w, 0.07, "#FFE11A")
    a.save()

    # Lüks 3 Katlı Rulo, the band round the roll
    w = 6.4
    a = Art("rulo", w, 512)
    a.rect(0, 0, w, 1, "#223A8F")
    for y in (0.07, 0.93):
        a.rect(0, y - 0.03, w, y + 0.03, "#E8BE4E")
    for i in range(64):
        a.star(w * (i + 0.5) / 64, 0.17, 0.022, "#8FA3E0", 4, 0.3)
        a.star(w * (i + 0.5) / 64, 0.83, 0.022, "#8FA3E0", 4, 0.3)
    for x in (0.0, w / 2, w):
        a.poly([(-0.17, -0.17), (0.17, -0.17), (0.22, 0.15), (0.09, 0.0), (0.0, 0.22), (-0.09, 0.0), (-0.22, 0.15)], "#F4D06A", (x - 0.98, 0.50))
        for dx, dy in ((-0.22, 0.17), (0.0, 0.24), (0.22, 0.17)):
            a.oval(x - 0.98 + dx, 0.50 + dy, 0.030, 0.030, "#D8442E")
        a.text("LÜKS", x - 0.32, 0.52, 0.38, "#FFFFFF", wide=0.82, bold=0.05, spacing=1.05)
        a.text("3 KATLI", x + 0.60, 0.52, 0.30, "#F4D06A", wide=0.86, bold=0.05)
    a.save()


def pic(p, name, uv, mask, rough=0.4):
    """A picture of arts() on a style; mask: where it may be"""
    t = p.n("ShaderNodeTexImage", {0: uv}, extension="CLIP").node
    t.image = bpy.data.images.load(png(name), check_existing=True)
    p.put(p.mul(t.outputs[1], mask), t.outputs[0], rough)


def flat(p, name, at, u, v, size, nrm, depth=0.01, rough=0.4):
    rel = p.n("ShaderNodeVectorMath", {0: p.pos, 1: tuple(at)}, operation="SUBTRACT")
    dot = lambda d, src=rel: p.n("ShaderNodeVectorMath", {0: src, 1: tuple(d)}, out=1, operation="DOT_PRODUCT")
    uv = p.n("ShaderNodeCombineXYZ", {0: p.m("ADD", p.m("DIVIDE", dot(u), size[0]), 0.5), 1: p.m("ADD", p.m("DIVIDE", dot(v), size[1]), 0.5)})
    pic(p, name, uv, p.mul(p.m("LESS_THAN", p.absv(dot(nrm)), depth), p.m("GREATER_THAN", dot(nrm, p.nor), 0.5)), rough)


def wrap(p, name, z0, z1, rmin, rough=0.35):
    """Round a can: the middle of the picture looks at +X"""
    u = p.m("ADD", p.m("DIVIDE", p.m("ARCTAN2", p.y, p.x), 2 * PI), 0.5)
    uv = p.n("ShaderNodeCombineXYZ", {0: u, 1: p.m("DIVIDE", p.m("SUBTRACT", p.z, z0), z1 - z0)})
    r = p.m("SQRT", p.m("ADD", p.mul(p.x, p.x), p.mul(p.y, p.y)))
    near = p.m("LESS_THAN", r, 0.3)                                                # the other tags stand 40 m away
    pic(p, name, uv, p.mul(near, p.m("GREATER_THAN", r, rmin), p.m("LESS_THAN", p.absv(p.up), 0.7)), rough)


# -- the goods -----------------------------------------------------------------------------------------------------------------
BRANDS = (("Samsun", "samsun"), ("Maltepe", "maltepe"), ("RoketGold", "gold"), ("Mentol", "mentol"))
STRIPE = {"samsun": "#F4E9CF", "maltepe": "#8E1F2D", "gold": "#1F2C57", "mentol": "#12806F"}
PW, PD, PH = 0.084, 0.032, 0.120


def packs(s):
    for tag, st in BRANDS:
        o = s.begin(tag)
        s.density = 3.2
        s.box((PD, PW, 0.0785), (0, 0, 0.03925), "g_" + st, bevel=0.0022)
        s.box((PD + 0.0012, PW + 0.0012, PH - 0.0800), (0, 0, 0.0800 + (PH - 0.0800) / 2), "g_" + st, bevel=0.0026)
        p = Paint("g_" + st, o)
        p.put(p.mul(p.ramp(p.z, 0.0085, 0.0088), p.ramp(p.z, 0.0318, 0.0315), p.m("LESS_THAN", p.absv(p.y), 0.2)), lin(STRIPE[st]), 0.45)
        for f in (1, -1):
            flat(p, st, (f * PD / 2, 0, PH / 2), (0, f, 0), (0, 0, 1), (PW, PH), (f, 0, 0))
        o = s.begin("carton" + tag)                                                # ten of them, seen from the narrow side
        s.density = 1.1
        s.box((0.086, 0.285, PH), (0, 0, PH / 2), "g_" + st, bevel=0.003)
        p = Paint("g_" + st, o)
        for k in (-1, 0, 1):
            for f in (1, -1):
                flat(p, st, (f * 0.043, k * 0.0925, PH / 2), (0, f, 0), (0, 0, 1), (PW, PH - 0.006), (f, 0, 0))

    s.begin("Cigarette")
    s.density = 2.6
    r = 0.0054
    s.lathe([(0.0, 0.0), (r * 0.9, 0.0), (r, 0.0008), (r, 0.0300)], (0, 0, 0), "g_filter", segs=12)
    s.lathe([(r, 0.0300), (r * 1.02, 0.0302), (r * 1.02, 0.0318), (r, 0.0320), (r, 0.1040)], (0, 0, 0), "g_white", segs=12)
    s.lathe([(r, 0.1040), (r * 0.97, 0.1065), (r * 0.86, 0.1100), (r * 0.5, 0.1125), (0.0, 0.1130)], (0, 0, 0), "g_ember", segs=12)


def can(s, r, h, paint, tab):
    """A drink can: the printed wall, the bright neck, lid and foot"""
    k = 0.86
    s.lathe([(0.0, 0.004), (r * 0.62, 0.003), (r * 0.74, 0.0), (r * 0.80, 0.001), (r * 0.985, 0.009), (r, 0.013)], (0, 0, 0), "g_foil", segs=24)
    s.lathe([(r, 0.013), (r, h - 0.017), (r * 0.985, h - 0.014)], (0, 0, 0), paint, segs=24)
    s.lathe([(r * 0.985, h - 0.014), (r * k, h - 0.003), (r * k + 0.0012, h - 0.001), (r * k, h), (r * k - 0.0022, h - 0.0006), (r * k - 0.0030, h - 0.0050), (0.0, h - 0.0050)], (0, 0, 0), "g_foil", segs=24)
    s.box((0.020, 0.012, 0.0012), (0.006, 0, h - 0.0038), tab, bevel=0.0004)
    s.cyl(0.0024, 0.0016, (0.0, 0, h - 0.0030), "g_foil", segs=8)


def drinks(s):
    s.density = 2.6
    o = s.begin("Kola")
    can(s, 0.0385, 0.140, "g_kola", "g_foil")
    wrap(Paint("g_kola", o), "kola", 0.013, 0.126, 0.02)
    o = s.begin("Enerji")
    can(s, 0.0320, 0.175, "g_enerji", "g_foil")
    wrap(Paint("g_enerji", o), "enerji", 0.013, 0.161, 0.02)

    o = s.begin("Gazoz")
    r = 0.0335
    s.lathe([(0.0, 0.006), (r * 0.6, 0.005), (r * 0.8, 0.0), (r * 0.95, 0.002), (r, 0.009), (r, 0.024), (r * 0.965, 0.0255)], (0, 0, 0), "g_glass", segs=22)
    s.lathe([(r * 0.965, 0.0255), (r * 0.985, 0.0262), (r * 0.985, 0.0918), (r * 0.965, 0.0925)], (0, 0, 0), "g_tag", segs=22)
    s.lathe([(r * 0.965, 0.0925), (r, 0.094), (r, 0.106), (r * 0.93, 0.118), (r * 0.70, 0.134), (r * 0.48, 0.150), (r * 0.40, 0.166), (r * 0.40, 0.176), (r * 0.46, 0.178), (r * 0.46, 0.184), (r * 0.38, 0.186)], (0, 0, 0), "g_glass", segs=22)
    for i in range(3):                                                             # rings pressed into the shoulder
        z = 0.103 + 0.0050 * i
        s.lathe([(r * 0.98, z - 0.0012), (r * 1.022, z), (r * 0.98, z + 0.0012)], (0, 0, 0), "g_glass", segs=22)
    n = 22
    rim = lambda q, z, wob: [((q + (wob if i % 2 else 0)) * math.cos(2 * PI * i / n), (q + (wob if i % 2 else 0)) * math.sin(2 * PI * i / n), z) for i in range(n)]
    s.loft([rim(r * 0.47, 0.1815, 0.0016), rim(r * 0.45, 0.1860, 0.0006), rim(r * 0.40, 0.1890, 0.0), rim(r * 0.20, 0.1900, 0.0)], "g_cap")
    wrap(Paint("g_tag", o), "gazoz", 0.0262, 0.0918, 0.02)

    o = s.begin("Rulo")
    s.density = 1.5
    R, c, h = 0.056, 0.020, 0.106
    s.lathe([(c, 0.002), (c + 0.003, 0.0), (R * 0.95, 0.0), (R, 0.004), (R, h - 0.004), (R * 0.95, h), (c + 0.003, h), (c, h - 0.002)], (0, 0, 0), "g_roll", segs=30)
    s.lathe([(c - 0.0015, h - 0.001), (c - 0.0015, 0.001)], (0, 0, 0), "g_core", segs=20)
    s.lathe([(c + 0.001, h + 0.0006), (c - 0.0015, h - 0.001)], (0, 0, 0), "g_core", segs=20)
    s.lathe([(R + 0.0002, 0.026), (R + 0.0011, 0.0264), (R + 0.0011, 0.0796), (R + 0.0002, 0.080)], (0, 0, 0), "g_band", segs=30)
    for k in range(3):                                                             # the loose end: three plies
        s.shell(lambda u, v, k=k: (R * math.cos(1.05 + 0.35 * v) + 0.0035 * v * (k + 1) * math.cos(1.2), R * math.sin(1.05 + 0.35 * v) + 0.0035 * v * (k + 1) * math.sin(1.2), 0.082 + 0.021 * u), 2, 3, 0.0006, "g_roll")
    wrap(Paint("g_band", o), "rulo", 0.0264, 0.0796, 0.03, 0.55)
    p = Paint("g_roll", o)                                                         # quilted diamonds
    a = p.m("DIVIDE", p.m("ARCTAN2", p.y, p.x), 2 * PI)
    q = p.m("DIVIDE", p.z, 0.0176)
    d1, d2 = (p.absv(p.m("SUBTRACT", p.m("FRACT", p.m("ADD", p.m("ADD", p.m("MULTIPLY", a, 20.0), p.m("MULTIPLY", q, f)), 50.0)), 0.5)) for f in (1.0, -1.0))
    seam = p.mul(p.m("MAXIMUM", p.ramp(d1, 0.40, 0.48), p.ramp(d2, 0.40, 0.48)), p.m("LESS_THAN", p.absv(p.up), 0.5))
    p.put(p.mul(seam, 0.35), lin("#C9C3B4"), 0.95)
    p.relief(seam, 0.0012)
    rings = p.mul(p.m("GREATER_THAN", p.absv(p.up), 0.7), p.ramp(p.m("SINE", p.m("MULTIPLY", p.m("SQRT", p.m("ADD", p.mul(p.x, p.x), p.mul(p.y, p.y))), 2 * PI / 0.0042)), 0.2, 0.9))
    p.put(p.mul(rings, 0.4), lin("#BDB6A5"), 0.95)


def stock(rng):
    out = []
    put = lambda tag, x, y, z, a=0.0: out.append((tag, MV(x, y, z) @ RZ(a)))
    for (tag, _), y in zip(BRANDS, COLS):
        for x in (0.505, 0.460, 0.415):
            for f in (-1, 0, 1):
                n = 2 if x < 0.48 or f == 0 else 1
                for k in range(n):
                    if not (x < 0.44 and k == 0) and not (f == 0 and x > 0.48 and k == 1):    # what nobody can see
                        put(tag, x + rng.uniform(-0.003, 0.003), y + f * 0.092 + rng.uniform(-0.002, 0.002), HIGH + k * (PH + 0.001), rng.uniform(-0.05, 0.05))
        for k in range(2 + (y > 0)):
            put("carton" + tag, 0.47 + rng.uniform(-0.01, 0.01), y - 0.02 + rng.uniform(-0.015, 0.015), 1.80 + k * (PH + 0.001), rng.uniform(-0.05, 0.05))
    for tag, y, step in (("Kola", COLS[0], 0.082), ("Gazoz", COLS[1], 0.074), ("Enerji", COLS[2], 0.069)):
        for i, x in enumerate((0.500, 0.500 - step * 0.9)):
            for f in ((-1.5, -0.5, 0.5, 1.5) if i else (-1, 1)):
                put(tag, x, y + f * step + rng.uniform(-0.003, 0.003), LOW, rng.uniform(-0.5, 0.5))
    y = COLS[3]
    for dy, z in ((-0.122, 0), (0.0, 0), (0.122, 0), (-0.061, 1), (0.061, 1)):
        put("Rulo", 0.440, y + dy, LOW + 0.107 * z, rng.uniform(-0.3, 0.3))
    return out


# -- the hut -------------------------------------------------------------------------------------------------------------------
def pieces(s):
    for tag, mat in (("sheet", "q_teal"), ("sheet_r", "q_rust")):                   # waves across x, runs along y
        s.begin(tag)
        s.density = 0.55
        s.tin(1.06, 2.90, (0, 0, 0), mat, rows=1, pitch=0.152, amp=0.018)
    for i in range(3):                                                             # upright board of the walls, seen from outside
        s.begin("wall%d" % i)
        s.density = 0.75
        s.box((0.024, 0.166, 2.24), (0, 0, 1.12), "q_wall", bevel=0.004)
        for z in (0.30, 1.90):
            for y in (-0.05, 0.05):
                s.rivet((0.0125, y, z), (1, 0, 0), 0.007, "q_iron")
    for i in range(3):                                                             # board of the step before the counter
        s.begin("deck%d" % i)
        s.density = 0.95
        s.plank((1.18, 0.146, 0.036), (0, 0, -0.018), "q_deck", bevel=0.007, warp=s.u(-0.002, 0.002))
        for x in (-0.50, 0.50):
            for y in (-0.045, 0.045):
                s.nail((x + s.u(-0.01, 0.01), y, 0.001), r=0.008, mat="q_iron")
    s.begin("post")
    s.density = 0.75
    s.box((0.10, 0.10, 2.90), (0, 0, 1.05), "q_post", bevel=0.010)
    s.begin("rafter")
    s.density = 0.6
    s.box((2.70, 0.06, 0.10), (0, 0, -0.05), "q_post", bevel=0.006)
    s.begin("strut")                                                               # carries the edge of the roof before the counter
    s.box((0.62, 0.05, 0.06), (0, 0, 0), "q_post", bevel=0.006)


def case(s):
    """What is seen through the window; it has a slot of its own that shines a little, as if the bulb lit it"""
    s.begin("case")
    s.density = 0.95
    n = 9
    for k in range(n):                                                             # boards of the back
        w = 2 * OPEN / n
        s.box((0.018, w - 0.004, 1.42), (0.315, -OPEN + w * (k + 0.5), 1.72), "c_case", bevel=0.003)
    for f in (1, -1):
        s.box((0.62, 0.020, 1.42), (0.62, f * (OPEN + 0.012), 1.72), "c_case", bevel=0.002)
    s.box((0.58, 2 * OPEN, 0.10), (0.61, 0, LOW - 0.050), "c_case", bevel=0.006)
    s.box((0.02, 2 * OPEN, 0.10), (0.905, 0, LOW - 0.062), "c_front", bevel=0.004)
    for z, x1 in ((HIGH, 0.72), (1.80, 0.64)):
        s.box((x1 - 0.325, 2 * OPEN, 0.022), ((x1 + 0.325) / 2, 0, z - 0.011), "c_case", bevel=0.004)
        s.box((0.010, 2 * OPEN, 0.034), (x1 + 0.004, 0, z - 0.017), "c_frame", bevel=0.002)
        for y in (-0.88, -0.44, 0.0, 0.44, 0.88):
            s.beam((0.33, y, z - 0.13), (x1 - 0.06, y, z - 0.026), 0.020, 0.012, "q_iron", up=(0, 1, 0), bevel=0.002)
    s.tube([(0.70, 0.0, 2.44), (0.702, 0.0, 2.30), (0.70, 0.0, 2.16)], 0.005, "black_rubber", segs=5)
    s.cyl(0.018, 0.045, (0.70, 0.0, 2.145), "black_rubber", segs=10)


def hut(s):
    s.begin("rest")
    lo, hi = -WIDE, WIDE
    s.density = 0.7
    for x in (BACK + 0.02, FRONT - 0.02):                                           # sleepers, they reach into the ground
        s.box((0.14, 2 * WIDE + 0.12, 0.46), (x, 0, -0.17), "q_post", bevel=0.010)
    for y in (lo, hi):
        s.box((1.90, 0.12, 0.44), (-0.05, y, -0.17), "q_post", bevel=0.010)
    for x in (BACK, FRONT):                                                        # beams under the rafters
        s.box((0.09, 2 * WIDE + 0.52, 0.12), (x, 0, under(x) - 0.165), "q_post", bevel=0.008)

    # the front: painted boards under the counter, beside the window and over it
    s.density = 0.95
    for k in range(5):
        s.box((0.026, 2 * WIDE + 0.13, 0.176), (FRONT + 0.064, 0, 0.145 + 0.181 * k), "c_front", rot=(s.u(-0.002, 0.002), 0, 0), bevel=0.005)
        for y in (-1.40, -0.48, 0.48, 1.40):
            for z in (-0.045, 0.045):
                s.rivet((FRONT + 0.077, y + s.u(-0.01, 0.01), 0.145 + 0.181 * k + z), (1, 0, 0), 0.008, "q_iron")
    top = under(FRONT) - 0.115
    for f in (1, -1):
        for k in range(2):
            s.box((0.026, 0.178, top - 1.00), (FRONT + 0.064, f * (OPEN + 0.087 + 0.182 * k), (top + 1.00) / 2), "c_front", bevel=0.005)
            for z in (1.10, top - 0.10):
                s.rivet((FRONT + 0.077, f * (OPEN + 0.087 + 0.182 * k), z), (1, 0, 0), 0.008, "q_iron")
    for k in range(2):
        s.box((0.026, 2 * OPEN - 0.004, 0.19), (FRONT + 0.064, 0, 2.125 + 0.195 * k), "c_front", bevel=0.005)

    # window: frame, twin bars between the goods, three flat irons across them
    x = FRONT + 0.088
    for f in (1, -1):
        s.box((0.045, 0.075, 1.09), (x, f * (OPEN + 0.012), 1.545), "c_frame", bevel=0.007)
    s.box((0.050, 2 * OPEN + 0.17, 0.080), (x + 0.002, 0, 2.055), "c_frame", bevel=0.007)
    for y in (-0.88, -0.44, 0.0, 0.44, 0.88):
        for f in (1, -1):
            s.cyl(0.0085, 1.06, (FRONT + 0.062, y + f * 0.036, 1.525), "q_iron", segs=8)
    for z in (1.20, 1.525, 1.80):                                                  # seen from the step the middle one lies on the edge of the shelf, not on the goods
        s.box((0.010, 2 * OPEN + 0.02, 0.036), (FRONT + 0.076, 0, z), "q_iron", bevel=0.002)
        for y in (-0.88, -0.44, 0.0, 0.44, 0.88):
            for f in (1, -1):
                s.rivet((FRONT + 0.081, y + f * 0.036, z), (1, 0, 0), 0.009, "q_iron")

    # counter: two thick planks with an iron edge, on three brackets
    s.density = 1.25
    for k in range(2):
        s.box((0.212, 2 * WIDE + 0.16, 0.046), (FRONT + 0.082 + 0.216 * k, 0, 0.977), "q_bin", rot=(0, 0, 0.001 * (k * 2 - 1)), bevel=0.008)
    s.density = 0.95
    s.box((0.012, 2 * WIDE + 0.17, 0.052), (FRONT + 0.410, 0, 0.975), "q_iron", bevel=0.002)
    for y in (-1.25, -0.42, 0.42, 1.25):
        s.beam((FRONT + 0.085, y, 0.66), (FRONT + 0.36, y, 0.945), 0.045, 0.030, "q_post", up=(0, 1, 0), bevel=0.004)
        s.rivet((FRONT + 0.4165, y, 0.977), (1, 0, 0), 0.010, "q_iron")

    # the valance under the edge of the roof
    s.density = 1.0
    n, x = 14, 1.42
    w = (2 * WIDE + 0.56) / n
    for k in range(n):
        y0 = -WIDE - 0.28 + w * k
        s.shell(lambda u, v, y0=y0, k=k: (x + 0.012 * math.sin(PI * u) * v + 0.006 * math.sin(k * 2.3) * v, y0 + w * u, under(x) - 0.055 - (0.13 + 0.075 * math.sin(PI * u)) * v), 6, 3, 0.004, "c_stripe" if k % 2 else "cloth_red")
    s.box((0.05, 2 * WIDE + 0.60, 0.06), (x - 0.02, 0, under(x) - 0.045), "q_post", bevel=0.006)

    # the board of the name over the roof; its letters are in letters()
    s.density = 0.8
    zc = under(1.30) + 0.46
    s.box((0.045, 2.50, 0.66), (1.34, 0, zc), "c_sign", bevel=0.010)
    for f in (1, -1):
        s.box((0.060, 2.56, 0.045), (1.342, 0, zc + f * 0.325), "brass", bevel=0.006)
        s.box((0.060, 0.045, 0.66), (1.342, f * 1.26, zc), "brass", bevel=0.006)
        for y in (0.42, 1.02):
            s.beam((1.30, f * y, zc - 0.44), (1.30, f * y, zc + 0.26), 0.05, 0.04, "q_post", up=(1, 0, 0), bevel=0.004)
            s.beam((1.29, f * y, zc + 0.10), (0.78, f * y, under(0.78) + 0.05), 0.04, 0.03, "q_iron", up=(0, 1, 0), bevel=0.003)

    # on the counter: a dish for the coins, an ashtray made of a tin; beside the hut: crates with empties, a bucket
    s.density = 1.3
    s.lathe([(0.0, 0.004), (0.060, 0.004), (0.070, 0.016), (0.076, 0.017), (0.070, 0.0), (0.0, 0.0)], (1.20, 0.02, 1.000), "brass", segs=18)
    for i in range(5):
        s.cyl(0.012, 0.003, (1.20 + s.u(-0.035, 0.035), 0.02 + s.u(-0.035, 0.035), 1.0065 + 0.0012 * i), "brass", rot=(s.u(-0.1, 0.1), s.u(-0.1, 0.1), 0), segs=9)
    s.lathe([(0.0, 0.004), (0.036, 0.004), (0.036, 0.030), (0.040, 0.031), (0.040, 0.0), (0.0, 0.0)], (1.19, 1.24, 1.000), "q_zinc", segs=14)
    for i in range(4):
        a = i * 1.7
        s.tube([(1.19 + 0.012 * math.cos(a), 1.24 + 0.012 * math.sin(a), 1.008), (1.19 + 0.040 * math.cos(a), 1.24 + 0.040 * math.sin(a), 1.036)], 0.0048, "g_filter" if i % 2 else "g_white", segs=6)
    for z, a in ((0.0, 0.10), (0.30, -0.06)):
        with s.at((0.10, WIDE + 0.36, z), (0, 0, a)):
            s.crate(0.52, 0.36, 0.28, "q_bin", slats=3, t=0.014)
    with s.at((0.10, WIDE + 0.36, 0.30), (0, 0, -0.06)):
        for i in range(4):
            for j in range(2):
                if (i, j) != (2, 1):
                    s.lathe([(0.0, 0.03), (0.033, 0.03), (0.033, 0.14), (0.014, 0.19), (0.013, 0.215), (0.016, 0.217), (0.016, 0.224), (0.0, 0.224)], (-0.18 + 0.12 * i, -0.07 + 0.14 * j, 0.0), "glass_green" if (i + j) % 3 else "g_glass", segs=10)
    with s.at((1.16, -WIDE - 0.22, 0)):
        s.bucket(0.13, 0.27, "q_zinc")

    # under the step: bearers and boards round its edge
    s.density = 0.7
    for x in (1.10, 1.63, 2.14):
        s.box((0.10, 2.70, 0.30), (x, 0, STEP_TOP - 0.036 - 0.15), "q_post", bevel=0.006)
    s.box((0.028, 2.78, 0.16), (2.225, 0, STEP_TOP - 0.092), "q_deck", bevel=0.005)
    for f in (1, -1):
        s.box((1.20, 0.028, 0.16), (1.63, f * 1.384, STEP_TOP - 0.092), "q_deck", bevel=0.005)

    # behind: two battens and a sheet over a hole; a smaller one at the side
    s.density = 0.6
    for z in (0.36, 1.86):
        s.box((0.030, 2 * WIDE + 0.10, 0.09), (BACK - 0.089, 0, z), "q_post", bevel=0.005)
    with s.at((BACK - 0.084, 0.62, 1.12), (0, 0, PI)):
        s.box((0.006, 0.74, 0.56), (0, 0, 0), "q_rust", rot=(0.05, 0, 0), bevel=0.001)
        for y in (-0.34, 0.0, 0.34):
            for z in (-0.25, 0.25):
                s.rivet((0.004, y, z + 0.05 * y), (1, 0, 0), 0.012, "q_iron")
    with s.at((-0.30, -WIDE - 0.082, 1.40), (0, 0, -PI / 2)):
        s.box((0.006, 0.52, 0.40), (0, 0, 0), "q_zinc", rot=(-0.07, 0, 0), bevel=0.001)
        for y in (-0.23, 0.23):
            for z in (-0.17, 0.17):
                s.rivet((0.004, y, z - 0.07 * y), (1, 0, 0), 0.012, "q_iron")
    solids(s)


def solids(s):
    top = 2.30
    s.solid(HUT, (0.0, 0, 0.42), (2.0, 2 * WIDE + 0.12, 1.16))                       # up to the counter
    s.solid(HUT, (FRONT + 0.20, 0, 0.94), (0.45, 2 * WIDE + 0.17, 0.12))
    s.solid(HUT, ((BACK + 0.30) / 2 - 0.03, 0, (1.0 + top) / 2), (1.36, 2 * WIDE + 0.12, top - 1.0))
    for f in (1, -1):
        s.solid(HUT, (0.62, f * (OPEN + WIDE + 0.06) / 2, (1.0 + top) / 2), (0.70, WIDE + 0.06 - OPEN, top - 1.0))
    s.solid(HUT, (0.62, 0, 2.20), (0.70, 2 * OPEN, 0.26))
    s.solid(HUT, (0.15, 0, under(0.15) + 0.04), (2.80, 2 * WIDE + 0.62, 0.46))
    s.solid(HUT, (1.34, 0, under(1.30) + 0.46), (0.10, 2.56, 0.70))
    s.solid(HUT, (0.10, WIDE + 0.36, 0.30), (0.54, 0.38, 0.60), 0.02)
    s.solid(HUT, (1.63, 0, -0.02), (1.24, 2.74, 0.20))                              # the step


STEP_TOP = 0.08


def assembly():
    its = [("rest", None), ("case", None, "M_Canteen_Inside")]
    n = 17
    for k in range(n):
        w = (2 * WIDE + 0.12) / n
        its.append(("wall%d" % (k * 5 % 3), MV(BACK - 0.062, -WIDE - 0.06 + w * (k + 0.5), 0.0) @ RZ(PI) @ Matrix.Diagonal((1, w / 0.170, (under(BACK - 0.06) - 0.01) / 2.24, 1))))
    n = 12
    for f in (1, -1):
        for k in range(n):
            w = (FRONT + 0.05 - BACK + 0.07) / n
            x = BACK - 0.07 + w * (k + 0.5)
            its.append(("wall%d" % ((k * 7 + (f > 0)) % 3), MV(x, f * (WIDE + 0.062), 0.0) @ RZ(f * PI / 2) @ Matrix.Diagonal((1, w / 0.170, (under(x) - 0.01) / 2.24, 1))))
    for x in (BACK, FRONT):
        for y in (-WIDE, WIDE):
            its.append(("post", MV(x, y, under(x) - 2.725)))
    T = MV(0.16, 0, under(0.16)) @ RY(-TILT)
    y0, count = -WIDE - 0.36, 4
    step = (2 * (WIDE + 0.36) - 1.06) / (count - 1)
    for k in range(count):
        its.append(("sheet_r" if k == 2 else "sheet", T @ MV(0, y0 + 0.53 + step * k, 0.024 + 0.004 * (k % 2)) @ RZ(PI / 2) @ (RZ(PI) if k % 2 else Matrix())))
    for k in range(5):
        its.append(("rafter", T @ MV(0, (k - 2) * (WIDE + 0.20) / 2, 0.0)))
    for y in (-WIDE, WIDE):
        its.append(("strut", MV(FRONT + 0.24, y, under(FRONT + 0.24) - 0.30) @ RY(-0.82)))
    n = 18
    for k in range(n):
        w = 2.74 / n
        its.append(("deck%d" % (k * 5 % 3), MV(1.63 + 0.010 * math.sin(k * 5.1), -1.37 + w * (k + 0.5), STEP_TOP) @ (RZ(PI) if k * 5 % 3 == 0 else Matrix()) @ Matrix.Diagonal((1, w / 0.1515, 1, 1))))
    return its


def letters(bm, uv, first):
    """The name and the bulb, in the slot that shines"""
    cu = bpy.data.curves.new("n", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude, cu.offset, cu.resolution_u, cu.space_character = "KANTİN", 0.52, "CENTER", "CENTER", 0.018, 0.012, 3, 1.10
    o = bpy.data.objects.new("n", cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
    k = 2.16 / (max(xs) - min(xs))
    mid = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
    zc = under(1.30) + 0.46
    print("[KIT] letters %.2f high" % (k * (max(ys) - min(ys))))

    def build(t):
        t.from_mesh(me)
        for v in t.verts:
            v.co = Vector((1.385 + v.co.z, (v.co.x - mid[0]) * k, zc + (v.co.y - mid[1]) * k))
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        b = bmesh.new()
        bmesh.ops.create_uvsphere(b, u_segments=12, v_segments=8, radius=0.032)
        for v in b.verts:
            v.co = Vector((v.co.x + 0.70, v.co.y, v.co.z * 1.25 + 2.095))
        m2 = bpy.data.meshes.new("b")
        b.to_mesh(m2)
        t.from_mesh(m2)
    common.tint(bm, uv, build, first)
    for f in bm.faces:
        if f.material_index == first:
            f.smooth = False
    bpy.data.objects.remove(o)
    return ["M_Canteen_Glow"]


def main():
    import random
    names, q = args()
    every = not {"art", "goods", "hut"} & set(names)
    if every or "art" in names:
        arts()
    if every or "goods" in names:
        s = Parts("CanteenGoods", 115)
        packs(s)
        drinks(s)
        s.bake(int(2048 * q))
        for tag in [b[0] for b in BRANDS] + ["Kola", "Gazoz", "Enerji", "Rulo", "Cigarette"]:
            s.export("SM_Canteen_" + tag, [(tag, None)], show=False)
        s.export(STOCK, stock(random.Random(115)), show=False)
        if "nopics" not in names:
            obs = {o.name: o for o in bpy.data.objects if o.name.startswith(("SM_Canteen_", STOCK))}
            row = [b[0] for b in BRANDS] + ["Kola", "Gazoz", "Enerji", "Rulo", "Cigarette"]
            for i, t in enumerate(row):
                o = obs["SM_Canteen_" + t]
                o.location, o.hide_render = (0, (i % 5 - 2) * 0.13, 0.0 if i > 4 else 0.0), False
                if i > 4:
                    o.location = (0.16, (i - 6.5) * 0.13, 0.0)
            common.shoot("goods", ((-0.03, -0.30, 0), (0.20, 0.30, 0.19)), (1.0, 0.12, 0.42), size=(1600, 900), lens=60)
            for t in row:
                obs["SM_Canteen_" + t].hide_render = True
            obs[STOCK].hide_render = False
            common.shoot("stock", ((0.4, -0.9, 1.1), (0.5, 0.9, 2.1)), (1.0, 0.0, 0.10), size=(1500, 900), lens=50)
    if every or "hut" in names:
        s = Parts("Canteen", 1150)
        pieces(s)
        case(s)
        hut(s)
        s.bake(int(2048 * q))
        s.export(HUT, assembly(), extra=letters, show=False)
        if "nopics" not in names:
            for o in bpy.data.objects:
                if o.name == HUT:
                    o.hide_render = False
            common.shoot("hut_front", ((-1.2, -1.8, 0), (1.6, 1.8, 3.4)), (1.0, -0.45, 0.16), size=(1500, 1000), lens=40)
            common.shoot("hut_near", ((0.6, -1.0, 1.0), (1.0, 1.0, 2.1)), (1.0, 0.0, 0.05), size=(1500, 900), lens=32)
            common.shoot("hut_back", ((-1.2, -1.8, 0), (1.6, 1.8, 3.4)), (-1.0, 0.7, 0.30), size=(1200, 800), lens=40)


if __name__ == "__main__":
    main()
