"""Convert Mixamo Walking (1) & Fast Run (1) to seamless In-Place UE5 loops on SK_Prisoner_V3_Clean
and generate matching Idle, Jump, Carry & Shove animations on the exact same 65-bone Mixamo skeleton.

Run: blender -b -P prep_prisoner_v3_mixamo_anims.py
"""

import math
import os
import bpy
from mathutils import Euler, Vector

CLEAN_SK_FBX = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Characters\Rigged\SK_Prisoner_V3_Clean.fbx"
MIXAMO_WALK = r"C:\Users\Taha\Downloads\Walking (1).fbx"
MIXAMO_RUN = r"C:\Users\Taha\Downloads\Fast Run (1).fbx"
OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Characters\Rigged"
PREVIEW_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\prisoner_v3_mixamo"


def export_armature_anim(arm, out_path, f_start, f_end):
    scene = bpy.context.scene
    scene.frame_start = int(f_start)
    scene.frame_end = int(f_end)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        object_types={"ARMATURE"},
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
    )


def convert_mixamo_inplace(src_fbx, out_fbx):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 30

    bpy.ops.import_scene.fbx(filepath=src_fbx)
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    act = arm.animation_data.action
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])

    hips = arm.pose.bones.get("mixamorig:Hips")
    if hips:
        scene.frame_set(f0)
        bpy.context.view_layer.update()
        base_world_xy = (arm.matrix_world @ hips.head).copy()
        hips_rest_mat = (arm.matrix_world @ hips.bone.matrix_local).to_3x3().normalized()

        for f in range(f0, f1 + 1):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            cur_world = arm.matrix_world @ hips.head
            drift_world = Vector((cur_world.x - base_world_xy.x, cur_world.y - base_world_xy.y, 0.0))
            drift_local = hips_rest_mat.inverted() @ (drift_world / max(arm.scale.x, 1e-4))
            hips.location = hips.location - drift_local
            hips.keyframe_insert(data_path="location", frame=f)

        scene.frame_set(f0); bpy.context.view_layer.update()
        p0 = (arm.matrix_world @ hips.head).copy()
        scene.frame_set(f1); bpy.context.view_layer.update()
        p1 = (arm.matrix_world @ hips.head).copy()
        print(f"[INPLACE_OK] {os.path.basename(out_fbx)} ({f0}..{f1}) hips0={tuple(round(x,3) for x in p0)} hips1={tuple(round(x,3) for x in p1)}")

    export_armature_anim(arm, out_fbx, f0, f1)


def load_clean_armature():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 30
    bpy.ops.import_scene.fbx(filepath=CLEAN_SK_FBX)
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    arm.animation_data_clear()
    return arm


def set_rot(arm, bname, rx, ry, rz):
    pb = arm.pose.bones.get(bname)
    if pb:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")


def build_idle(out_fbx):
    arm = load_clean_armature()
    N = 90
    for f in range(0, N + 1, 6):
        t = (f / float(N)) * 2.0 * math.pi
        breath = math.sin(t * 2.0)
        glance = math.sin(t) * 14.0
        set_rot(arm, "mixamorig:Spine", -1.5 - breath * 1.2, 0.0, 0.0)
        set_rot(arm, "mixamorig:Spine1", -1.0 - breath * 1.0, glance * 0.2, 0.0)
        set_rot(arm, "mixamorig:Head", 1.0 + breath * 0.8, glance * 0.8, 0.0)
        # Relax arms down from T-pose toward sides
        set_rot(arm, "mixamorig:LeftArm", 6.0, 0.0, 62.0 - breath * 1.2)
        set_rot(arm, "mixamorig:LeftForeArm", 0.0, 14.0, 0.0)
        set_rot(arm, "mixamorig:RightArm", 6.0, 0.0, -62.0 + breath * 1.2)
        set_rot(arm, "mixamorig:RightForeArm", 0.0, -14.0, 0.0)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_euler", frame=f)
    export_armature_anim(arm, out_fbx, 0, N)
    print(f"[IDLE_OK] {out_fbx}")


