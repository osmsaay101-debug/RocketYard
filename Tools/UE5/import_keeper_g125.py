"""
G-125: the canteen keeper: body, pictures, material instance, far versions, clips and the rag he wipes with. Made by Tools/Blender/build_keeper_g125.py.
Everything lands beside the ship traders in /Game/Art/Characters/G50 and is written over, never deleted: C++ classes load it in their constructors.

  body    SK_Trader_Canteen (skeleton of V3, 4 LODs), T_Trader_Canteen_BC/N/ORM, MI_Trader_Canteen (child of M_Character_G50)
  clips   Anim_Trader_Canteen_Idle, _Wipe, _Serve, _Greet, _Chain, _Shrug
  rag     SM_Trader_Canteen_Rag, and the sockets Rag and Serve of the right hand
  info    sizes for the report

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_keeper_g125.py body clips rag info"
"""
import os
import sys

import unreal

sys.path.insert(0, unreal.SystemLibrary.get_project_directory() + "Tools/UE5")
import import_characters_g50 as G  # noqa: E402

EAL, D, NAME = unreal.EditorAssetLibrary, G.D, "Trader_Canteen"
V, R = unreal.Vector, unreal.Rotator
FPS, FAR = 30.0, 27                        # frame of Serve in which the hand is furthest
RAG = V(-73.55, -6.20, 97.45)              # under side of the rag in the rest pose, component space (RAG0 and RAG_DROP of the Blender script)
ITEM = V(0.65, 55.5, 92.0)                  # where the thing he serves stands at FAR, component space: on the counter, in the middle of his hand


def log(m):
    unreal.log_warning("VV [G125] " + str(m))


def load(n):
    return unreal.load_asset("%s/%s" % (D, n))


def body():
    G.do_body([NAME])


def clips():
    G.do_idle([NAME])


def bone_at(clip, t, name="RightHand"):
    """Component space transform of a bone, in a clip or (clip None) in the reference pose."""
    P = unreal.AnimPoseExtensions
    if clip is None:
        pose = P.get_reference_pose(load("SK_" + NAME).get_editor_property("skeleton"))
    else:
        pose = P.get_anim_pose_at_time(clip, t, unreal.AnimPoseEvaluationOptions())
    return P.get_bone_pose(pose, name, unreal.AnimPoseSpaces.WORLD)


def socket(sk, name, bone, local):
    """A socket of this mesh only, not of the shared skeleton."""
    s = sk.find_socket(name)
    if s is None or s.get_outer() != sk:
        s = unreal.new_object(unreal.SkeletalMeshSocket, sk)
        s.set_socket_parent(sk, bone)
        sk.add_socket(s, False)
        unreal.SkeletalMeshEditorSubsystem.rename_socket(sk, s.get_editor_property("socket_name"), name)
    s.set_socket_parent(sk, bone)
    s.set_socket_local_transform(local)
    p, q, z = (s.get_editor_property("relative_" + k) for k in ("location", "rotation", "scale"))
    log("socket %s on %s: place (%.5f, %.5f, %.5f) pitch %.2f yaw %.2f roll %.2f scale %.4f" % (s.get_editor_property("socket_name"), s.get_editor_property("bone_name"), p.x, p.y, p.z, q.pitch, q.yaw, q.roll, z.x))


def rag():
    n = "SM_%s_Rag" % NAME
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_as_skeletal, o.import_animations, o.import_materials, o.import_textures = True, False, False, False, False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    d = o.static_mesh_import_data
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("auto_generate_collision", False)
    d.set_editor_property("generate_lightmap_u_vs", False)
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    m = G.task(G.SRC + n + ".fbx", n, D, o)
    m.set_material(0, load("MI_" + NAME))
    nan = m.get_editor_property("nanite_settings")
    nan.enabled = False
    m.set_editor_property("nanite_settings", nan)
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    q = unreal.StaticMeshReductionOptions()
    q.auto_compute_lod_screen_size = False
    q.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=a, screen_size=b) for a, b in ((1.0, 1.0), (.45, .12), (.18, .045))]
    sub.set_lods(m, q)
    EAL.save_loaded_asset(m, only_if_is_dirty=False)
    b = m.get_bounding_box()
    log("%s %s..%s, %d LODs, slots %d" % (n, b.min, b.max, m.get_num_lods(), len(m.static_materials)))
    sk = load("SK_" + NAME)
    M = unreal.MathLibrary
    rel = lambda at, turn, bone: M.make_relative_transform(unreal.Transform(at, turn, V(1, 1, 1)), bone)      # the bones have a scale of 100: the socket takes it back, what hangs on it keeps its size
    socket(sk, "Rag", "RightHand", rel(RAG, R(0, 0, 0), bone_at(None, 0)))
    socket(sk, "Serve", "RightHand", rel(ITEM, R(0, 0, 90), bone_at(load("Anim_%s_Serve" % NAME), FAR / FPS)))          # x of the thing = where he looks
    EAL.save_loaded_asset(sk, only_if_is_dirty=False)


def info():
    sk = load("SK_" + NAME)
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem) or unreal.new_object(unreal.SkeletalMeshEditorSubsystem)
    for n in (NAME, "Trader_Mafia"):
        k = load("SK_" + n)
        out = []
        for i in range(sub.get_lod_count(k)):
            tri = -1
            try:
                dm = unreal.DynamicMesh()
                unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(k, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.RENDER_DATA, lod_index=i))
                tri = dm.get_triangle_count()
            except Exception as e:                                                    # the plug-in may be off
                tri = "? (%s)" % str(e)[:60]
            out.append("LOD%d %s tris %d verts" % (i, tri, sub.get_num_verts(k, i)))
        log("%s: %s" % (n, out))
    for k in ("BC", "N", "ORM"):
        t = load("Textures/T_%s_%s" % (NAME, k))
        o = load("Textures/T_Trader_Mafia_" + k)
        same = all(t.get_editor_property(q) == o.get_editor_property(q) for q in ("compression_settings", "srgb", "lod_group", "max_texture_size", "never_stream"))
        log("T_%s_%s %d x %d, %s, settings as Mafia's %s" % (NAME, k, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("compression_settings"), same))
    for c in ("Idle", "Wipe", "Serve", "Greet", "Chain", "Shrug"):
        a = load("Anim_%s_%s" % (NAME, c))
        log("Anim_%s_%s %.3f s" % (NAME, c, a.get_play_length()))
    # where the hand is in Wipe 0: there the rag can lie on the counter while he does something else
    M = unreal.MathLibrary
    for c, f, s in (("Wipe", 0, "Rag"), ("Serve", 12, "Serve"), ("Serve", FAR, "Serve"), ("Serve", FAR + 1, "Serve")):
        w = M.compose_transforms(sk.find_socket(s).get_socket_local_transform(), bone_at(load("Anim_%s_%s" % (NAME, c)), f / FPS))
        p, r = w.translation, w.rotation.rotator()
        log("%s frame %d: socket %s ahead %.1f, to his right %.1f, up %.1f; in the component pitch %.1f yaw %.1f roll %.1f, scale %.3f" % (c, f, s, p.y, 3.25 - p.x, p.z, r.pitch, r.yaw, r.roll, w.scale3d.x))


if __name__ == "__main__":
    steps = dict(body=body, clips=clips, rag=rag, info=info)
    for w in sys.argv[1:] or list(steps):
        steps[w]()
    log("done")
