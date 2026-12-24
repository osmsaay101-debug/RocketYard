"""
G-31: the playable football and basketball of the dorm island, and the yard fire taken away.

  import  kick and throw clips, ball sounds, the hoop's collision mesh (no net, so a ball falls through the ring)
  map     removes the burn barrel with its light and sound, swaps the two still balls for ASportsBall, tags goals and hoop
  check   logs what is in the map and where the hands are in the carry pose

Run "map" again after place_dorm_west_g27.py map (that one puts the still balls back).

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/place_dorm_balls_g31.py import"
"""
import sys

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
DORM, RIG, SND = "/Game/Art/DormIsland", "/Game/Art/Characters/Rigged", "/Game/Audio/Environment"
SRC = unreal.SystemLibrary.get_project_directory() + "SourceArt/"
EAL = unreal.EditorAssetLibrary
FIRE = ("Dorm_BurnBarrel_Main", "Dorm_Light_BurnBarrel", "MapV2_Amb_Fire_DormYard")
KICK = ["SFX_Ball_Kick_01", "SFX_Ball_Kick_02"]
BOUNCE = ["SFX_Ball_Bounce_01", "SFX_Ball_Bounce_02", "SFX_Ball_Bounce_03"]
RIM = "SFX_Ball_Rim_01"
ARMS = "SM_Prisoner_V3_FPArms_Ball"


def log(m):
    unreal.log_warning("VV [G31] " + m)


def run(filename, dest, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = SRC + filename, dest, name
    t.replace_existing = t.automated = True
    t.save = False
    if options:
        t.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return unreal.load_asset(dest + "/" + name)


def do_import():
    for n in ("Anim_Prisoner_V3_Kick", "Anim_Prisoner_V3_BallThrow"):
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = False, False, False, False
        o.import_animations = True
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_ANIMATION
        o.skeleton = unreal.load_asset(RIG + "/SK_Prisoner_V3_Clean_Skeleton")
        a = run("Art/Characters/Rigged/%s.fbx" % n, RIG, n, o)
        a.set_editor_property("enable_root_motion", False)
        EAL.save_asset(RIG + "/" + n, only_if_is_dirty=False)
        log("%s %.3f s" % (n, a.get_play_length()))

    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.auto_generate_collision = False
    o.static_mesh_import_data.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    arms = run("Art/Characters/Rigged/%s.fbx" % ARMS, RIG, ARMS, o)
    skin = {str(m.material_slot_name): m.material_interface for m in unreal.load_asset(RIG + "/SM_Prisoner_V3_FPArm").static_materials}
    for i, m in enumerate(arms.static_materials):
        arms.set_material(i, skin.get(str(m.material_slot_name), list(skin.values())[0]))
    EAL.save_asset(RIG + "/" + ARMS, only_if_is_dirty=False)
    b = arms.get_bounding_box()
    log("arms %s, x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % ([m.material_interface.get_name() for m in arms.static_materials], b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z))

    for n in KICK + BOUNCE + [RIM]:
        s = run("Audio/Environment/%s.wav" % n, SND, n)
        EAL.save_asset(SND + "/" + n, only_if_is_dirty=False)
        log("%s %.2f s" % (n, s.get_editor_property("duration")))

    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.generate_lightmap_u_vs = False
    o.static_mesh_import_data.auto_generate_collision = False
    col = run("Art/DormIsland/SM_Dorm_Hoop_Col.fbx", DORM, "SM_Dorm_Hoop_Col", o)
    trace = unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
    col.get_editor_property("body_setup").set_editor_property("collision_trace_flag", trace)
    EAL.save_asset(DORM + "/SM_Dorm_Hoop_Col", only_if_is_dirty=False)
    hoop = unreal.load_asset(DORM + "/SM_Dorm_Hoop")
    hoop.set_editor_property("complex_collision_mesh", col)
    EAL.save_asset(DORM + "/SM_Dorm_Hoop", only_if_is_dirty=False)
    a, b = hoop.get_bounding_box(), col.get_bounding_box()
    log("hoop x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f, collision x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % tuple(
        v for q in (a, b) for v in (q.min.x, q.max.x, q.min.y, q.max.y, q.min.z, q.max.z)))


def load():
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem), unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def ground_under(world, ball):
    """How high a ball lies does not say where the ground is: a football has grown since it was placed (G-113)"""
    p = ball.get_actor_location()
    h = unreal.SystemLibrary.line_trace_single(world, p + unreal.Vector(0, 0, 20), p - unreal.Vector(0, 0, 60),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [ball], unreal.DrawDebugTrace.NONE, True)
    t = h.to_tuple() if h else None
    return t[4] if t and t[0] else p - unreal.Vector(0, 0, ball.ball_radius)


