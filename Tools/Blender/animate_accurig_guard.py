"""Chubby Guard on AccuRIG UE5 skeleton: bind-pose SK export + custom Idle / Patrol-Walk / Chase-Run.

Reuses the world-space delta pose helpers from animate_accurig_prisoner.py.
Run: blender -b -P animate_accurig_guard.py
"""

import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import animate_accurig_prisoner as P  # noqa: E402

ACCURIG_FBX = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\accurig_guard\Actor\SK_Guard_V2\autorig_actor.fbx"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\AccuRIG")
PREVIEW_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\guard_preview"
FPS = 30

# Arm roll that brings arms down beside the belly (guard is wider than prisoner).
ARM_OUT = float(os.environ.get("GUARD_ARM_OUT", "40"))


def arms(l_pitch, r_pitch, l_elb, r_elb, out=ARM_OUT):
    return {
        "upperarm_l": (l_pitch, out, 0.0),
        "lowerarm_l": (l_pitch - l_elb, out - 2.0, 0.0),
        "hand_l": (l_pitch - l_elb, out - 4.0, 0.0),
        "upperarm_r": (r_pitch, -out, 0.0),
        "lowerarm_r": (r_pitch - r_elb, -(out - 2.0), 0.0),
        "hand_r": (r_pitch - r_elb, -(out - 4.0), 0.0),
    }


def build_idle(arm_obj, rc):
    """Slow belly breathing, leaning back slightly, looking around (0..90 = 3s)."""
    arm_obj.animation_data_clear()
    N = 90
    for f in range(0, N + 1, 6):
        t = (f / float(N)) * 2.0 * math.pi
        breath = math.sin(t * 2.0)
        glance = math.sin(t) * 18.0
        pose = {
            "pelvis": (0.0, 0.0, math.sin(t) * 2.0),
            "spine_01": (-2.0 - breath * 1.2, 0.0, 0.0),
            "spine_03": (-1.5 - breath * 1.2, 0.0, glance * 0.25),
            "head": (1.0 + breath * 0.8, 0.0, glance * 0.75),
        }
        pose.update(arms(4.0, 4.0, 10.0, 10.0, ARM_OUT - breath * 1.0))
        P.apply_pose(arm_obj, rc, breath * 0.005, pose)
        P.key_used_bones(arm_obj, f)
    return 0, N


def build_walk(arm_obj, rc):
    """Heavy, self-important patrol waddle (0..36 = 1.2s loop): wide hip sway, small steps."""
    arm_obj.animation_data_clear()
    N = 36
    for f in range(0, N + 1, 2):
        phase = (f / float(N)) * 2.0 * math.pi
        s = math.sin(phase)
        c = math.cos(phase)
        bounce = abs(c) * 0.016 - 0.006
        l_thigh = -s * 20.0
        r_thigh = s * 20.0
        l_knee = max(0.0, -c) * 26.0 + 6.0
        r_knee = max(0.0, c) * 26.0 + 6.0
        pose = {
            # Waddle: strong side roll (Y) of the pelvis, torso counter-rolls
            "pelvis": (-1.0, s * 6.0, -s * 4.0),
            "spine_01": (-2.5, -s * 4.0, s * 3.0),
            "spine_03": (-2.0, -s * 2.0, s * 3.0),
            "head": (1.5, s * 1.5, -s * 2.0),
            "thigh_l": (l_thigh, -3.0, 0.0),
            "calf_l": (l_thigh + l_knee, -3.0, 0.0),
            "foot_l": (s * 8.0, 0.0, 0.0),
            "thigh_r": (r_thigh, 3.0, 0.0),
            "calf_r": (r_thigh + r_knee, 3.0, 0.0),
            "foot_r": (-s * 8.0, 0.0, 0.0),
        }
        l_arm = s * 16.0
        r_arm = -s * 16.0
        pose.update(arms(l_arm, r_arm, 12.0 + max(0.0, -s) * 10.0, 12.0 + max(0.0, s) * 10.0))
        P.apply_pose(arm_obj, rc, bounce, pose)
        P.key_used_bones(arm_obj, f)
    return 0, N


