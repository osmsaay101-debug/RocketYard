"""
G-62: the number signs over the dorm cells, in the places and under the names the map already uses.

  SourceArt/Art/DormIsland/SM_CellNumberPlaque.fbx         enamel sign on brackets, the same at every cell; origin where the old plate had it, 8 cm in front of the
                                                           beam. The map stretches it by 1.35 in width and height, so it is exported that much smaller.
  SourceArt/Art/DormIsland/SM_CellNumber_01.fbx .. _08     cast plate with the raised number and nothing else (G-64): once on the sign, once on the beam
                                                           inside the cell; origin on the back, in the middle of the plate
  SourceArt/Art/DormIsland/Textures/T_Dorm_CellSign_*      one baked set (2048) for all nine

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_cell_signs_g62.py

Blender (x, y, z) metres -> Unreal (x, -y, z); the front is +X. Import: Tools/UE5/import_dorm_cell_props_g47.py SM_CellNumberPlaque SM_CellNumber_01 ..
"""
import math
import os
import random
import subprocess
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_cell_props_g47 as pr
import build_dorm_radio_door_g60 as rd
import dorm_detail_kit as kit
from build_dorm_cell_props_g47 import Layer, Prop, export, rrect
from build_dorm_radio_door_g60 import picture_node, rivet, screw, txt, yz
from dorm_detail_kit import OUT, style

STRETCH = 1.35
STEP = 0.90                                                            # metres between the nine while they are baked
AT = lambda n: n * STEP                                                # n = 0: the sign, 1..8: the numbers
style("sign_iron", kind="metal", a="#3C4644", b="#2C3533", under="#77746D", wear=0.55, rust=0.42, rough=0.55, streaks=0.4, dust=0.15, edge=0.006)
style("sign_rim", like="paint_green", a="#C4952F", b="#A87C24", under="#6A6258", wear=0.60, rust=0.40, rough=0.48, streaks=0.4, dust=0.1, edge=0.006)
style("sign_enamel", like="enamel_old", a="#DDD5BC", b="#C9BE9F", under="#2F2622", wear=0.46, rust=0.42, streaks=0.8, edge=0.006)
style("sign_cast", kind="metal", a="#22423F", b="#193330", under="#7B7A74", wear=0.48, rust=0.30, rough=0.42, streaks=0.3, dust=0.1, edge=0.004)
style("sign_digit", kind="metal", a="#EADFBF", b="#D8CAA2", under="#6F6B64", wear=0.42, rust=0.22, rough=0.40, streaks=0.25, dust=0.0, edge=0.003)
style("sign_steel", kind="bare", a="#8E9292", b="#6F7474", under="#C4C7C6", wear=0.6, rough=0.36, metal=0.7, rust=0.3, dust=0.0, edge=0.003)

EW, EH = 0.242, 0.165                                                  # half sizes of the flat enamel


def photo(*a):
    """Edge now and then hangs: once more, then."""
    try:
        return rd.photo(*a)
    except subprocess.TimeoutExpired:
        return rd.photo(*a)


def enamel_ink():
    s = 2000                                                          # pixels a metre
    w, h = int(EW * 2 * s), int(EH * 2 * s)
    o = '<rect x="22" y="22" width="%d" height="%d" rx="58" fill="none" stroke="#000" stroke-width="13"/><rect x="46" y="46" width="%d" height="%d" rx="40" fill="none" stroke="#000" stroke-width="4"/>' % (w - 44, h - 44, w - 92, h - 92)
    return photo("sign_ink", w, h, o, "#fff")


def lay_enamel():
    l = Layer("sign_enamel")
    t, box = picture_node(l, enamel_ink(), -EW, EW, -EH, EH)
    keep = l.m_("SUBTRACT", 1.0, l.ramp(l.noise(17.0, 9.0, 0.74), 0.60, 0.63), True)
    l.paint(l.m_("MULTIPLY", l.m_("MULTIPLY", l.m_("SUBTRACT", 1.0, t), box), keep), "#25364A", 0.9)


pr.LAYERS.update(sign_enamel=lay_enamel)


