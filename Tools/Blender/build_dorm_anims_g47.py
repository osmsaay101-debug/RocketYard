"""G-47: the two body clips of the dorm interactions, on the 65-bone Mixamo prisoner V3 skeleton.

Anim_Prisoner_V3_Sit_Toilet  4 s loop: sitting on the toilet chair (SM_Toilet_Chair), leaning forward, forearms on the knees,
                             breathing, one strain with a head drop in the loop.
Anim_Prisoner_V3_Lie_Bed     4 s loop: lying on his back on the prison bed (SM_PrisonBed), head on the pillow, right hand
                             beside / under the head, left hand on the belly, one knee up, slow breathing.

Built with the world-space IK helpers of build_prisoner_v3_carry_shove.py / build_reaction_anims.py. The character faces
Blender -Y (Unreal +X of the seat point), his left is +X (Unreal -Y), z = 0 is the floor.
The origin of both clips (the seat point) is the furniture's own origin on the floor, turned like the furniture:
    toilet: point = chair origin, +X = the way the chair faces     bed: point = bed origin, +X = from the pillow to the feet

Run:     blender -b -P Tools/Blender/build_dorm_anims_g47.py [-- toilet|bed]
Preview: blender -b -P Tools/Blender/build_dorm_anims_g47.py -- --preview <folder with copies of the furniture FBX> [toilet|bed]
         (body on the real furniture from several sides, plus how deep the skin goes into it; exports nothing)
"""

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_carry_shove as base  # noqa: E402
from build_prisoner_v3_carry_shove import bone, key_pose, lean, load_armature, move_hips, reset, snapshot  # noqa: E402
import build_reaction_anims as rx  # noqa: E402
from build_reaction_anims import limb_arm, limb_leg  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PREVIEW = ARGS[1] if ARGS[:1] == ["--preview"] else None
ONLY = [a for a in (ARGS[2:] if PREVIEW else ARGS)]
rx.PREVIEW = None

TAU = 2.0 * math.pi
CX = 0.033          # the rest pose stands 3.3 cm beside its own origin: every clip here is centred on x = 0
LAST = 120          # 4 s at 30 fps
STEP = 2
EYE = Vector((CX, -0.20, 1.43))  # between the eyes in the rest pose


def bump(t, start, end, ramp):
    """0 outside start..end of the loop, 1 inside, smooth ramps."""
    up = min(max((t - start) / ramp, 0.0), 1.0)
    down = min(max((end - t) / ramp, 0.0), 1.0)
    return rx.smooth(up) * rx.smooth(down)


def eye(arm):
    pb = bone(arm, "Head")
    return pb.matrix @ pb.bone.matrix_local.inverted() @ EYE


# --- toilet --------------------------------------------------------------------------------------

def toilet_pose(arm, t):
    b = math.sin(TAU * 2.0 * t)              # two breaths in the loop
    s = bump(t, 0.42, 0.86, 0.12)            # the strain
    shake = s * math.sin(TAU * 22.0 * t)     # trembling while it lasts (whole periods: the loop stays closed)
    reset(arm)
    move_hips(arm, (-CX, -0.21, -0.115 + 0.004 * s))
    lean(arm, "Hips", 8.0)
    lean(arm, "Spine", 11.0 + 5.0 * s + 0.4 * shake)
    lean(arm, "Spine2", 7.0 + 1.2 * b * (1.0 - s) + 4.0 * s)
    lean(arm, "Head", -14.0 - 0.8 * b * (1.0 - s) + 20.0 * s + 0.8 * shake, 3.0 * math.sin(TAU * t) * (1.0 - s))
    for side, k in (("Left", 1.0), ("Right", -1.0)):
        limb_leg(arm, side, (k * 0.160, -0.45, 0.094), (k * 0.10, -1.0, 0.6), (k * 0.10, -1.0, 0.0))
        knee = bone(arm, side + "Leg").head
        wrist = Vector((k * 0.172, knee.y - 0.065, knee.z + 0.125 + 0.002 * b))
        limb_arm(arm, side, wrist, (k * 1.0, 0.35, -0.15), (-k * 0.16, -0.65, -0.75), (-k * 0.20, 0.60, -0.75), 14.0 + 22.0 * s)
    return snapshot(arm)


