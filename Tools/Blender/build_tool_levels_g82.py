"""
G-82: what the levels 2 to 5 put on the axe end of the pick and on the corn basket (one piece per level, each stays when the
next one comes), and the two icons the upgrade screen was short of (hoe, corn basket).

  blender --background --factory-startup --python Tools/Blender/build_tool_levels_g82.py -- [axe2..axe5] [basket2..basket5] [bake] [look] [icons]
      -> SourceArt/Art/Tools/Upgrades (fbx, Textures), SourceArt/UI/Theme/IronBrass (icons); look: pictures in Saved/ToolLevels
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_corn_basket_g78 as cb                                                                 # noqa: E402
import dorm_detail_kit as kit                                                                      # noqa: E402
from dorm_detail_kit import style                                                                  # noqa: E402

PI = math.pi
ART = os.path.join(kit.ROOT, "SourceArt", "Art")
OUT = os.path.join(ART, "Tools", "Upgrades")
ICONS = os.path.join(kit.ROOT, "SourceArt", "UI", "Theme", "IronBrass")
LOOK = os.path.join(kit.ROOT, "Saved", "ToolLevels")
style("lv_edge", like="steel", a="#AEB4B7", b="#8E9599", under="#DDE2E4", rough=0.3, rust=0.12, wear=0.6)
style("lv_steel", like="steel_dark", a="#4A4E52", b="#36393C", under="#8E9296", rough=0.46, rust=0.15)
style("lv_brass", like="steel", a="#B98D3E", b="#93692A", under="#EBCB7E", rough=0.33, rust=0.05, wear=0.6)
style("lv_leather", like="leather_black", a="#6E4124", b="#50301B", under="#A97546", wear=0.55, rough=0.62, bump=0.35)
style("lv_stitch", kind="plain", a="#CDB57F", b="#A98F5B", under="#E6D6A8", wear=0.3, rough=0.85, bump=0.3)


# -- the axe: the blade of SM_Tool_PickAxe points along +x, its old edge runs from (0.40, 0.59) up to (0.44, 0.78) ---------
E0, E1 = Vector((0.398, 0, 0.583)), Vector((0.447, 0, 0.789))
ALONG = (E1 - E0).normalized()
OUTW = Vector((ALONG.z, 0, -ALONG.x))


def edge(t, out, y):
    """t: 0 at the lower end of the edge, 1 at the upper one"""
    return E0.lerp(E1, t) + OUTW * out + Vector((0, y, 0))


def bow(t):
    return 0.017 + 0.017 * (1 - (2 * t - 1) ** 2)


def plate(a, pts, y0, y1, mat, bevel=0.0025):
    """A flat piece: its outline in x, z, from y0 to y1"""
    t = bmesh.new()
    f = t.faces.new([t.verts.new((x, y0, z)) for x, z in pts])
    new = bmesh.ops.extrude_face_region(t, geom=[f])["geom"]
    bmesh.ops.translate(t, vec=(0, y1 - y0, 0), verts=[v for v in new if isinstance(v, bmesh.types.BMVert)])
    if bevel:
        es = [e for e in t.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.6]
        bmesh.ops.bevel(t, geom=es, offset=bevel, segments=1, affect="EDGES", profile=0.5, clamp_overlap=True)
    a.add(t, mat)


def axe2(a):
    """A new steel edge, ground bright, riveted over the notched one"""
    n = 15
    ts = [-0.03 + 1.06 * i / (n - 1) for i in range(n)]
    cb.strip(a, [[edge(t, -0.004, -0.0295), edge(t, bow(t), -0.0011), edge(t, bow(t), 0.0011), edge(t, -0.004, 0.0295)] for t in ts], "lv_edge", "open")
    for s in (-1, 1):
        inn = [-0.040 - 0.009 * math.cos(3 * 2 * PI * (t + 0.03) / 1.06) for t in ts]
        cb.strip(a, [[edge(t, i, s * 0.0265), edge(t, i + 0.003, s * 0.0325), edge(t, -0.004, s * 0.0315), edge(t, -0.002, s * 0.0265)] for t, i in zip(ts, inn)], "lv_edge", "open")
        for t in (0.137, 0.5, 0.863):
            a.sphere(0.0068, edge(t, -0.027, s * 0.0325), "lv_steel", scale=(1, 0.6, 1), u=10, v=6)


def axe3(a):
    """Cheek plates on both faces of the blade, held by a strap over its back"""
    outline = [(0.308, 0.640), (0.366, 0.612), (0.374, 0.640), (0.366, 0.668), (0.379, 0.698), (0.374, 0.730), (0.386, 0.760), (0.384, 0.779), (0.308, 0.785)]
    for s in (-1, 1):
        plate(a, outline, s * 0.0255, s * 0.0335, "lv_steel")
        plate(a, [(0.318, 0.668), (0.350, 0.654), (0.360, 0.706), (0.356, 0.754), (0.318, 0.760)], s * 0.033, s * 0.0362, "lv_brass", 0.0015)
        for x, z in ((0.316, 0.650), (0.360, 0.626), (0.374, 0.768), (0.316, 0.774)):
            a.sphere(0.0062, (x, s * 0.0335, z), "lv_brass", scale=(1, 0.6, 1), u=10, v=6)
        for x, z in ((0.330, 0.690), (0.341, 0.734)):
            a.bolt((x, s * 0.0360, z), "lv_steel", (0, s, 0), 0.0072)
    for x in (0.322, 0.366):
        a.box((0.022, 0.067, 0.008), (x, 0, 0.7885), "lv_steel", bevel=0.002)
        a.bolt((x, 0, 0.7922), "lv_brass", (0, 0, 1), 0.006)


def axe4(a):
    """The blade grows: a beard below and a horn above, both ground sharp towards the edge"""
    for low in (True, False):
        z = -1 if low else 1
        root = edge(-0.03, 0, 0) if low else edge(1.03, 0, 0)
        long, n = (0.072 if low else 0.046), 9
        rows, back = [], []
        for i in range(n):
            u = i / (n - 1)
            c = root + ALONG * z * long * u + OUTW * (bow(-0.03) + (0.016 if low else 0.022) * u * u)
            w = (0.066 if low else 0.052) * (1 - u) ** 0.75 + 0.004                                # how far the piece goes back from the edge
            th = 0.0235 * (1 - 0.62 * u)
            tip = c + Vector((0, 0, 0))
            shoulder = c - OUTW * min(w * 0.45, 0.021)
            rows.append([shoulder + Vector((0, -th, 0)), tip + Vector((0, -0.0011, 0)), tip + Vector((0, 0.0011, 0)), shoulder + Vector((0, th, 0))])
            rear = c - OUTW * w
            back.append([rear + Vector((0, -th * 0.92, 0)), shoulder + Vector((0, -th, 0)), shoulder + Vector((0, th, 0)), rear + Vector((0, th * 0.92, 0))])
        cb.strip(a, rows, "lv_edge", "open")
        cb.strip(a, back, "lv_steel", "open")
        for s in (-1, 1):                                                                          # a fish plate holds it to the blade
            p, q = root - OUTW * 0.040 - ALONG * z * 0.030, root - OUTW * 0.030 + ALONG * z * 0.024
            mid = (p + q) / 2
            g = math.atan2(q.x - p.x, q.z - p.z)
            a.box((0.020, 0.006, 0.064), (mid.x, s * 0.0360, mid.z), "lv_steel", rot=(0, g, 0), bevel=0.002)
            for e in (p.lerp(q, 0.12), p.lerp(q, 0.88)):
                a.sphere(0.0056, (e.x, s * 0.0390, e.z), "lv_brass", scale=(1, 0.6, 1), u=10, v=6)


def axe5(a):
    """Brass: a weight along the back of the neck, a collar round it and a line set into the edge"""
    neck = [(0.110, 0.808), (0.132, 0.800), (0.236, 0.782), (0.236, 0.803), (0.214, 0.823), (0.190, 0.815), (0.166, 0.830), (0.142, 0.823), (0.122, 0.836)]
    plate(a, neck, -0.0215, 0.0215, "lv_brass", 0.004)
    for x, z in ((0.148, 0.811), (0.182, 0.806), (0.214, 0.800)):
        for s in (-1, 1):
            a.bolt((x, s * 0.0210, z), "lv_steel", (0, s, 0), 0.0065)
    for s in (-1, 1):                                                                              # the collar
        a.box((0.034, 0.006, 0.132), (0.180, s * 0.0435, 0.727), "lv_brass", rot=(0, 0.10, 0), bevel=0.002)
        for z in (0.686, 0.768):
            a.bolt((0.180 - 0.10 * (0.727 - z), s * 0.0460, z), "lv_steel", (0, s, 0), 0.0068)
    a.box((0.034, 0.092, 0.006), (0.1735, 0, 0.6615), "lv_brass", rot=(0, 0.10, 0), bevel=0.002)
    for s in (-1, 1):
        a.tube([edge(t, -0.0095, s * 0.0322) for t in (0.02 + 0.96 * i / 11 for i in range(12))], 0.0028, "lv_brass", segs=8)


# -- the basket (its measures: build_corn_basket_g78) -----------------------------------------------------------------------
def ring(a, z0, z1, off, thick, mat, segs=44):
    cb.hoop(a, z0, z1, off, thick, mat, segs)


def basket2(a):
    """A leather belt with a buckle, leather round the handles"""
    ring(a, 0.128, 0.166, 0.0085, 0.0045, "lv_leather")
    for z in (0.1325, 0.1615):                                                                     # its seams
        for i in range(36):
            g = 2 * PI * i / 36
            if abs(math.atan2(math.sin(g), math.cos(g))) > 0.16:
                with a.at_turn(g):
                    a.box((0.0018, 0.022, 0.0022), (cb.rad(z) + 0.0134, 0, z), "lv_stitch", bevel=0.0)
    r = cb.rad(0.147) + 0.0155
    for y, z, w, h in ((0, 0.170, 0.056, 0.0065), (0, 0.124, 0.056, 0.0065), (-0.0255, 0.147, 0.0065, 0.050), (0.0255, 0.147, 0.0065, 0.050), (0.004, 0.147, 0.048, 0.0050)):
        a.box((0.0065, w, h), (r + (0.004 if h == 0.0050 else 0.0), y, z), "lv_steel", bevel=0.0018)
    a.box((0.0045, 0.074, 0.028), (r + 0.0005, -0.064, 0.147), "lv_leather", rot=(0, 0, -0.30), bevel=0.0015)
    for s in (-1, 1):
        def at(u):
            return Vector((0.078 * u / 0.82, s * (cb.rad(cb.H) + 0.0165), cb.H + 0.052 * math.sqrt(max(0.0, 1 - (abs(u) / 0.72) ** 2.4))))
        a.tube([at(-0.46 + 0.92 * i / 10) for i in range(11)], 0.0128, "lv_leather", segs=14)
        for u in (-0.47, -0.27, -0.09, 0.09, 0.27, 0.47):
            p, d = at(u), (at(u + 0.02) - at(u - 0.02)).normalized()
            q = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
            a.cyl(0.0142, 0.0042, p, "lv_stitch", rot=q, segs=14)


def basket3(a):
    """A leather collar: the rim is a hand higher"""
    n, z0, z1 = 44, 0.292, 0.386
    r0, r1 = cb.R1 - 0.0190, cb.R1 + 0.0035
    def row(g):
        c, s, w = math.cos(g), math.sin(g), 0.0012 * math.sin(11 * g)
        return [Vector((r * c, r * s, z)) for r, z in ((r0, z0), (r1 + w, z1), (r1 + w + 0.0048, z1), (r0 + 0.0048, z0))]
    cb.strip(a, [row(2 * PI * i / n) for i in range(n)], "lv_leather", "closed")
    at = lambda z: r0 + (r1 - r0) * (z - z0) / (z1 - z0) + 0.0048
    a.tube([(math.cos(2 * PI * i / 40) * (r1 + 0.0024), math.sin(2 * PI * i / 40) * (r1 + 0.0024), z1 + 0.001) for i in range(40)], 0.0056, "lv_leather", segs=10, closed=True)
    for i in range(22):
        g = 2 * PI * (i + 0.5) / 22
        with a.at_turn(g):
            a.sphere(0.0056, (at(0.349), 0, 0.349), "lv_brass", scale=(0.6, 1, 1), u=10, v=6)
            for q in (-0.018, 0.0, 0.018):                                                         # the stitches below its rolled edge
                a.box((0.0020, 0.0105, 0.0024), (at(0.3725) + 0.0004, q, 0.3725), "lv_stitch", bevel=0.0)
    for g in (0.0, PI):                                                                            # where its ends are laced together
        with a.at_turn(g):
            a.box((0.0045, 0.030, 0.048), (at(0.358) + 0.0010, 0, 0.358), "lv_leather", rot=(0, 0.23, 0), bevel=0.0015)
            for k, z in enumerate((0.343, 0.357, 0.371)):
                for t in (-0.6, 0.6):
                    a.box((0.0030, 0.027, 0.0032), (at(z) + 0.0044, 0, z), "lv_stitch", rot=(t, 0, 0), bevel=0.0)


def basket4(a):
    """Steel: two hoops and six ribs, so that it carries the weight"""
    for z0, z1 in ((0.034, 0.056), (0.252, 0.274)):
        ring(a, z0, z1, 0.0088, 0.0040, "lv_steel")
    for i in range(6):
        with a.at_turn(2 * PI * (i + 0.5) / 6):
            zs = [0.006, 0.045, 0.10, 0.147, 0.20, 0.263, 0.292]
            cb.strip(a, [[Vector((cb.rad(z) + o, y, z)) for y, o in ((-0.0095, 0.0126), (0.0095, 0.0126), (0.0095, 0.0166), (-0.0095, 0.0166))] for z in zs], "lv_steel", "open")
            for z in (0.045, 0.263):
                a.bolt((cb.rad(z) + 0.0164, 0, z), "lv_brass", (1, 0, -0.2), 0.0066)
            for z in (0.092, 0.205):
                a.sphere(0.0046, (cb.rad(z) + 0.0164, 0, z), "lv_edge", scale=(0.6, 1, 1), u=8, v=5)


def basket5(a):
    """Brass: the edge of the collar, the foot, and caps on the ribs"""
    a.tube([(math.cos(2 * PI * i / 44) * (cb.R1 + 0.0060), math.sin(2 * PI * i / 44) * (cb.R1 + 0.0060), 0.3885) for i in range(44)], 0.0078, "lv_brass", segs=12, closed=True)
    ring(a, 0.0, 0.024, 0.0100, 0.0045, "lv_brass")
    for i in range(6):
        with a.at_turn(2 * PI * (i + 0.5) / 6):
            a.box((0.0045, 0.030, 0.030), (cb.rad(0.147) + 0.0190, 0, 0.147), "lv_brass", rot=(PI / 4, 0, 0), bevel=0.0015)
            a.bolt((cb.rad(0.147) + 0.0208, 0, 0.147), "lv_steel", (1, 0, 0), 0.0070)
            a.box((0.0050, 0.028, 0.030), (cb.rad(0.014) + 0.0172, 0, 0.015), "lv_brass", bevel=0.0018)
            a.box((0.0140, 0.026, 0.040), (cb.R1 + 0.0065, 0, 0.3780), "lv_brass", bevel=0.0030)
            a.bolt((cb.R1 + 0.0132, 0, 0.3740), "lv_steel", (1, 0, 0), 0.0060)


PARTS = {"axe": (axe2, axe3, axe4, axe5), "basket": (basket2, basket3, basket4, basket5)}


# -- looking at it, icons ----------------------------------------------------------------------------------------------------
def textured(fbx, tex):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fbx)
    obs = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    m = bpy.data.materials.new(os.path.basename(tex))
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(tex + ("_BC.png" if os.path.exists(tex + "_BC.png") else "_BaseColor.png"))
    nt.links.new(t.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.6
    if os.path.exists(tex + "_ORM.png"):
        o = nt.nodes.new("ShaderNodeTexImage")
        o.image = bpy.data.images.load(tex + "_ORM.png")
        o.image.colorspace_settings.name = "Non-Color"
        s = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(o.outputs[0], s.inputs[0])
        nt.links.new(s.outputs[1], b.inputs["Roughness"])
        nt.links.new(s.outputs[2], b.inputs["Metallic"])
    for o in obs:
        o.data.materials.clear()
        o.data.materials.append(m)
    return obs


def base(kind):
    return textured(os.path.join(ART, "Tools", "SM_Tool_PickAxe.fbx"), os.path.join(ART, "Tools", "Textures", "T_SM_Tool_PickAxe")) if kind == "axe" \
        else textured(os.path.join(ART, "Props", "Goods", "SM_Goods_CornBasket.fbx"), os.path.join(ART, "Props", "Goods", "Textures", "T_Goods_CornBasket"))


def look():
    os.makedirs(LOOK, exist_ok=True)
    kit.PREVIEW = LOOK
    for kind, box, cam in (("axe", ((0.05, -0.05, 0.50), (0.48, 0.05, 0.88)), (0.35, -1.0, 0.30)), ("basket", ((-0.27, -0.27, 0), (0.27, 0.27, 0.42)), (0.9, -1.0, 0.75))):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        base(kind)
        for lv in (2, 3, 4, 5):
            name = "Upg_%s_Lv%d" % (kind.capitalize(), lv)
            textured(os.path.join(OUT, "SM_%s.fbx" % name), os.path.join(OUT, "Textures", "T_" + name))
            kit.shoot("%s%d" % (kind, lv), box, cam, (820, 640))


def icons():
    """256 x 256, the model itself with a dark line round it, like the painted ones beside it"""
    import numpy as np
    for name, make, cam, up, wide in (
            ("Hoe", lambda: textured(os.path.join(ART, "Tools", "SM_Tool_Hoe.fbx"), os.path.join(ART, "Tools", "Textures", "T_SM_Tool_Hoe")), (0.50, -1.0, 0.30), 0.72, 1.06),
            ("CornBasket", lambda: base("basket"), (0.55, -1.0, 0.62), 0.0, 0.68)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        obs = make()
        if name == "CornBasket":
            cob = textured(os.path.join(ART, "Props", "Goods", "SM_Goods_Corn.fbx"), os.path.join(ART, "Props", "Goods", "Textures", "T_Goods_Corn"))[0]
            own = cob.matrix_world.copy()
            text = open(os.path.join(kit.ROOT, "Source", "RocketYard", "WorkStations", "CornBasketCobs.h")).read()
            import re
            from mathutils import Quaternion
            for r in re.findall(r"\{ FVector3f\((.*?)\), FQuat4f\((.*?)\) \}", text):
                p, q = ([float(v.strip().rstrip("f")) for v in s.split(",")] for s in r)
                o = bpy.data.objects.new("c", cob.data)
                sc.collection.objects.link(o)
                o.matrix_world = Matrix.Translation((p[0] / 100, -p[1] / 100, p[2] / 100)) @ Quaternion((q[3], -q[0], q[1], -q[2])).to_matrix().to_4x4() @ Matrix.Scale(cb.COB, 4) @ own
            bpy.data.objects.remove(cob)
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ v.co for o in sc.objects if o.type == "MESH" for v in o.data.vertices]
        mid = (Vector([min(p[i] for p in pts) for i in range(3)]) + Vector([max(p[i] for p in pts) for i in range(3)])) / 2
        c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(c)
        sc.camera = c
        c.data.type, c.data.ortho_scale = "ORTHO", wide
        d = Vector(cam).normalized()
        c.matrix_world = Matrix.Translation(mid + d * 3) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(up, 4, "Z")
        for e, power, size in (((-1.2, -1.6, 2.0), 90, 1.2), ((1.8, -0.6, 0.8), 35, 1.0), ((0.5, 1.8, 1.4), 60, 0.8)):
            l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
            l.data.energy, l.data.size = power * (0.8 if name == "Hoe" else 1.0), size
            sc.collection.objects.link(l)
            l.matrix_world = Matrix.Translation(mid + Vector(e)) @ Vector(e).to_track_quat("Z", "Y").to_matrix().to_4x4()
        w = bpy.data.worlds.new("w")
        sc.world = w
        w.use_nodes = True
        next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[1].default_value = 1.5 if name == "Hoe" else 0.6
        sc.render.engine = "CYCLES"
        sc.cycles.samples, sc.cycles.use_denoising = 64, True
        sc.render.film_transparent = True
        sc.view_settings.view_transform = "Standard"
        sc.render.resolution_x = sc.render.resolution_y = 512
        path = os.path.join(ICONS, "T_Icon_IB_%s.png" % name)
        sc.render.filepath = path
        sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(path)
        px = np.array(im.pixels[:], dtype=np.float32).reshape(512, 512, 4)
        al, near = px[..., 3], px[..., 3].copy()
        for dy in range(-4, 5):                                                                    # the line: what lies within 4 pixels of the shape
            for dx in range(-4, 5):
                if dx * dx + dy * dy <= 16:
                    near = np.maximum(near, np.roll(np.roll(al, dy, 0), dx, 1))
        line = np.array((0.13, 0.075, 0.04), dtype=np.float32)
        rgb = px[..., :3] * al[..., None] + line * (1 - al[..., None])
        out = np.dstack([rgb, near])
        pre = np.dstack([out[..., :3] * near[..., None], near]).reshape(256, 2, 256, 2, 4).mean((1, 3))
        small = np.dstack([pre[..., :3] / np.maximum(pre[..., 3:], 1e-4), pre[..., 3]])
        res = bpy.data.images.new("icon", 256, 256, alpha=True)
        res.pixels[:] = np.clip(small, 0, 1).ravel().tolist()
        res.filepath_raw, res.file_format = path, "PNG"
        res.save()
        print("[G82] icon", path)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    kit.OUT, kit.TEX = OUT, os.path.join(OUT, "Textures")
    os.makedirs(kit.TEX, exist_ok=True)
    os.makedirs(LOOK, exist_ok=True)
    kit.PREVIEW = LOOK
    for kind, fns in PARTS.items():
        for lv, fn in enumerate(fns, 2):
            if "%s%d" % (kind, lv) in args:
                a = cb.Part("SM_Upg_%s_Lv%d" % (kind.capitalize(), lv), 82 + lv)
                fn(a)
                print("[G82] %s%d: %d tris" % (kind, lv, sum(len(f.verts) - 2 for f in a.bm.faces)))
                if "bake" in args:
                    a.finish(tex=512, samples=24, preview=False)
    if "look" in args:
        look()
    if "icons" in args:
        icons()
