"""Optimize, auto-rig (12-bone humanoid), and animate (Idle/Walk/Run) the new Slim Prisoner & Chubby Guard GLBs."""

import math
import os
import bpy
import bmesh
from mathutils import Matrix, Vector

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
CHAR_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters")
RIGGED_DIR = os.path.join(CHAR_DIR, "Rigged")
TEX_DIR = os.path.join(CHAR_DIR, "Textures")
PREVIEW_PATH = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\characters_v2_preview.png"
FPS = 30

os.makedirs(RIGGED_DIR, exist_ok=True)
os.makedirs(TEX_DIR, exist_ok=True)

CHARACTERS = [
    {
        "name": "SK_Prisoner_V2",
        "anim_prefix": "Anim_Prisoner_V2",
        "glb": r"c:\Users\Taha\Downloads\20261209212357_8ce51caf.glb",
        "target_h": 1.70,
        "target_tris": 22000,
        "is_chubby": False,
    },
    {
        "name": "SK_Guard_V2",
        "anim_prefix": "Anim_Guard_V2",
        "glb": r"c:\Users\Taha\Downloads\20261209212546_1d5ea823.glb",
        "target_h": 1.78,
        "target_tris": 22000,
        "is_chubby": True,
    },
]


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = FPS


def find_upstream_image(sock, visited=None):
    if visited is None:
        visited = set()
    if not sock or not sock.is_linked:
        return None
    node = sock.links[0].from_node
    if node in visited:
        return None
    visited.add(node)
    if node.type == "TEX_IMAGE" and node.image:
        return node.image
    for inp in node.inputs:
        im = find_upstream_image(inp, visited)
        if im:
            return im
    return None


def save_texture(img, out_path, max_size=2048):
    if img.size[0] > max_size or img.size[1] > max_size:
        img.scale(max_size, max_size)
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()


def extract_pbr_textures(obj, base_name):
    saved = {}
    for mat in obj.data.materials:
        if not mat or not mat.use_nodes:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        bc_im = find_upstream_image(bsdf.inputs.get("Base Color"))
        orm_im = find_upstream_image(bsdf.inputs.get("Roughness")) or find_upstream_image(bsdf.inputs.get("Metallic"))
        nrm_im = find_upstream_image(bsdf.inputs.get("Normal"))
        for tag, im in (("BaseColor", bc_im), ("ORM", orm_im), ("Normal", nrm_im)):
            if im and tag not in saved and im.size[0] > 0:
                out_path = os.path.join(TEX_DIR, f"T_{base_name}_{tag}.png")
                save_texture(im, out_path, max_size=2048)
                saved[tag] = out_path
    return saved


def point_to_segment_dist(p, a, b):
    ab = b - a
    denom = ab.length_squared
    if denom < 1e-8:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / denom))
    return (p - (a + ab * t)).length