def build_jump(out_fbx):
    arm = load_clean_armature()
    N = 24
    for f in range(0, N + 1, 4):
        a = math.sin((f / float(N)) * math.pi)
        set_rot(arm, "mixamorig:Spine", 8.0 * a, 0.0, 0.0)
        set_rot(arm, "mixamorig:LeftUpLeg", -32.0 * a, 0.0, 0.0)
        set_rot(arm, "mixamorig:LeftLeg", 52.0 * a, 0.0, 0.0)
        set_rot(arm, "mixamorig:RightUpLeg", -20.0 * a, 0.0, 0.0)
        set_rot(arm, "mixamorig:RightLeg", 38.0 * a, 0.0, 0.0)
        set_rot(arm, "mixamorig:LeftArm", -25.0 * a, 0.0, 35.0 - 45.0 * a)
        set_rot(arm, "mixamorig:RightArm", -25.0 * a, 0.0, -35.0 + 45.0 * a)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_euler", frame=f)
    export_armature_anim(arm, out_fbx, 0, N)
    print(f"[JUMP_OK] {out_fbx}")


def build_carry(out_fbx):
    arm = load_clean_armature()
    N = 40
    for f in range(0, N + 1, 5):
        t = (f / float(N)) * 2.0 * math.pi
        bob = math.sin(t) * 2.0
        set_rot(arm, "mixamorig:Spine", -5.0 + bob, 0.0, 0.0)
        set_rot(arm, "mixamorig:LeftArm", -52.0, 0.0, 48.0)
        set_rot(arm, "mixamorig:LeftForeArm", 0.0, 58.0, 0.0)
        set_rot(arm, "mixamorig:RightArm", -52.0, 0.0, -48.0)
        set_rot(arm, "mixamorig:RightForeArm", 0.0, -58.0, 0.0)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_euler", frame=f)
    export_armature_anim(arm, out_fbx, 0, N)
    print(f"[CARRY_OK] {out_fbx}")


def build_shove(out_fbx):
    arm = load_clean_armature()
    N = 18
    for f in range(0, N + 1, 3):
        a = math.sin((f / float(N)) * math.pi)
        set_rot(arm, "mixamorig:Spine", 18.0 * a, 0.0, 0.0)
        set_rot(arm, "mixamorig:LeftArm", -68.0 * a, 0.0, 58.0 - 40.0 * a)
        set_rot(arm, "mixamorig:LeftForeArm", 0.0, 30.0 * (1.0 - a), 0.0)
        set_rot(arm, "mixamorig:RightArm", -68.0 * a, 0.0, -58.0 + 40.0 * a)
        set_rot(arm, "mixamorig:RightForeArm", 0.0, -30.0 * (1.0 - a), 0.0)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_euler", frame=f)
    export_armature_anim(arm, out_fbx, 0, N)
    print(f"[SHOVE_OK] {out_fbx}")


def run():
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    convert_mixamo_inplace(MIXAMO_WALK, os.path.join(OUT_DIR, "Anim_Prisoner_V3_Walk.fbx"))
    convert_mixamo_inplace(MIXAMO_RUN, os.path.join(OUT_DIR, "Anim_Prisoner_V3_Run.fbx"))
    build_idle(os.path.join(OUT_DIR, "Anim_Prisoner_V3_Idle.fbx"))
    build_jump(os.path.join(OUT_DIR, "Anim_Prisoner_V3_Jump.fbx"))
    build_carry(os.path.join(OUT_DIR, "Anim_Prisoner_V3_Carry.fbx"))
    build_shove(os.path.join(OUT_DIR, "Anim_Prisoner_V3_Shove.fbx"))
    print("[PRISONER_V3_ANIMS_READY]")


if __name__ == "__main__":
    run()