def digit(a, ch, y, z, high, wide, x0, x1, tilt):
    cu = bpy.data.curves.new("d", "FONT")
    cu.font = bpy.data.fonts.load(r"C:\Windows\Fonts\impact.ttf", check_existing=True)
    cu.body, cu.size, cu.resolution_u, cu.extrude, cu.bevel_depth, cu.bevel_resolution = ch, 1.0, 5, 0.03, 0.012, 1
    ob = bpy.data.objects.new("d", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    t = bmesh.new()
    t.from_mesh(me)
    bpy.data.objects.remove(ob)
    bmesh.ops.remove_doubles(t, verts=t.verts, dist=1e-4)
    lo, hi = ([f(v.co[i] for v in t.verts) for i in range(3)] for f in (min, max))
    c, s = math.cos(tilt), math.sin(tilt)
    for v in t.verts:
        p, q = ((v.co.x - (lo[0] + hi[0]) / 2) / (hi[0] - lo[0]) * wide, (v.co.y - (lo[1] + hi[1]) / 2) / (hi[1] - lo[1]) * high)
        v.co = Vector((x0 + (v.co.z - lo[2]) / (hi[2] - lo[2]) * (x1 - x0), p * c - q * s, p * s + q * c))
    bmesh.ops.delete(t, geom=[f for f in t.faces if all(v.co.x < x0 + 1e-5 for v in f.verts)], context="FACES")       # nobody sees its back
    a.add(t, "sign_digit", loc=(0, y, z))


def sign(a):
    ring = lambda hy, hz, r, x, n=6: yz(rrect(0, 0, hy, hz, r, 0, n), x)
    a.density = 0.35
    a.loft([ring(0.272, 0.195, 0.055, -0.014), ring(0.272, 0.195, 0.055, -0.001)], "sign_iron", cap1=False, smooth=False)
    a.density = 1.0
    a.tube(ring(0.272, 0.195, 0.055, 0.000, 7), 0.0105, "sign_rim", segs=10, closed=True)
    a.loft([ring(0.263, 0.186, 0.048, 0.000), ring(0.256, 0.179, 0.044, 0.0075), ring(EW, EH, 0.034, 0.0110)], "sign_enamel", cap0=False)
    a.loft([ring(0.184, 0.130, 0.030, 0.0095), ring(0.184, 0.130, 0.030, 0.0190), ring(0.179, 0.125, 0.026, 0.0235), ring(0.150, 0.100, 0.020, 0.0235)], "sign_iron", cap0=False, cap1=False, smooth=False)
    a.loft([ring(0.172, 0.122, 0.026, 0.0230), ring(0.172, 0.122, 0.026, 0.0278)], "sign_rim", cap0=False, cap1=False, smooth=False)
    for s in (-1, 1):
        for z in (-0.146, 0.146):                                      # corners: washer and bolt
            a.cyl(0.0135, 0.003, (0.0122, s * 0.212, z), "sign_steel", rot=(0, math.pi / 2, 0), segs=14)
            a.bolt((0.0135, s * 0.212, z), "sign_steel", normal=(1, 0, 0), r=0.0085)
        for z in (-0.085, 0.0, 0.085):
            rivet(a, (0.0100, s * 0.2565, z), (0.9, s * 0.43, 0), 0.006, "sign_steel", segs=8)
        for y in (0.06, 0.16):
            for zz in (-1, 1):
                rivet(a, (0.0075, s * y, zz * 0.1795), (0.9, 0, zz * 0.43), 0.006, "sign_steel", segs=8)
        for y, z in ((0.168, 0.114), (0.168, -0.114)):
            rivet(a, (0.0235, s * y, z), (1, 0, 0), 0.0065, "sign_steel", segs=8)
        a.density = 0.5                                               # brackets to the beam behind
        for z in (-0.075, 0.035):
            a.box((0.064, 0.042, 0.006), (-0.046, s * 0.175, z), "sign_iron", bevel=0.001)
            a.box((0.006, 0.042, 0.050), (-0.077, s * 0.175, z + 0.022), "sign_iron", bevel=0.001)
            a.bolt((-0.074, s * 0.175, z + 0.030), "sign_steel", normal=(1, 0, 0), r=0.008)
        a.density = 1.0


def number(a, n):
    r, Y = random.Random(620 + n), AT(n)
    ring = lambda hy, hz, q, x: yz(rrect(Y, 0, hy, hz, q, 0, 5), x)
    a.loft([ring(0.165, 0.1175, 0.022, 0.0), ring(0.165, 0.1175, 0.022, 0.0100), ring(0.1625, 0.1150, 0.020, 0.0130), ring(0.1525, 0.1050, 0.014, 0.0130), ring(0.1490, 0.1015, 0.011, 0.0085)], "sign_cast", cap0=False, smooth=False)
    loose = {5: (0, 0.07), 7: (1, -0.10)}.get(n)                       # two numbers have lost a screw
    for k, ch in enumerate("%02d" % n):
        t = r.uniform(-0.018, 0.018) + (loose[1] if loose and loose[0] == k else 0.0)
        y, w = Y + (k - 0.5) * 0.108 + r.uniform(-0.0015, 0.0015), {"1": 0.058}.get(ch, 0.093)
        digit(a, ch, y, r.uniform(-0.002, 0.002), 0.170, w, 0.0083, 0.0200, t)
        pins = {"0": ((0, 0.071), (0, -0.071)), "1": ((0.012, 0.050), (0.012, -0.055)), "4": ((0.014, 0.055), (0.014, -0.062)), "7": ((-0.018, 0.071), (-0.014, -0.058))}.get(ch, ((0, 0.071), (0, -0.071)))
        for j, (dy, dz) in enumerate(pins):
            if loose and loose[0] == k and j == 1:
                continue
            c, s = math.cos(t), math.sin(t)
            screw(a, (0.0200, y + dy * c - dz * s, dy * s + dz * c), (1, 0, 0), 0.0050, "sign_steel", turn=r.uniform(0, 3))
    for sy in (-1, 1):
        for z in (-0.088, 0.088):
            screw(a, (0.0085, Y + sy * 0.134, z), (1, 0, 0), 0.0085, "sign_steel", turn=r.uniform(0, 3))


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    a = Prop("SM_Dorm_CellSign", seed=62)
    sign(a)
    for n in range(1, 9):
        number(a, n)
    ob = a.finish(tex=2048)
    os.remove(os.path.join(OUT, "SM_Dorm_CellSign.fbx"))                # the nine together: only for the bake
    for n in range(9):
        name = "SM_CellNumber_%02d" % n if n else "SM_CellNumberPlaque"
        me = ob.data.copy()
        me.name = name
        b = bmesh.new()
        b.from_mesh(me)
        bmesh.ops.delete(b, geom=[v for v in b.verts if abs(v.co.y - AT(n)) > STEP / 2], context="VERTS")
        k = 1.0 if n else 1 / STRETCH
        for v in b.verts:
            v.co = Vector((v.co.x, (v.co.y - AT(n)) * k, v.co.z * k))
        b.to_mesh(me)
        b.free()
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        export(o, name, boxes=() if n else [((-0.0335, 0, 0), (0.093, 0.564 * k, 0.410 * k))])
        o.location = (0.028 if n else 0.0, 2.0 * (n if n else 0), 0.0)
        if n:                                                         # for the pictures: the number on its sign
            p = bpy.data.objects.new("p", bpy.data.meshes["SM_CellNumberPlaque"])
            p.location, p.scale = (0, 2.0 * n, 0), (1, STRETCH, STRETCH)
            bpy.context.scene.collection.objects.link(p)
        else:
            o.hide_render = True
    ob.hide_render = True
    for n in (1, 3, 5, 7):
        c = (0, 2.0 * n, 0)
        kit.shoot("cellsign_%d" % n, ((-0.08, c[1] - 0.36, -0.22), (0.03, c[1] + 0.36, 0.22)), (1.0, 0.45 if n in (3, 7) else -0.1, 0.1), target=c, lens=62)


if __name__ == "__main__":
    build()
