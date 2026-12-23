"""G-08: the two body clips of the card table, on the 65-bone Mixamo prisoner V3 skeleton.

Anim_Prisoner_V3_Sit_Cards       4 s loop: on the low stool, the fan of cards in the left hand before the chest, the right hand
                                 on the thigh, breathing, a look at the cards and one at the table.
Anim_Prisoner_V3_Sit_Cards_Play  0.8 s: the same seat, the right hand puts a card on the middle of the table and comes back
                                 (played over the loop on the upper body only).

Origin: the stool's middle on the floor (seat 32 cm high), the body faces Blender -Y (Unreal +X of the seat point), his left is +X.
The table's edge is 23 cm in front of the origin, its top 58 cm high (APistiTable: StoolOut 60, TableTop 58).

Run:     blender -b -P Tools/Blender/build_card_anims_g08.py
Preview: blender -b -P Tools/Blender/build_card_anims_g08.py -- --preview <folder>   (pictures with stool, table edge and fan)
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_anims_g47 as dorm  # noqa: E402
from build_dorm_anims_g47 import CX, TAU, base, bone, bump, lean, limb_arm, limb_leg, move_hips, reset, rx, snapshot  # noqa: E402

SEAT, TOP, EDGE = 0.32, 0.58, 0.23
FAN = Vector((0.050, -0.250, 0.835))     # middle of the cards (APistiTable: BodyFanCentre 23.5, -5, 84.5: between thumb and fingers)
FAN_PITCH = math.radians(-40.0)          # BodyFanPitch: which way he looks at them
PLAY_LAST = 24                           # frames at 30 fps


def seat_pose(arm, t, play=0.0, late=0.0):
    b = math.sin(TAU * 2.0 * t)
    cards = bump(t, 0.10, 0.62, 0.10)     # looks at his cards, then at the table
    reset(arm)
    move_hips(arm, (-CX, 0.045, SEAT + 0.098 - bone(arm, "Hips").head.z))
    lean(arm, "Hips", 0.0)
    lean(arm, "Spine", 4.0 + 6.0 * play)
    lean(arm, "Spine2", 4.0 + 1.1 * b + 4.0 * play)
    lean(arm, "Head", 1.0 + 7.0 * cards - 0.5 * b - 6.0 * play, 4.0 * cards - 2.0)
    # low stool: the knees are higher than the seat and go round the table's corner legs
    for side, k in (("Left", 1.0), ("Right", -1.0)):
        limb_leg(arm, side, (k * 0.165, -0.235, 0.094), (k * 0.55, -1.0, 0.9), (k * 0.22, -1.0, 0.0))
    # the left hand holds the fan from below: fingers behind the cards, thumb on their faces
    up = Vector((0.0, math.sin(FAN_PITCH), math.cos(FAN_PITCH)))
    face = Vector((0.0, math.cos(FAN_PITCH), -math.sin(FAN_PITCH)))
    grip = FAN - up * 0.092 + Vector((0, 0, 0.002 * b))
    fingers = (up * 0.30 + Vector((-0.95, 0, 0))).normalized()
    wrist = grip - fingers * 0.100 - face * 0.046
    limb_arm(arm, "Left", wrist, (0.9, 0.25, -0.75), fingers, (face - up * 0.60).normalized(), 34.0)
    # the right one: on the thigh; playing: up, out to the middle of the table and back
    knee, hip = bone(arm, "RightLeg").head, bone(arm, "RightUpLeg").head
    rest = hip.lerp(knee, 0.72) + Vector((0.01, 0.045, 0.125 + 0.003 * b))
    if play > 0.0:
        table = Vector((-0.045, -0.50, TOP + 0.075))
        w = rest.lerp(table, play) + Vector((0, 0, 0.13 * math.sin(math.pi * play) * (1.0 - 0.45 * late)))
        limb_arm(arm, "Right", w, (-1.0, 0.45, -0.35), Vector((-0.10, -0.85, -0.45)).lerp(Vector((0.10, -0.98, -0.18)), play), Vector((0.10, 0.35, -0.95)), 16.0 + 14.0 * math.sin(math.pi * play))
    else:
        limb_arm(arm, "Right", rest, (-1.0, 0.45, -0.25), (0.10, -0.85, -0.45), (0.10, 0.35, -0.95), 16.0)
    return snapshot(arm)


def play_pose(arm, f):
    x = f / PLAY_LAST
    out = rx.smooth(min(x / 0.42, 1.0))
    back = rx.smooth(max(0.0, (x - 0.55) / 0.45))
    return seat_pose(arm, 0.0, max(0.0, out - back), 1.0 if back > 0 else 0.0)


dorm.CLIPS["cards"] = ("Anim_Prisoner_V3_Sit_Cards", lambda arm, t: seat_pose(arm, t), None)


def build_play():
    arm = base.load_armature()
    poses = [play_pose(arm, f) for f in range(0, PLAY_LAST + 1, 2)]
    reset(arm)
    for i, p in enumerate(poses):
        base.key_pose(arm, p, i * 2)
    return arm, "Anim_Prisoner_V3_Sit_Cards_Play"


def preview(folder):
    tiles = []
    for which, frames in (("cards", (95,)), ("play", (6, 11))):
        arm, _ = dorm.build("cards") if which == "cards" else build_play()
        scene = bpy.context.scene
        body = next(o for o in scene.objects if o.type == "MESH")
        dorm.textured(body, os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "Textures", "T_SK_Prisoner_V3_BaseColor.png"))

        def box(size, at, turn=None):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=at)
            o = bpy.context.object
            o.scale = size
            if turn:
                o.rotation_euler = turn
            return o
        box((0.34, 0.34, 0.03), (0, 0, SEAT - 0.015))
        for x in (-0.14, 0.14):
            for y in (-0.14, 0.14):
                box((0.035, 0.035, 0.30), (x, y, 0.15))
        box((0.74, 0.74, 0.11), (0, -EDGE - 0.37, TOP - 0.055))
        for x in (-0.32, 0.32):
            box((0.05, 0.05, 0.47), (x, -EDGE - 0.05, 0.235))
        up = Vector((0.0, math.sin(FAN_PITCH), math.cos(FAN_PITCH)))
        face = Vector((0.0, math.cos(FAN_PITCH), -math.sin(FAN_PITCH)))
        right = up.cross(face)
        for i in range(4):
            q = math.radians((i - 1.5) * 14.0)
            u = up * math.cos(q) + right * math.sin(q)
            r = u.cross(face)
            c = FAN - up * 0.11 + u * 0.11 + face * 0.0009 * i
            o = box((0.075, 0.107, 0.0006), c)
            o.matrix_world = Matrix.Translation(c) @ Matrix((r, u, face)).transposed().to_4x4() @ Matrix.Diagonal((0.075, 0.107, 0.0006, 1.0))
        co = dorm.world_co(body)
        print("[REACH] shoulder", [round(v * 100, 1) for v in bone(arm, "LeftArm").head], "arm", round((bone(arm, "LeftForeArm").head - bone(arm, "LeftArm").head).length * 100 + (bone(arm, "LeftHand").head - bone(arm, "LeftForeArm").head).length * 100, 1))
        print("[SKIN] %s lowest %.1f cm" % (which, co[:, 2].min() * 100))
        for n in ("Hips", "LeftLeg", "RightLeg", "LeftHand", "RightHand", "Head"):
            print("[JOINT]", n, [round(v * 100, 1) for v in bone(arm, n).head])
        scene.render.engine = "BLENDER_WORKBENCH"
        sh = scene.display.shading
        sh.light, sh.color_type, sh.show_cavity = "STUDIO", "TEXTURE", True
        scene.view_settings.view_transform = "Standard"
        scene.render.resolution_x, scene.render.resolution_y = 560, 520
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        cam.data.type, cam.data.ortho_scale = "ORTHO", 1.55
        whole = Vector((0, -0.28, 0.66))
        for f in frames:
            scene.frame_set(f)
            row = []
            for d, at, size in (((3, -0.2, 0.4), whole, 1.55), ((0.6, -3, 0.7), whole, 1.55), ((3.0, 0.5, 0.6), FAN, 0.42), ((0.8, -2.8, 0.6), FAN, 0.42)):
                d, cam.data.ortho_scale = Vector(d), size
                cam.location, cam.rotation_euler = at + d, (-d).to_track_quat("-Z", "Y").to_euler()
                scene.render.filepath = os.path.join(folder, "_tile.png")
                bpy.ops.render.render(write_still=True)
                im = bpy.data.images.load(scene.render.filepath, check_existing=False)
                row.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4))
                bpy.data.images.remove(im)
            tiles.append(np.concatenate(row, 1))
    a = np.concatenate(tiles[::-1], 0)
    a[..., 3] = 1.0
    out = bpy.data.images.new("o", a.shape[1], a.shape[0])
    out.pixels = a.ravel()
    out.filepath_raw, out.file_format = os.path.join(folder, "sit_cards.png"), "PNG"
    out.save()


if __name__ == "__main__":
    if dorm.PREVIEW:
        preview(dorm.PREVIEW)
    else:
        arm, name = dorm.build("cards")
        base.export(arm, name, dorm.LAST)
        arm, name = build_play()
        base.export(arm, name, PLAY_LAST)