def build_armature(base_name, h, w_x, is_chubby):
    arm_data = bpy.data.armatures.new(f"{base_name}_Skeleton")
    arm_obj = bpy.data.objects.new(f"{base_name}_Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    # Proportional bone layout for Slim Prisoner vs Chubby Guard (pelvis strictly BELOW belt!)
    if is_chubby:
        pelvis_z = h * 0.20
        spine_z = h * 0.34
        neck_z = h * 0.62
        head_top = h * 0.96
        sh_z = h * 0.54
        el_z = h * 0.40
        wr_z = h * 0.25
        torso_half_x = w_x * 0.29
        sh_x = w_x * 0.30
        el_x = w_x * 0.40
        wr_x = w_x * 0.47
        leg_x = w_x * 0.13
        knee_z = h * 0.11
    else:
        pelvis_z = h * 0.33
        spine_z = h * 0.45
        neck_z = h * 0.66
        head_top = h * 0.96
        sh_z = h * 0.59
        el_z = h * 0.44
        wr_z = h * 0.29
        torso_half_x = w_x * 0.18
        sh_x = w_x * 0.19
        el_x = w_x * 0.34
        wr_x = w_x * 0.46
        leg_x = w_x * 0.095
        knee_z = h * 0.18

    layout = {
        "h": h, "w_x": w_x, "pelvis_z": pelvis_z, "spine_z": spine_z, "neck_z": neck_z,
        "sh_z": sh_z, "el_z": el_z, "wr_z": wr_z, "torso_half_x": torso_half_x,
        "sh_x": sh_x, "el_x": el_x, "wr_x": wr_x, "leg_x": leg_x, "knee_z": knee_z,
    }

    bone_specs = [
        ("Root", None, (0.0, 0.0, 0.0), (0.0, 0.0, h * 0.08), False),
        ("Pelvis", "Root", (0.0, 0.0, pelvis_z), (0.0, 0.0, spine_z), True),
        ("Spine", "Pelvis", (0.0, 0.0, spine_z), (0.0, 0.0, neck_z), True),
        ("Head", "Spine", (0.0, 0.0, neck_z), (0.0, 0.0, head_top), True),
        ("UpperArm_L", "Spine", (-sh_x, 0.0, sh_z), (-el_x, 0.0, el_z), True),
        ("LowerArm_L", "UpperArm_L", (-el_x, 0.0, el_z), (-wr_x, -0.04, wr_z), True),
        ("UpperArm_R", "Spine", (sh_x, 0.0, sh_z), (el_x, 0.0, el_z), True),
        ("LowerArm_R", "UpperArm_R", (el_x, 0.0, el_z), (wr_x, -0.04, wr_z), True),
        ("Thigh_L", "Pelvis", (-leg_x, 0.0, pelvis_z), (-leg_x, 0.0, knee_z), True),
        ("Calf_L", "Thigh_L", (-leg_x, 0.0, knee_z), (-leg_x, 0.0, h * 0.03), True),
        ("Thigh_R", "Pelvis", (leg_x, 0.0, pelvis_z), (leg_x, 0.0, knee_z), True),
        ("Calf_R", "Thigh_R", (leg_x, 0.0, knee_z), (leg_x, 0.0, h * 0.03), True),
    ]

    ebones = {}
    bone_segments = {}
    fwd_vec = Vector((0.0, -1.0, 0.0))
    for bname, parent_name, head, tail, use_deform in bone_specs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        eb.use_deform = use_deform
        eb.align_roll(fwd_vec)
        if parent_name is not None:
            eb.parent = ebones[parent_name]
        ebones[bname] = eb
        if use_deform:
            bone_segments[bname] = (Vector(head), Vector(tail))

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj, bone_segments, layout


def smoothstep(edge0, edge1, x):
    if abs(edge1 - edge0) < 1e-6:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def skin_mesh(mesh_obj, arm_obj, bone_segments, layout):
    """Strict anatomical region skinning: ZERO cross-limb contamination (hands stay 100% rigid!)."""
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    if mesh_obj.parent is not None:
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    mesh_obj.vertex_groups.clear()
    for mod in list(mesh_obj.modifiers):
        if mod.type == "ARMATURE":
            mesh_obj.modifiers.remove(mod)

    mesh_obj.parent = arm_obj
    arm_mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = arm_obj

    vgroups = {bname: mesh_obj.vertex_groups.new(name=bname) for bname in bone_segments}
    mw = mesh_obj.matrix_world

    pelvis_z = layout["pelvis_z"]
    spine_z = layout["spine_z"]
    neck_z = layout["neck_z"]
    sh_z = layout["sh_z"]
    el_z = layout["el_z"]
    torso_half_x = layout["torso_half_x"]
    sh_x = layout["sh_x"]
    el_x = layout["el_x"]
    knee_z = layout["knee_z"]
    h = layout["h"]

    for idx, v in enumerate(mesh_obj.data.vertices):
        p = mw @ v.co
        ax = abs(p.x)
        side = "L" if p.x < 0.0 else "R"

        # 1) HEAD REGION (strictly above neck)
        if p.z >= neck_z - 0.02:
            w_head = smoothstep(neck_z - 0.02, neck_z + 0.06, p.z)
            if w_head > 0.001:
                vgroups["Head"].add([idx], w_head, "REPLACE")
            if 1.0 - w_head > 0.001:
                vgroups["Spine"].add([idx], 1.0 - w_head, "REPLACE")
            continue

        # 2) ARM & HAND REGION (outside torso width -> NEVER touches legs or pelvis!)
        # Armpit slopes slightly outward from shoulder down to hand
        arm_boundary_x = torso_half_x * (0.92 if p.z > el_z else 1.02)
        if ax > arm_boundary_x and p.z > h * 0.16:
            ua = f"UpperArm_{side}"
            la = f"LowerArm_{side}"
            # Smooth shoulder blend only right next to torso
            sh_blend = smoothstep(arm_boundary_x, arm_boundary_x + 0.06, ax)
            # Blend UpperArm -> LowerArm around elbow (outermost forearm + hand = 100% LowerArm!)
            dist_along = (ax - sh_x) / max(el_x - sh_x, 0.05)
            w_lower = smoothstep(0.72, 1.15, dist_along)
            w_upper = (1.0 - w_lower) * sh_blend
            w_spine = (1.0 - sh_blend)
            w_la_final = w_lower * sh_blend
            tot = w_spine + w_upper + w_la_final
            if tot < 1e-6:
                vgroups[la].add([idx], 1.0, "REPLACE")
            else:
                if w_spine > 0.001:
                    vgroups["Spine"].add([idx], w_spine / tot, "REPLACE")
                if w_upper > 0.001:
                    vgroups[ua].add([idx], w_upper / tot, "REPLACE")
                if w_la_final > 0.001:
                    vgroups[la].add([idx], w_la_final / tot, "REPLACE")
            continue

        # 3) LEG REGION (strictly below belt/pelvis & inside torso width -> NEVER touches belt or arms!)
        if p.z < pelvis_z:
            th = f"Thigh_{side}"
            cf = f"Calf_{side}"
            w_hip_leg = smoothstep(pelvis_z, pelvis_z - 0.05, p.z)
            w_calf = smoothstep(knee_z + 0.035, knee_z - 0.035, p.z)
            w_pelvis = 1.0 - w_hip_leg
            w_thigh = w_hip_leg * (1.0 - w_calf)
            w_calf_final = w_hip_leg * w_calf
            if ax < 0.025 and p.z > pelvis_z - 0.06:
                vgroups["Pelvis"].add([idx], 1.0, "REPLACE")
            else:
                if w_pelvis > 0.001:
                    vgroups["Pelvis"].add([idx], w_pelvis, "REPLACE")
                if w_thigh > 0.001:
                    vgroups[th].add([idx], w_thigh, "REPLACE")
                if w_calf_final > 0.001:
                    vgroups[cf].add([idx], w_calf_final, "REPLACE")
            continue

        # 4) TORSO REGION (Pelvis <-> Spine only)
        w_spine = smoothstep(pelvis_z, spine_z + 0.08, p.z)
        if w_spine > 0.001:
            vgroups["Spine"].add([idx], w_spine, "REPLACE")
        if 1.0 - w_spine > 0.001:
            vgroups["Pelvis"].add([idx], 1.0 - w_spine, "REPLACE")

    return "ANATOMICAL_STRICT"


def reset_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)