# --- bed -----------------------------------------------------------------------------------------

def bed_pose(arm, t):
    b = math.sin(TAU * t)                    # one slow breath
    reset(arm)
    move_hips(arm, (-CX, -0.235, 0.035))
    lean(arm, "Hips", -96.5)
    lean(arm, "Spine", 2.0)
    lean(arm, "Spine2", 5.0 - 1.4 * b)
    lean(arm, "Head", 17.0 + 1.0 * b)
    limb_leg(arm, "Left", (0.16, -0.735, 0.690), (0.25, -0.1, 1.0), (0.22, -0.30, 1.0))
    limb_leg(arm, "Right", (-0.13, -0.42, 0.690), (-0.10, -0.2, 1.0), (-0.05, -1.0, 0.05))
    c = bone(arm, "Spine2").head
    limb_arm(arm, "Left", (0.13, c.y - 0.20, 0.985 + 0.007 * b), (1.0, 0.1, -0.2), (-0.9, -0.25, -0.1), (-0.1, 0.0, -1.0), 16.0)
    limb_arm(arm, "Right", (-0.33, 0.66, 0.68), (-1.0, -0.2, -0.05), (0.85, 0.45, 0.0), (0.0, 0.0, 1.0), 14.0)
    return snapshot(arm)


CLIPS = {
    "toilet": ("Anim_Prisoner_V3_Sit_Toilet", toilet_pose, "SM_Toilet_Chair"),
    "bed": ("Anim_Prisoner_V3_Lie_Bed", bed_pose, "SM_PrisonBed"),
}


def build(key):
    name, pose_at, _ = CLIPS[key]
    arm = load_armature()
    poses = [pose_at(arm, f / LAST) for f in range(0, LAST, STEP)]
    eyes = []
    for p in poses:
        rx.apply_pose(arm, p)
        e = eye(arm)
        eyes.append((-e.y * 100.0, -e.x * 100.0, e.z * 100.0))  # Unreal cm in the seat point's own axes
    eyes = np.array(eyes)
    hips = bone(arm, "Hips").head.copy()
    reset(arm)
    for i, p in enumerate(poses + poses[:1]):
        key_pose(arm, p, i * STEP)
    print(f"[EYE] {name}: mean {eyes.mean(0).round(1)}, min {eyes.min(0).round(1)}, max {eyes.max(0).round(1)} cm (seat point local, Unreal)")
    print(f"[HIPS] {name}: {[round(v, 1) for v in (-hips.y * 100, -hips.x * 100, hips.z * 100)]} cm")
    return arm, name


# --- preview -------------------------------------------------------------------------------------

def textured(ob, path):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    n = m.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path)
    m.node_tree.nodes.active = n
    ob.data.materials.clear()
    ob.data.materials.append(m)


def world_co(ob):
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    m = np.array(ob.matrix_world)
    return co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def inside(tree, p):
    """Inside a closed mesh: odd number of hits in two unlike directions."""
    for d in (Vector((0.13, 0.27, 0.95)).normalized(), Vector((-0.71, 0.21, 0.67)).normalized()):
        q, n = p.copy(), 0
        while True:
            hit = tree.ray_cast(q, d)
            if hit[0] is None:
                break
            n += 1
            q = hit[0] + d * 1e-5
        if n % 2 == 0:
            return False
    return True


