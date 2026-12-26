"""
G-209: the okey tiles do not shine any more, and their numbers are darker and sharper. Changes M_OkeyTile where it is (nothing is deleted, every reference
stays), no map is opened. Can run again. The text of the material is LOOK in import_okey_g109.py: change it there, then run this.

  UnrealEditor-Cmd.exe RocketYard.uproject -run=pythonscript -AllowCommandletRendering -script="Tools/UE5/tile_matte_g209.py"
"""
import re

import unreal

MEL, P = unreal.MaterialEditingLibrary, unreal.MaterialProperty
PATH = "/Game/Art/Props/Okey/M_OkeyTile"
root = unreal.Paths.convert_relative_path_to_full(unreal.SystemLibrary.get_project_directory())
with open(root + "Tools/UE5/import_okey_g109.py", encoding="utf-8") as f:
    source = f.read()
look = re.search(r'^LOOK = """(.*?)"""', source, re.S | re.M).group(1).strip()
shine = float(re.search(r'par\("Specular", ([0-9.]+)\)', source).group(1))

m = unreal.load_asset(PATH)
custom, specular = MEL.get_material_property_input_node(m, P.MP_BASE_COLOR), MEL.get_material_property_input_node(m, P.MP_SPECULAR)
if not isinstance(custom, unreal.MaterialExpressionCustom) or not isinstance(specular, unreal.MaterialExpressionScalarParameter):
    raise RuntimeError("[G209] M_OkeyTile is not built as expected: %s, %s" % (custom, specular))
custom.set_editor_property("code", look)
specular.set_editor_property("default_value", shine)
MEL.recompile_material(m)
if not unreal.EditorAssetLibrary.save_asset(PATH, only_if_is_dirty=False):
    raise RuntimeError("[G209] M_OkeyTile was not saved")
unreal.log_warning("[G209] M_OkeyTile saved, specular %.2f, %d characters of LOOK" % (shine, len(custom.get_editor_property("code"))))
