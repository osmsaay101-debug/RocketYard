"""F1-15: give placeholder-looking models a style-guide (B, flat palette) material and ground floating stones.

Run inside the editor (it saves and quits itself):
  UnrealEditor.exe RocketYard.uproject -ExecCmds="py Tools/UE5/fix_f1_15_materials.py" -RenderOffscreen -unattended -nosplash -nosound

Safe to run again: assets are updated in place, stones are only moved when they float.
What it does:
  1. /Game/Art/Materials/Style/M_Prop_Flat: the production copy of the approved style-test master
     (Color parameter, soft top-down gradient, no textures), plus MI_Prop_Flat_<colour> instances.
  2. SM_Tool_Taser gets real materials (it had 4 empty slots, so AI_GuardPatrol painted it with the
     engine's grey BasicShapeMaterial at runtime; with real materials that fallback no longer runs).
  3. Map_Island_Main, K1_QuotaDropoff_Main: the saved instance used a white engine cube with the
     WorldGrid material (BeginPlay swaps it to SM_QuotaBin and drops it by the cube's half height);
     the map now stores SM_QuotaBin itself, standing on the ground.
  4. Map_Island_Main, Dorm_StraitBarrier_*: invisible walls (hidden in game) get MI_Prop_Flat_Metal
     instead of the engine WorldGrid material, so nothing in the map uses an engine material by mistake.
  5. Map_Island_Main, Dorm_Nature_Stone_*: stones whose bottom floats above the ground are lowered
     so they sit SINK_CM into it.
"""
import unreal

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

MAP = "/Game/Maps/Main/Map_Island_Main"
STYLE_DIR = "/Game/Art/Materials/Style"
MASTER = STYLE_DIR + "/M_Prop_Flat"
SOURCE_MASTER = "/Game/Art/StyleTest/M_StyleTest_Flat"
TASER = "/Game/Art/Tools/SM_Tool_Taser"
QUOTA_BIN = "/Game/Art/Props/Gameplay/SM_QuotaBin"
STONE_PREFIX = "Dorm_Nature_Stone_"
BARRIER_PREFIX = "Dorm_StraitBarrier_"   # invisible walls (hidden in game); only the editor shows them
FLOAT_CM = 15.0
SINK_CM = 8.0

# docs/STIL_REHBERI.md section 3
PALETTE = {
    "KoyuMetal": "#34383C",
    "Metal": "#7C8790",
    "Misir": "#D8A82A",
    "Gardiyan": "#2F4B71",
}
# SM_Tool_Taser slot order (see AI_GuardPatrol.cpp): body, hazard stripe, grip, prongs
TASER_SLOTS = ["KoyuMetal", "Misir", "Gardiyan", "Metal"]
TRACE_VISIBILITY = getattr(unreal.TraceTypeQuery, "ECC_VISIBILITY", None) or unreal.TraceTypeQuery.TRACE_TYPE_QUERY1


def log(msg):
    unreal.log("F115 " + msg)


def lin(hex_colour):
    h = hex_colour.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return unreal.LinearColor(out[0], out[1], out[2], 1.0)


def master():
    if not EAL.does_directory_exist(STYLE_DIR):
        EAL.make_directory(STYLE_DIR)
    if not EAL.does_asset_exist(MASTER):
        EAL.duplicate_asset(SOURCE_MASTER, MASTER)
        log("created " + MASTER + " from " + SOURCE_MASTER)
    m = unreal.load_asset(MASTER)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    MEL.recompile_material(m)
    EAL.save_asset(MASTER)
    return m