def key_all_bones(arm_obj, frame):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="location", frame=frame)
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def deg_xyz(rx=0.0, ry=0.0, rz=0.0):
    return (math.radians(rx), math.radians(ry), math.radians(rz))


def build_idle_action(arm_obj, is_chubby=False):
    arm_obj.animation_data_clear()
    # Lower A-pose arms naturally down close to legs!
    drop = 24.0 if is_chubby else 34.0
    for f in (0, 15, 30, 45, 60):
        reset_pose(arm_obj)
        pb = arm_obj.pose.bones
        if f in (0, 60):
            pb["Spine"].rotation_euler = deg_xyz(1.5, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(0.0, -4.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(2.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(2.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-10.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-10.0, 0.0, -4.0)
        elif f == 15:
            pb["Pelvis"].location = (0.0, 0.010, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(-1.0, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(-2.0, 9.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, drop - 2.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, -(drop - 2.0))
            pb["LowerArm_L"].rotation_euler = deg_xyz(-14.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-14.0, 0.0, -4.0)
        elif f == 30:
            pb["Spine"].rotation_euler = deg_xyz(2.0, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(1.5, -9.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(3.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(3.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-10.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-10.0, 0.0, -4.0)
        elif f == 45:
            pb["Pelvis"].location = (0.0, 0.010, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(-1.0, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(-1.0, 5.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, drop - 2.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, -(drop - 2.0))
            pb["LowerArm_L"].rotation_euler = deg_xyz(-14.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-14.0, 0.0, -4.0)
        key_all_bones(arm_obj, f)
    return 60


def build_walk_action(arm_obj, is_chubby):
    arm_obj.animation_data_clear()
    waddle = 5.5 if is_chubby else 3.0
    drop = 22.0 if is_chubby else 32.0
    for f in (0, 8, 15, 23, 30):
        reset_pose(arm_obj)
        pb = arm_obj.pose.bones
        if f in (0, 30):
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, -waddle)
            pb["Spine"].rotation_euler = deg_xyz(3.0, 4.0, waddle * 0.5)
            pb["Thigh_L"].rotation_euler = deg_xyz(-24.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(10.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(22.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(16.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(18.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(-18.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-14.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-20.0, 0.0, -4.0)
        elif f == 8:
            pb["Pelvis"].location = (0.0, 0.025, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(4.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-4.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(6.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-8.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(24.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-16.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-16.0, 0.0, -4.0)
        elif f == 15:
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, waddle)
            pb["Spine"].rotation_euler = deg_xyz(3.0, -4.0, -waddle * 0.5)
            pb["Thigh_L"].rotation_euler = deg_xyz(22.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(16.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-24.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(10.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(-18.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(18.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-20.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-14.0, 0.0, -4.0)
        elif f == 23:
            pb["Pelvis"].location = (0.0, 0.025, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(4.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-8.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(24.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-4.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(6.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-16.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-16.0, 0.0, -4.0)
        key_all_bones(arm_obj, f)
    return 30


def build_run_action(arm_obj, is_chubby):
    arm_obj.animation_data_clear()
    waddle = 6.5 if is_chubby else 4.5
    leg_f = 28.0 if is_chubby else 36.0
    leg_b = 24.0 if is_chubby else 32.0
    drop = 20.0 if is_chubby else 28.0
    for f in (0, 5, 10, 15, 20):
        reset_pose(arm_obj)
        pb = arm_obj.pose.bones
        if f in (0, 20):
            pb["Pelvis"].location = (0.0, -0.012, 0.0)
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, -waddle)
            pb["Spine"].rotation_euler = deg_xyz(10.0, 6.0, 2.5)
            pb["Head"].rotation_euler = deg_xyz(-7.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-leg_f, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(18.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(leg_b, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(30.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(30.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(-30.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-32.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-40.0, 0.0, -4.0)
        elif f == 5:
            pb["Pelvis"].location = (0.0, 0.038, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(11.0, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(-8.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-6.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(8.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-14.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(34.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-34.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-34.0, 0.0, -4.0)
        elif f == 10:
            pb["Pelvis"].location = (0.0, -0.012, 0.0)
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, waddle)
            pb["Spine"].rotation_euler = deg_xyz(10.0, -6.0, -2.5)
            pb["Head"].rotation_euler = deg_xyz(-7.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(leg_b, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(30.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-leg_f, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(18.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(-30.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(30.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-40.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-32.0, 0.0, -4.0)
        elif f == 15:
            pb["Pelvis"].location = (0.0, 0.038, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(11.0, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(-8.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-14.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(34.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-6.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(8.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, drop)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, -drop)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-34.0, 0.0, 4.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-34.0, 0.0, -4.0)
        key_all_bones(arm_obj, f)
    return 20


def export_fbx(filepath, objects, bake_anim=False):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        object_types={"ARMATURE", "MESH"} if not bake_anim else {"ARMATURE"},
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=bake_anim,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )


def process_character(cfg):
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=cfg["glb"])

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = cfg["name"]

    # Detach parent & bake world transform into bmesh
    world_mat = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = Matrix.Identity(4)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.transform(bm, matrix=world_mat, verts=bm.verts)

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    cur_h = max(zs) - min(zs)
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmin = min(zs)
    scale = cfg["target_h"] / max(cur_h, 1e-4)

    t_mat = Matrix.Translation((-cx, -cy, -zmin))
    s_mat = Matrix.Scale(scale, 4)
    bmesh.ops.transform(bm, matrix=s_mat @ t_mat, verts=bm.verts)
    bm.to_mesh(obj.data)
    bm.free()

    # Decimate cleanly to budget
    cur_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if cur_tris > cfg["target_tris"]:
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = float(cfg["target_tris"]) / float(cur_tris)
        mod.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    final_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)

    tex_map = extract_pbr_textures(obj, cfg["name"])

    # Compute final dimensions for bone rig
    xs2 = [v.co.x for v in obj.data.vertices]
    zs2 = [v.co.z for v in obj.data.vertices]
    w_x = max(xs2) - min(xs2)
    h = max(zs2) - min(zs2)

    arm_obj, bone_segments, layout = build_armature(cfg["name"], h, w_x, cfg["is_chubby"])
    skin_mode = skin_mesh(obj, arm_obj, bone_segments, layout)

    # Export Bind-Pose SkeletalMesh FBX
    sk_fbx = os.path.join(RIGGED_DIR, f"{cfg['name']}.fbx")
    export_fbx(sk_fbx, [arm_obj, obj], bake_anim=False)

    # Export Idle / Walk / Run Animation FBXs
    scene = bpy.context.scene
    for anim_name, fn in (
        ("Idle", lambda: build_idle_action(arm_obj, cfg["is_chubby"])),
        ("Walk", lambda: build_walk_action(arm_obj, cfg["is_chubby"])),
        ("Run",  lambda: build_run_action(arm_obj, cfg["is_chubby"])),
    ):
        end_f = fn()
        scene.frame_start = 0
        scene.frame_end = end_f
        anim_fbx = os.path.join(RIGGED_DIR, f"{cfg['anim_prefix']}_{anim_name}.fbx")
        export_fbx(anim_fbx, [arm_obj], bake_anim=True)

    print(f"[CHAR_V2_OK] {cfg['name']}: {cur_tris}->{final_tris} tris, H={h:.2f}m, skin={skin_mode}, tex={list(tex_map.keys())}")


def render_walk_check():
    reset_scene()
    for cfg, xoff in zip(CHARACTERS, (-0.85, 0.85)):
        bpy.ops.import_scene.fbx(filepath=os.path.join(RIGGED_DIR, f"{cfg['name']}.fbx"))
        sel = list(bpy.context.selected_objects)
        arm = next((o for o in sel if o.type == "ARMATURE"), None)
        mesh = next((o for o in sel if o.type == "MESH"), None)
        if arm:
            arm.location.x = xoff
            # Pose Idle frame 0 to verify arms hang naturally close to the legs!
            build_idle_action(arm, cfg["is_chubby"])
            bpy.context.scene.frame_set(0)
        bc_path = os.path.join(TEX_DIR, f"T_{cfg['name']}_BaseColor.png")
        if mesh and os.path.exists(bc_path):
            mat = bpy.data.materials.new(f"M_{cfg['name']}")
            mat.use_nodes = True
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(bc_path)
            mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            mesh.data.materials.clear()
            mesh.data.materials.append(mat)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.6
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    cam.location = (0.0, -5.0, 0.92)
    cam.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.context.scene.camera = cam

    bpy.context.scene.render.engine = "BLENDER_WORKBENCH"
    bpy.context.scene.display.shading.color_type = "TEXTURE"
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 720
    bpy.context.scene.render.filepath = PREVIEW_PATH
    bpy.ops.render.render(write_still=True)
    print(f"[CHAR_RUN_CHECK_OK] {PREVIEW_PATH}")


if __name__ == "__main__":
    for cfg in CHARACTERS:
        process_character(cfg)
    render_walk_check()