def build_run(arm_obj, rc):
    """Clumsy chase jog (0..22 = 0.73s loop): leaning forward, bent pumping arms, belly bounce."""
    arm_obj.animation_data_clear()
    N = 22
    for f in range(0, N + 1, 2):
        phase = (f / float(N)) * 2.0 * math.pi
        s = math.sin(phase)
        c = math.cos(phase)
        bounce = abs(c) * 0.036 - 0.012
        l_thigh = -s * 32.0
        r_thigh = s * 32.0
        l_knee = max(0.0, -c) * 48.0 + 10.0
        r_knee = max(0.0, c) * 48.0 + 10.0
        pose = {
            "pelvis": (6.0, s * 5.0, -s * 6.0),
            "spine_01": (6.0, -s * 3.0, s * 4.5),
            "spine_03": (5.0, -s * 2.0, s * 4.5),
            "head": (-6.0, s * 1.5, -s * 3.0),
            "thigh_l": (l_thigh, -3.0, 0.0),
            "calf_l": (l_thigh + l_knee, -3.0, 0.0),
            "foot_l": (s * 14.0, 0.0, 0.0),
            "thigh_r": (r_thigh, 3.0, 0.0),
            "calf_r": (r_thigh + r_knee, 3.0, 0.0),
            "foot_r": (-s * 14.0, 0.0, 0.0),
        }
        l_arm = s * 30.0
        r_arm = -s * 30.0
        pose.update(arms(l_arm, r_arm, 55.0, 55.0, ARM_OUT - 4.0))
        P.apply_pose(arm_obj, rc, bounce, pose)
        P.key_used_bones(arm_obj, f)
    return 0, N


def render(scene, path, loc, rot_z):
    cam = scene.camera
    cam.location = loc
    cam.rotation_euler = (math.radians(90.0), 0.0, math.radians(rot_z))
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = FPS

    bpy.ops.import_scene.fbx(filepath=ACCURIG_FBX)
    objs = list(bpy.context.selected_objects)
    arm = next(o for o in objs if o.type == "ARMATURE")
    mesh = next(o for o in objs if o.type == "MESH")
    arm.name = "SK_Guard_AccuRIG_Armature"
    mesh.name = "SK_Guard_AccuRIG"
    arm.animation_data_clear()

    # Height diagnostics
    zs = [(mesh.matrix_world @ v.co).z for v in mesh.data.vertices]
    print(f"[GUARD_DIM] height={max(zs) - min(zs):.3f} minz={min(zs):.3f} bones={len(arm.data.bones)}")

    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    only_preview = os.environ.get("GUARD_PREVIEW_ONLY") == "1"

    if not only_preview:
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        mesh.select_set(True)
        bpy.ops.export_scene.fbx(
            filepath=os.path.join(OUT_DIR, "SK_Guard_AccuRIG.fbx"),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            use_mesh_modifiers=True,
            add_leaf_bones=False,
            bake_anim=False,
            axis_forward="-Y",
            axis_up="Z",
            apply_scale_options="FBX_SCALE_ALL",
            mesh_smooth_type="FACE",
        )

    rc = P.build_rest_cache(arm)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.2
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640

    for suffix, fn, frames in (
        ("Idle", build_idle, (0, 45)),
        ("Walk", build_walk, (0, 9, 18)),
        ("Run", build_run, (0, 6)),
    ):
        f0, f1 = fn(arm, rc)
        if not only_preview:
            P.export_anim_fbx(arm, os.path.join(OUT_DIR, f"Anim_Guard_AccuRIG_{suffix}.fbx"), f0, f1)
            print(f"[GUARD_ANIM_OK] {suffix} ({f0}..{f1})")
        for fr in frames:
            scene.frame_set(fr)
            bpy.context.view_layer.update()
            # Front view (character faces -Y) and side view
            render(scene, os.path.join(PREVIEW_DIR, f"{suffix}_f{fr:02d}_front.png"), (0.0, -4.0, 0.9), 0.0)
            render(scene, os.path.join(PREVIEW_DIR, f"{suffix}_f{fr:02d}_side.png"), (4.0, 0.0, 0.9), 90.0)
    print("[GUARD_PREVIEW_OK]", PREVIEW_DIR)


if __name__ == "__main__":
    run()
