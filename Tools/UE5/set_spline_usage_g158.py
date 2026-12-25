"""
G-158: the fishing rod bends as spline meshes, so its material must be made for them.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -script="<repo>/Tools/UE5/set_spline_usage_g158.py" -AllowCommandletRendering
"""
import unreal

PATH = "/Game/Art/DormIsland/Materials/M_Dorm_Baked"
mat = unreal.load_asset(PATH)
MEL = unreal.MaterialEditingLibrary
if MEL.has_material_usage(mat, unreal.MaterialUsage.MATUSAGE_SPLINE_MESH):
    unreal.log_warning("VV %s already is" % PATH)
else:
    MEL.set_material_usage(mat, unreal.MaterialUsage.MATUSAGE_SPLINE_MESH)
    MEL.recompile_material(mat)
    unreal.log_warning("VV %s usage=%s saved=%s" % (PATH, MEL.has_material_usage(mat, unreal.MaterialUsage.MATUSAGE_SPLINE_MESH),
                                                    unreal.EditorAssetLibrary.save_loaded_asset(mat, False)))
