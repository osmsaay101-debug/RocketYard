"""
F2-13: replaces the dorm's 16 TextRender cell numbers (Dorm_CellNum_NN outside, Dorm_CellNum_In_NN inside) with the
raised number meshes from Tools/Blender/build_cell_number_signs.py, then saves Map_Island_Main.
Outside (on the light plaque) the digits are dark iron, inside (on the dark wall) mustard.

Each number goes where its TextRender was, facing the same way, pushed back until it sits on the surface behind
it (the cell plaque outside, the wall inside), found with a line trace. Re-running it is safe: signs that are already there only get
their material refreshed.

Run as a commandlet:
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script=Tools/UE5/replace_cell_number_textrenders.py
"""

import os
import re

import unreal

MAP = "/Game/Maps/Main/Map_Island_Main"
DEST = "/Game/Art/DormIsland"
SRC = os.path.join(unreal.Paths.project_content_dir(), "Art", "DormIsland")
MAX_PUSH = 40.0   # how far behind the old text to look for the surface (cm)


def log(msg):
    unreal.log_warning("VV [CELLSIGN] " + msg)


# 1) import the meshes
tasks = []
for n in range(1, 9):
    t = unreal.AssetImportTask()
    t.filename = os.path.join(SRC, "SM_CellNumber_%02d.fbx" % n)
    t.destination_path = DEST
    t.destination_name = "SM_CellNumber_%02d" % n
    t.replace_existing = True
    t.automated = True
    t.save = True
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False      # reuse M_CellPlaque_Mustard
    opts.import_textures = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    t.options = opts
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

mustard = unreal.EditorAssetLibrary.load_asset(DEST + "/M_CellPlaque_Mustard")


def dark_iron_material():
    """Near-black painted iron for the numbers on the plaques: the plaque face is light, so dark digits read best."""
    path = DEST + "/M_CellNumber_DarkIron"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    mel = unreal.MaterialEditingLibrary
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_CellNumber_DarkIron", DEST, unreal.Material, unreal.MaterialFactoryNew())
    col = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 0)
    col.set_editor_property("constant", unreal.LinearColor(0.035, 0.032, 0.03, 1.0))
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 200)
    rough.set_editor_property("r", 0.6)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    metal = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 300)
    metal.set_editor_property("r", 0.4)
    mel.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    return mat


dark_iron = dark_iron_material()
meshes = {}
for n in range(1, 9):
    path = "%s/SM_CellNumber_%02d" % (DEST, n)
    mesh = unreal.EditorAssetLibrary.load_asset(path)
    if mustard:
        mesh.set_material(0, mustard)
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    meshes[n] = mesh
log("meshes imported: %d, mustard material %s" % (len(meshes), "found" if mustard else "MISSING"))

# 2) swap them in on the map
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
actors_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

# Signs from an earlier run: just refresh their material (their TextRenders are already gone)
for a in actors_sub.get_all_level_actors():
    lab = a.get_actor_label()
    if lab.startswith("Dorm_CellNumSign_") and isinstance(a, unreal.StaticMeshActor):
        a.modify()
        a.static_mesh_component.set_editor_property("override_materials", [mustard if "_In_" in lab else dark_iron])
        log("refreshed %s" % lab)

replaced = 0
for a in actors_sub.get_all_level_actors():
    label = a.get_actor_label()
    m = re.match(r"^Dorm_CellNum_(In_)?(\d\d)$", label)
    if not m or not isinstance(a, unreal.TextRenderActor):
        continue
    inside, num = bool(m.group(1)), int(m.group(2))
    loc, rot = a.get_actor_location(), a.get_actor_rotation()
    facing = rot.get_forward_vector()
    folder = a.get_folder_path()

    start = loc + facing * 1.0
    end = loc - facing * MAX_PUSH
    hit = unreal.SystemLibrary.line_trace_single(world, start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [a],
                                                 unreal.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[0] if hit and hit[0] else None
    if hit:
        surface = hit.to_tuple()[4] if hasattr(hit, "to_tuple") else hit.location
        where = "on surface %.1f cm behind" % ((loc - surface).length())
    else:
        surface = loc - facing * 3.5
        where = "no surface found, 3.5 cm behind"

    sign = actors_sub.spawn_actor_from_class(unreal.StaticMeshActor, surface + facing * 0.2, rot)
    sign.set_actor_label("Dorm_CellNumSign_%s%02d" % ("In_" if inside else "", num))
    sign.set_folder_path(folder)
    smc = sign.static_mesh_component
    smc.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    smc.set_static_mesh(meshes[num])
    # dark on the light plaque face; inside they stay mustard on the dark wall
    smc.set_editor_property("override_materials", [mustard if inside else dark_iron])
    smc.set_collision_profile_name("NoCollision")
    smc.set_editor_property("cast_shadow", False)
    actors_sub.destroy_actor(a)
    replaced += 1
    log("%s -> %s (%s)" % (label, sign.get_actor_label(), where))

left = [x.get_actor_label() for x in actors_sub.get_all_level_actors() if isinstance(x, unreal.TextRenderActor)]
log("replaced %d, TextRender actors left: %d %s" % (replaced, len(left), left))
unreal.EditorLoadingAndSavingUtils.save_current_level()
log("map saved")
