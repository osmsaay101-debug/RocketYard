"""Convert Mixamo Strut Walking & Fast Run to seamless In-Place UE5 loops on SK_Guard_V3_Clean
and generate a matching subtle Idle breathing animation on the exact same 65-bone Mixamo skeleton.

Run: blender -b -P prep_guard_v3_mixamo_anims.py
"""

import math
import os
import bpy
from mathutils import Euler, Vector

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
CLEAN_SK_FBX = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\Rigged\SK_Guard_V3_Clean.fbx")
MIXAMO_WALK = r"C:\Users\Taha\Downloads\Strut Walking.fbx"
MIXAMO_RUN = r"C:\Users\Taha\Downloads\Fast Run.fbx"
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\Rigged")
PREVIEW_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\guard_v3_mixamo"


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


def convert_mixamo_inplace(src_fbx, out_fbx, preview_png, preview_frame_ratio=0.35):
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
        # Record world-space Hips XY at frame f0, and neutralize forward/lateral drift on every frame while keeping Z bounce!
        scene.frame_set(f0)
        bpy.context.view_layer.update()
        base_world_xy = (arm.matrix_world @ hips.head).copy()
        hips_rest_mat = (arm.matrix_world @ hips.bone.matrix_local).to_3x3().normalized()

        for f in range(f0, f1 + 1):
            scene.frame_set(f)
            bpy.context.view_layer.update()
            cur_world = arm.matrix_world @ hips.head
            drift_world = Vector((cur_world.x - base_world_xy.x, cur_world.y - base_world_xy.y, 0.0))
            # Convert world drift into Hips local bone space and subtract it
            drift_local = hips_rest_mat.inverted() @ (drift_world / max(arm.scale.x, 1e-4))
            hips.location = hips.location - drift_local
            hips.keyframe_insert(data_path="location", frame=f)

        # Verify in-place start vs end
        scene.frame_set(f0); bpy.context.view_layer.update()
        p0 = (arm.matrix_world @ hips.head).copy()
        scene.frame_set(f1); bpy.context.view_layer.update()
        p1 = (arm.matrix_world @ hips.head).copy()
        print(f"[INPLACE_OK] {os.path.basename(out_fbx)} ({f0}..{f1}) hips0={tuple(round(x,3) for x in p0)} hips1={tuple(round(x,3) for x in p1)}")

    export_armature_anim(arm, out_fbx, f0, f1)

    # Render mid-cycle preview
    pf = int(f0 + (f1 - f0) * preview_frame_ratio)
    scene.frame_set(pf)
    bpy.context.view_layer.update()
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.3
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    cam.location = (3.0, -2.5, 0.92)
    cam.rotation_euler = (math.radians(90.0), 0.0, math.radians(50.0))
    scene.render.filepath = preview_png
    bpy.ops.render.render(write_still=True)


def build_idle(out_fbx):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 30

    bpy.ops.import_scene.fbx(filepath=CLEAN_SK_FBX)
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    arm.animation_data_clear()

    def set_rot(bname, rx, ry, rz):
        pb = arm.pose.bones.get(bname)
        if pb:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")

    N = 90
    for f in range(0, N + 1, 6):
        t = (f / float(N)) * 2.0 * math.pi
        breath = math.sin(t * 2.0)
        glance = math.sin(t) * 16.0
        set_rot("mixamorig:Spine", -1.5 - breath * 1.2, 0.0, 0.0)
        set_rot("mixamorig:Spine1", -1.0 - breath * 1.0, glance * 0.2, 0.0)
        set_rot("mixamorig:Head", 1.0 + breath * 0.8, glance * 0.8, 0.0)
        # Relax arms slightly down from A-pose toward sides
        set_rot("mixamorig:LeftArm", 4.0, 0.0, 22.0 - breath * 1.0)
        set_rot("mixamorig:LeftForeArm", 0.0, 14.0, 0.0)
        set_rot("mixamorig:RightArm", 4.0, 0.0, -22.0 + breath * 1.0)
        set_rot("mixamorig:RightForeArm", 0.0, -14.0, 0.0)
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_euler", frame=f)

    export_armature_anim(arm, out_fbx, 0, N)
    print(f"[IDLE_OK] {out_fbx} (0..{N})")


def run():
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    convert_mixamo_inplace(MIXAMO_WALK, os.path.join(OUT_DIR, "Anim_Guard_V3_Walk.fbx"), os.path.join(PREVIEW_DIR, "walk_preview.png"), 0.35)
    convert_mixamo_inplace(MIXAMO_RUN, os.path.join(OUT_DIR, "Anim_Guard_V3_Run.fbx"), os.path.join(PREVIEW_DIR, "run_preview.png"), 0.40)
    build_idle(os.path.join(OUT_DIR, "Anim_Guard_V3_Idle.fbx"))


if __name__ == "__main__":
    run()
