"""
Pictures of the new dorm island (G-29) without Unreal: ground, cliffs, scatter layout, pier, and plain boxes for the fence and the cell block.

  DORM_PREVIEW=<folder> blender --background --factory-startup --python Tools/Blender/preview_dorm_island_g29.py -- [bare] [view names]
"""
import json
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SRC, OUT = os.path.join(ROOT, "SourceArt", "Art", "DormIsland"), os.environ.get("DORM_PREVIEW", os.path.join(ROOT, "Saved", "DormPreview"))
LAY = json.load(open(os.path.join(ROOT, "Tools", "UE5", "dorm_island_layout_g29.json")))
PIER = json.load(open(os.path.join(ROOT, "Tools", "UE5", "dorm_pier_layout_g28.json")))
OX, OY = 11500, -16300
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def P(x, y, z):
    return Vector(((x - OX) / 100, -(y - OY) / 100, z / 100))


class Mat:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.b = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        self.k = self.t.links.new

    def n(self, kind, **kw):
        x = self.t.nodes.new(kind)
        for a, b in kw.items():
            setattr(x, a, b)
        return x

    def tex(self, name, vec=None, srgb=False):
        p = os.path.join(SRC, "Textures", name + ".png")
        x = self.n("ShaderNodeTexImage")
        if os.path.exists(p):
            x.image = bpy.data.images.load(p, check_existing=True)
            x.image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
        else:
            print("[PREVIEW] missing", name)
        if vec:
            self.k(vec, x.inputs[0])
        return x.outputs[0]

    def mix(self, a, b, f, kind="MIX"):
        x = self.n("ShaderNodeMix", data_type="RGBA", blend_type=kind)
        for s, i in ((a, 6), (b, 7)):
            if isinstance(s, tuple):
                x.inputs[i].default_value = s
            else:
                self.k(s, x.inputs[i])
        if isinstance(f, float):
            x.inputs[0].default_value = f
        else:
            self.k(f, x.inputs[0])
        return x.outputs[2]

    def ramp(self, v, a, b):
        x = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.k(v, x.inputs[0])
        x.inputs[1].default_value, x.inputs[2].default_value = a, b
        return x.outputs[0]

    def scale(self, v, s):
        x = self.n("ShaderNodeVectorMath", operation="SCALE")
        x.inputs["Scale"].default_value = s
        self.k(v, x.inputs[0])
        return x.outputs[0]

    def split(self, c):
        x = self.n("ShaderNodeSeparateColor")
        self.k(c, x.inputs[0])
        return x.outputs

    def normal(self, c, strength=1.0):
        s, inv, j, nm = self.split(c), self.n("ShaderNodeMath", operation="SUBTRACT"), self.n("ShaderNodeCombineColor"), self.n("ShaderNodeNormalMap")
        inv.inputs[0].default_value = 1.0
        self.k(s[1], inv.inputs[1])
        for a, i in ((s[0], 0), (inv.outputs[0], 1), (s[2], 2)):
            self.k(a, j.inputs[i])
        nm.inputs["Strength"].default_value = strength
        self.k(j.outputs[0], nm.inputs["Color"])
        return nm.outputs[0]

    def finish(self, col, rough=None, nrm=None):
        self.k(col, self.b.inputs["Base Color"])
        if rough is not None:
            self.k(rough, self.b.inputs["Roughness"])
        if nrm is not None:
            self.k(nrm, self.b.inputs["Normal"])
        return self.m