def do_map():
    sub, world = load()
    gone, spots = [], {}
    for a in sub.get_all_level_actors():
        n = a.get_actor_label()
        if n in FIRE or n.startswith("G31_"):
            if n.startswith("G31_"):
                spots[n[4:]] = (ground_under(world, a), a.get_actor_rotation())
            gone.append(n)
            sub.destroy_actor(a)
        elif n.endswith("_Dorm_Football") or n.endswith("_Dorm_Basketball"):
            spots[n.split("_Dorm_")[1]] = (a.get_actor_location() - unreal.Vector(0, 0, 11 if "Foot" in n else 12), a.get_actor_rotation())
            gone.append(n)
            sub.destroy_actor(a)
        elif n.endswith("_Dorm_Hoop") or n.endswith("_Dorm_Goal"):
            a.set_editor_property("tags", ["RY_Hoop" if n.endswith("Hoop") else "RY_Goal"])
            log("tagged %s %s" % (n, a.tags))
    for name, kind, radius, bounce in (("Football", unreal.SportsBallType.FOOTBALL, 19.0, 0.62), ("Basketball", unreal.SportsBallType.BASKETBALL, 16.0, 0.76)):
        ground, rot = spots[name]
        at = ground + unreal.Vector(0, 0, radius)
        a = sub.spawn_actor_from_class(unreal.SportsBall, at, rot)
        a.set_actor_label("G31_" + name)
        a.set_folder_path("DormIsland/West")
        for k, v in dict(ball_type=kind, ball_mesh=unreal.load_asset("%s/SM_Dorm_%s" % (DORM, name)), ball_radius=radius, bounciness=bounce,
                         kick_sounds=[unreal.load_asset(SND + "/" + s) for s in KICK], bounce_sounds=[unreal.load_asset(SND + "/" + s) for s in BOUNCE],
                         hands_mesh=unreal.load_asset(RIG + "/" + ARMS), metal_sound=unreal.load_asset(SND + "/" + RIM), sound_attenuation=unreal.load_asset(SND + "/ATT_ToolHits")).items():
            a.set_editor_property(k, v)
        a.set_actor_location(at, False, True)  # runs the construction script with the values above
        log("%s at %s" % (name, at))
    log("removed %s, saved %s" % (gone, unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)))


def do_check():
    sub, world = load()
    for a in sub.get_all_level_actors():
        n = a.get_actor_label()
        if "ball" in n.lower() or n in FIRE or "RY_Hoop" in [str(t) for t in a.tags] or "RY_Goal" in [str(t) for t in a.tags]:
            log("%s %s %s tags %s" % (n, a.get_class().get_name(), a.get_actor_location(), [str(t) for t in a.tags]))
        if isinstance(a, unreal.SportsBall):
            m = a.get_component_by_class(unreal.StaticMeshComponent)
            s = a.get_component_by_class(unreal.SphereComponent)
            log("  mesh %s, sphere %.1f, sounds %d %d" % (m.static_mesh.get_name(), s.get_unscaled_sphere_radius(), len(a.kick_sounds), len(a.bounce_sounds)))
        if "RY_Hoop" in [str(t) for t in a.tags]:
            # a ball of 16 cm dropped through the ring, and one beside it on the ring
            p = a.get_actor_location()
            for dx in (0.0, 5.0, 22.0):
                h = unreal.SystemLibrary.sphere_trace_single(world, p + unreal.Vector(dx, 0, 350), p + unreal.Vector(dx, 0, 40), 16.0,
                                                             unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
                t = h.to_tuple() if h else None
                log("  drop at %+.0f cm: %s" % (dx, "stops at height %.0f on %s" % (t[4].z - p.z, t[9].get_actor_label() if t[9] else "?") if t and t[0] else "falls through"))
    lib = unreal.AnimPoseExtensions
    for clip, at in (("Anim_Prisoner_V3_Carry", 0.0), ("Anim_Prisoner_V3_BallThrow", 0.18)):
        pose = lib.get_anim_pose_at_time(unreal.load_asset(RIG + "/" + clip), at, unreal.AnimPoseEvaluationOptions())
        q = [lib.get_bone_pose(pose, b, unreal.AnimPoseSpaces.WORLD).translation for b in ("LeftHand", "RightHand")]
        log("%s hands %s %s, %.0f apart" % (clip, q[0], q[1], (q[0] - q[1]).length()))


if __name__ == "__main__":
    for step in [a for a in sys.argv if a in ("import", "map", "check")]:
        {"import": do_import, "map": do_map, "check": do_check}[step]()
