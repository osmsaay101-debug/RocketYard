"""Build the Prisoner V3 tool-holding clips and the first-person right arm.

Hold_* clips: Idle/Walk/Run/Jump with the right arm gripping an upright shaft (pickaxe, hoe, rod).
Flash_* clips: the same four with the right hand pointing a flashlight forward.
SM_Prisoner_V3_FPArm(_Flash): static right arm already closed into a fist, authored in the tool's frame
(origin at the grip, +Z up the shaft, +X along the knuckles), for the owner's first-person view.

Run: blender -b -P Tools/Blender/build_prisoner_v3_tool_hold.py
"""

import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_prisoner_v3_carry_shove import (  # noqa: E402
    PRE, RIG_DIR, UP, bone, export, key_pose, load_armature, pose_hand, reset, set_world_rot, snapshot, solve_limb,
)

# Grip centre under the right palm in the mesh's rest pose. The shaft runs toward the thumb (-Y).
GRIP_REST = Vector((-0.722, 0.070, 0.955))
TOOL_AXES_REST = Matrix(((-1, 0, 0), (0, 0, -1), (0, -1, 0)))  # columns: tool X, Y, Z

FINGER_BEND = (34.0, 40.0, 44.0)
THUMB_DIRS = ((0.15, -0.35, -0.92), (-0.30, -0.30, -0.90), (-0.93, -0.10, -0.34))


def rest_delta(arm, name):
    pb = bone(arm, name)
    return pb.matrix.to_3x3().normalized() @ pb.bone.matrix_local.to_3x3().normalized().transposed()


def make_fist(arm, bend=FINGER_BEND):
    palm = rest_delta(arm, "RightHand") @ -UP
    for finger in ("Index", "Middle", "Ring", "Pinky"):
        for i, angle in enumerate(bend, 1):
            pb = bone(arm, f"RightHand{finger}{i}")
            mid = rest_delta(arm, "RightHand") @ Vector((-1, 0, 0))
            rot = Quaternion(mid.cross(palm).normalized(), math.radians(angle)).to_matrix()
            set_world_rot(arm, pb, rot @ pb.matrix.to_3x3().normalized())
    hand = rest_delta(arm, "RightHand")
    for i, direction in enumerate(THUMB_DIRS, 1):
        pb = bone(arm, f"RightHandThumb{i}")
        cur = pb.matrix.to_3x3().normalized()
        want = (hand @ Vector(direction)).normalized()
        set_world_rot(arm, pb, cur.col[1].rotation_difference(want).to_matrix() @ cur)


def tool_matrix(arm):
    """World transform of the held tool for the current pose."""
    pb = bone(arm, "RightHand")
    rest = Matrix.Translation(GRIP_REST) @ TOOL_AXES_REST.to_4x4()
    return pb.matrix @ pb.bone.matrix_local.inverted() @ rest


# wrist target, elbow hint, shaft direction and knuckle direction, all in the rest-pose body frame
HOLDS = {
    "Hold": dict(wrist=(-0.335, -0.115, 0.835), elbow=(-0.7, 0.8, -0.6), shaft=(-0.10, -0.34, 1.0), knuckles=(0.10, -1.0, -0.2)),
    # G-01/G-02: the flashlight was held at the hip with the beam leaving the head; now the fist is in front of the chest
    # and the flashlight points ahead, thumb on top
    "Flash": dict(wrist=(-0.215, -0.215, 0.975), elbow=(-0.55, 0.25, -0.8), shaft=(0.06, -1.0, 0.16), knuckles=(0.0, -0.05, -1.0),
                  fist=(52.0, 62.0, 56.0)),
}


# The run leans far forward, so lift the hand clear of the thigh (the flashlight is already held high).
CLIP_OFFSET = {("Run", "Hold"): Vector((-0.03, -0.05, 0.16))}


def hold_tool(arm, kind, clip=""):
    """Override the right arm so it follows the chest while gripping the tool."""
    h = HOLDS[kind]
    chest = bone(arm, "Spine2")
    body = chest.matrix @ chest.bone.matrix_local.inverted()
    rot = body.to_3x3().normalized()
    # Keep the arm mostly upright: take only half of the chest's lean and twist.
    rot = Quaternion().slerp(rot.to_quaternion(), 0.5).to_matrix()
    root = bone(arm, "RightArm").head.copy()
    target = root + rot @ (Vector(h["wrist"]) + CLIP_OFFSET.get((clip, kind), Vector()) - bone(arm, "RightArm").bone.head_local)
    solve_limb(arm, "RightArm", "RightForeArm", "RightHand", target, rot @ Vector(h["elbow"]), Vector((0, -1, 0)))
    shaft = (rot @ Vector(h["shaft"])).normalized()
    knuckles = rot @ Vector(h["knuckles"])
    knuckles = (knuckles - shaft * knuckles.dot(shaft)).normalized()
    pose_hand(arm, "Right", knuckles, shaft.cross(knuckles))
    make_fist(arm, h.get("fist", FINGER_BEND))