def cliff():
    q = Mat("cliff")
    uv, g = q.n("ShaderNodeUVMap").outputs[0], q.n("ShaderNodeNewGeometry")
    pos, nz = q.split(g.outputs["Position"]), q.split(g.outputs["True Normal"])[2]
    xyz = q.n("ShaderNodeSeparateXYZ")
    q.k(g.outputs["Position"], xyz.inputs[0])
    z = xyz.outputs[2]
    nxyz = q.n("ShaderNodeSeparateXYZ")
    q.k(g.outputs["Normal"], nxyz.inputs[0])
    mac = q.split(q.tex("T_Dorm_Macro", q.scale(uv, 0.23)))
    c = q.tex("T_Dorm_CliffRock_BC", uv, True)
    c = q.mix(c, q.mix(c, (0.72, 0.66, 0.62, 1), 1.0, "MULTIPLY"), q.ramp(mac[0], 0.4, 0.8))
    c = q.mix(c, q.mix(c, (0.62, 0.58, 0.52, 1), 1.0, "MULTIPLY"), q.ramp(mac[2], 0.5, 0.85))
    col = q.n("ShaderNodeVertexColor")
    ao = q.split(col.outputs[0])[0]
    c = q.mix(q.mix(c, (0.25, 0.20, 0.17, 1), 1.0, "MULTIPLY"), c, q.ramp(ao, 0.15, 0.75))
    up = q.n("ShaderNodeMath", operation="MULTIPLY")
    q.k(q.ramp(nxyz.outputs[2], 0.70, 0.97), up.inputs[0])
    q.k(q.ramp(z, 3.6, 7.0), up.inputs[1])
    patch = q.n("ShaderNodeMath", operation="MULTIPLY")
    q.k(up.outputs[0], patch.inputs[0])
    q.k(q.ramp(q.split(q.tex("T_Dorm_Macro", q.scale(g.outputs["Position"], 0.21)))[1], 0.35, 0.6), patch.inputs[1])
    moss = q.mix(q.tex("T_Dorm_IslandGrass_BC", q.scale(g.outputs["Position"], 0.4), True), (0.62, 0.66, 0.5, 1), 1.0, "MULTIPLY")
    c = q.mix(c, moss, patch.outputs[0])
    c = q.mix(q.mix(c, (0.30, 0.32, 0.25, 1), 1.0, "MULTIPLY"), c, q.ramp(z, 0.85, 1.75))
    return q.finish(c, q.split(q.tex("T_Dorm_CliffRock_ORM", uv))[1], q.normal(q.tex("T_Dorm_CliffRock_N", uv)))


def ground():
    q = Mat("ground")
    g = q.n("ShaderNodeNewGeometry").outputs["Position"]
    uv = q.scale(g, 1 / 2.5)
    x0, x1, y0, y1 = [v / 100 for v in LAY["mask_box"]]
    mp = q.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / (x1 - x0), 1 / (y1 - y0), 1)
    mp.inputs["Location"].default_value = ((OX / 100 - x0) / (x1 - x0), (y1 - OY / 100) / (y1 - y0) - 0.0, 0)
    q.k(g, mp.inputs[0])
    m = q.split(q.tex("T_DormIsland_Mask", mp.outputs[0]))
    s = {k: [q.tex("T_Dorm_%s_%s" % (k, e), uv, e == "BC") for e in ("BC", "ORM", "N")] for k in ("IslandGrass", "BeachSand", "WetSand", "Dirt")}
    f = (None, m[2], m[1], m[0])
    out = []
    for i in range(3):
        a = q.mix(s["BeachSand"][i], s["WetSand"][i], m[2])
        b = q.mix(s["IslandGrass"][i], s["Dirt"][i], q.ramp(m[1], 0.35, 0.75))
        out.append(q.mix(a, b, q.ramp(m[0], 0.3, 0.6)))
    mac = q.split(q.tex("T_Dorm_Macro", q.scale(g, 0.055)))
    c = q.mix(out[0], q.mix(out[0], (0.62, 0.62, 0.55, 1), 1.0, "MULTIPLY"), q.ramp(mac[0], 0.35, 0.75))
    return q.finish(c, q.split(out[1])[1], q.normal(out[2]))


def baked(short):
    q = Mat(short)
    q.b.inputs["Roughness"].default_value = 0.8
    return q.finish(q.tex("T_%s_BC" % short, None, True), q.split(q.tex("T_%s_ORM" % short))[1], q.normal(q.tex("T_%s_N" % short)))


CLIFF, SRCS = cliff(), {}


def get(name, mat):
    if name not in SRCS:
        p = os.path.join(SRC, name + ".fbx")
        if not os.path.exists(p):
            print("[PREVIEW] no", name)
            SRCS[name] = []
            return []
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=p)
        new = [o for o in bpy.data.objects if o not in old]
        for o in new:
            if o.type == "MESH":
                o.data.materials.clear()
                o.data.materials.append(mat() if callable(mat) else mat)
        SRCS[name] = [(o.data, o.matrix_world.copy()) for o in new if o.type == "MESH"]
        for o in new:
            bpy.data.objects.remove(o)
    return SRCS[name]


