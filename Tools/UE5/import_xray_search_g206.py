"""
G-206: everything of the search at the X-ray that is not code. Can run again; an asset that is there is imported over.

  Tools/Blender/build_xray_search_anims_g206.py  -> Avatar/Anim_Av_Guard_Scan, _Pass, _Take
  Tools/Blender/build_hand_detector_g206.py      -> Security/SM_HandDetector (its sheet T_HandDetector with the dorm's), slot "Lamp" for the game, no collision
  Tools/Audio/make_detector_sounds_g206.py       -> Audio/Environment/SFX_Detector_Beep, _Caught, _Cloth

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="Tools/UE5/import_xray_search_g206.py [clips] [props] [sounds]"      no word: all
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WHAT, sys.argv = sys.argv[1:] or ["clips", "props", "sounds"], sys.argv[:1]
with open(os.path.join(HERE, "import_sports_g179.py"), encoding="utf-8") as f:              # its three steps with other names
    code = f.read().split("\nfor what in WHAT:")[0].replace("[G179]", "[G206]").replace('SourceArt/Audio/Sports/', 'SourceArt/Audio/Environment/')
WORDS = WHAT
exec(compile(code, "import_sports_g179.py", "exec"))
CLIPS = (("Avatar", "Anim_Av_Guard_Scan", 2.4), ("Avatar", "Anim_Av_Guard_Pass", 1.8), ("Avatar", "Anim_Av_Guard_Take", 1.2))
SOUNDS, WAVES = "/Game/Audio/Environment", (("SFX_Detector_Beep", .08), ("SFX_Detector_Caught", 1.20), ("SFX_Detector_Cloth", .38))


def detector():
    sheet = ["T_HandDetector_" + s for s in ("BC", "N", "ORM")]
    west.import_textures(sheet)
    mi = west.instance("MI_Dorm_HandDetector", "M_Dorm_Baked", dict(zip(("BC", "N", "ORM"), sheet)))
    unreal.load_module("StaticMeshEditor")
    sm = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.new_object(unreal.StaticMeshEditorSubsystem)
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_textures, o.import_materials, o.import_as_skeletal = True, False, False, False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs, d.auto_generate_collision = True, False, False
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    m = task(west.SRC + "SM_HandDetector.fbx", "/Game/Art/Security", "SM_HandDetector", o)
    if not m:
        return log("SM_HandDetector: not imported", False)
    slots = [str(s.material_slot_name) for s in m.static_materials]
    for i, s in enumerate(slots):
        if s != "Lamp":
            m.set_material(i, mi)
    sm.remove_collisions(m)
    saved, b = EAL.save_loaded_asset(m, only_if_is_dirty=False), m.get_bounding_box()
    log("SM_HandDetector z %.1f..%.1f cm, %d triangles, slots %s, saved %s" % (b.min.z, b.max.z, m.get_num_triangles(0), slots, saved), saved and "Lamp" in slots and len(slots) == 2)


for what in WORDS:
    {"clips": clips, "props": detector, "sounds": sounds}[what]()
log("zz done, %d wrong %s" % (len(bad), bad))
