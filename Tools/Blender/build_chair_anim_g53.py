"""G-53: sitting on one of the rocket's chairs (Anim_Prisoner_V3_Sit_Rocket, 4 s loop, hands on the knees, breathing).

The clip was made for the old cabin's belted seat; the four scrap chairs are higher and have no belts. Its origin is the chair's
own origin on the floor, the body faces Blender -Y like the chair.

Run:     blender -b -P Tools/Blender/build_chair_anim_g53.py
Preview: blender -b -P Tools/Blender/build_chair_anim_g53.py -- --preview <folder>   (the body on the four chairs, how deep it goes in)
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_anims_g47 as dorm  # noqa: E402
from build_dorm_anims_g47 import CX, TAU, base, bone, lean, limb_arm, limb_leg, move_hips, reset, snapshot  # noqa: E402

NAME = "Anim_Prisoner_V3_Sit_Rocket"
CHAIRS = ("Wood", "Fold", "Plastic", "School")


def chair_pose(arm, t):
    b = math.sin(TAU * t)
    reset(arm)
    move_hips(arm, (-CX, -0.105, -0.062))
    lean(arm, "Hips", -3.0)
    lean(arm, "Spine", 4.0)
    lean(arm, "Spine2", 3.0 + 1.0 * b)
    lean(arm, "Head", -4.0 - 0.6 * b, 2.0 * math.sin(TAU * t))
    for side, k in (("Left", 1.0), ("Right", -1.0)):
        limb_leg(arm, side, (k * 0.150, -0.40, 0.094), (k * 0.10, -1.0, 0.6), (k * 0.12, -1.0, 0.0))
        knee = bone(arm, side + "Leg").head
        limb_arm(arm, side, Vector((k * 0.175, knee.y + 0.055, knee.z + 0.135 + 0.002 * b)), (k * 1.0, 0.45, -0.25),
                 (-k * 0.10, -0.85, -0.45), (-k * 0.10, 0.35, -0.95), 16.0)
    return snapshot(arm)


dorm.CLIPS["chair"] = (NAME, chair_pose, None)


def preview(folder):
    arm, _ = dorm.build("chair")
    scene = bpy.context.scene
    body = next(o for o in scene.objects if o.type == "MESH")
    dorm.textured(body, os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "Textures", "T_SK_Prisoner_V3_BaseColor.png"))
    names = {g.index: g.name[len(base.PRE):] for g in body.vertex_groups}
    owner = np.array([names[max(v.groups, key=lambda g: g.weight).group] for v in body.data.vertices])
    scene.frame_set(0)
    co = dorm.world_co(body)
    print("[SKIN] lowest %.1f, feet %.1f cm" % (co[:, 2].min() * 100, min(co[i, 2] for i in range(len(co)) if "Foot" in owner[i] or "Toe" in owner[i]) * 100))
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light, sh.color_type, sh.show_cavity = "STUDIO", "TEXTURE", True
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 520, 560
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type, cam.data.ortho_scale = "ORTHO", 1.75
    at, rows = Vector((0, -0.1, 0.72)), []
    for c in CHAIRS:
        before = set(scene.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(base.ROOT, "SourceArt", "Art", "Rocket", "Scrap", "SM_RocketChair_%s.fbx" % c))
        new = [o for o in scene.objects if o not in before]
        prop = next(o for o in new if o.type == "MESH" and not o.name.startswith("UCX"))
        for o in new:
            o.hide_render = o is not prop
        pc = dorm.world_co(prop)
        if pc[pc[:, 2] > pc[:, 2].max() - 0.05][:, 1].mean() < 0:  # its back belongs behind him
            prop.matrix_world = Matrix.Rotation(math.pi, 4, "Z") @ prop.matrix_world
            bpy.context.view_layer.update()
            pc = dorm.world_co(prop)
            print("[CHAIR] %s turned" % c)
        tree = BVHTree.FromPolygons([Vector(v) for v in pc], [tuple(p.vertices) for p in prop.data.polygons])
        tops = {y: tree.ray_cast(Vector((0.07, y, 0.75)), Vector((0, 0, -1)))[0] for y in (-0.22, -0.15, -0.05, 0.05, 0.15)}
        deep = {}
        for i, v in enumerate(co):  # the body under the seat's face, straight above the seat
            if owner[i] in ("Hips", "LeftUpLeg", "RightUpLeg") and abs(v[0]) < 0.19:
                hit = tree.ray_cast(Vector((v[0], v[1], 0.62)), Vector((0, 0, -1)))
                if hit[0] is not None and hit[0].z > 0.35 and v[2] < hit[0].z:
                    deep.setdefault(owner[i], []).append((hit[0].z - v[2]) * 100)
        print("[CHAIR] %s seat %s back y %.2f; under the face: %s" % (c, {y: round(h.z * 100, 1) if h else None for y, h in tops.items()},
              pc[pc[:, 2] > pc[:, 2].max() - 0.05][:, 1].mean(), {k: (len(v), round(float(np.median(v)), 1), round(float(max(v)), 1)) for k, v in deep.items()}))
        tiles = []
        for d in ((3, 0, 0.3), (0.5, -3, 0.6), (-2, -2.4, 1.4)):
            d = Vector(d)
            cam.location, cam.rotation_euler = at + d, (-d).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = os.path.join(folder, "_tile.png")
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(scene.render.filepath, check_existing=False)
            tiles.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4))
            bpy.data.images.remove(im)
        rows.append(np.concatenate(tiles, 1))
        for o in new:
            bpy.data.objects.remove(o)
    a = np.concatenate([np.concatenate(rows[:2], 1), np.concatenate(rows[2:], 1)][::-1], 0)
    a[..., 3] = 1.0
    out = bpy.data.images.new("o", a.shape[1], a.shape[0])
    out.pixels = a.ravel()
    out.filepath_raw, out.file_format = os.path.join(folder, "sit.png"), "PNG"
    out.save()


if __name__ == "__main__":
    if dorm.PREVIEW:
        preview(dorm.PREVIEW)
    else:
        arm, name = dorm.build("chair")
        base.export(arm, name, dorm.LAST)