def preview(key, folder):
    arm, name = build(key)
    furniture = CLIPS[key][2]
    scene = bpy.context.scene
    body = next(o for o in scene.objects if o.type == "MESH")
    textured(body, os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "Textures", "T_SK_Prisoner_V3_BaseColor.png"))
    before = set(scene.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(folder, furniture + ".fbx"))
    new = [o for o in scene.objects if o not in before]
    prop = next(o for o in new if o.type == "MESH" and not o.name.startswith("UCX"))
    for o in new:
        o.hide_render = o is not prop  # collision boxes
    prop.matrix_world = Matrix.Rotation(-math.pi / 2.0, 4, "Z") @ prop.matrix_world  # furniture +X -> Blender -Y
    bpy.context.view_layer.update()
    if key == "toilet":
        textured(prop, os.path.join(base.ROOT, "SourceArt", "Art", "Props", "Textures", "T_SM_Toilet_Chair_BaseColor.png"))
    pc = world_co(prop)
    faces = [tuple(p.vertices) for p in prop.data.polygons]
    tree = BVHTree.FromPolygons([Vector(v) for v in pc], faces)
    names = {g.index: g.name[len(base.PRE):] for g in body.vertex_groups}
    owner = np.array([names[max(v.groups, key=lambda g: g.weight).group] for v in body.data.vertices])
    for f in (0, 72):
        scene.frame_set(f)
        co = world_co(body)
        deep = {}
        for i, v in enumerate(co):
            if key == "toilet":
                p = Vector(v)
                near = tree.find_nearest(p, 0.12)
                if near[0] is None or not inside(tree, p):
                    continue
                d = near[3]
            else:  # soft mattress: how far under the surface straight above
                up = tree.ray_cast(Vector((v[0], v[1], 3.0)), Vector((0, 0, -1)))
                if up[0] is None or v[2] >= up[0].z or v[2] < 0.4:
                    continue
                d = up[0].z - v[2]
            deep.setdefault(owner[i], []).append(d * 100.0)
        print(f"[SKIN] {name} frame {f}: lowest {co[:, 2].min() * 100:.1f} cm, x {co[:, 0].min() * 100:.0f}..{co[:, 0].max() * 100:.0f}, "
              f"y {co[:, 1].min() * 100:.0f}..{co[:, 1].max() * 100:.0f}; inside furniture (count, deepest cm): "
              + ", ".join(f"{k} {len(v)}/{max(v):.1f}" for k, v in sorted(deep.items(), key=lambda kv: -max(kv[1]))))
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light, sh.color_type, sh.show_cavity, sh.show_shadows = "STUDIO", "TEXTURE", True, False
    scene.view_settings.view_transform = "Standard"
    scene.world = bpy.data.worlds.new("w")
    scene.world.color = (0.35, 0.38, 0.42)
    scene.render.resolution_x, scene.render.resolution_y = 640, 560
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    if key == "toilet":
        at, cam.data.ortho_scale = Vector((0, -0.18, 0.72)), 1.95
        views = [((3, 0, 0.3), 0), ((-3, -0.6, 0.6), 0), ((0.4, -3, 0.5), 0), ((3, -0.1, 0.3), 72), ((-2, -3, 1.6), 72), ((0.5, -1.6, -1.2), 0)]
    else:
        at, cam.data.ortho_scale = Vector((0, 0, 0.62)), 2.15
        views = [((3, 0, 0.25), 0), ((-3, -0.2, 0.6), 0), ((0, 0.001, 3), 0), ((2.2, -2.4, 2.0), 0), ((-2.4, 1.6, 1.6), 30), ((0, -3, 0.8), 90)]
    tiles = []
    for d, f in views:
        scene.frame_set(f)
        d = Vector(d)
        cam.location = at + d
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(folder, "_tile.png")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(scene.render.filepath, check_existing=False)
        tiles.append(np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4))
        bpy.data.images.remove(im)
    a = np.concatenate([np.concatenate(tiles[:3], 1), np.concatenate(tiles[3:], 1)][::-1], 0)
    a[..., 3] = 1.0
    out = bpy.data.images.new("o", a.shape[1], a.shape[0])
    out.pixels = a.ravel()
    out.filepath_raw, out.file_format = os.path.join(folder, name + ".png"), "PNG"
    out.save()
    os.remove(os.path.join(folder, "_tile.png"))
    print("[SHEET]", out.filepath_raw)


if __name__ == "__main__":
    for key in CLIPS:
        if ONLY and key not in ONLY:
            continue
        if PREVIEW:
            preview(key, PREVIEW)
        else:
            arm, name = build(key)
            base.export(arm, name, LAST)