def load_with_clip(clip):
    """Return the clean armature plus per-frame poses copied from an existing in-place clip."""
    arm = load_armature()
    scene = bpy.context.scene
    before = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(RIG_DIR, f"Anim_Prisoner_V3_{clip}.fbx"))
    fps = scene.render.fps / scene.render.fps_base
    src = next(o for o in scene.objects if o not in before and o.type == "ARMATURE")
    f0, f1 = (int(round(v)) for v in src.animation_data.action.frame_range)
    for pb in arm.pose.bones:
        c = pb.constraints.new("COPY_ROTATION")
        c.target, c.subtarget = src, pb.name
        if pb.name == PRE + "Hips":
            c = pb.constraints.new("COPY_LOCATION")
            c.target, c.subtarget = src, pb.name
    poses = []
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        poses.append({pb.name: pb.matrix.copy() for pb in arm.pose.bones})
    for pb in arm.pose.bones:
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    bpy.data.objects.remove(src, do_unlink=True)
    scene.render.fps, scene.render.fps_base = int(round(fps)), 1.0
    return arm, poses


def apply_pose(arm, pose):
    for pb in arm.pose.bones:  # parents come first
        pb.matrix = pose[pb.name]
        if pb.parent:
            pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
        bpy.context.view_layer.update()


def build_clip(clip, kind):
    arm, poses = load_with_clip(clip)
    for f, pose in enumerate(poses):
        apply_pose(arm, pose)
        hold_tool(arm, kind, clip)
        key_pose(arm, snapshot(arm), f)
    export(arm, f"Anim_Prisoner_V3_{clip}_{kind}", len(poses) - 1)


def build_fp_arm(name="SM_Prisoner_V3_FPArm", wrist_bend=0.0):
    """Cut the right arm from the fist-posed body and store it in the tool's frame.

    wrist_bend tips the hand toward the little finger, so a flashlight can point along the forearm.
    """
    arm = load_armature()
    mesh = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    reset(arm)
    hand = bone(arm, "RightHand")
    bend = Quaternion(UP, math.radians(-wrist_bend)).to_matrix()
    set_world_rot(arm, hand, bend @ hand.matrix.to_3x3().normalized())
    make_fist(arm)
    to_tool = tool_matrix(arm).inverted()
    baked = bpy.data.meshes.new_from_object(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    rest_x = [v.co.x for v in mesh.data.vertices]
    baked.transform(to_tool @ mesh.matrix_world)
    obj = bpy.data.objects.new(name, baked)
    bpy.context.collection.objects.link(obj)

    import bmesh
    bm = bmesh.new()
    bm.from_mesh(baked)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for i, v in enumerate(bm.verts) if rest_x[i] > -0.27], context="VERTS")
    # Lengthen the sleeve past the elbow so its open end stays off screen during a swing.
    back = (to_tool.to_3x3() @ Vector((1, 0, 0))).normalized() * 0.55
    ends = bmesh.ops.extrude_edge_only(bm, edges=[e for e in bm.edges if e.is_boundary])["geom"]
    bmesh.ops.translate(bm, vec=back, verts=[g for g in ends if isinstance(g, bmesh.types.BMVert)])
    bm.to_mesh(baked)
    bm.free()
    return arm, mesh, obj


def export_fp_arm(name, wrist_bend):
    _, _, obj = build_fp_arm(name, wrist_bend)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(RIG_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, mesh_smooth_type="FACE",
                             axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", path_mode="STRIP")
    print("[FPARM_OK]", path, len(obj.data.vertices))


if __name__ == "__main__":
    # blender -b -P <this> -- Flash   rebuilds only the flashlight clips (no args: every clip and both first-person arms)
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for clip_name in ("Idle", "Walk", "Run", "Jump"):
        for hold_kind in HOLDS:
            if not only or hold_kind in only:
                build_clip(clip_name, hold_kind)
    if not only:
        export_fp_arm("SM_Prisoner_V3_FPArm", 0.0)
        export_fp_arm("SM_Prisoner_V3_FPArm_Flash", 75.0)
