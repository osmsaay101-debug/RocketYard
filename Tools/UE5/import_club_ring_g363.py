"""G-363: the ring on the club ship: the loose models of Tools/Blender/build_club_ring_g363.py, the recorded gong and DT_ClubRing. Safe to run again.
  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_club_ring_g363.py [mesh] [sound] [table]"   (nothing named: all)
"""
import glob
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.SystemLibrary.get_project_directory(), "Tools", "UE5"))
import import_ships_g50 as kit  # noqa: E402

EAL, old = kit.EAL, kit.old
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
ASKED = [a for a in sys.argv[1:] if a in ("mesh", "sound", "table")] or ["mesh", "sound", "table"]


def log(m):
    unreal.log_warning("VV [G363] " + m)


def meshes():
    sm, dest = old.subsystem(), "/Game/Art/Ships/Club"
    for f in sorted(glob.glob(kit.SRC + "SM_ClubRing_*.fbx")):
        n = os.path.basename(f)[:-4]
        if EAL.does_asset_exist(dest + "/" + n):
            was = unreal.load_asset(dest + "/" + n)
            sm.remove_lods(was)
            was.set_editor_property("static_materials", [])
        mesh = old.mesh_task(f, dest, n)
        if not mesh:
            log("FAILED " + n)
            continue
        for i, s in enumerate(mesh.static_materials):
            mesh.set_material(i, kit.slot_material(str(s.material_slot_name)))
        for i in range(sm.get_lod_count(mesh)):
            b = sm.get_lod_build_settings(mesh, i)
            b.set_editor_property("use_full_precision_u_vs", True)
            b.set_editor_property("generate_lightmap_u_vs", False)
            sm.set_lod_build_settings(mesh, i, b)
        sm.remove_collisions(mesh)
        bs = mesh.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)   # AClubRing has shapes of its own
        mesh.set_editor_property("body_setup", bs)
        EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
        old.report(sm, mesh)


def sound():
    like = unreal.load_asset("/Game/Audio/Club/SFX_Club_Cheer")
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = ROOT + "SourceArt/Audio/Club/SFX_Club_Gong.wav", "/Game/Audio/Club", "SFX_Club_Gong"
    t.replace_existing, t.automated, t.save = True, True, False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    wave = unreal.load_asset("/Game/Audio/Club/SFX_Club_Gong")
    for k in ("attenuation_settings", "sound_class_object", "concurrency_set", "volume", "pitch", "virtualization_mode", "sound_submix_object"):
        wave.set_editor_property(k, like.get_editor_property(k))
    log("gong %.2f s saved=%s" % (wave.get_editor_property("duration"), EAL.save_loaded_asset(wave, False)))


def table():
    path = "/Game/Data/DT_ClubRing"
    t = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
    if not t:
        f = unreal.DataTableFactory()
        f.struct = unreal.load_object(None, "/Script/RocketYard.RYClubRingRow")
        t = unreal.AssetToolsHelpers.get_asset_tools().create_asset("DT_ClubRing", "/Game/Data", unreal.DataTable, f)
    lib = unreal.DataTableFunctionLibrary
    ok = lib.fill_data_table_from_csv_file(t, ROOT + "Content/Data/DT_ClubRing.csv")
    EAL.save_loaded_asset(t, False)
    log("table ok=%s prize %s rest %s" % (ok, lib.get_data_table_column_as_string(t, "DayiPrize"), lib.get_data_table_column_as_string(t, "DayiRest")))


for step in ASKED:
    {"mesh": meshes, "sound": sound, "table": table}[step]()