def instance(parent, key):
    path = "%s/MI_Prop_Flat_%s" % (STYLE_DIR, key)
    if EAL.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        tools = unreal.AssetToolsHelpers.get_asset_tools()
        mi = tools.create_asset("MI_Prop_Flat_" + key, STYLE_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    MEL.set_material_instance_vector_parameter_value(mi, "Color", lin(PALETTE[key]))
    EAL.save_asset(path)
    return mi


def fix_taser(mis):
    mesh = unreal.load_asset(TASER)
    mats = list(mesh.get_editor_property("static_materials"))
    names = []
    for i, sm in enumerate(mats):
        key = TASER_SLOTS[i] if i < len(TASER_SLOTS) else "Metal"
        sm.set_editor_property("material_interface", mis[key])
        names.append("%s=%s" % (sm.get_editor_property("material_slot_name"), key))
    mesh.set_editor_property("static_materials", mats)
    EAL.save_asset(TASER)
    log("taser slots: " + ", ".join(names))


def ground_z(world, x, y, top, ignore):
    hit = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x, y, top), unreal.Vector(x, y, top - 6000.0),
                                                 TRACE_VISIBILITY, False, ignore, unreal.DrawDebugTrace.NONE, True)
    if not hit:
        return None
    h = hit.to_tuple()
    return h[4].z if h[0] else None


def fix_barriers(actors, mi):
    for a in actors:
        if not a.get_actor_label().startswith(BARRIER_PREFIX):
            continue
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            a.modify()
            c.modify()
            for i in range(c.get_num_materials()):
                c.set_material(i, mi)
        log("barrier %s: %s, hidden in game %s" % (a.get_actor_label(), mi.get_name(), a.get_editor_property("hidden")))


def fix_map(mis):
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    world = unreal.EditorLevelLibrary.get_editor_world()
    actors = list(eas.get_all_level_actors())
    ignore = [a for a in actors if a.get_actor_label().startswith(STONE_PREFIX)]

    fix_barriers(actors, mis["Metal"])

    bin_mesh = unreal.load_asset(QUOTA_BIN)
    for a in actors:
        if a.get_class().get_name() == "QuotaDropoffActor":
            comp = a.get_editor_property("dropoff_mesh")
            before = comp.static_mesh.get_path_name() if comp.static_mesh else None
            a.modify()
            comp.modify()
            comp.set_static_mesh(bin_mesh)
            comp.set_editor_property("override_materials", [])
            comp.set_world_scale3d(unreal.Vector(1, 1, 1))
            # BeginPlay used to drop the bin by the cube's half height; with the cube gone, put the bin on the ground here.
            o, e = a.get_actor_bounds(False)
            ground = ground_z(world, o.x, o.y, o.z + e.z + 50.0, [a])
            if ground is not None:
                loc = a.get_actor_location()
                a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z - ((o.z - e.z) - ground)), False, False)
            o2, e2 = a.get_actor_bounds(False)
            log("quota %s: %s -> %s, bottom %.0f, ground %s" % (a.get_actor_label(), before, bin_mesh.get_path_name(), o2.z - e2.z, ground))

    for a in ignore:
        o, e = a.get_actor_bounds(False)
        bottom = o.z - e.z
        top = o.z + e.z + 50.0
        zs = [ground_z(world, o.x + dx * e.x * 0.5, o.y + dy * e.y * 0.5, top, ignore)
              for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
        zs = [z for z in zs if z is not None]
        if not zs:
            log("stone %s: no ground found" % a.get_actor_label())
            continue
        ground = max(zs)
        gap = bottom - ground
        if gap > FLOAT_CM:
            loc = a.get_actor_location()
            a.modify()
            a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z - gap - SINK_CM), False, False)
            log("stone %s: lowered %.0f cm (gap was %.0f)" % (a.get_actor_label(), gap + SINK_CM, gap))
        else:
            log("stone %s: ok (gap %.0f)" % (a.get_actor_label(), gap))

    ok = unreal.EditorLoadingAndSavingUtils.save_map(world, MAP)
    log("map saved: %s" % ok)


try:
    parent = master()
    mis = {k: instance(parent, k) for k in PALETTE}
    fix_taser(mis)
    fix_map(mis)
    log("done")
except Exception as exc:
    import traceback
    log("ERROR " + traceback.format_exc().replace("\n", " | "))
finally:
    unreal.SystemLibrary.execute_console_command(None, "QUIT_EDITOR")