def put(name, mat, at, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    # Unreal's yaw turns the other way round in Blender's mirrored y; pitch lifts the nose, roll leans to the right
    M = Matrix.Translation(P(*at)) @ Matrix.Rotation(-math.radians(yaw), 4, "Z") @ Matrix.Rotation(-math.radians(pitch), 4, "Y") @ Matrix.Rotation(math.radians(roll), 4, "X") @ Matrix.Scale(scale, 4)
    for d, w in get(name, mat):
        o = bpy.data.objects.new(name, d)
        sc.collection.objects.link(o)
        o.matrix_world = M @ w


g = ground()
for n in ("SM_DormIsland_Grass", "SM_DormIsland_Beach"):
    put(n, g, (OX, OY, 0))
for i in range(1, 9):
    put("SM_DormIsland_Cliff_%02d" % i, CLIFF, (OX, OY, 0))
if "bare" not in args:
    for name, L in LAY["place"].items():
        full = "SM_Dorm_" + name
        for x, y, z, yaw, pitch, roll, s in L:
            put(full, CLIFF if name.startswith("Rock") else (lambda n="Dorm_" + name: baked(n)), (x, y, z), yaw, pitch, roll, s)
    for q in PIER["place"]:
        put(q[0], lambda n=q[0][3:]: baked(n), q[1], q[2])


def box(x0, x1, y0, y1, z0, z1, c, a=1.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(P(x0, y0, z0) + P(x1, y1, z1)) / 2)
    o = bpy.context.object
    o.scale = ((x1 - x0) / 100, (y1 - y0) / 100, (z1 - z0) / 100)
    q = Mat("box")
    q.b.inputs["Base Color"].default_value = c
    q.b.inputs["Alpha"].default_value = a
    o.data.materials.append(q.m)


box(10950, 13350, -18500, -14200, 400, 446, (0.33, 0.32, 0.30, 1))
box(11555, 12745, -18430, -16452, 446, 816, (0.45, 0.43, 0.40, 1))
for a in ((8780, 13550, -18552, -18548), (8780, 13550, -14122, -14118), (8778, 8782, -18550, -14673), (13548, 13552, -18550, -15328), (13548, 13552, -14926, -14120)):
    box(*a, 440, 852, (0.35, 0.37, 0.38, 1), 0.35)
box(3844, 8756, -14680, -14120, 380, 400, (0.30, 0.2, 0.12, 1))
box(8750, 8810, -14924, -14700, 400, 768, (0.2, 0.28, 0.4, 1))
box(8750, 8810, -14100, -13876, 400, 768, (0.2, 0.28, 0.4, 1))
bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 0, 0.65))
q = Mat("sea")
q.b.inputs["Base Color"].default_value = (0.02, 0.13, 0.17, 1)
q.b.inputs["Roughness"].default_value = 0.12
q.b.inputs["Alpha"].default_value = 0.88
bpy.context.object.data.materials.append(q.m)
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (0.45, 0.60, 0.80, 1), 0.75
s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
s.data.energy, s.data.angle, s.data.color = 3.4, 0.02, (1, 0.93, 0.82)
s.rotation_euler = (math.radians(50), 0, math.radians(35))
sc.collection.objects.link(s)
for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = e
        break
    except TypeError:
        pass
sc.view_settings.view_transform = "AgX"
sc.render.resolution_x, sc.render.resolution_y = 1500, 850
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.clip_end = 600
VIEWS = {"all": ((20500, -9800, 5200), (11800, -16200, 200), 32), "west": ((2600, -20500, 3000), (10600, -16600, 300), 32), "top": ((11600, -16301, 12500), (11600, -16300, 0), 36),
         "beach": ((15250, -15900, 330), (14700, -18300, 330), 24), "shore": ((17300, -16500, 260), (14000, -15600, 380), 24), "bridge": ((6200, -14400, 560), (8700, -14500, 450), 26),
         "cliff": ((9800, -11600, 260), (11200, -12800, 420), 28), "inside": ((10700, -15800, 610), (9300, -18700, 640), 22), "rim": ((13300, -18880, 700), (11500, -19900, 620), 22),
         "pier": ((18200, -14900, 330), (14000, -15300, 300), 26)}
for n, (a, b, f) in VIEWS.items():
    if [v for v in args if v != "bare"] and n not in args:
        continue
    cam.location = P(*a)
    cam.rotation_euler = (P(*b) - P(*a)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = f
    sc.render.filepath = os.path.join(OUT, "isl_%s.png" % n)
    bpy.ops.render.render(write_still=True)
    print("[PREVIEW]", n)
