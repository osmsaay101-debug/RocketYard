"""
G-167: the dancer and the uncle of the club ship in everybody's new proportions: a head 12 % smaller, broad shoulders over a slim waist.
They are single meshes with faces of their own (build_dancer_g100.py, build_dayi_g100.py), so only the bend of avatar_look_g167.py goes over them; clips, bones and textures stay.

  blender -b --factory-startup -P Tools/Blender/club_look_g167.py -- [Dancer] [Dayi] [look=<png>]
Reads the files as they were before (git show cc68145d:SourceArt/Art/Characters/G50/SK_Club_<Name>.fbx | git lfs smudge > Saved/G161/old/SK_Club_<Name>.fbx).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
import avatar_kit_g161 as AK  # noqa: E402
import avatar_look_g167 as LOOK  # noqa: E402
from avatar_kit_g161 import A, F, np  # noqa: E402

OUT = os.path.join(AK.K.ROOT, "SourceArt", "Art", "Characters", "G50")
SRC = os.path.join(AK.SAVE, "old")
CX = AK.K.RIGS["prisoner"]["cx"]


def picture(path):
    """Before and after, front and side."""
    import math
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    x = 0
    for name in ("Dancer", "Dayi"):
        for folder in (SRC, OUT):
            for yaw in (18, 90):
                have = set(bpy.data.objects)
                bpy.ops.import_scene.fbx(filepath=os.path.join(folder, "SK_Club_%s.fbx" % name))
                new = [o for o in bpy.data.objects if o not in have]
                arm = next(o for o in new if o.type == "ARMATURE")
                arm.location.x, arm.rotation_euler.z = x, arm.rotation_euler.z + math.radians(yaw)
                x += 1.35 if yaw == 18 else .95
                for o in new:
                    if o.type == "MESH":
                        m = bpy.data.materials.new("m")
                        m.use_nodes = True
                        b = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
                        t = m.node_tree.nodes.new("ShaderNodeTexImage")
                        t.image = bpy.data.images.load(os.path.join(OUT, "Textures", "T_Club_%s_BC.png" % name), check_existing=True)
                        m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
                        b.inputs["Roughness"].default_value = .7
                        o.data.materials.clear()
                        o.data.materials.append(m)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale = "ORTHO", x + .2
    cam.location, cam.rotation_euler = (x / 2 - .55, -8, .95), (math.radians(90), 0, 0)
    sc.camera = cam
    for loc, e in (((-3, -6, 5), 900), ((x + 2, -5, 3), 500), ((x / 2, 5, 6), 700)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size, l.location = e, 4, loc
        l.rotation_euler = Vector((x / 2 - loc[0], -loc[1], .9 - loc[2])).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(l)
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    next(q for q in w.node_tree.nodes if q.type == "BACKGROUND").inputs[0].default_value = (.35, .36, .38, 1)
    sc.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "GPU", 24, True
    sc.render.resolution_x, sc.render.resolution_y = 2200, int(2200 * 2.05 / (x + .2))
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("[G167] picture", path)


def main(names):
    AK.Avatar("Hair_Any")                                                                           # fills the joints the bend measures the arms from
    for name in names:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, "SK_Club_%s.fbx" % name))
        arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
            me, M = o.data, np.array(o.matrix_world, np.float64)
            n = len(me.vertices)
            g = np.empty(n * 3, F)
            me.vertices.foreach_get("co", g)
            V = (g.reshape(-1, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3] - (CX, 0, 0)).astype(F)
            # hair, hood and scarf hang from the head: what the head's bone holds goes with the head, also below the chin
            w = np.zeros(n)
            head = {q.index for q in o.vertex_groups if q.name.split(":")[-1].startswith(("Head", "Neck"))}
            for v in me.vertices:
                w[v.index] = sum(q.weight for q in v.groups if q.group in head)
            as_body, as_head = LOOK.bend(V), LOOK.bend(V, True)
            t = np.clip((w - .55) / .4, 0, 1)[:, None].astype(F)
            N = as_body * (1 - t) + as_head * t
            inv = np.linalg.inv(M[:3, :3])
            me.vertices.foreach_set("co", (((N + A(CX, 0, 0)).astype(np.float64) - M[:3, 3]) @ inv.T).astype(F).ravel())
            me.update()
            print("[G167] SK_Club_%s %s: %d points, moved up to %.3f m, height %.3f -> %.3f" % (name, o.name, n, np.linalg.norm(N - V, axis=1).max(), V[:, 2].max(), N[:, 2].max()))
        bpy.ops.object.select_all(action="DESELECT")
        for o in bpy.context.scene.objects:
            if o.type in ("MESH", "ARMATURE"):
                o.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SK_Club_%s.fbx" % name), use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=False, add_leaf_bones=False,
                                 bake_anim=False, axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", path_mode="STRIP")


if __name__ == "__main__":
    a = AK.T.ARGS
    main([n for n in ("Dancer", "Dayi") if n in a] or ["Dancer", "Dayi"])
    for q in a:
        if q.startswith("look="):
            picture(q[5:])
