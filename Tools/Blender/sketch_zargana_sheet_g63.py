"""G-63: pictures of the concept built by sketch_zargana_g63.py -> Saved/G63/<name>.png
  blender -b --factory-startup -P Tools/Blender/sketch_zargana_sheet_g63.py -- <picture> ... [clay] [px=700] [samples=24]
Pictures: on, yan, arka, tpoz (whole body), yuz, profil, detay_ust, detay_el, detay_kemer, detay_bot (close), grup (old model, Zargana and Koca side by side)
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from character_kit_g50 import *  # noqa
AR = sys.argv[sys.argv.index("--") + 1:]
OP = {a.split("=")[0]: a.split("=")[1] for a in AR if "=" in a}
S = os.path.join(ROOT, "Saved", "G63")
TV = os.path.join(ROOT, "SourceArt", "Art", "Characters", "Textures", "T_SK_Prisoner_V3_%s.png")
IDLE = os.path.join(RIGGED, "Anim_Prisoner_V3_Idle.fbx")
W = {"zargana": (os.path.join(S, "SK_Zargana.fbx"), {k: os.path.join(S, "T_Zargana_%s.png" % k) for k in ("BC", "N", "ORM")}),
     "koca": (os.path.join(OUT, "SK_Prisoner_G50_1.fbx"), {k: os.path.join(TEX, "T_Prisoner_G50_1_%s.png" % k) for k in ("BC", "N", "ORM")}),
     "eski": (os.path.join(RIGGED, "SK_Prisoner_V3_Clean.fbx"), dict(BC=TV % "BaseColor", N=TV % "Normal", ORM=TV % "ORM"))}
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def put(who, x=0., idle=True):
    """One character, frozen in the pose."""
    old = set(sc.objects)
    bpy.ops.import_scene.fbx(filepath=W[who][0])
    new = [o for o in sc.objects if o not in old]
    arm = next(o for o in new if o.type == "ARMATURE")
    obs = [o for o in new if o.type == "MESH"]
    for o in obs:
        m = bpy.data.materials.new(who)
        textured(m, None if "clay" in AR else W[who][1])
        o.data.materials.clear()
        o.data.materials.append(m)
    if idle:
        use_clip(arm, IDLE, .3)
    out = []
    for o in obs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        me.transform(o.matrix_world)
        n = bpy.data.objects.new(who, me)
        n.location.x = x
        sc.collection.objects.link(n)
        out.append(n)
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    return out


studio(sc)
sc.cycles.samples = int(OP.get("samples", 24))
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(cam)
sc.camera, cam.data.lens = cam, 70
PX = int(OP.get("px", 700))
# picture: (pose idle?, direction, target, height of the frame in m, width / height)
V = dict(on=(1, (.42, -1, .10), (0, 0, .90), 1.98, .62), yan=(1, (1, -.06, .05), (0, 0, .90), 1.98, .62), arka=(1, (-.5, 1, .16), (0, 0, .90), 1.98, .62), tpoz=(0, (0, -1, .03), (0, 0, .90), 1.98, 1.12),
         yuz=(0, (.42, -1, .02), (0, -.06, 1.51), .66, 1), profil=(0, (1, -.10, .03), (0, -.06, 1.51), .66, 1), ense=(0, (-.6, 1, .25), (0, .0, 1.52), .66, 1), duz=(0, (0, -1, .0), (0, -.06, 1.51), .66, 1),
         detay_ust=(0, (.10, -1, .10), (0, -.10, 1.0), .56, 1), detay_el=(0, (.25, -.75, .8), (.68, .05, 1.05), .56, 1), detay_kemer=(0, (.15, -1, .08), (0, -.10, .62), .56, 1), detay_bot=(0, (.35, -1, .30), (0, -.02, .20), .56, 1),
         grup=(1, (.25, -1, .07), (0, 0, .90), 2.02, 1.75))
WHO = OP.get("kim", "zargana")
have = None
for n in [a for a in AR if a in V]:
    idle, d, tg, h, wh = V[n]
    want = "grup" if n == "grup" else (WHO, idle)
    if want != have:
        for o in [o for o in sc.objects if o.type == "MESH"]:
            bpy.data.objects.remove(o, do_unlink=True)
        if n == "grup":
            put("eski", -1.05), put("zargana", 0), put("koca", 1.08)
        else:
            put(WHO, 0, idle)
        have = want
    d = Vector(d).normalized()
    big = max(h, h * wh)
    cam.location = Vector(tg) + Vector((.0325, 0, 0)) + d * big * 70 / 36
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = int(PX * wh), PX
    sc.render.filepath = os.path.join(S, ("" if WHO == "zargana" else WHO + "_") + n + ".png")
    bpy.ops.render.render(write_still=True)
